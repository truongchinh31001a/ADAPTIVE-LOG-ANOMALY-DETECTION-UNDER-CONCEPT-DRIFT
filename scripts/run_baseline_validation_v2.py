"""One bounded, frozen V2-03 fit/inference worker or paired context contrast."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.experiments.baseline_validation import (
    block_decisions,
    causal_contexts,
    infer_top_k,
    population_metrics,
)
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.hdfs import blocks_to_events
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/baseline_validation_v2.yaml"
INPUT_COLUMNS = ["event_uid", "timestamp", "host", "template_id"]


def path_for(config: dict, dataset: str, seed: int, length: int, contrast: bool) -> Path:
    base = config["output"].format(dataset=dataset)
    return ROOT / base / f"seed{seed}" / f"L{length}{'_continuous' if contrast else ''}"


def load_populations(config: dict, dataset: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Read model candidates only in train/detector-validation, never policy/eval."""
    filters = [("split", "in", ["train", "detector_validation"])]
    if dataset == "thunderbird":
        path = ROOT / config[dataset]["events"]
        assert sha256_file(path) == config[dataset]["events_sha256"]
        columns = INPUT_COLUMNS + ["source_line", "window_id", "split", "anomaly_label"]
        frame = pd.read_parquet(path, columns=columns, filters=filters)
        assert frame.timestamp.is_monotonic_increasing and not frame.event_uid.duplicated().any()
        training = frame[(frame.split == "train") & (frame.anomaly_label == 0)]
        evaluation = frame[frame.split == "detector_validation"].copy()
        metadata = evaluation.drop(columns=["timestamp", "host", "template_id"]).copy()
        warm = frame[frame.split == "train"][INPUT_COLUMNS].copy()
        training = training[INPUT_COLUMNS].copy()
        evaluation = evaluation[INPUT_COLUMNS + ["source_line", "window_id"]].copy()
        assert metadata.source_line.min() == 2000001 and metadata.source_line.max() == 4000000
        return training, evaluation, metadata.assign(_warm_rows=len(warm))
    path = ROOT / config[dataset]["sessions"]
    materialized = json.loads((path.parent / "materialization_manifest.json").read_text())
    assert materialized["status"] == "complete"
    assert sha256_file(path) == materialized["sessions_sha256"]
    sessions = pd.read_parquet(path, filters=filters)
    training = sessions[(sessions.split == "train") & (sessions.block_anomaly_label == 0)]
    evaluation = sessions[sessions.split == "detector_validation"].copy()
    metadata = evaluation[["block_id", "block_anomaly_label", "events", "end_clock"]].copy()
    assert len(training) == 108683 and len(evaluation) == 114932
    assert training.end_clock.max() < evaluation.end_clock.min()
    return blocks_to_events(training), blocks_to_events(evaluation), metadata


