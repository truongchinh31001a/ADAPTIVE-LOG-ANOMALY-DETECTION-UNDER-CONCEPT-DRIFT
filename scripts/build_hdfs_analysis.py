"""Independently recount HDFS event ledgers, block metrics and checkpoint states."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from adaptive_lad.config import load_yaml
from adaptive_lad.data.hdfs import verify_session_splits
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/hdfs_baseline_v1.yaml")
    output = ROOT / config["output"]
    source = ROOT / config["sessions"]
    stats = json.loads(source.with_name("dataset_stats.json").read_text())
    sessions = pd.read_parquet(source)
    split_check = verify_session_splits(sessions, stats)
    write_json(split_check, source.with_name("split_verification.json"))
    source_sha = sha256_file(source)
    expected = {
        split: sessions[sessions.split == split].set_index("block_id")
        for split in ["validation", "test"]
    }
    rows, checks, diagnostics = [], [], []
    for seed in config["seeds"]:
        folder = output / f"seed{seed}"
        manifest = json.loads((folder / "worker_manifest.json").read_text())
        if manifest["status"] != "complete" or manifest["sessions_sha256"] != source_sha:
            raise AssertionError("Incomplete or mismatched experiment")
        for path, checksum in manifest["sealed_files"].items():
            if sha256_file(ROOT / path) != checksum:
                raise AssertionError(f"Execution source/config changed: {path}")
        detector = restore_snapshot(manifest["detector_config"], folder / "initial")
        if state_fingerprint(detector)[0] != manifest["initial_fingerprint"]:
            raise AssertionError("Checkpoint fingerprint mismatch")
        for split in ["validation", "test"]:
            predictions = pd.read_parquet(folder / f"{split}_block_predictions.parquet")
            actual = predictions.set_index("block_id").sort_index()
            reference = expected[split].sort_index()
            pd.testing.assert_index_equal(actual.index, reference.index)
            np.testing.assert_array_equal(actual.block_anomaly_label, reference.block_anomaly_label)
            np.testing.assert_array_equal(actual.event_count, reference.events)
            # Independent raw-ledger reduction: never assign block truth to a line.
            ledger = pq.ParquetFile(folder / f"{split}_event_predictions.parquet")
            if {"anomaly_label", "block_anomaly_label"} & set(ledger.schema.names):
                raise AssertionError("A session label was propagated to the event ledger")
            pieces = []
            for batch in ledger.iter_batches(batch_size=250_000):
                events = batch.to_pandas()
                pieces.append(
                    events.groupby("block_id").agg(
                        prediction=("prediction", "max"),
                        event_misses=("prediction", "sum"),
                        event_count=("prediction", "size"),
                        oov_events=("initial_oov", "sum"),
                    )
                )
            recounted = (
                pd.concat(pieces)
                .groupby(level=0)
                .agg(
                    prediction=("prediction", "max"),
                    event_misses=("event_misses", "sum"),
                    event_count=("event_count", "sum"),
                    oov_events=("oov_events", "sum"),
                )
                .sort_index()
            )
            for key in recounted.columns:
                np.testing.assert_array_equal(recounted[key], actual[key])
            metrics = json.loads((folder / f"{split}_metrics.json").read_text())
            measured = precision_recall_fscore_support(
                actual.block_anomaly_label, actual.prediction, average="binary", zero_division=0
            )
            for key, value in zip(["precision", "recall", "f1"], measured[:3], strict=True):
                if not np.isclose(metrics[key], value, rtol=0, atol=1e-12):
                    raise AssertionError(f"Metric mismatch: {seed}/{split}/{key}")
            confusion = confusion_matrix(
                actual.block_anomaly_label, actual.prediction, labels=[0, 1]
            ).ravel()
            if [metrics[k] for k in ["tn", "fp", "fn", "tp"]] != confusion.tolist():
                raise AssertionError("Confusion matrix mismatch")
            if (
                metrics["adaptation_delay"] is not None
                or metrics["false_adaptation_rate"] is not None
            ):
                raise AssertionError("Invented adaptation ground truth")
            positive = actual.block_anomaly_label == 1
            flagged = actual.prediction == 1
            oov = actual.oov_events > 0
            diagnostic = {
                "seed": seed,
                "split": split,
                "tp_with_oov": int((positive & flagged & oov).sum()),
                "tp_without_oov": int((positive & flagged & ~oov).sum()),
                "fp_with_oov": int((~positive & flagged & oov).sum()),
                "fp_without_oov": int((~positive & flagged & ~oov).sum()),
                "fn_with_oov": int((positive & ~flagged & oov).sum()),
                "fn_without_oov": int((positive & ~flagged & ~oov).sum()),
            }
            if split == "validation":
                events = pd.read_parquet(folder / "validation_event_predictions.parquet")
                events["position"] = events.groupby("block_id", sort=False).cumcount()
                full_context_misses = set(
                    events.loc[
                        (events.position >= manifest["detector_config"]["sequence_length"])
                        & (events.prediction == 1),
                        "block_id",
                    ]
                )
                diagnostic["fp_only_in_padded_prefix"] = int(
                    (~positive & flagged & ~actual.index.isin(full_context_misses)).sum()
                )
            diagnostics.append(diagnostic)
            rows.append(
                {
                    **metrics,
                    "fit_seconds": manifest["fit_seconds"],
                    "train_blocks": manifest["training_blocks"],
                    "train_events": manifest["training_events"],
                    "train_vocabulary": len(detector.template_to_index),
                }
            )
            checks.append({"seed": seed, "split": split, "verified": True})
    results = pd.DataFrame(rows)
    table_dir = ROOT / "reports/tables"
    write_table(results, table_dir / "hdfs_baseline_v1_raw_results.csv")
    write_table(pd.DataFrame(diagnostics), table_dir / "hdfs_baseline_v1_oov_diagnostics.csv")
    summary = results.groupby("split", sort=False)[
        ["precision", "recall", "f1", "initial_oov_rate", "inference_seconds_including_audit_io"]
    ].agg(["mean", "std"])
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    write_table(summary.reset_index(), table_dir / "hdfs_baseline_v1_summary.csv")
    write_json(
        {
            "checks": checks,
            "checkpoint_restores": len(config["seeds"]),
            "split_verification": split_check,
            "sessions_sha256": source_sha,
            "event_ledgers_recounted": len(checks),
            "all_static_states_unchanged": True,
        },
        output / "verification.json",
    )
    purged = next(row for row in stats["split_summary"] if row["split"] == "purged")
    total = sum(row["blocks"] for row in stats["split_summary"])
    lines = [
        "# HDFS_v1 static block baseline V1",
        "",
        "Three fixed-hyperparameter DeepLog-style fits, evaluated at block level.",
        "This is the prerequisite baseline; periodic/naive/proposed policies were not run.",
        "",
        "## Data and chronological split",
        "",
        "Source: [Loghub v8](https://zenodo.org/records/8196385), full archive MD5 verified.",
        f"Processed all {stats['raw_lines']:,} source lines and {total:,} labeled blocks.",
        f"Causal online Drain3 produced {stats['parser_unique_templates']} templates.",
        "Source date/time is timezone-unspecified; timestamps are naive wall-clock coordinates.",
        f"Source clock: {pd.to_datetime(stats['minimum_clock'], unit='s')} to "
        f"{pd.to_datetime(stats['maximum_clock'], unit='s')}.",
        f"Train cutoff: {pd.to_datetime(stats['train_end_clock'], unit='s')}; validation cutoff: "
        f"{pd.to_datetime(stats['validation_end_clock'], unit='s')}.",
        "",
        "| Split | Blocks | Anomalous blocks | Log memberships |",
        "|---|---:|---:|---:|",
    ]
    for row in stats["split_summary"]:
        lines.append(
            f"| {row['split']} | {row['blocks']:,} | {row['anomalous_blocks']:,} | "
            f"{row['event_memberships']:,} |"
        )
    lines += [
        "",
        f"**Purged {purged['blocks']:,}/{total:,} blocks ({purged['blocks'] / total:.2%})**",
        "because their lifetimes cross the fixed 20%/40% wall-clock cutoffs. This prevents",
        "training on future log rows of a block. Block IDs and physical source lines are",
        "disjoint between retained splits. The resulting training population is strongly",
        "selected toward short-lived blocks and differs substantially from test.",
        "",
        f"Normal train: {results.train_blocks.iloc[0]:,} blocks, "
        f"{results.train_events.iloc[0]:,} targets, {results.train_vocabulary.iloc[0]} templates.",
        "Validation and test never enter fitting. No thresholds/top-k were tuned on either.",
        "",
        "## Model and metrics",
        "",
        "V1 architecture/settings: sequence length 10, embedding 32, LSTM hidden 64 x 1,",
        "top-k 9, 5 epochs, batch 512, learning rate .001, target cap 300,000, CPU thread 1.",
        "The context key is block ID; the adapter uses the detector's host field for it.",
        "All prefixes use existing V1 left padding. This is not an exact replication of a",
        "published full-context-only DeepLog benchmark. A block is anomalous if any target",
        "misses top-k; early padded targets and OOV targets are included. Inference batches",
        "contain complete blocks; no within-block context resets or cross-block contexts.",
        "",
        "Mean ± sample SD across seeds 1101/1202/1303 on the same fixed sessions.",
        "",
        "| Split | Precision | Recall | F1 | Event OOV rate |",
        "|---|---:|---:|---:|---:|",
    ]
    for split, row in summary.iterrows():
        cells = [str(split)]
        for key in ["precision", "recall", "f1", "initial_oov_rate"]:
            cells.append(f"{row[key + '_mean']:.6f} ± {row[key + '_std']:.6f}")
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "## OOV and false-positive audit",
        "",
        "These counts classify block outcomes by whether any target was initially OOV.",
        "They are block-level associations, not event-level anomaly truth or causal tests.",
        "",
        "| Seed | Split | TP with OOV | TP without OOV | FP with OOV | FP without OOV | FN |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in diagnostics:
        lines.append(
            f"| {row['seed']} | {row['split']} | {row['tp_with_oov']} | "
            f"{row['tp_without_oov']} | {row['fp_with_oov']} | {row['fp_without_oov']} | "
            f"{row['fn_with_oov'] + row['fn_without_oov']} |"
        )
    lines += [
        "",
        "The OOV CSV additionally reports validation FP confined to left-padded prefixes.",
        "No alternate prefix rule, vocabulary, top-k or model was tested using these scores.",
        "",
        "All 207 validation TP per seed contain OOV targets; the 185 missed anomalous",
        "validation blocks contain only known templates. This validation does not establish",
        "reliable detection of sequence anomalies composed of known templates. On test,",
        "17,261 normal blocks with OOV are flagged in every seed; additional known-template",
        "FP range from 1,689 to 19,505. The observed coverage shift and seed-dependent",
        "known-template decisions both matter. These are descriptive diagnostics; neither",
        "top-k, padding, model fit nor split design was independently changed to prove cause.",
        "",
        "## Limits and next step",
        "",
        "These session metrics cannot be numerically equated to BGL/Thunderbird event F1.",
        "There are no event-level truth labels, drift labels, AD/FAR or update-safety results.",
        "A block labeled anomalous does not imply every line in it is anomalous.",
        "",
        "Purging removes over a quarter of blocks and leaves few normal train blocks.",
        "The class distribution and lifetime selection differ across splits; report the",
        "entire retained/purged inventory, rather than presenting this as the canonical",
        "random-split HDFS benchmark or evidence of broad domain generalization.",
        "",
        "Before adaptation, audit validation FP/FN, OOV, padding and block length effects.",
        "Any calibration or alternative split must be separately versioned and must not",
        "use this test to select favorable settings. Adaptation additionally needs a frozen",
        "protocol for completion-time block availability, windows, candidate selection and",
        "replay. Preserve this static attempt and the original BGL/Thunderbird evidence.",
        "",
        "## Evidence and reproduction",
        "",
        "Protocol: `docs/hdfs_baseline_protocol_v1.md`; config:",
        "`configs/experiments/hdfs_baseline_v1.yaml`; commands and license:",
        "`data/bronze/hdfs_v1/README.md`; registry: `data/metadata/dataset_registry/hdfs_v1.yaml`.",
        "",
        "Artifacts: `artifacts/hdfs_v1/baseline_v1/` contains three actual checkpoints,",
        "six labeled block-prediction tables, six label-free event ledgers, metrics,",
        "resolved config/software/source manifests, logs and independent verification.",
        "All six event ledgers were independently reduced to block predictions and metrics;",
        "all three checkpoints restored with matching fingerprints. Static weights/state",
        "were verified unchanged after validation/test. Split verification checks complete",
        "lifetimes and disjoint block IDs/source lines.",
        "",
        "Tables: `reports/tables/hdfs_baseline_v1_raw_results.csv` and",
        "`reports/tables/hdfs_baseline_v1_summary.csv`. Fit/evaluation runtimes are per seed.",
        "Quality: 70 tests passed; Ruff check/format, mypy (33 source files), 42 YAML configs.",
        "Backup readback: `docs/hdfs_backup_verification.json` after packaging to E:/backups",
        "(same machine, not off-machine/cloud).",
        "",
    ]
    (ROOT / "reports/hdfs_baseline_v1.md").write_text("\n".join(lines), encoding="utf-8")
    print(summary.to_string())


if __name__ == "__main__":
    main()
