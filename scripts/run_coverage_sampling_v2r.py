"""Freeze or execute the one separately registered Thunderbird sampling contrast."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import threading
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import torch
from run_baseline_followup_v2r import acquire_slot, watch, workspace_bytes
from threadpoolctl import threadpool_limits

from adaptive_lad.config import load_yaml
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.experiments.baseline_validation import (
    causal_contexts,
    infer_top_k,
    population_metrics,
)
from adaptive_lad.experiments.coverage_sampling import (
    CoverageSamplerDeepLog,
    coverage_sample_indices,
)
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/coverage_sampling_v2r_r2.yaml"
INPUT = ["event_uid", "timestamp", "host", "template_id"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def guard(items):
    for name, digest in items.items():
        assert sha256_file(ROOT / name) == digest, name


def weight_hash(model):
    digest = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        value = tensor.detach().cpu().contiguous()
        digest.update(json.dumps([name, str(value.dtype), list(value.shape)]).encode())
        digest.update(value.numpy().tobytes())
    return digest.hexdigest()


def training_population(config):
    data = pd.read_parquet(
        ROOT / config["events"],
        columns=INPUT + ["anomaly_label"],
        filters=[("split", "==", "train")],
    )
    normal = (
        data[data.anomaly_label == 0][INPUT]
        .sort_values("timestamp", kind="stable")
        .reset_index(drop=True)
    )
    assert len(normal) == 1993410
    return normal


def prepare(config):
    control = ROOT / config["controls"]
    if control.exists():
        raise FileExistsError(control)
    previous = read(ROOT / "artifacts/v2r/01/baseline_followup_v2r_r1/freeze.json")
    seals = {**previous["sealed_files"], **previous["inputs"]}
    upstream = read(ROOT / "docs/v2r_results_backup_verification.json")
    backup = Path(upstream["destination"])
    assert sha256_file(backup / "payload_manifest.csv") == upstream["manifest_sha256"]
    manifest = pd.read_csv(backup / "payload_manifest.csv")
    mutable = {
        "checklist.md",
        "docs/checklist_external_validation_v2.md",
        "docs/checklist_baseline_followup_v2.md",
    }
    for row in manifest.itertuples(index=False):
        if row.path not in mutable:
            seals[row.path] = row.sha256
    guard(seals)
    for name in [
        "src/adaptive_lad/experiments/coverage_sampling.py",
        "scripts/run_coverage_sampling_v2r.py",
        "tests/test_coverage_sampling.py",
        "configs/experiments/coverage_sampling_v2r_r2.yaml",
        "docs/coverage_sampling_protocol_v2r_r2.md",
        "docs/v2r_results_backup_verification.json",
    ]:
        seals[name] = sha256_file(ROOT / name)
    for seed in config["seeds"]:
        for name in ["per_seed.csv", f"seed{seed}/nll_scale_x2/predictions.parquet"]:
            path = Path(config["parent_calibration"]) / name
            seals[path.as_posix()] = sha256_file(ROOT / path)
    control.mkdir(parents=True)
    normal = training_population(config)
    indices = coverage_sample_indices(normal, config["sampler"]["targets"])
    base_config = read(ROOT / config["parent_root"] / "seed101/L20/detector_config.json")
    detector = build_detector(base_config)
    detector._ensure_templates(normal)
    contexts, targets = detector._sequence_arrays(normal, sample_limit=None)
    old_indices = np.linspace(0, len(normal) - 1, 300000, dtype=np.int64)
    for seed in config["seeds"]:
        parent = ROOT / config["parent_root"] / f"seed{seed}/L20"
        saved = np.load(parent / "training_arrays.npz")
        assert np.array_equal(saved["contexts"], contexts[old_indices])
        assert np.array_equal(saved["targets"], targets[old_indices])
        assert (
            normal.iloc[old_indices]
            .event_uid.reset_index(drop=True)
            .equals(pd.read_parquet(parent / "training_targets.parquet").event_uid)
        )
    write_table(
        normal.iloc[indices].assign(original_position=indices),
        control / "prepared/training_targets.parquet",
    )
    np.savez_compressed(
        control / "prepared/training_arrays.npz",
        contexts=contexts[indices],
        targets=targets[indices],
    )
    np.save(control / "prepared/indices.npy", indices, allow_pickle=False)
    ledger = normal.groupby("template_id").size().rename("candidates").to_frame()
    ledger["parent_targets"] = normal.iloc[old_indices].groupby("template_id").size()
    ledger["new_targets"] = normal.iloc[indices].groupby("template_id").size()
    ledger = ledger.fillna(0).astype(int)
    ledger["rare"] = ledger.candidates <= 100
    ledger["epoch_exposures"] = ledger.new_targets * 5
    assert len(indices) == len(np.unique(indices)) == 300000
    assert (ledger.new_targets > 0).all()
    assert ledger.loc[ledger.rare, "new_targets"].equals(ledger.loc[ledger.rare, "candidates"])
    write_table(ledger.reset_index(), control / "sampling_template_ledger.csv")
    for file in (control / "prepared").iterdir():
        seals[file.relative_to(ROOT).as_posix()] = sha256_file(file)
    guard(seals)
    write_json(
        {
            **environment_manifest(),
            "status": "frozen_before_first_fit",
            "config": config,
            "seals": seals,
            "workspace_bytes": workspace_bytes(),
            "previous_backup": upstream["destination"],
            "scientific_fits": 0,
            "scientific_evaluations": 0,
            "parent_training_array_checks": 3,
            "sampling": {
                "unique_targets": len(indices),
                "templates": len(ledger),
                "rare_candidate_targets": int(ledger.loc[ledger.rare, "candidates"].sum()),
                "rare_sampled_targets": int(ledger.loc[ledger.rare, "new_targets"].sum()),
                "original_missed_templates": int((ledger.parent_targets == 0).sum()),
                "new_missed_templates": int((ledger.new_targets == 0).sum()),
            },
        },
        control / "freeze.json",
    )
    print(
        "FROZEN: 3 parents' arrays match; all979 templates covered; no scientific fits/evals yet",
        flush=True,
    )


def execute(config, seed):
    assert seed in config["seeds"]
    control = ROOT / config["controls"]
    freeze = read(control / "freeze.json")
    assert freeze["status"] == "frozen_before_first_fit"
    guard(freeze["seals"])
    output = ROOT / config["output"] / f"seed{seed}"
    if output.exists():
        raise FileExistsError(output)
    slot = acquire_slot(control)
    output.mkdir(parents=True)
    started = time.monotonic()
    state = {"job_started": started, "job_limit_seconds": 600 if seed == 101 else 1800}
    done = threading.Event()
    observer = threading.Thread(
        target=watch,
        args=(control, output, done, state, freeze["workspace_bytes"], started),
        daemon=True,
    )
    observer.start()
    manifest = {
        **environment_manifest(),
        "status": "running",
        "seed": seed,
        "freeze_sha256": sha256_file(control / "freeze.json"),
        "fit_attempts": 0,
        "logical_evaluations": 0,
        "validation_forward_passes": 0,
        "holdout_unopened": True,
        "policy_validation_unscored": True,
    }
    write_json(manifest, output / "execution.json")
    try:
        with threadpool_limits(limits=1):
            run_seed(config, seed, output, manifest)
        guard(freeze["seals"])
        manifest.update(
            status="complete",
            runtime_seconds=time.monotonic() - started,
            source_and_inputs_unchanged=True,
        )
        write_json(manifest, output / "execution.json")
    except Exception as error:
        write_json(
            {
                "status": "failed",
                "error_type": type(error).__name__,
                "error": str(error),
                "manifest": manifest,
            },
            output / "failure.json",
        )
        raise
    finally:
        done.set()
        observer.join(timeout=5)
        if slot.exists() and read(slot)["pid"] == __import__("os").getpid():
            slot.unlink()


def run_seed(config, seed, output, manifest):
    control = ROOT / config["controls"]
    parent = ROOT / config["parent_root"] / f"seed{seed}/L20"
    detector_config = read(parent / "detector_config.json")
    normal = training_population(config)
    parent_state = read(parent / "initial/state.json")["state"]
    baseline = build_detector(detector_config)
    baseline._ensure_templates(normal)
    expected_initialization = weight_hash(baseline.model)
    del baseline
    sampler_args = dict(detector_config)
    sampler_args.pop("kind")
    detector = CoverageSamplerDeepLog(**sampler_args)
    prepared = np.load(control / "prepared/training_arrays.npz")
    original_sequence_arrays = detector._sequence_arrays
    array_checks = []

    def verified_arrays(events, *, sample_limit):
        contexts, targets = original_sequence_arrays(events, sample_limit=sample_limit)
        if sample_limit is not None:
            assert list(events.columns) == INPUT
            assert np.array_equal(contexts, prepared["contexts"])
            assert np.array_equal(targets, prepared["targets"])
            array_checks.append(True)
        return contexts, targets

    detector._sequence_arrays = verified_arrays
    step_count = 0
    original_step = torch.optim.Adam.step

    def counted_step(optimizer, *args, **kwargs):
        nonlocal step_count
        if step_count == 0:
            assert weight_hash(detector.model) == expected_initialization
        step_count += 1
        return original_step(optimizer, *args, **kwargs)

    manifest["fit_attempts"] = 1
    write_json(manifest, output / "execution.json")
    print(f"FIT seed{seed}:300000targets/5epochs/2930steps", flush=True)
    fit_started = time.perf_counter()
    with patch.object(torch.optim.Adam, "step", counted_step):
        detector.fit(normal)
    manifest["fit_seconds"] = time.perf_counter() - fit_started
    assert step_count == 2930 and len(array_checks) == 1
    assert detector.template_to_index == parent_state["vocabulary"]
    assert detector.training_summary.sequences == 300000 and detector.training_summary.epochs == 5
    assert math.ceil(300000 / detector.batch_size) * detector.epochs == step_count
    fp, model_state = state_fingerprint(detector)
    checkpoint = output / "initial"
    checkpoint.mkdir()
    torch.save({"state_dict": detector.model.state_dict()}, checkpoint / "weights.pt")
    write_table(detector._replay, checkpoint / "replay.parquet")
    write_json(
        {
            "fingerprint": fp,
            "state": model_state,
            "provenance": "actual coverage_sampling_v2r_r2 normal-train fit",
        },
        checkpoint / "state.json",
    )
    write_json(detector_config, output / "detector_config.json")
    restored = restore_snapshot(detector_config, checkpoint)
    assert state_fingerprint(restored)[0] == fp
    positions = np.linspace(0, 299999, 1024, dtype=np.int64)
    expected = infer_top_k(
        detector, prepared["contexts"][positions], prepared["targets"][positions], [9]
    )
    restored_sample = infer_top_k(
        restored, prepared["contexts"][positions], prepared["targets"][positions], [9]
    )
    assert all(np.array_equal(expected[k], restored_sample[k]) for k in expected)
    manifest.update(
        optimizer_steps=step_count,
        target_exposures=1500000,
        training_arrays_verified=True,
        initialization_hash=expected_initialization,
        checkpoint_restore_verified=True,
        restore_sample_forwards=2,
        restore_sample_targets=1024,
        fitted_fingerprint=fp,
    )
    prepared.close()
    detector._sequence_arrays = original_sequence_arrays
    del normal, restored
    gc.collect()
    frame = pd.read_parquet(
        ROOT / config["events"],
        columns=INPUT + ["source_line", "window_id", "split", "anomaly_label"],
        filters=[("split", "in", ["train", "detector_validation"])],
    )
    warm = frame[frame.split == "train"][INPUT]
    evaluation = frame[frame.split == "detector_validation"].reset_index(drop=True)
    metadata = evaluation[["event_uid", "source_line", "window_id", "anomaly_label"]].copy()
    all_events = pd.concat([warm, evaluation[INPUT]], ignore_index=True)
    all_targets = (
        all_events.template_id.map(detector.template_to_index).fillna(1).to_numpy(dtype=np.int64)
    )
    contexts, history = causal_contexts(all_targets, all_events.host.to_numpy(), 20)
    contexts, targets = contexts[len(warm) :].copy(), all_targets[len(warm) :].copy()
    history = history[len(warm) :].copy()
    audit = read(parent.parent / "L20_continuous/context_audit.json")
    assert hashlib.sha256(contexts.tobytes()).hexdigest() == audit["context_sha256"]
    sample = np.load(parent.parent / "L20_continuous/evaluation_context_sample.npz")
    assert np.array_equal(contexts[sample["positions"]], sample["contexts"])
    assert np.array_equal(targets[sample["positions"]], sample["targets"])
    original_predictions = pd.read_parquet(
        parent.parent / "L20_continuous/L20_k9_continuous_predictions.parquet"
    )
    assert len(metadata) == 2000000 and metadata.anomaly_label.sum() == 156363
    assert metadata.event_uid.equals(original_predictions.event_uid)
    assert metadata.anomaly_label.equals(original_predictions.anomaly_label)
    assert np.array_equal(history, original_predictions.history_count)
    initial_oov = targets == 1
    assert np.array_equal(initial_oov, original_predictions.initial_oov)
    del frame, warm, all_events, all_targets, evaluation
    gc.collect()
    manifest["validation_forward_passes"] = 1
    write_json(manifest, output / "execution.json")
    print(f"INFER seed{seed}:2000000events, one population pass", flush=True)
    inference_started = time.perf_counter()
    evidence = infer_top_k(detector, contexts, targets, [9])
    manifest["inference_seconds"] = time.perf_counter() - inference_started
    assert state_fingerprint(detector)[0] == fp
    write_table(
        metadata[["event_uid"]].assign(
            initial_oov=initial_oov,
            history_count=history,
            nll=evidence["nll"],
            miss_k9=evidence["miss_k9"],
        ),
        output / "event_evidence.parquet",
    )
    threshold = 2 * parent_state["score_scale"]
    rows = []
    for candidate in ["top_k9", "nll_fixed_parent_x2"]:
        decision_started = time.perf_counter()
        prediction = (
            evidence["miss_k9"]
            if candidate == "top_k9"
            else (initial_oov | (evidence["nll"].astype(np.float64) > threshold)).astype(np.int8)
        )
        decision_seconds = time.perf_counter() - decision_started
        units = metadata.assign(initial_oov=initial_oov, covered=True, prediction=prediction)
        row = {
            "candidate": candidate,
            "seed": seed,
            "deterministic": False,
            **population_metrics(units.anomaly_label.to_numpy(), prediction),
            "decision_seconds": decision_seconds,
            "fixed_parent_threshold": threshold if candidate.startswith("nll") else None,
        }
        write_table(units, output / f"{candidate}_predictions.parquet")
        rows.append(row)
        print(
            f"RESULT seed{seed} {candidate}:F1={row['f1']:.6f},"
            f"FPR={row['normal_fpr']:.6%},recall={row['recall']:.6%}",
            flush=True,
        )
    write_table(pd.DataFrame(rows), output / "per_seed.csv")
    manifest.update(
        logical_evaluations=2,
        fitted_scale_unused=detector.score_scale,
        fixed_parent_nll_threshold=threshold,
        context_sha256=audit["context_sha256"],
        static_state_unchanged=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["freeze", "run"], required=True)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    config = load_yaml(CONFIG)
    if args.stage == "freeze":
        prepare(config)
    else:
        execute(config, args.seed)


if __name__ == "__main__":
    main()
