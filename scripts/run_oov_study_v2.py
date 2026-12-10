"""Train-only OOV catalogue audit and six paired target-alias evaluations."""

from __future__ import annotations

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
import pyarrow.parquet as pq
from sklearn.metrics import confusion_matrix, f1_score

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_validation import infer_top_k, population_metrics
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.oov_study import (
    SignatureCatalogue,
    recurrence_audit,
    selected_prior_contexts,
)
from adaptive_lad.io import environment_manifest, frame_sha256, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/oov_study_v2.yaml"


def monitor(control: Path, done: threading.Event, started: float) -> None:
    process = psutil.Process(os.getpid())
    peak = 0
    samples = []
    while not done.is_set():
        rss = process.memory_info().rss
        peak = max(peak, rss)
        d_free, e_free = shutil.disk_usage("D:/").free, shutil.disk_usage("E:/").free
        over = rss > 22 * 1024**3 or d_free < 15 * 1024**3 or e_free < 20 * 1024**3
        over = over or time.monotonic() - started > 7200
        samples.append(
            {
                "at": environment_manifest()["created_at_utc"],
                "rss": rss,
                "free_d": d_free,
                "free_e": e_free,
            }
        )
        write_json(
            {
                "actual_worker_pid": os.getpid(),
                "maximum_sampled_rss": peak,
                "sampling_interval_seconds": 2,
                "budget_exceeded": over,
                "samples": samples,
            },
            control / "resources.json",
        )
        if over:
            print("STOP: OOV resource/stage budget exceeded", flush=True)
            os._exit(2)
        done.wait(2)


def parent_folder(dataset: str, seed: int, continuous: bool = False) -> Path:
    base = ROOT / f"artifacts/{dataset}/v2/baseline_validation_v2_r1/development/seed{seed}"
    return base / ("L20_continuous" if continuous else "L20")


def vocabulary(dataset: str) -> dict:
    return json.loads((parent_folder(dataset, 101) / "initial/state.json").read_text())["state"][
        "vocabulary"
    ]


def apply_catalogue(
    catalogue: SignatureCatalogue,
    raw: pd.DataFrame,
    train_ids: set[str],
    first: dict[str, int],
    cutoff: int,
) -> pd.DataFrame:
    rows = []
    for row in raw.itertuples(index=False):
        alias, status, signature = catalogue.lookup(row.component, row.raw_message)
        rows.append(
            {
                "event_uid": row.event_uid,
                "source_line": int(row.source_line),
                "template_id": row.template_id,
                "component": row.component,
                "signature": signature,
                "alias": alias or "",
                "status": status,
                "train_parser_id_seen": row.template_id in train_ids,
                "first_parser_source_line": first[row.template_id],
                "lineage": "train_seen_excluded_from_normal_fit"
                if row.template_id in train_ids
                else (
                    "parser_cluster_created_after_train_source_cutoff"
                    if first[row.template_id] > cutoff
                    else "preexisting_parser_id_outside_available_train_traces"
                ),
            }
        )
    return pd.DataFrame(rows)


