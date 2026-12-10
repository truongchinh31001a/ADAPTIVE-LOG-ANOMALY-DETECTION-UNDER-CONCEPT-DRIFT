"""Execute one separately requested, previously frozen V2R stage."""

from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import psutil
from threadpoolctl import threadpool_limits

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_followup import (
    CountPCA,
    calibrated_predictions,
    count_features,
    coverage_tables,
    select_candidate,
)
from adaptive_lad.experiments.baseline_validation import population_metrics
from adaptive_lad.experiments.hdfs import blocks_to_events
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/baseline_followup_v2r.yaml"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def workspace_bytes() -> int:
    total = 0
    for directory, folders, files in os.walk(ROOT):
        folders[:] = [
            name
            for name in folders
            if name
            not in {".git", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
        ]
        for name in files:
            try:
                total += (Path(directory) / name).stat().st_size
            except FileNotFoundError:
                pass
    return total


def acquire_slot(control: Path) -> Path:
    folder = control / "runtime_slots"
    folder.mkdir(exist_ok=True)
    for number in range(2):
        slot = folder / f"worker{number}.json"
        if slot.exists():
            try:
                old = read_json(slot)
                if not psutil.pid_exists(old["pid"]) or (
                    psutil.Process(old["pid"]).create_time() != old["process_created_at"]
                ):
                    slot.unlink()
            except (FileNotFoundError, json.JSONDecodeError):
                continue
        try:
            with slot.open("x", encoding="utf-8") as handle:
                json.dump(
                    {
                        "pid": os.getpid(),
                        "created_at": time.time(),
                        "process_created_at": psutil.Process(os.getpid()).create_time(),
                    },
                    handle,
                )
            return slot
        except FileExistsError:
            continue
    raise RuntimeError("Two V2R workers already active; no additional dispatch")


def watch(
    control: Path,
    output: Path,
    done: threading.Event,
    state: dict,
    baseline_bytes: int,
    started: float,
) -> None:
    peak = 0
    samples = []
    size = workspace_bytes()
    while not done.is_set():
        processes = {}
        for path in (control / "runtime_slots").glob("worker*.json"):
            try:
                item_state = read_json(path)
                process = psutil.Process(item_state["pid"])
                if process.create_time() != item_state["process_created_at"]:
                    continue
                for item in [process, *process.children(recursive=True)]:
                    processes[item.pid] = item.memory_info().rss
            except (psutil.NoSuchProcess, FileNotFoundError, json.JSONDecodeError):
                pass
        rss = sum(processes.values())
        peak = max(peak, rss)
        d_free, e_free = shutil.disk_usage("D:/").free, shutil.disk_usage("E:/").free
        if len(samples) % 10 == 0:
            size = workspace_bytes()
        over = (
            rss > 22 * 1024**3
            or d_free < 15 * 1024**3
            or e_free < 20 * 1024**3
            or size - baseline_bytes > 12 * 1024**3
            or time.monotonic() - started > 7200
            or time.monotonic() - state["job_started"] > state["job_limit_seconds"]
        )
        samples.append(
            {
                "at": environment_manifest()["created_at_utc"],
                "pids_rss": processes,
                "free_d": d_free,
                "free_e": e_free,
                "workspace_bytes": size,
            }
        )
        write_json(
            {
                "maximum_sampled_aggregate_worker_tree_rss": peak,
                "sample_interval_seconds": 2,
                "workspace_interval_seconds": 20,
                "budget_exceeded": over,
                "samples": samples,
            },
            output / "resources.json",
        )
        if over:
            write_json({"status": "budget_stop", "state": state}, output / "failure.json")
            os._exit(2)
        done.wait(2)


def groups(units: pd.DataFrame, label: str, common: dict) -> list[dict]:
    rows = []
    for truth, prefix in [(0, "normal"), (1, "anomaly")]:
        for oov, suffix in [(False, "known"), (True, "oov")]:
            part = units[(units[label] == truth) & (units.initial_oov == oov)]
            metric = population_metrics(part[label].to_numpy(), part.prediction.to_numpy())
            rows.append(
                {
                    **common,
                    "group": f"{prefix}_{suffix}",
                    **metric,
                    "support_ready": len(part) >= (50 if truth else 100),
                }
            )
    return rows


def calibrate(config: dict, output: Path, state: dict) -> dict:
    spec = config["thunderbird"]
    metadata = pd.read_parquet(
        ROOT / spec["events"],
        columns=["event_uid", "anomaly_label", "window_id", "timestamp"],
        filters=[("split", "==", "detector_validation")],
    )
    rows, subgroup = [], []
    for seed in config["seeds"]:
        root = ROOT / spec["parent_root"] / f"seed{seed}"
        cache = pd.read_parquet(root / "L20_continuous/event_evidence.parquet")
        assert metadata.event_uid.equals(cache.event_uid)
        scale = read_json(root / "L20/initial/state.json")["state"]["score_scale"]
        for multiplier in spec["calibration"]["multipliers"]:
            state["job_started"] = time.monotonic()
            state["job_limit_seconds"] = 600 if not rows else 1800
            started = time.perf_counter()
            prediction = calibrated_predictions(
                cache.nll.to_numpy(), cache.initial_oov.to_numpy(), scale, multiplier
            )
            elapsed = time.perf_counter() - started
            candidate = f"nll_scale_x{multiplier:g}"
            units = metadata.copy()
            units["prediction"], units["initial_oov"], units["covered"] = (
                prediction,
                cache.initial_oov,
                True,
            )
            metric = population_metrics(units.anomaly_label.to_numpy(), prediction)
            common = {
                "dataset": "thunderbird",
                "candidate": candidate,
                "seed": seed,
                "deterministic": False,
                "decision_seconds": elapsed,
            }
            rows.append(
                {**common, **metric, "multiplier": multiplier, "threshold": scale * multiplier}
            )
            subgroup.extend(groups(units, "anomaly_label", common))
            write_table(units, output / f"seed{seed}/{candidate}/predictions.parquet")
            write_table(pd.DataFrame(rows), output / "per_seed.csv")
            print(f"CALIBRATE {candidate} seed{seed}", flush=True)
    assert len(rows) == 18
    write_table(pd.DataFrame(subgroup), output / "groups.csv")
    write_json(select_candidate(pd.DataFrame(rows), config["seeds"]), output / "decision.json")
    return {"detector_fits": 0, "logical_evaluations": 18, "full_population_forwards": 0}


def count(config: dict, output: Path, state: dict) -> dict:
    spec = config["hdfs_v1"]
    sessions = pd.read_parquet(
        ROOT / spec["sessions"], filters=[("split", "in", ["train", "detector_validation"])]
    )
    train = sessions[(sessions.split == "train") & (sessions.block_anomaly_label == 0)]
    evaluation = sessions[sessions.split == "detector_validation"]
    assert (
        len(train) == spec["normal_train_blocks"] and len(evaluation) == spec["evaluation_blocks"]
    )
    vocabulary = sorted(
        read_json(ROOT / spec["parent_root"] / "seed101/L20/initial/state.json")["state"][
            "vocabulary"
        ]
    )
    rows, subgroup = [], []
    for variant in spec["count"]["feature_variants"]:
        state["job_started"] = time.monotonic()
        state["job_limit_seconds"] = 600 if not rows else 1800
        folder = output / variant
        folder.mkdir()
        include_length = variant == "relative_count_plus_log_length"
        training, train_oov, schema = count_features(
            train[["block_id", "template_ids"]], vocabulary, include_length=include_length
        )
        testing, initial_oov, _ = count_features(
            evaluation[["block_id", "template_ids"]], vocabulary, include_length=include_length
        )
        assert not train_oov.any()
        fit_started = time.perf_counter()
        write_json(
            {"detector_fit_attempts": 1, "scope": "normal_train_only"}, folder / "fit_started.json"
        )
        model = CountPCA.fit(training, spec["count"]["pca_retained_variance"])
        fit_seconds = time.perf_counter() - fit_started
        train_scores, scores = model.score(training), model.score(testing)
        model.save(folder / "model")
        assert np.allclose(
            CountPCA.restore(folder / "model").score(testing), scores, rtol=0, atol=1e-12
        )
        write_json(
            {
                "columns": schema,
                "vocabulary": vocabulary,
                "unknown_column": "freq_OTHER",
                "fit_rows": len(train),
                "fit_seconds": fit_seconds,
            },
            folder / "feature_schema.json",
        )
        np.savez_compressed(
            folder / "feature_scores.npz",
            normal_train_scores=train_scores,
            evaluation_scores=scores,
            initial_oov=initial_oov,
        )
        for quantile in spec["count"]["threshold_quantiles"]:
            state["job_started"] = time.monotonic()
            threshold = max(float(np.quantile(train_scores, quantile, method="linear")), 1e-12)
            started = time.perf_counter()
            prediction = (initial_oov | (scores > threshold)).astype(np.int8)
            elapsed = time.perf_counter() - started
            candidate = f"{variant}_q{quantile:g}"
            units = (
                evaluation[["block_id", "block_anomaly_label", "events", "end_clock"]]
                .copy()
                .reset_index(drop=True)
            )
            units["prediction"], units["initial_oov"], units["covered"] = (
                prediction,
                initial_oov,
                True,
            )
            common = {
                "dataset": "hdfs_v1",
                "candidate": candidate,
                "seed": 0,
                "deterministic": True,
                "decision_seconds": elapsed,
            }
            metric = population_metrics(units.block_anomaly_label.to_numpy(), prediction)
            rows.append({**common, **metric, "quantile": quantile, "threshold": threshold})
            subgroup.extend(groups(units, "block_anomaly_label", common))
            write_table(units, folder / f"q{quantile:g}_predictions.parquet")
        write_table(pd.DataFrame(rows), output / "per_seed.csv")
        print(f"COUNT fit/evaluated {variant}", flush=True)
    assert len(rows) == 8
    write_table(pd.DataFrame(subgroup), output / "groups.csv")
    write_json(select_candidate(pd.DataFrame(rows), config["seeds"]), output / "decision.json")
    return {"detector_fits": 2, "logical_evaluations": 8, "population_scoring_passes": 2}


def coverage(config: dict, output: Path, state: dict) -> dict:
    for dataset in config["coverage"]["datasets"]:
        state["job_started"] = time.monotonic()
        state["job_limit_seconds"] = 1800
        spec = config[dataset]
        root = ROOT / spec["parent_root"]
        targets = [
            pd.read_parquet(root / f"seed{s}/L20/training_targets.parquet") for s in config["seeds"]
        ]
        assert all(targets[0].event_uid.equals(t.event_uid) for t in targets[1:])
        if dataset == "thunderbird":
            normal = pd.read_parquet(
                ROOT / spec["events"],
                columns=["event_uid", "timestamp", "host", "template_id"],
                filters=[("split", "==", "train"), ("anomaly_label", "==", 0)],
            )
        else:
            normal_blocks = pd.read_parquet(
                ROOT / spec["sessions"],
                filters=[("split", "==", "train"), ("block_anomaly_label", "==", 0)],
            )
            normal = blocks_to_events(normal_blocks)[
                ["event_uid", "timestamp", "host", "template_id"]
            ]
        vocabulary = read_json(root / "seed101/L20/initial/state.json")["state"]["vocabulary"]
        tables = coverage_tables(normal, targets[0].event_uid.tolist(), vocabulary)
        template = tables["template"]
        template["rare_by_frozen_rule"] = template.candidates <= 100
        template["epoch_target_exposures"] = template.sampled_targets * 5
        for name, table in tables.items():
            write_table(table, output / dataset / f"{name}.csv")
        del normal, targets, tables
        gc.collect()
        print(f"COVERAGE {dataset} training only", flush=True)
    return {"detector_fits": 0, "logical_evaluations": 0, "training_only_audit_jobs": 2}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["calibrate", "count", "coverage"], required=True)
    args = parser.parse_args()
    config = load_yaml(CONFIG)
    control = ROOT / config["controls"]
    assert read_json(control / "verification.json")["status"] == "verified"
    freeze = read_json(control / "freeze.json")
    paths = {**freeze["sealed_files"], **freeze["inputs"]}
    for name, digest in paths.items():
        assert sha256_file(ROOT / name) == digest, name
    dataset = {"calibrate": "thunderbird", "count": "hdfs_v1", "coverage": "training_audit"}[
        args.stage
    ]
    output = ROOT / config["output"].format(dataset=dataset, stage=args.stage)
    if output.exists():
        raise FileExistsError(output)
    slot = acquire_slot(control)
    try:
        output.mkdir(parents=True)
    except Exception:
        slot.unlink()
        raise
    started = time.monotonic()
    state = {"job_started": started, "job_limit_seconds": 600}
    done = threading.Event()
    observer = threading.Thread(
        target=watch,
        args=(control, output, done, state, freeze["workspace_bytes"], started),
        daemon=True,
    )
    observer.start()
    write_json(
        {
            **environment_manifest(),
            "status": "running",
            "stage": args.stage,
            "freeze_sha256": sha256_file(control / "freeze.json"),
        },
        output / "execution.json",
    )
    try:
        with threadpool_limits(limits=1):
            accounting = {"calibrate": calibrate, "count": count, "coverage": coverage}[args.stage](
                config, output, state
            )
        for name, digest in paths.items():
            assert sha256_file(ROOT / name) == digest, name
        write_json(
            {
                **environment_manifest(),
                "status": "complete",
                "stage": args.stage,
                "accounting": accounting,
                "holdout_unopened": True,
                "policy_validation_unscored": True,
                "runtime_seconds": time.monotonic() - started,
                "source_and_inputs_unchanged": True,
            },
            output / "execution.json",
        )
    except Exception as error:
        write_json(
            {
                "status": "failed",
                "error_type": type(error).__name__,
                "error": str(error),
                "scope": args.stage,
            },
            output / "failure.json",
        )
        raise
    finally:
        done.set()
        observer.join(timeout=5)
        if slot.exists() and read_json(slot)["pid"] == os.getpid():
            slot.unlink()


if __name__ == "__main__":
    main()
