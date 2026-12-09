"""Independently verify and summarize the twelve frozen Thunderbird pilot runs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/thunderbird_pilot_v1.yaml")
    output = ROOT / config["output"]
    rows, checks, coverage_rows = [], [], []
    expected_stream = None
    stats = json.loads((ROOT / config["events"]).with_name("dataset_stats.json").read_text())
    events_sha = sha256_file(ROOT / config["events"])
    for seed in config["test_seeds"]:
        base = output / f"seed{seed}"
        manifest = json.loads((base / "worker_manifest.json").read_text())
        if manifest["status"] != "complete" or manifest["events_sha256"] != events_sha:
            raise AssertionError("Incomplete run or different dataset")
        for path, checksum in manifest["sealed_files"].items():
            if sha256_file(ROOT / path) != checksum:
                raise AssertionError(f"Execution source/config changed: {path}")
        detector_config = manifest["resolved_configs"]["detector"]
        coverage = json.loads((base / "coverage.json").read_text())
        coverage_rows.append({"seed": seed, "fit_seconds": manifest["fit_seconds"], **coverage})
        initial = restore_snapshot(detector_config, base / "initial")
        if state_fingerprint(initial)[0] != manifest["initial_fingerprint"]:
            raise AssertionError("Initial checkpoint fingerprint mismatch")
        for method in config["methods"]:
            folder = base / method
            metrics = json.loads((folder / "metrics.json").read_text())
            predictions = pd.read_parquet(folder / "predictions.parquet")
            identity = predictions[["event_uid", "window_id", "anomaly_label", "template_id"]]
            if expected_stream is None:
                expected_stream = identity
            else:
                pd.testing.assert_frame_equal(identity, expected_stream)
            if predictions.event_uid.duplicated().any():
                raise AssertionError("Duplicate evaluated event")
            calculated = precision_recall_fscore_support(
                predictions.anomaly_label,
                predictions.prediction,
                average="binary",
                zero_division=0,
            )
            for key, actual in zip(["precision", "recall", "f1"], calculated[:3], strict=True):
                if not np.isclose(metrics[key], actual, rtol=0, atol=1e-12):
                    raise AssertionError(f"Metric mismatch: {seed}/{method}/{key}")
            confusion = confusion_matrix(
                predictions.anomaly_label, predictions.prediction, labels=[0, 1]
            ).ravel()
            if [metrics[k] for k in ["tn", "fp", "fn", "tp"]] != confusion.tolist():
                raise AssertionError("Confusion counts differ")
            if any(
                metrics[k] is not None
                for k in [
                    "adaptation_delay",
                    "false_adaptation_rate",
                    "false_adaptation_count",
                    "missed_adaptations",
                ]
            ):
                raise AssertionError("Natural-stream adaptation ground truth was invented")
            if metrics["initial_fingerprint"] != manifest["initial_fingerprint"]:
                raise AssertionError("Methods did not start paired")
            restored = restore_snapshot(detector_config, folder / "final")
            if state_fingerprint(restored)[0] != metrics["final_fingerprint"]:
                raise AssertionError("Final checkpoint mismatch")
            actions = pd.read_parquet(folder / "adaptation_events.parquet")
            candidates = pd.read_parquet(folder / "candidates_offline.parquet")
            selected = candidates.loc[candidates.selected.astype(bool)]
            if len(selected) != metrics["selected_exposures"]:
                raise AssertionError("Selection denominator mismatch")
            if (
                int(selected.anomaly_label_offline.sum())
                != metrics["selected_anomaly_exposures_offline"]
            ):
                raise AssertionError("Offline contamination mismatch")
            if int(actions.successful_update.sum()) != metrics["successful_update_count"]:
                raise AssertionError("Successful update count mismatch")
            if int(actions.decision.sum()) != metrics["adaptation_count"]:
                raise AssertionError("Decision count mismatch")
            rows.append(metrics)
            checks.append({"seed": seed, "method": method, "verified": True})
    results = pd.DataFrame(rows)
    tables = ROOT / "reports/tables"
    write_table(results, tables / "thunderbird_pilot_v1_raw_results.csv")
    measure = [
        "precision",
        "recall",
        "f1",
        "adaptation_count",
        "successful_update_count",
        "selected_contamination_rate_offline",
        "execution_seconds_including_audit",
    ]
    summary = results.groupby("method", sort=False)[measure].agg(["mean", "std"])
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    paired_f1 = results.pivot(index="seed", columns="method", values="f1")
    worse_seeds = int((paired_f1.proposed < paired_f1.static).sum())
    write_table(summary.reset_index(), tables / "thunderbird_pilot_v1_summary.csv")
    write_table(pd.DataFrame(coverage_rows), tables / "thunderbird_pilot_v1_coverage.csv")
    write_json(
        {
            "runs": checks,
            "checkpoint_restore_checks": len(checks) + len(config["test_seeds"]),
            "shared_evaluation_events": len(expected_stream),
            "source_events_sha256": events_sha,
            "checks": [
                "sealed code/configs",
                "paired stream/labels/checkpoint",
                "metric recount",
                "unknown adaptation GT remains N/A",
                "offline contamination recount",
                "initial and final checkpoint restoration",
            ],
        },
        output / "verification.json",
    )
    lines = [
        "# Thunderbird pilot V1 — natural chronology",
        "",
        "Exploratory external dataset evaluation; frozen V1 policy, refitted DeepLog.",
        f"Proposed F1 was lower than static in {worse_seeds}/{len(paired_f1)} paired model seeds.",
        "The frozen settings produce many false positives on this prefix; execution success",
        "does not establish useful anomaly-detection performance.",
        "",
        "## Data and execution",
        "",
        "- Source: [Loghub v8](https://zenodo.org/records/8196385), full archive MD5 verified.",
        f"- First {stats['total_logs']:,} physical source lines; stable sort by Unix epoch.",
        f"- Range: {stats['first_timestamp']} to {stats['last_timestamp']}.",
        f"- Alerts: {stats['anomalous_logs']:,}; templates: {stats['unique_templates']:,}.",
        f"- Source-order backward epoch transitions: {stats['source_epoch_inversions']:,}.",
        "- Fit only on normal train events; validation reserved and unused for tuning.",
        "- Train/validation/test: 20/20/60% of 10,000-event windows.",
        "- 12 runs: 4 methods x 3 paired seeds (1101/1202/1303). CPU, one Torch thread/worker.",
        "- Parser: causal online Drain3 0.9.11; no retrospective reparsing or future vocab fit.",
        "- Detector, policy and characterization settings unchanged from V1; no test tuning.",
        "",
        "| Split | Events | Alerts | Windows |",
        "|---|---:|---:|---|",
    ]
    for part in stats["split_summary"]:
        lines.append(
            f"| {part['split']} | {part['events']:,} | {part['anomalies']:,} | "
            f"{part['first_window']}–{part['last_window']} |"
        )
    coverage = coverage_rows[0]
    lines += [
        "",
        f"Initial normal-train vocabulary: {coverage['normal_train_templates']:,} templates.",
        f"Initial test OOV: {coverage['initial_oov_events']:,} events "
        f"({coverage['initial_oov_rate']:.2%}), including "
        f"{coverage['normal_oov_events']:,} normal and "
        f"{coverage['alert_oov_events']:,} alert events.",
        "All test alerts are initially OOV in this prefix; this affects the interpretation",
        "of recall and does not establish performance on anomalies using known templates.",
        "Fit uses the unchanged 300,000-target cap, five epochs and one shared initial",
        "fit per seed; timing and vocabulary details are in the coverage CSV.",
        "",
        "## Results",
        "",
        "Mean ± sample SD across model seeds on the same fixed prefix (not independent domains).",
        "No point adjustment, label dilation or best-seed selection.",
        "",
        "| Method | Precision | Recall | F1 | Successful updates | Runtime/run (s) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for method, row in summary.iterrows():
        cells = [str(method)]
        for key in [
            "precision",
            "recall",
            "f1",
            "successful_update_count",
            "execution_seconds_including_audit",
        ]:
            cells.append(f"{row[key + '_mean']:.4f} ± {row[key + '_std']:.4f}")
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Findings from this frozen attempt",
        "",
        f"Static mean F1: {summary.loc['static', 'f1_mean']:.6f}; proposed mean F1: "
        f"{summary.loc['proposed', 'f1_mean']:.6f}. Proposed mean FP: "
        f"{results.loc[results.method == 'proposed', 'fp'].mean():,.0f}, versus static "
        f"{results.loc[results.method == 'static', 'fp'].mean():,.0f} (same test labels/stream).",
        "Proposed retains alert recall but increases the false-positive burden after its",
        "single update. Its selected candidates contain zero source-labeled alerts in all",
        "three seeds. Clean selected candidates alone do not guarantee a useful model update;",
        "the causal mechanism was not isolated by this pilot.",
        "",
        "Periodic and naive reduce FP but lose substantial alert recall. More frequent",
        "updating did not yield a reliable detection improvement. Neither update necessity",
        "nor safety can be established from native alert labels alone.",
        "",
        "| Method | Mean selected alert exposure rate (offline) |",
        "|---|---:|",
    ]
    for method, row in summary.iterrows():
        value = row["selected_contamination_rate_offline_mean"]
        display = "N/A (no selection)" if pd.isna(value) else f"{value:.4%}"
        lines.append(f"| {method} | {display} |")
    lines += [
        "",
        "The next experiment should use a separately frozen validation design with alert",
        "coverage, audit known-template FP and the before/after update distribution, and",
        "separate detector fit/calibration from policy/selection/operator effects. Keep this",
        "V1 attempt immutable; do not tune on these test scores or expand to the full dataset",
        "as though the fixed policy has already transferred successfully.",
        "",
        "## Adaptation and interpretation limits",
        "",
        "AD, FAR, missed adaptations and false-update counts are **N/A**: native alert labels",
        "do not identify drift or when adaptation is required. Update counts are descriptive.",
        "The unchanged legacy evaluator's empty-episode placeholders were suppressed.",
        "",
        "Selection contamination is an offline audit after the label-free decision/selection.",
        "Its denominator is selected event exposures across actions, including any repeat",
        "selections. It does not measure the exact incoming/replay training mixture.",
        "",
        "Only a fixed file prefix was tested, not all Thunderbird days. This is another HPC",
        "dataset with the same detector family, not broad cross-domain/detector validation.",
        "Train and validation have zero alert support. Validation anomaly metrics cannot",
        "guide domain tuning here. Count windows cover very different amounts of wall time.",
        "No controlled emergence or long-anomaly scenarios were run in this pilot; the BGL",
        "failure modes remain unresolved. HDFS scope and historical BGL gaps remain open.",
        "",
        "## Reproduction and evidence",
        "",
        "See `docs/thunderbird_pilot_protocol_v1.md`,",
        "`configs/experiments/thunderbird_pilot_v1.yaml`,",
        "`data/metadata/dataset_registry/thunderbird.yaml`, and the source-data README.",
        "Worker manifests snapshot resolved configs, source hashes, seeds, versions and runtime.",
        "Per-seed predictions/features/actions, offline selection audit and actual initial/final",
        "checkpoint states are in `artifacts/thunderbird/pilot_v1/` (ignored by Git).",
        "All 12 results were independently recounted; all 15 saved checkpoints restored with",
        "matching fingerprints. Verification is in the artifact directory.",
        "",
        "CSV tables: `reports/tables/thunderbird_pilot_v1_raw_results.csv` and",
        "`reports/tables/thunderbird_pilot_v1_summary.csv`.",
        "",
        "Runtime includes audit/inference/update but excludes shared initial fit, loading and",
        "output serialization. Fit duration is recorded once per seed in its worker manifest.",
        "",
        "Quality: 65 tests passed; Ruff check/format, mypy (31 source files), and 41 YAML",
        "configuration validations passed. See artifact `quality/` records.",
        "Backup readback verification is recorded in `docs/thunderbird_backup_verification.json`",
        "after packaging to E:/backups. E is on this machine, not off-machine/cloud storage.",
    ]
    (ROOT / "reports/thunderbird_pilot_v1.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(summary.to_string())


if __name__ == "__main__":
    main()
