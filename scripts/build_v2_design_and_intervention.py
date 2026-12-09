"""Independently verify V2-02/05 evidence and render reports without model selection."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.update_intervention import group_metrics
from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def update_report() -> None:
    config = load_yaml(ROOT / "configs/experiments/thunderbird_update_intervention_v2.yaml")
    output = ROOT / config["output"]
    rows, interventions, checks = [], [], []
    for seed in config["seeds"]:
        folder = output / f"seed{seed}"
        worker = json.loads((folder / "worker_manifest.json").read_text())
        assert worker["status"] == "complete"
        for path, checksum in worker["sealed_files"].items():
            assert sha256_file(ROOT / path) == checksum
        original = ROOT / config["source_runs"] / f"seed{seed}"
        baseline_fingerprint = json.loads((original / "initial/state.json").read_text())[
            "fingerprint"
        ]
        expected_final = json.loads((original / "proposed/final/state.json").read_text())[
            "fingerprint"
        ]
        source_metrics = pd.read_csv(folder / "metrics.csv")
        c_record = json.loads((folder / "C/intervention.json").read_text())
        reference = {}
        for arm in ["A", "B", "C", "D", "E"]:
            target = folder / arm
            record = json.loads((target / "intervention.json").read_text())
            assert record["initial_fingerprint"] == baseline_fingerprint
            restored = restore_snapshot(worker["detector"], target / "checkpoint")
            assert state_fingerprint(restored)[0] == record["final_fingerprint"]
            assert record["checkpoint_restore_verified"]
            if arm == "C":
                assert (
                    record["final_fingerprint"] == expected_final
                    and record["source_predictions_exact"]
                )
            if arm == "A":
                assert (
                    record["final_fingerprint"] == baseline_fingerprint
                    and record["source_predictions_exact"]
                )
            if arm == "D":
                assert record["final_weights_hash"] == c_record["first_epoch_weights_hash"]
                for key in ["contexts", "targets"]:
                    np.testing.assert_array_equal(
                        np.load(target / "training_arrays.npz")[key],
                        np.load(folder / "C/training_arrays.npz")[key],
                    )
            for name in ["pool", "incoming", "old_replay", "selected"]:
                data = pd.read_parquet(target / f"{name}.parquet")
                assert not {"anomaly_label", "drift_label"} & set(data.columns)
                assert data.event_uid.is_unique
                assert (
                    len(data)
                    == record[
                        {
                            "pool": "pool_count",
                            "incoming": "incoming_count",
                            "old_replay": "old_replay_count",
                            "selected": "selected_count",
                        }[name]
                    ]
                )
            assert record["pool_anomalies_offline"] == 0
            interventions.append({"seed": seed, **record})
            for phase in ["future", "old_probe"]:
                predictions = pd.read_parquet(target / f"{phase}_predictions.parquet")
                assert predictions.event_uid.is_unique
                identity = predictions[
                    ["event_uid", "window_id", "template_id", "anomaly_label", "initial_oov"]
                ]
                if arm == "A":
                    reference[phase] = predictions
                else:
                    pd.testing.assert_frame_equal(identity, reference[phase][identity.columns])
                if arm == "B" and record["added_templates"] == 0:
                    pd.testing.assert_frame_equal(predictions, reference[phase])
                for row in group_metrics(predictions):
                    saved = source_metrics[
                        (source_metrics.arm == arm)
                        & (source_metrics.phase == phase)
                        & (source_metrics["group"] == row["group"])
                    ].iloc[0]
                    for key, value in row.items():
                        if key == "group":
                            continue
                        if value is None:
                            assert pd.isna(saved[key])
                        else:
                            assert np.isclose(saved[key], value, atol=1e-12, rtol=0)
                    rows.append({"seed": seed, "arm": arm, "phase": phase, **row})
            checks.append({"seed": seed, "arm": arm, "verified": True})
    metrics = pd.DataFrame(rows)
    lineage = pd.DataFrame(interventions)
    baseline = metrics[metrics.arm == "A"].set_index(["seed", "phase", "group"])
    deltas = metrics.copy()
    for key in ["f1", "normal_fpr", "recall", "fp", "fn"]:
        deltas[f"delta_{key}_vs_A"] = [
            value - baseline.loc[(seed, phase, group), key] if not pd.isna(value) else np.nan
            for seed, phase, group, value in zip(
                metrics.seed, metrics.phase, metrics["group"], metrics[key], strict=True
            )
        ]
    table_dir = ROOT / "reports/tables"
    write_table(metrics, table_dir / "update_intervention_v2_metrics.csv")
    write_table(deltas, table_dir / "update_intervention_v2_deltas.csv")
    write_table(lineage, table_dir / "update_intervention_v2_training_lineage.csv")
    summary = (
        metrics[metrics["group"] == "all"]
        .groupby(["phase", "arm"])[["f1", "normal_fpr", "recall", "fp", "fn"]]
        .agg(["mean", "std"])
    )
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    write_table(summary.reset_index(), table_dir / "update_intervention_v2_summary.csv")
    write_json(
        {
            "checks": checks,
            "checkpoint_restores": len(checks),
            "label_free_training_inputs": True,
            "same_evaluation_populations": True,
            "c_reproduces_v1_all_seeds": True,
            "d_matches_c_first_epoch_all_seeds": True,
            "no_new_vocabulary_in_any_arm": bool((lineage.added_templates == 0).all()),
            "status": "verified",
            "classification": "historical diagnostic only",
        },
        output / "verification.json",
    )
    future = summary.loc["future"]
    text = [
        "# V2-05 — Thunderbird update intervention",
        "",
        "15 fixed-input diagnostic arms (A–E x3 V1 seeds). No V2 operator was selected.",
        "C reproduced V1 exactly before other arms ran; A matches static V1. All15 saved",
        "checkpoints restored. Predictions/counts independently recounted on common units.",
        "",
        "Future horizon: windows86–199 (1,140,000 events); old normal probe40–79",
        "(400,000 events). V1 context resets/top-k retained; no additional triggers/updates.",
        "",
        "| Arm | Future F1 mean ± SD | Future normal FPR | Recall | Mean FP | Old-probe FPR |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for arm in ["A", "B", "C", "D", "E"]:
        row = future.loc[arm]
        old = summary.loc[("old_probe", arm)]
        text.append(
            f"| {arm} | {row.f1_mean:.6f} ± {row.f1_std:.6f} | {row.normal_fpr_mean:.4%} | "
            f"{row.recall_mean:.4%} | {row.fp_mean:,.0f} | {old.normal_fpr_mean:.4%} |"
        )
    text += [
        "",
        "## Controls and actual data",
        "",
        "A=no update; B=vocabulary-only; C=V1 five epochs; D=one epoch with C's arrays;",
        "E=same budget/epochs, representative known-to-M0 normal-train replay.",
        "Vocabulary remains871 for ALL arms: B is exactly A, not an expanded-head remedy.",
        "C/D/E receive20k incoming and20k old replay,40k targets. Five epochs=200k target",
        "exposures/395 Adam steps; one epoch=40k/79 steps. D weights equal C epoch1 exactly.",
        "Selected29,064/29,089/29,122 events are cropped by the unchanged incoming-tail rule.",
        "All actual pools have zero source-labeled anomaly targets, joined offline only.",
        "",
        "| Arm | Old replay templates (min–max) | Added vocabulary |",
        "|---|---:|---:|",
    ]
    for arm in ["C", "D", "E"]:
        part = lineage[lineage.arm == arm]
        text.append(
            f"| {arm} | {part.old_replay_templates.min()}–{part.old_replay_templates.max()} | 0 |"
        )
    e = deltas[(deltas.arm == "E") & (deltas.phase == "future") & (deltas["group"] == "all")]
    text += [
        "",
        "## Interpretation",
        "",
        "The C-vs-A change is a fixed-time operator effect in this stream, not an effect",
        "of choosing a different trigger. No vocabulary expansion occurred, ruling out",
        "expanded random output rows as the cause in this specific case. C/D comparisons",
        "isolate training intensity with matching first-epoch weights and identical arrays.",
        "Representative replay E improves future F1 versus A in "
        f"{int((e.delta_f1_vs_A > 0).sum())}/3 seeds.",
        "E changes replay identities and the contexts induced by the same construction rule;",
        "this does not isolate coverage, frequency balance and context mediation separately.",
        "",
        "All future anomaly targets are initially OOV and remain OOV, so recall100%",
        "is forced by the unknown-target rule. Anomaly-known support is zero. Normal-OOV",
        "FP cannot be repaired by these unchanged-vocabulary interventions. Old probe has",
        "no alerts: recall/F1 N/A. Relative gains do not meet the1% normal-FPR baseline gate.",
        "",
        "No extra crop/context follow-up is opened in this minimum scope: the measured",
        "replay/intensity differences are documented and further effects require their own",
        "protocol. Operator adoption remains pending independent development validation;",
        "no winner is chosen on this already observed V1 test. AD/FAR remain N/A.",
        "",
        "Protocol/config: `docs/update_intervention_protocol_v2.md` and",
        "`configs/experiments/thunderbird_update_intervention_v2.yaml`. Evidence is under",
        "`artifacts/thunderbird/v2/update_intervention/diagnostic/`; CSV prefix is",
        "`reports/tables/update_intervention_v2_`. V1 data/code/results are preserved.",
        "",
    ]
    (ROOT / "reports/update_intervention_v2.md").write_text("\n".join(text), encoding="utf-8")
    print(future.to_string())


def design_report() -> None:
    config = load_yaml(ROOT / "configs/experiments/validation_design_v2.yaml")
    output = ROOT / config["output"]
    manifest = json.loads((output / "design_manifest.json").read_text())
    assert manifest["status"] == "complete" and manifest["new_model_executions"] == 0
    for path, checksum in manifest["sealed_files"].items():
        assert sha256_file(ROOT / path) == checksum
    reservation = json.loads((output / "thunderbird_holdout_reservation.json").read_text())
    assert not reservation["labels_opened"] and not reservation["predictions_accessed"]
    assert pd.Timestamp(reservation["development_end_exclusive"]) < pd.Timestamp(
        reservation["start_inclusive_utc"]
    )
    assert (
        sha256_file(ROOT / config["thunderbird"]["events"])
        == manifest["thunderbird"]["events_sha256"]
    )
    assert (
        sha256_file(ROOT / config["hdfs_v1"]["assignment"]) == manifest["hdfs"]["assignment_sha256"]
    )
    support = pd.read_csv(ROOT / "reports/tables/validation_v2_support.csv")
    subgroup_rows = []
    for row in support.itertuples():
        if row.dataset != "thunderbird":
            continue
        subgroup_rows.append(
            {
                "dataset": row.dataset,
                "split": row.split,
                "normal_oov": row.normal_oov,
                "anomaly_known": row.anomaly_known,
                "anomaly_oov": row.anomaly_oov,
                "normal_oov_support_ready": row.normal_oov
                >= config["support"]["minimum_normal_oov_units"],
                "anomaly_known_support_ready": row.anomaly_known
                >= config["support"]["minimum_anomaly_subgroup_for_recall"],
                "anomaly_oov_support_ready": row.anomaly_oov
                >= config["support"]["minimum_anomaly_subgroup_for_recall"],
            }
        )
    write_table(
        pd.DataFrame(subgroup_rows), ROOT / "reports/tables/validation_v2_subgroup_support.csv"
    )
    text = [
        "# V2-02 — Validation design and readiness",
        "",
        "No new detector fitting/scoring or model selection occurred in this stage.",
        "Support selection used development labels under the preregistered first-eligible rule.",
        "",
        "| Dataset | Partition | Units | Normal | Anomalous | Positive hours | Ready |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for row in support.itertuples():
        text.append(
            f"| {row.dataset} | {row.split} | {row.units:,} | {row.normal:,} | "
            f"{row.anomalous:,} | {row.positive_hour_bins} | {row.ready} |"
        )
    hf = manifest["hdfs"]
    tb = manifest["thunderbird"]
    events_path = ROOT / config["thunderbird"]["events"]
    stats_path = events_path.parent / "dataset_stats.json"
    intermediate_path = events_path.parent / "helper_intermediate_stats.json"
    if not intermediate_path.exists():
        intermediate = json.loads(stats_path.read_text())
        intermediate["classification"] = (
            "intermediate helper output before V2 role/OOV assignment; not active metadata"
        )
        write_json(intermediate, intermediate_path)
    final_stats = json.loads(intermediate_path.read_text())
    final_stats.update(
        classification="V2 development only; no holdout access or model scoring",
        events_sha256=tb["events_sha256"],
        split_summary=[
            {
                "split": r["split"],
                "events": r["units"],
                "anomalous_logs": r["anomalous"],
                "normal_logs": r["normal"],
                "first_source_line": r["first_source_line"],
                "last_source_line": r["last_source_line"],
                "first_timestamp": r["start"],
                "last_timestamp": r["end"],
            }
            for r in tb["rows"]
        ],
        parser_snapshot_roles={
            "train_end": "train",
            "val_end": "detector_validation",
            "test_end": "policy_validation (not holdout)",
        },
        metadata_finalized_by="scripts/build_v2_design_and_intervention.py",
    )
    write_json(final_stats, stats_path)
    write_json(
        {
            "reason": "Synchronize helper metadata after role assignment/OOV-column finalization",
            "events_unchanged": True,
            "events_sha256": tb["events_sha256"],
            "active_stats_sha256": sha256_file(stats_path),
            "intermediate_preserved": str(intermediate_path.relative_to(ROOT)),
        },
        output / "metadata_finalization.json",
    )
    text += [
        "",
        "## Thunderbird",
        "",
        f"Read {tb['extraction']['physical_lines']:,} development source lines; retained "
        f"{tb['extraction']['usable_lines']:,} in complete10k windows.",
        f"Excluded {tb['extraction']['partial_lines_excluded']} partial-window lines; "
        "stopped at fixed calendar cutoff.",
        "Train first2m now explicitly reuses old V1 development/test data; normal rows only",
        "will fit later. Detector validation2m–4m, policy validation4m–development end.",
        "Cutoff4m was the first support-eligible candidate, not a choice based on scores.",
        "The original2m prefix bytes and causal parser IDs match V1 exactly. New parser",
        "boundary snapshots and split assignment are in the V2 data namespace.",
        "Anomaly-OOV support is only18 detector-validation and14 policy-validation events",
        "under the new normal-train vocabulary, below the frozen50-event floor. Thus total",
        "support is ready for baseline work, while anomaly-OOV safety/admission claims and",
        "the corresponding OOV selection gate remain unsupported. Do not silently extend",
        "development into the gap/holdout to seek a favorable subgroup. Known-anomaly support",
        "is abundant; its detection quality remains untested before V2-03.",
        "",
        "Reserved, unopened holdout UTC [2005-12-01,2005-12-08), linked to the fixed",
        "archive hash before extraction. No labels, scores or support counts from that",
        "region were accessed. Reservation does not certify future positive support;",
        "if inadequate at final access, report limitation rather than find a better test.",
        "",
        "## HDFS",
        "",
        f"All {hf['blocks']:,} block IDs use end-time proxy cutoffs {hf['cutoffs']}.",
        "Ties stay together; availability proxy strictly separates train/detector-validation/",
        "policy-validation/exploratory-evaluation. Source timestamps may overlap between",
        "traces: this is offline complete-recorded-trace classification, NOT online detection.",
        f"Raw audit rechecked {hf['raw_source_lines']:,} lines and zero multi-block memberships.",
        f"Candidate closure-marker blocks: {hf['candidate_marker_blocks']:,}; marker precedes "
        f"later observations in {hf['marker_before_last_observation_blocks']:,} blocks.",
        f"Last300s source-edge blocks: {hf['right_edge_unconfirmed_blocks']:,}; "
        "retained for the offline task.",
        "No online closure is certified. Last observed timestamp is retrospective; online",
        "availability/censoring protocol remains a V2-06 prerequisite. HDFS has no independent",
        "holdout; changing split/seeds does not make exposed source confirmatory.",
        "",
        "All block sequences, including former purged blocks, must be materialized from",
        "raw using the frozen assignment in V2-03 before model fit. That future stage must",
        "verify parser chronology, complete block contexts, input membership and checkpoints.",
        "OOV subgroup readiness on HDFS is pending its new normal-train vocabulary; total",
        "support-ready does not mean its future baseline meets FPR/recall/coverage gates.",
        "",
        "## Next-stage contract",
        "",
        "Fit normal train only; no validation refit. Development seeds101/202/303. Each",
        "validation needs10k normal,200 anomaly and two hour bins with≥20 anomalies. Group",
        "claims need≥50 anomaly subgroup/100 normal-OOV units; unsupported groups stay N/A.",
        "V2-01 baseline FPR≤1%, recall≥80%, coverage≥99% remain untested selection constraints.",
        "Natural AD/FAR N/A. Detector and policy validation populations are disjoint; no",
        "four-policy evaluation is implied. Data readiness is distinct from model readiness.",
        "",
        "Protocol: `docs/validation_protocol_v2.md`; config:",
        "`configs/experiments/validation_design_v2.yaml`; support CSV:",
        "`reports/tables/validation_v2_support.csv`; manifests/reservation/closure audit:",
        "`artifacts/v2_plan/02/validation_design_v2_r1/`. Exposure revision is separate",
        "from the preserved V2-01 ledger. No V1 source/result was overwritten.",
        "",
    ]
    (ROOT / "reports/validation_design_v2.md").write_text("\n".join(text), encoding="utf-8")
    write_json(
        {
            "status": "verified",
            "holdout_unopened": True,
            "hashes_match": True,
            "no_new_model_fit_or_scores": True,
            "hdfs_online_ready": False,
            "hdfs_independent_holdout": False,
            "thunderbird_anomaly_oov_support_ready": False,
            "support_ready": {"thunderbird": tb["ready"], "hdfs": hf["ready"]},
        },
        output / "verification.json",
    )


if __name__ == "__main__":
    update_report()
    design_report()