def record_metrics(
    dataset: str, variant: str, seed: int, units: pd.DataFrame, elapsed: float, fp: str
) -> dict[str, Any]:
    label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
    result = population_metrics(
        units[label].to_numpy(), units.prediction.to_numpy(), units.covered.to_numpy()
    )
    if units.covered.any():
        covered = units[units.covered]
        result["covered_only"] = population_metrics(
            covered[label].to_numpy(), covered.prediction.to_numpy()
        )
    return {
        **result,
        "dataset": dataset,
        "variant": variant,
        "seed": seed,
        "unit": "event" if dataset == "thunderbird" else "block",
        "split": "detector_validation",
        "inference_seconds": elapsed,
        "initial_fingerprint": fp,
        "adaptation_count": 0,
        "adaptation_delay": None,
        "false_adaptation_rate": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["thunderbird", "hdfs_v1"], required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--context", type=int, required=True)
    parser.add_argument("--continuous", action="store_true")
    parser.add_argument("--top-k", type=int)
    args = parser.parse_args()
    started = perf_counter()
    config = load_yaml(CONFIG)
    assert args.seed in config["seeds"] and args.context in config["contexts"]
    assert not args.continuous or args.dataset == "thunderbird"
    output = path_for(config, args.dataset, args.seed, args.context, args.continuous)
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    control = ROOT / config["controls"]
    freeze = json.loads((control / "freeze.json").read_text())
    for name, digest in freeze["sealed_files"].items():
        assert sha256_file(ROOT / name) == digest, name
    manifest: dict[str, Any] = {
        **environment_manifest(),
        "status": "running",
        "dataset": args.dataset,
        "seed": args.seed,
        "context": args.context,
        "continuous": args.continuous,
        "config_sha256": sha256_file(CONFIG),
        "freeze_sha256": sha256_file(control / "freeze.json"),
        "fit_split": "normal_train_only",
        "scored_split": "detector_validation_only",
        "holdout_accessed": False,
        "policy_validation_scored": False,
    }
    write_json(manifest, output / "worker_manifest.json")
    print(
        f"LOAD {args.dataset} seed={args.seed} L={args.context} continuous={args.continuous}",
        flush=True,
    )
    training, evaluation, metadata = load_populations(config, args.dataset)
    detector_config = {
        **load_yaml(ROOT / config["detector_config"]),
        **config["training"],
        "sequence_length": args.context,
        "random_seed": args.seed,
    }
    write_json(detector_config, output / "detector_config.json")
    if args.continuous:
        parent = path_for(config, args.dataset, args.seed, args.context, False)
        detector = restore_snapshot(detector_config, parent / "initial")
        initial_fp = state_fingerprint(detector)[0]
        manifest.update(full_fits=0, parent=str(parent.relative_to(ROOT)), fit_seconds=0.0)
    else:
        detector: Any = build_detector(detector_config)
        assert set(training.columns).issubset(set(INPUT_COLUMNS + ["block_id", "source_line"]))
        fit_started = perf_counter()
        print(
            f"FIT {args.dataset} seed={args.seed} L={args.context} events={len(training):,}",
            flush=True,
        )
        detector.fit(training)
        manifest.update(full_fits=1, fit_seconds=perf_counter() - fit_started)
        initial_fp, state = state_fingerprint(detector)
        import torch

        checkpoint = output / "initial"
        checkpoint.mkdir()
        torch.save({"state_dict": detector.model.state_dict()}, checkpoint / "weights.pt")
        write_table(detector._replay, checkpoint / "replay.parquet")
        write_json(
            {
                "fingerprint": initial_fp,
                "state": state,
                "provenance": "actual V2-03 normal-train baseline",
            },
            checkpoint / "state.json",
        )
        restored = restore_snapshot(detector_config, checkpoint)
        assert state_fingerprint(restored)[0] == initial_fp
        del restored
        train_contexts, train_targets = detector._sequence_arrays(
            training, sample_limit=detector.max_training_sequences
        )
        indices = np.linspace(0, len(training) - 1, len(train_targets), dtype=np.int64)
        ordered = training.sort_values("timestamp", kind="stable")
        write_table(ordered.iloc[indices][INPUT_COLUMNS], output / "training_targets.parquet")
        np.savez_compressed(
            output / "training_arrays.npz", contexts=train_contexts, targets=train_targets
        )
        assert (train_targets >= 2).all()
        manifest.update(
            training_events=len(training),
            vocabulary_size=len(detector.template_to_index),
            training_summary=asdict(detector.training_summary),
            optimizer_steps=int(np.ceil(len(train_targets) / detector.batch_size))
            * detector.epochs,
            target_exposures=len(train_targets) * detector.epochs,
            training_input_columns=list(training.columns),
            checkpoint_restore_verified=True,
        )
        del train_contexts, train_targets, ordered
    del training
    gc.collect()
    infer_started = perf_counter()
    target = (
        evaluation.template_id.map(detector.template_to_index).fillna(1).to_numpy(dtype=np.int64)
    )
    if args.dataset == "thunderbird":
        keys = evaluation.host.astype(str) + "@" + evaluation.window_id.astype(str)
    else:
        keys = evaluation.block_id
    reset_contexts, reset_history = causal_contexts(target, keys.to_numpy(), args.context)
    if args.continuous:
        warm = pd.read_parquet(
            ROOT / config["thunderbird"]["events"],
            columns=INPUT_COLUMNS,
            filters=[("split", "==", "train")],
        )
        all_events = pd.concat([warm, evaluation[INPUT_COLUMNS]], ignore_index=True)
        all_target = (
            all_events.template_id.map(detector.template_to_index)
            .fillna(1)
            .to_numpy(dtype=np.int64)
        )
        all_contexts, all_history = causal_contexts(
            all_target, all_events.host.to_numpy(), args.context
        )
        contexts, history = all_contexts[len(warm) :].copy(), all_history[len(warm) :].copy()
        changed = np.any(contexts != reset_contexts, axis=1)
        new_hosts = ~evaluation.host.isin(set(warm.host))
        del all_events, all_contexts, all_target, all_history, warm
    else:
        contexts, history = reset_contexts, reset_history
        changed = np.zeros(len(target), dtype=bool)
        new_hosts = np.zeros(len(target), dtype=bool)
    top_ks = [args.top_k] if args.continuous else config["top_k"]
    assert all(k in config["top_k"] for k in top_ks)
    print(
        f"INFER {args.dataset} seed={args.seed} L={args.context} targets={len(target):,}",
        flush=True,
    )
    evidence = infer_top_k(detector, contexts, target, top_ks)
    # Check actual production arrays and predictions against original V1 operations.
    check_count = min(10000, len(target))
    if not args.continuous:
        if args.dataset == "thunderbird":
            check = evaluation.iloc[:check_count]
        else:
            first_blocks = evaluation.block_id.drop_duplicates().iloc[:50]
            check = evaluation[evaluation.block_id.isin(first_blocks)]
        reference, reference_targets = detector._sequence_arrays(check, sample_limit=None)
        locations = evaluation.index.get_indexer(check.index)
        assert np.array_equal(reference, contexts[locations])
        assert np.array_equal(reference_targets, target[locations])
        for k in top_ks:
            detector.top_k = k
            _, predicted = detector._infer_arrays(reference, reference_targets)
            assert np.array_equal(predicted, evidence[f"miss_k{k}"][locations])
    elapsed = perf_counter() - infer_started
    evidence_frame = evaluation.drop(columns=["timestamp", "host"]).copy()
    for name, values in evidence.items():
        evidence_frame[name] = values
    evidence_frame["initial_oov"] = target == 1
    evidence_frame["history_count"] = history
    evidence_frame["full_context"] = history >= args.context
    evidence_frame["context_changed"] = changed
    evidence_frame["new_host_since_train"] = np.asarray(new_hosts)
    write_table(evidence_frame, output / "event_evidence.parquet")
    audit = {
        "targets": len(target),
        "padded_targets": int((history < args.context).sum()),
        "empty_context_targets": int((history == 0).sum()),
        "oov_targets": int((target == 1).sum()),
        "changed_context_targets": int(changed.sum()),
        "new_host_targets": int(np.asarray(new_hosts).sum()),
        "new_hosts": int(evaluation.loc[new_hosts, "host"].nunique())
        if args.dataset == "thunderbird"
        else None,
        "context_sha256": hashlib.sha256(contexts.tobytes()).hexdigest(),
        "prior_only_contexts_verified": True,
        "original_context_and_prediction_reference_verified": not args.continuous,
        "input_columns": list(evaluation.columns),
    }
    if args.dataset == "thunderbird":
        boundary = evidence_frame.source_line % 10000 == 1
        audit.update(
            window_boundary_targets=int(boundary.sum()),
            changed_window_boundary_targets=int((boundary & changed).sum()),
        )
    write_json(audit, output / "context_audit.json")
    # Persist deterministic sample contexts for independent lineage review.
    sample = np.unique(
        np.r_[
            np.arange(min(100, len(target))), np.linspace(0, len(target) - 1, 1000, dtype=np.int64)
        ]
    )
    np.savez_compressed(
        output / "evaluation_context_sample.npz",
        positions=sample,
        contexts=contexts[sample],
        targets=target[sample],
    )
    rows = []
    for k in top_ks:
        variant = f"L{args.context}_k{k}{'_continuous' if args.continuous else ''}"
        if args.dataset == "thunderbird":
            units = (
                metadata.drop(columns="_warm_rows")
                .merge(
                    evidence_frame[
                        [
                            "event_uid",
                            f"miss_k{k}",
                            "initial_oov",
                            "history_count",
                            "context_changed",
                            "new_host_since_train",
                        ]
                    ],
                    on="event_uid",
                    validate="one_to_one",
                )
                .rename(columns={f"miss_k{k}": "prediction"})
            )
            units["covered"] = True
        else:
            units = metadata.merge(
                block_decisions(evidence_frame, f"miss_k{k}", "any_miss"),
                on="block_id",
                validate="one_to_one",
            )
            assert units.events.eq(units.event_count).all()
        write_table(units, output / f"{variant}_predictions.parquet")
        row = record_metrics(args.dataset, variant, args.seed, units, elapsed, initial_fp)
        rows.append(row)
        print(
            f"RESULT {args.dataset} seed={args.seed} {variant} "
            f"F1={row['f1']:.6f} FPR={row['normal_fpr']:.6f} recall={row['recall']:.6f}",
            flush=True,
        )
    write_table(pd.DataFrame(rows).drop(columns="covered_only"), output / "results.csv")
    write_json(rows, output / "metrics.json")
    assert state_fingerprint(detector)[0] == initial_fp
    for name, digest in freeze["sealed_files"].items():
        assert sha256_file(ROOT / name) == digest, name
    manifest.update(
        status="complete",
        initial_fingerprint=initial_fp,
        static_state_unchanged=True,
        reference_checks_passed=True,
        inference_seconds=elapsed,
        logical_evaluations=len(top_ks),
        lstm_inference_passes=1,
        total_seconds=perf_counter() - started,
        event_evidence_sha256=sha256_file(output / "event_evidence.parquet"),
    )
    write_json(manifest, output / "worker_manifest.json")
    print(
        f"DONE {args.dataset} seed={args.seed} L={args.context} {manifest['total_seconds']:.1f}s",
        flush=True,
    )


if __name__ == "__main__":
    main()