def prepare_thunderbird(config: dict, control: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    path = ROOT / config["datasets"]["thunderbird"]["events"]
    vocab = vocabulary("thunderbird")
    cat = SignatureCatalogue(vocab)
    columns = ["source_line", "host", "component", "raw_message", "template_id"]
    training = pd.read_parquet(
        path, columns=columns, filters=[("split", "==", "train"), ("anomaly_label", "==", 0)]
    )
    assert len(training) == 1993410 and set(training.template_id) == set(vocab)
    for row in training.itertuples(index=False):
        cat.observe(row.component, row.raw_message, row.template_id, row.host, row.source_line)
    catalogue = cat.freeze()
    folder = control / "thunderbird"
    write_table(catalogue, folder / "catalogue.parquet")
    digest = frame_sha256(catalogue)
    write_json(
        {
            "frozen_at": environment_manifest()["created_at_utc"],
            "source_rows": len(training),
            "normal_train_only": True,
            "catalogue_sha256": sha256_file(folder / "catalogue.parquet"),
            "source_cutoff": 2000000,
            "eligible_signatures": int((catalogue.status == "eligible").sum()),
            "before_validation_lookup": True,
        },
        folder / "catalogue_freeze.json",
    )
    del training
    history = pd.read_parquet(
        path,
        columns=["source_line", "host", "template_id"],
        filters=[("split", "in", ["train", "detector_validation"])],
    )
    assert len(history) == 4000000 and np.array_equal(history.source_line, np.arange(1, 4000001))
    train_ids = set(history.iloc[:2000000].template_id)
    first = history.groupby("template_id").source_line.min().to_dict()
    raw = pd.read_parquet(
        path,
        columns=["event_uid", *columns],
        filters=[("split", "==", "detector_validation"), ("development_initial_oov", "==", True)],
    )
    assert len(raw) == 2088 and not raw.template_id.isin(vocab).any()
    requests = apply_catalogue(cat, raw, train_ids, first, 2000000)
    assert frame_sha256(cat.freeze()) == digest
    return requests, history


def prepare_hdfs(config: dict, control: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    spec = config["datasets"]["hdfs_v1"]
    path = ROOT / spec["sessions"]
    vocab = vocabulary("hdfs_v1")
    cat = SignatureCatalogue(vocab)
    sessions = pd.read_parquet(path, filters=[("split", "==", "train")])
    line_template = np.zeros(11175630, dtype=np.int16)
    line_block = np.zeros(11175630, dtype=np.int32)
    names = {i: f"HF_D{i:08d}" for i in range(1, 48)}
    blocks = [""] + sessions.block_id.tolist()
    train_ids = set()
    train_source_horizon = 0
    for i, row in enumerate(sessions.itertuples(index=False), 1):
        train_source_horizon = max(train_source_horizon, int(row.source_lines[-1]))
        train_ids.update(names[int(code)] for code in row.template_ids)
        if row.block_anomaly_label == 0:
            line_template[row.source_lines] = row.template_ids
            line_block[row.source_lines] = i
    assert int((line_template > 0).sum()) == 2589194
    history = pd.read_parquet(
        parent_folder("hdfs_v1", 101) / "event_evidence.parquet",
        columns=["block_id", "template_id", "source_line", "event_uid", "initial_oov"],
    )
    raw = history[history.initial_oov].copy()
    assert len(raw) == 953
    request_lines = set(raw.source_line)
    messages = {}
    maximum = max(int(np.flatnonzero(line_template)[-1]), max(request_lines))
    print(f"HDFS train catalogue raw scan through source line {maximum:,}", flush=True)
    with (ROOT / spec["raw"]).open(encoding="utf-8") as source:
        for number, line in enumerate(source, 1):
            if number > maximum:
                break
            if line_template[number] or number in request_lines:
                fields = line.rstrip("\r\n").split(maxsplit=5)
                component, message = fields[3] + "|" + fields[4], fields[5]
                if line_template[number]:
                    cat.observe(
                        component,
                        message,
                        names[int(line_template[number])],
                        blocks[int(line_block[number])],
                        number,
                    )
                if number in request_lines:
                    messages[number] = (component, message)
            if number % 1000000 == 0:
                print(f"HDFS CATALOGUE {number:,}", flush=True)
    catalogue = cat.freeze()
    folder = control / "hdfs_v1"
    write_table(catalogue, folder / "catalogue.parquet")
    digest = frame_sha256(catalogue)
    write_json(
        {
            "frozen_at": environment_manifest()["created_at_utc"],
            "normal_train_only": True,
            "source_rows": 2589194,
            "source_blocks": 108683,
            "catalogue_sha256": sha256_file(folder / "catalogue.parquet"),
            "eligible_signatures": int((catalogue.status == "eligible").sum()),
            "before_validation_lookup": True,
        },
        folder / "catalogue_freeze.json",
    )
    raw["component"] = raw.source_line.map(lambda n: messages[n][0])
    raw["raw_message"] = raw.source_line.map(lambda n: messages[n][1])
    # First parser occurrence is audit metadata only, never a mapping source.
    arrays = pq.read_table(path, columns=["template_ids", "source_lines"])
    ids = arrays.column("template_ids").combine_chunks().flatten().to_numpy()
    lines = arrays.column("source_lines").combine_chunks().flatten().to_numpy()
    minima = np.full(48, np.iinfo(np.int64).max, dtype=np.int64)
    np.minimum.at(minima, ids, lines)
    first = {name: int(minima[code]) for code, name in names.items()}
    requests = apply_catalogue(cat, raw, train_ids, first, train_source_horizon)
    assert frame_sha256(cat.freeze()) == digest
    return requests, history


def evaluate(
    config: dict, dataset: str, requests: pd.DataFrame, history: pd.DataFrame, control: Path
) -> list[dict]:
    spec = config["datasets"][dataset]
    vocab = vocabulary(dataset)
    accepted = requests[requests.status == "eligible"].copy()
    codes = history.template_id.map(vocab).fillna(1).to_numpy(dtype=np.int64)
    keys = history.host.to_numpy() if dataset == "thunderbird" else history.block_id.to_numpy()
    if dataset == "thunderbird":
        accepted_positions = accepted.source_line.to_numpy(dtype=np.int64) - 1
    else:
        accepted_positions = pd.Index(history.source_line).get_indexer(accepted.source_line)
    assert (accepted_positions >= 0).all() and (codes[accepted_positions] == 1).all()
    alias_targets = accepted.alias.map(vocab).to_numpy(dtype=np.int64)
    assert (alias_targets >= 2).all()
    write_json(
        {
            "initial": vocab,
            "current": vocab,
            "unchanged": True,
            "effective_aliases_are_separate_not_class_expansion": True,
        },
        control / dataset / "vocabulary.json",
    )
    rows = []
    for seed in config["seeds"]:
        started = time.monotonic()
        checkpoint_folder = parent_folder(dataset, seed)
        parent = parent_folder(dataset, seed, dataset == "thunderbird")
        parent_config = json.loads((checkpoint_folder / "detector_config.json").read_text())
        model = restore_snapshot(parent_config, checkpoint_folder / "initial")
        assert model.template_to_index == vocab
        fingerprint = state_fingerprint(model)[0]
        manifest = json.loads((parent / "worker_manifest.json").read_text())
        assert fingerprint == manifest["initial_fingerprint"]
        sample = np.load(parent / "evaluation_context_sample.npz")
        sample_positions = sample["positions"] + (2000000 if dataset == "thunderbird" else 0)
        selected = np.r_[accepted_positions, sample_positions]
        contexts = selected_prior_contexts(codes, keys, selected, 20)
        assert np.array_equal(contexts[len(accepted) :], sample["contexts"])
        assert np.array_equal(codes[sample_positions], sample["targets"])
        if len(accepted):
            alias_evidence = infer_top_k(model, contexts[: len(accepted)], alias_targets, [9])
            mapped_prediction = alias_evidence["miss_k9"]
        else:
            mapped_prediction = np.zeros(0, dtype=np.int8)
        base = pd.read_parquet(parent / f"{spec['parent']}_predictions.parquet")
        _, sample_prediction = model._infer_arrays(
            contexts[len(accepted) :], codes[sample_positions]
        )
        units = base.copy()
        units["baseline_prediction"] = base.prediction
        if dataset == "thunderbird":
            positions = pd.Index(units.event_uid).get_indexer(accepted.event_uid)
            assert (positions >= 0).all()
            units["mapped_target"] = False
            units.loc[positions, "prediction"] = mapped_prediction
            units.loc[positions, "mapped_target"] = True
            assert np.array_equal(
                sample_prediction, base.prediction.to_numpy()[sample["positions"]]
            )
        else:
            event_misses = pd.read_parquet(parent / "event_evidence.parquet", columns=["miss_k9"])
            assert np.array_equal(
                sample_prediction, event_misses.miss_k9.to_numpy()[sample["positions"]]
            )
            event_misses["block_id"] = history.block_id.to_numpy()
            event_misses.loc[accepted_positions, "miss_k9"] = mapped_prediction
            aggregated = event_misses.groupby("block_id", sort=False).miss_k9.agg(["max", "sum"])
            units["prediction"] = units.block_id.map(aggregated["max"]).astype("int8")
            units["event_misses"] = units.block_id.map(aggregated["sum"])
            mapped_blocks = history.iloc[accepted_positions].block_id.value_counts()
            units["mapped_event_memberships"] = (
                units.block_id.map(mapped_blocks).fillna(0).astype(int)
            )
        assert units.covered.all() and np.array_equal(units.initial_oov, base.initial_oov)
        assert (
            units.loc[~units.initial_oov, "prediction"]
            .eq(base.loc[~base.initial_oov, "prediction"])
            .all()
        )
        label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
        metric = population_metrics(
            units[label].to_numpy(), units.prediction.to_numpy(), units.covered.to_numpy()
        )
        tn, fp, fn, tp = confusion_matrix(units[label], units.prediction, labels=[0, 1]).ravel()
        assert [metric[k] for k in ["tn", "fp", "fn", "tp"]] == [tn, fp, fn, tp]
        assert np.isclose(metric["f1"], f1_score(units[label], units.prediction))
        destination = (
            ROOT / config["output"].format(dataset=dataset) / f"seed{seed}" / "signature_alias"
        )
        if destination.exists():
            raise FileExistsError(destination)
        destination.mkdir(parents=True)
        audit = requests.copy()
        audit["mapped_prediction"] = -1
        audit.loc[audit.status == "eligible", "mapped_prediction"] = mapped_prediction
        if dataset == "thunderbird":
            audit = audit.merge(base[["event_uid", label]], on="event_uid", validate="one_to_one")
        else:
            audit = audit.merge(
                history[["event_uid", "block_id"]], on="event_uid", validate="one_to_one"
            )
            audit = audit.merge(base[["block_id", label]], on="block_id", validate="many_to_one")
        write_table(audit, destination / "requests_offline.parquet")
        write_table(units, destination / "predictions.parquet")
        np.savez_compressed(
            destination / "alias_arrays.npz",
            positions=accepted_positions,
            contexts=contexts[: len(accepted)],
            original_targets=codes[accepted_positions],
            alias_targets=alias_targets,
            predictions=mapped_prediction,
        )
        assert state_fingerprint(model)[0] == fingerprint
        metric.update(
            dataset=dataset,
            seed=seed,
            variant=config["variant"],
            parent=spec["parent"],
            requests=len(requests),
            accepted=len(accepted),
            changed_predictions=int(units.prediction.ne(base.prediction).sum()),
            initial_fingerprint=fingerprint,
            baseline_f1=float(f1_score(base[label], base.prediction)),
            full_fits=0,
            subset_forward_passes=int(bool(len(accepted))),
            elapsed_seconds=time.monotonic() - started,
            checkpoint_restore_verified=True,
            original_context_sample_verified=True,
            catalogue_sha256=sha256_file(control / dataset / "catalogue.parquet"),
            predictions_sha256=sha256_file(destination / "predictions.parquet"),
            normalizer_wait_events=0,
            selected_contamination=None,
            selected_contamination_reason="no online admission, selection or SGD",
        )
        assert metric["elapsed_seconds"] < 1800
        write_json(metric, destination / "metrics.json")
        rows.append(metric)
        print(
            f"DONE {dataset} seed{seed} accepted={len(accepted)}/{len(requests)} "
            f"changed={metric['changed_predictions']} F1={metric['f1']:.6f}",
            flush=True,
        )
        del units, base, model, contexts, audit
        gc.collect()
    return rows


def main() -> None:
    started = time.monotonic()
    config = load_yaml(CONFIG)
    control = ROOT / config["controls"]
    if control.exists():
        raise FileExistsError(control)
    control.mkdir(parents=True)
    sealed_paths = list((ROOT / "src").rglob("*.py")) + [
        Path(__file__),
        CONFIG,
        ROOT / config["protocol"],
        ROOT / "configs/experiments/baseline_validation_v2.yaml",
    ]
    sealed = {str(p.relative_to(ROOT)): sha256_file(p) for p in sealed_paths}
    source_paths = [
        ROOT / config["datasets"]["thunderbird"]["events"],
        ROOT / config["datasets"]["hdfs_v1"]["sessions"],
    ]
    data_hashes = {str(p.relative_to(ROOT)): sha256_file(p) for p in source_paths}
    write_json(
        {
            **environment_manifest(),
            "config": config,
            "sealed_files": sealed,
            "data_sha256": data_hashes,
            "phase": "before_catalogue_and_variant_scoring",
            "full_fits": 0,
            "planned_evaluations": 6,
            "holdout_accessed": False,
            "policy_validation_scored": False,
        },
        control / "freeze.json",
    )
    done = threading.Event()
    observer = threading.Thread(target=monitor, args=(control, done, started), daemon=True)
    observer.start()
    rows = []
    try:
        for dataset in config["datasets"]:
            print(f"PREPARE {dataset} train-only catalogue", flush=True)
            function = prepare_thunderbird if dataset == "thunderbird" else prepare_hdfs
            requests, history = function(config, control)
            write_table(requests, control / dataset / "requests_label_free.parquet")
            write_table(recurrence_audit(requests), control / dataset / "recurrence.csv")
            eligible_requests = int((requests.status == "eligible").sum())
            print(
                f"CATALOGUE FROZEN {dataset}; eligible {eligible_requests} "
                f"of {len(requests)} OOV requests",
                flush=True,
            )
            rows.extend(evaluate(config, dataset, requests, history, control))
            del requests, history
            gc.collect()
        for name, digest in {**sealed, **data_hashes}.items():
            assert sha256_file(ROOT / name) == digest, name
        write_table(pd.DataFrame(rows), control / "results.csv")
        write_json(
            {
                **environment_manifest(),
                "status": "complete",
                "evaluations": len(rows),
                "full_fits": 0,
                "runtime_seconds": time.monotonic() - started,
                "holdout_unopened": True,
                "policy_validation_unscored": True,
                "source_seal_verified": True,
                "known_predictions_unchanged": True,
                "catalogues_frozen_train_only": True,
            },
            control / "execution.json",
        )
        print("OOV EXECUTION COMPLETE", flush=True)
    finally:
        done.set()
        observer.join(timeout=5)


if __name__ == "__main__":
    main()
