"""Run one frozen static HDFS block baseline with label-free event inference."""

from __future__ import annotations

import argparse
import gc
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import torch

from adaptive_lad.config import load_yaml
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.hdfs import block_metrics, blocks_to_events, predict_block_batches
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def save_checkpoint(detector: Any, folder: Path) -> str:
    folder.mkdir(parents=True)
    fingerprint, state = state_fingerprint(detector)
    torch.save({"state_dict": detector.model.state_dict()}, folder / "weights.pt")
    write_table(detector._replay, folder / "replay.parquet")
    write_json(
        {"fingerprint": fingerprint, "state": state, "provenance": "actual HDFS block baseline"},
        folder / "state.json",
    )
    return fingerprint


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    config_path = ROOT / "configs/experiments/hdfs_baseline_v1.yaml"
    config = load_yaml(config_path)
    if args.seed not in config["seeds"]:
        raise ValueError("Seed not in frozen experiment")
    output = ROOT / config["output"] / f"seed{args.seed}"
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    source_path = ROOT / config["sessions"]
    detector_config = {**load_yaml(ROOT / config["detector_config"]), "random_seed": args.seed}
    sealed_paths = list((ROOT / "src/adaptive_lad").rglob("*.py")) + [
        Path(__file__),
        config_path,
        ROOT / config["protocol"],
        ROOT / config["detector_config"],
        ROOT / "uv.lock",
    ]
    sealed = {str(p.relative_to(ROOT)): sha256_file(p) for p in sealed_paths}
    manifest = {
        **environment_manifest(),
        "status": "running",
        "seed": args.seed,
        "experiment": config,
        "detector_config": detector_config,
        "sealed_files": sealed,
        "sessions_sha256": sha256_file(source_path),
        "package_versions": {p: version(p) for p in ["torch", "pandas", "numpy", "drain3"]},
    }
    write_json(manifest, output / "worker_manifest.json")
    sessions = pd.read_parquet(source_path)
    if sessions.block_id.duplicated().any() or "purged" in set(sessions.split):
        raise ValueError("Invalid retained sessions")
    train = sessions[(sessions.split == "train") & (sessions.block_anomaly_label == 0)]
    training = blocks_to_events(train)
    print(
        f"FIT seed={args.seed} normal_blocks={len(train):,} targets={len(training):,}", flush=True
    )
    detector: Any = build_detector(detector_config)
    started = perf_counter()
    detector.fit(training)
    manifest["fit_seconds"] = perf_counter() - started
    manifest["training_blocks"] = len(train)
    manifest["training_events"] = len(training)
    fingerprint = save_checkpoint(detector, output / "initial")
    restored = restore_snapshot(detector_config, output / "initial")
    if state_fingerprint(restored)[0] != fingerprint:
        raise AssertionError("Checkpoint restore failed")
    del restored, training, train
    gc.collect()
    rows = []
    for split in ["validation", "test"]:
        part = sessions[sessions.split == split]
        if part.empty:
            raise ValueError(f"No {split} blocks")
        print(f"EVAL seed={args.seed} split={split} blocks={len(part):,}", flush=True)
        started = perf_counter()
        predictions = []
        writer = None
        try:
            for number, (summary, events) in enumerate(
                predict_block_batches(
                    detector, part, batch_blocks=config["evaluation_batch_blocks"]
                ),
                start=1,
            ):
                predictions.append(summary)
                table = pa.Table.from_pandas(events, preserve_index=False)
                if writer is None:
                    writer = pq.ParquetWriter(
                        output / f"{split}_event_predictions.parquet", table.schema
                    )
                writer.write_table(table)
                if number % 20 == 0:
                    print(f"PROGRESS seed={args.seed} {split} batches={number}", flush=True)
        finally:
            if writer is not None:
                writer.close()
        elapsed = perf_counter() - started
        combined = pd.concat(predictions, ignore_index=True)
        write_table(combined, output / f"{split}_block_predictions.parquet")
        metrics = {
            **block_metrics(combined),
            "seed": args.seed,
            "split": split,
            "method": "static",
            "inference_seconds_including_audit_io": elapsed,
            "initial_fingerprint": fingerprint,
        }
        write_json(metrics, output / f"{split}_metrics.json")
        rows.append(metrics)
        print(
            f"DONE seed={args.seed} {split} F1={metrics['f1']:.6f} seconds={elapsed:.1f}",
            flush=True,
        )
    if state_fingerprint(detector)[0] != fingerprint:
        raise AssertionError("Static detector mutated")
    if {str(p.relative_to(ROOT)): sha256_file(p) for p in sealed_paths} != sealed:
        raise AssertionError("Frozen execution source/config changed")
    write_table(pd.DataFrame(rows), output / "results.csv")
    manifest.update(
        status="complete",
        initial_fingerprint=fingerprint,
        checkpoint_restore_verified=True,
        static_state_unchanged=True,
    )
    write_json(manifest, output / "worker_manifest.json")


if __name__ == "__main__":
    main()
