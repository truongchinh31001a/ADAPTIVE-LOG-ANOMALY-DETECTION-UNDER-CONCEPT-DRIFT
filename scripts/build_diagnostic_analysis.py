"""Audit frozen V1 error attribution, training lineage and checkpoint probes."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from build_stress_analysis import confusion, stats, table

from adaptive_lad.adaptation.selection import select_adaptation_candidates
from adaptive_lad.config import load_yaml
from adaptive_lad.evaluation.metrics import evaluate_run
from adaptive_lad.io import sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]
SEEDS = [1101, 1202, 1303, 1404, 1505]


def equal(a, b, name):
    if not np.isclose(a, b, rtol=0, atol=1e-12, equal_nan=True):
        raise ValueError(f"Recomputed diagnostic differs: {name}: {a} != {b}")


def verify_matrix(session):
    frames = []
    for phase, seeds in [("validation", [101]), ("test", SEEDS)]:
        for seed in seeds:
            worker = session / phase / f"seed{seed}"
            frame = pd.read_csv(worker / "results_raw.csv")
            count = 4 if phase == "validation" or seed > 1303 else 6
            if (
                len(frame) != count
                or json.loads((worker / "completion.json").read_text())["runs"] != count
            ):
                raise ValueError("Incomplete diagnostic worker")
            for completed in worker.glob("scenarios/*/completion.json"):
                for name, expected in json.loads(completed.read_text())["output_hashes"].items():
                    if sha256_file(worker / name) != expected:
                        raise ValueError(f"Output changed: {name}")
            if phase == "test":
                frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    expected = {
        (case, seed, method)
        for case in ["S3", "S4"]
        for seed in SEEDS
        for method in ["static", "proposed"]
    }
    expected |= {(case, seed, "proposed") for case in ["S7", "S8"] for seed in SEEDS[:3]}
    keys = ["case", "seed", "method"]
    if (
        len(raw) != 26
        or raw.duplicated(keys).any()
        or set(raw[keys].itertuples(index=False, name=None)) != expected
    ):
        raise ValueError("Diagnostic 26-execution matrix incomplete")
    if int(raw.probe_anchor_checks.sum()) != 44 or int(raw.successful_updates.sum()) != 22:
        raise ValueError("Unexpected source update/probe anchor count")
    if (
        raw.reference_kind.eq("full_existing_telemetry").sum() != 16
        or raw.reference_kind.eq("primary_metrics_only").sum() != 10
    ):
        raise ValueError("Reference comparison coverage differs")
    return raw


def entries(session, config, raw):
    rows = [
        dict(
            case=r.case,
            seed=r.seed,
            method=r.method,
            path=ROOT / r.source_run,
            source_kind="new_diagnostic_replay",
        )
        for r in raw.itertuples(index=False)
    ]
    ablation = ROOT / config["ablation_source"]
    for seed in SEEDS:
        for case in ["S3", "S4"]:
            path = (
                ablation
                / "test"
                / f"seed{seed}"
                / "runs"
                / f"BGL_TEST_{case}_seed{seed}_mag0.25_A5"
            )
            rows.append(
                dict(case=case, seed=seed, method="A5", path=path, source_kind="existing_ablation")
            )
        path = ablation / "test" / f"seed{seed}" / "runs" / f"BGL_TEST_S5_seed{seed}_mag0.25_A0"
        rows.append(
            dict(
                case="S5",
                seed=seed,
                method="proposed",
                path=path,
                source_kind="existing_no_update_control",
            )
        )
    for seed in SEEDS[:3]:
        for case in ["S7", "S8"]:
            path = (
                ROOT
                / config["stress_source"]
                / "test"
                / f"seed{seed}"
                / "runs"
                / f"BGL_TEST_{case}_seed{seed}_static"
            )
            rows.append(
                dict(
                    case=case,
                    seed=seed,
                    method="static",
                    path=path,
                    source_kind="existing_stress_static",
                )
            )
    assert len(rows) == 47
    return rows


def group_metrics(frame, keys):
    work = frame[keys].copy()
    y = frame.anomaly_label.to_numpy(dtype=int)
    p = frame.prediction.to_numpy(dtype=int)
    for name, values in dict(
        tp=(y == 1) & (p == 1),
        fp=(y == 0) & (p == 1),
        fn=(y == 1) & (p == 0),
        tn=(y == 0) & (p == 0),
    ).items():
        work[name] = values.astype(int)
    work["oov_targets"] = frame.target_oov_online.to_numpy(dtype=int)
    result = work.groupby(keys, dropna=False, observed=True).sum().reset_index()
    result["events"] = result[["tp", "fp", "fn", "tn"]].sum(axis=1)
    result["anomaly_support"] = result.tp + result.fn
    result["normal_support"] = result.tn + result.fp
    result["recall"] = result.tp / result.anomaly_support.replace(0, np.nan)
    result["precision"] = result.tp / (result.tp + result.fp).replace(0, np.nan)
    result["f1"] = 2 * result.tp / (2 * result.tp + result.fp + result.fn).replace(0, np.nan)
    result.loc[result.anomaly_support.eq(0), "f1"] = np.nan
    result["normal_fpr"] = result.fp / result.normal_support.replace(0, np.nan)
    return result


def phases(case, truth, first):
    if case in {"S3", "S4"}:
        episode = truth["episodes"][0]
        start = episode["drift_start"]
        end = episode["drift_end"]
        result = [
            ("pre_drift", 190, start - 1),
            ("during_drift", start, end),
            ("post_drift", end + 1, 259),
            ("common_recovery", 206, 259),
        ]
    else:
        end = {"S5": 224, "S7": 229, "S8": 239}[case]
        result = [
            ("pre_event", 190, 219),
            ("burst", 220, end),
            ("recovery", end + 1, 259),
            ("common_recovery", 240, 259),
        ]
    if first is not None:
        result += [
            ("before_first_proposed_update", 190, first),
            ("after_first_proposed_update", first + 1, 259),
        ]
    return result


def error_analysis(source_rows, config):
    registry = json.loads((ROOT / config["checkpoint_registry"]).read_text())["checkpoints"]
    raw_rows = []
    phase_rows = []
    template_frames = []
    origin_frames = []
    sources = []
    proposed = {(r["case"], r["seed"]): r["path"] for r in source_rows if r["method"] == "proposed"}
    for entry in source_rows:
        folder = entry["path"]
        case = entry["case"]
        seed = entry["seed"]
        method = entry["method"]
        pred = pd.read_parquet(folder / "predictions.parquet")
        actions = pd.read_parquet(folder / "adaptation_events.parquet")
        truth = json.loads((folder / "ground_truth.json").read_text())
        actual = evaluate_run(pred, actions, truth, evaluation_windows=list(range(190, 260)))
        stored = json.loads((folder / "metrics.json").read_text())
        for name, value in actual.items():
            equal(
                np.nan if value is None else value,
                np.nan if stored[name] is None else stored[name],
                name,
            )
        initial_source = ROOT / registry[f"test/seed{seed}"]["source"]
        initial = json.loads((initial_source / "initial_state.json").read_text())["state"][
            "vocabulary"
        ]
        affected = set(truth["scenario"]["affected_templates"])
        pred["template_origin"] = np.where(
            pred.template_id.isin(affected),
            "injected_benign",
            np.where(pred.template_id.isin(initial), "initial_known", "other_initial_oov"),
        )
        onset = {name: 190 for name in initial}
        update_file = proposed[(case, seed)] / "update_audit.json"
        records = json.loads(update_file.read_text())["updates"] if update_file.exists() else []
        if method == "proposed":
            for record in records:
                for name in record["expansion"]["after_vocabulary"]:
                    onset.setdefault(name, record["window_id"] + 1)
        pred["target_oov_online"] = pred.window_id < pred.template_id.map(onset).fillna(np.inf)
        basis = (
            "A5_code_implication_no_OOV_can_pass_low_risk_gate"
            if method == "A5"
            else "observed_updates_or_no_update_control"
        )
        p_actions = pd.read_parquet(proposed[(case, seed)] / "adaptation_events.parquet")
        first = (
            int(p_actions.loc[p_actions.decision, "window_id"].min())
            if p_actions.decision.any()
            else None
        )
        if case == "S5" and actions.decision.any():
            raise ValueError("S5 no-update control changed")
        if method == "A5":
            before = pd.read_parquet(proposed[(case, seed)] / "predictions.parquet")
            columns = ["event_uid", "anomaly_score", "prediction"]
            pd.testing.assert_frame_equal(
                pred.loc[pred.window_id <= first, columns],
                before.loc[before.window_id <= first, columns],
                check_exact=True,
            )
        base = dict(
            case=case,
            seed=seed,
            method=method,
            source_kind=entry["source_kind"],
            vocabulary_basis=basis,
        )
        for phase, lo, hi in phases(case, truth, first):
            frame = pred[pred.window_id.between(lo, hi)]
            metric = confusion(frame)
            benign = frame.anomaly_label.eq(0)
            false = benign & frame.prediction.eq(1)
            metric.update(
                benign_injected_fp=int((false & frame.template_origin.eq("injected_benign")).sum()),
                known_target_fp=int((false & ~frame.target_oov_online).sum()),
                oov_target_fp=int((false & frame.target_oov_online).sum()),
                injected_oov_fp=int(
                    (
                        false
                        & frame.template_origin.eq("injected_benign")
                        & frame.target_oov_online
                    ).sum()
                ),
                injected_known_fp=int(
                    (
                        false
                        & frame.template_origin.eq("injected_benign")
                        & ~frame.target_oov_online
                    ).sum()
                ),
            )
            phase_rows.append(
                {**base, "phase": phase, "start_window": lo, "end_window": hi, **metric}
            )
            for keys, collection in [
                (["template_id", "template_origin"], template_frames),
                (["template_origin"], origin_frames),
            ]:
                group = group_metrics(frame, keys)
                for name, value in {**base, "phase": phase}.items():
                    group[name] = value
                collection.append(group)
        raw_rows.append(
            {
                **base,
                **actual,
                "successful_updates": int(
                    (actions.decision & actions.adaptation_selected_count.gt(0)).sum()
                ),
                "source_run": folder.relative_to(ROOT).as_posix(),
            }
        )
        for name in [
            "predictions.parquet",
            "adaptation_events.parquet",
            "ground_truth.json",
            "metrics.json",
        ]:
            p = folder / name
            sources.append(dict(path=p.relative_to(ROOT).as_posix(), sha256=sha256_file(p)))
    return (
        pd.DataFrame(raw_rows),
        pd.DataFrame(phase_rows),
        pd.concat(template_frames, ignore_index=True),
        pd.concat(origin_frames, ignore_index=True),
        sources,
    )


def stage_summary(frame):
    count = len(frame)
    anomalies = int(frame.anomaly_label_offline.sum())
    return dict(
        event_exposures=count,
        unique_events=int(frame.event_uid.nunique()),
        anomaly_exposures=anomalies,
        contamination_rate=anomalies / count if count else np.nan,
    )


def update_analysis(raw, config, require_complete=True):
    contamination = []
    updates = []
    probes = []
    target_templates = []
    checks = 0
    selection_rows = []
    template_lineage_rows = []
    registry = json.loads((ROOT / config["checkpoint_registry"]).read_text())["checkpoints"]
    initial_uids = set()
    for seed in SEEDS:
        source = ROOT / registry[f"test/seed{seed}"]["source"]
        initial_uids.update(pd.read_parquet(source / "initial_replay.parquet").event_uid)
    labels = pd.read_parquet(ROOT / config["input_events"], columns=["event_uid", "anomaly_label"])
    initial_labels = (
        labels[labels.event_uid.isin(initial_uids)].set_index("event_uid").anomaly_label
    )
    if len(initial_labels) != len(initial_uids) or initial_labels.sum():
        raise ValueError("Initial replay contains missing/non-normal historical training labels")
    del labels
    for row in raw[raw.method.eq("proposed")].itertuples(index=False):
        folder = ROOT / row.source_run
        manifest = json.loads((folder / "run_manifest.json").read_text())
        audit = json.loads((folder / "update_audit.json").read_text())
        online = pd.read_parquet(folder / "predictions.parquet").set_index("event_uid")
        label_map = pd.concat([initial_labels, online.anomaly_label])
        if label_map.index.duplicated().any():
            raise ValueError("Ambiguous audit labels")
        candidates = pd.read_parquet(folder / "candidate_audit.parquet")
        previous = manifest["initial_fingerprint"]
        for index, record in enumerate(audit["updates"], 1):
            current = folder / "updates" / record["folder"]
            before = json.loads((current / "before/state.json").read_text())
            after = json.loads((current / "after/state.json").read_text())
            if (
                before["fingerprint"] != previous
                or after["fingerprint"] != record["after_fingerprint"]
            ):
                raise ValueError("Checkpoint chain broken")
            previous = after["fingerprint"]
            if before["state"]["score_scale"] != after["state"]["score_scale"]:
                raise ValueError("Unexpected score recalibration in V1 update")
            base = dict(
                case=row.case,
                seed=row.seed,
                method="proposed",
                update_index=index,
                update_window=record["window_id"],
                evidence="observed_update",
            )
            frames = {
                stage: pd.read_parquet(current / f"{stage}.parquet")
                for stage in ["selected", "effective_incoming", "training_pool", "replay_after"]
            }
            model_cols = ["event_uid", "timestamp", "host", "template_id"]
            selected = frames["selected"]
            buffer = candidates[candidates.decision_window_id.eq(record["window_id"])].copy()
            clean = buffer.drop(columns=["selected", "anomaly_label_offline", "decision_window_id"])
            policy = manifest["policy_config"]
            eligible = select_adaptation_candidates(
                clean,
                maximum_normalized_score=policy["adaptation_maximum_normalized_score"],
                minimum_recurrent_template_windows=policy[
                    "adaptation_minimum_recurrent_template_windows"
                ],
                minimum_recurrent_template_events=policy[
                    "adaptation_minimum_recurrent_template_events"
                ],
            )
            if eligible.events.event_uid.tolist() != selected.event_uid.tolist():
                raise ValueError("Selected buffer UIDs differ from frozen eligibility")
            low_risk = buffer._prediction.eq(0) & buffer._normalized_anomaly_score.le(0.8)
            recurrence = buffer.groupby("template_id").agg(
                windows=("window_id", "nunique"), events=("event_uid", "size")
            )
            recurrent_ids = recurrence.index[(recurrence.windows >= 3) & (recurrence.events >= 200)]
            recurrent = buffer.template_id.isin(recurrent_ids)
            np.testing.assert_array_equal(low_risk | recurrent, buffer.selected)
            buffer["eligibility_route"] = np.select(
                [low_risk & recurrent, low_risk, recurrent],
                ["both", "low_risk_only", "recurrence_only"],
                default="rejected",
            )
            for template_id, group in buffer.groupby("template_id"):
                chosen = group[group.selected]
                selection_rows.append(
                    {
                        **base,
                        "template_id": template_id,
                        "observed": len(group),
                        "recurrence_windows": int(group.window_id.nunique()),
                        "recurrence_events": len(group),
                        "selected": len(chosen),
                        "rejected": len(group) - len(chosen),
                        "selected_anomalies": int(chosen.anomaly_label_offline.sum()),
                        "rejected_anomalies": int(
                            group.loc[~group.selected, "anomaly_label_offline"].sum()
                        ),
                        "recurrence_only": int(group.eligibility_route.eq("recurrence_only").sum()),
                        "low_risk_only": int(group.eligibility_route.eq("low_risk_only").sum()),
                        "both": int(group.eligibility_route.eq("both").sum()),
                        "novel_to_reference": int(group._novel_to_reference.sum()),
                        "known_to_model_before": template_id in before["state"]["vocabulary"],
                        "injected_benign": template_id
                        in set(manifest["scenario"]["affected_templates"]),
                    }
                )
            frames["observed_buffer"] = buffer
            expected = selected.sort_values("timestamp", kind="stable").tail(20000)
            pd.testing.assert_frame_equal(
                expected[model_cols].reset_index(drop=True),
                frames["effective_incoming"][model_cols].reset_index(drop=True),
            )
            old = pd.read_parquet(current / "before/replay.parquet")
            pool = pd.concat(
                [old, frames["effective_incoming"][model_cols]], ignore_index=True
            ).drop_duplicates("event_uid", keep="last")
            pd.testing.assert_frame_equal(
                pool[model_cols].reset_index(drop=True),
                frames["training_pool"][model_cols].reset_index(drop=True),
            )
            expected = pool.sort_values("timestamp", kind="stable").tail(20000)
            retained = pd.read_parquet(current / "after/replay.parquet")
            pd.testing.assert_frame_equal(
                expected[model_cols].reset_index(drop=True),
                retained[model_cols].reset_index(drop=True),
            )
            pd.testing.assert_frame_equal(
                retained[model_cols].reset_index(drop=True),
                frames["replay_after"][model_cols].reset_index(drop=True),
            )
            training = pd.read_parquet(current / "training_targets.parquet")
            tensors = np.load(current / "training_arrays.npz")
            if not np.array_equal(tensors["targets"], training.target_code):
                raise ValueError("Training targets changed")
            if not np.array_equal((tensors["contexts"] == 0).sum(axis=1), training.left_padding):
                raise ValueError("Padding lineage changed")
            if not np.array_equal(
                (tensors["contexts"] == 1).sum(axis=1), training.unknown_contexts
            ):
                raise ValueError("OOV context lineage changed")
            positions = np.linspace(0, len(pool) - 1, min(300000, len(pool)), dtype=np.int64)
            ordered = pool.sort_values("timestamp", kind="stable").iloc[positions]
            if ordered.event_uid.tolist() != training.event_uid.tolist():
                raise ValueError("Sampled UIDs differ")
            equal(len(training), record["training_targets"], "Training row count")
            equal(
                training.anomaly_label_offline.sum(),
                record["training_anomaly_targets"],
                "Training anomaly count",
            )
            equal(
                len(training) * record["epochs"],
                record["target_exposures_with_epochs"],
                "Epoch exposure",
            )
            pool_label_map = frames["training_pool"].set_index("event_uid").anomaly_label_offline
            np.testing.assert_array_equal(
                pool_label_map.loc[training.event_uid], training.anomaly_label_offline
            )
            frames["sampled_training_targets"] = training
            for frame in frames.values():
                np.testing.assert_array_equal(
                    label_map.loc[frame.event_uid], frame.anomaly_label_offline
                )
            affected = set(manifest["scenario"]["affected_templates"])
            for stage, frame in frames.items():
                metric = stage_summary(frame)
                metric["injected_benign_targets"] = int(
                    (frame.template_id.isin(affected) & frame.anomaly_label_offline.eq(0)).sum()
                )
                contamination.append(
                    {
                        **base,
                        "stage": stage,
                        **metric,
                        "epochs": record["epochs"]
                        if stage == "sampled_training_targets"
                        else np.nan,
                        "target_epoch_exposures": len(frame) * record["epochs"]
                        if stage == "sampled_training_targets"
                        else np.nan,
                    }
                )
            for template_id, group in training.groupby("template_id"):
                target_templates.append(
                    {**base, "template_id": template_id, **stage_summary(group)}
                )
            updates.append(
                {
                    **base,
                    "selected_events": len(selected),
                    "effective_incoming": len(frames["effective_incoming"]),
                    "training_pool": len(pool),
                    "training_targets": len(training),
                    "training_anomaly_targets": int(training.anomaly_label_offline.sum()),
                    "target_epoch_exposures": record["target_exposures_with_epochs"],
                    "epochs": record["epochs"],
                    "before_vocabulary": len(before["state"]["vocabulary"]),
                    "after_vocabulary": len(after["state"]["vocabulary"]),
                    "added_templates": len(record["expansion"]["added_templates"]),
                    "inherited_weights_equal": record["expansion"]["inherited_weights_equal"],
                    "shared_weight_l2": record["shared_parameter_l2_change"],
                    "new_rows_l2": record["new_rows_l2_change"],
                    "cache_invalidated": record["cache_invalidated"],
                    "training_seconds": record["training_seconds"],
                    "training_padding_mean": training.left_padding.mean(),
                    "training_unknown_context_mean": training.unknown_contexts.mean(),
                    "training_cross_window_fraction": training.cross_window_contexts.gt(0).mean(),
                    "training_gap_context_fraction": training["older_than_previous_window_contexts"]
                    .gt(0)
                    .mean(),
                }
            )
            for side in ["before", "after"]:
                frame = pd.read_parquet(current / f"probes_{side}.parquet")
                for (role, window), part in frame.groupby(["probe_role", "window_id"]):
                    for kind, keys in [
                        ("template", ["template_id", "anomaly_label_offline"]),
                        ("class", ["anomaly_label_offline"]),
                    ]:
                        for key, group in part.groupby(keys):
                            key = key if isinstance(key, tuple) else (key,)
                            template_id = key[0] if kind == "template" else "ALL"
                            label = key[-1]
                            ranks = group.target_rank.dropna()
                            probes.append(
                                {
                                    **base,
                                    "snapshot_side": side,
                                    "probe_role": role,
                                    "probe_window": window,
                                    "grouping": kind,
                                    "template_id": template_id,
                                    "anomaly_label": label,
                                    "events": len(group),
                                    "injected_benign": template_id in affected,
                                    "oov_targets": int(group.target_oov.sum()),
                                    "predicted_anomalies": int(group.prediction.sum()),
                                    "anomaly_prediction_rate": group.prediction.mean(),
                                    "rank_mean": ranks.mean() if len(ranks) else np.nan,
                                    "rank_median": ranks.median() if len(ranks) else np.nan,
                                    "mean_left_padding": group.left_padding.mean(),
                                    "mean_unknown_contexts": group.unknown_contexts.mean(),
                                    "top_k": int(group.effective_k.iloc[0]),
                                }
                            )
            checks += 2
            if row.case in {"S3", "S4"}:
                for template_id in sorted(affected):
                    early = online[
                        online.template_id.eq(template_id)
                        & online.window_id.le(record["window_id"])
                    ]
                    b = buffer[buffer.template_id.eq(template_id)]
                    s = selected[selected.template_id.eq(template_id)]
                    incoming = frames["effective_incoming"][
                        frames["effective_incoming"].template_id.eq(template_id)
                    ]
                    trained = training[training.template_id.eq(template_id)]
                    post = online[
                        online.template_id.eq(template_id) & online.window_id.between(206, 259)
                    ]
                    known_after = template_id in after["state"]["vocabulary"]
                    if len(incoming) and not known_after:
                        raise ValueError("Incoming target missing from expanded vocabulary")
                    reason = (
                        "entered_vocabulary"
                        if known_after
                        else "not_seen_before_update"
                        if not len(early)
                        else "outside_action_buffer"
                        if not len(b)
                        else "failed_selection_eligibility"
                        if not len(s)
                        else "cropped_before_vocabulary"
                    )
                    template_lineage_rows.append(
                        {
                            **base,
                            "template_id": template_id,
                            "observed_before_action": len(early),
                            "buffer_events": len(b),
                            "buffer_distinct_windows": int(b.window_id.nunique()),
                            "selected_events": len(s),
                            "effective_incoming_events": len(incoming),
                            "sampled_training_targets": len(trained),
                            "known_after_update": known_after,
                            "vocabulary_path": reason,
                            "common_normal_events": int(post.anomaly_label.eq(0).sum()),
                            "common_false_positives": int(
                                (post.anomaly_label.eq(0) & post.prediction.eq(1)).sum()
                            ),
                        }
                    )
                a5 = pd.read_parquet(folder / "first_action_a5_selection.parquet")
                chosen = a5[a5.a5_selected]
                contamination.append(
                    {
                        **base,
                        "method": "A5_first_action_reconstructed",
                        "evidence": "existing_A5_first_selection_reconstruction",
                        "stage": "selected",
                        **stage_summary(chosen),
                        "injected_benign_targets": int(
                            (
                                chosen.template_id.isin(affected)
                                & chosen.anomaly_label_offline.eq(0)
                            ).sum()
                        ),
                    }
                )
    for seed in SEEDS:
        contamination.append(
            dict(
                case="S5",
                seed=seed,
                method="proposed",
                update_index=0,
                update_window=np.nan,
                evidence="existing_no_update_control",
                stage="no_update",
                event_exposures=0,
                unique_events=0,
                anomaly_exposures=0,
                contamination_rate=np.nan,
                injected_benign_targets=0,
            )
        )
    if require_complete and (checks != 44 or len(updates) != 22):
        raise ValueError("Update/probe coverage incomplete")
    return (
        pd.DataFrame(contamination),
        pd.DataFrame(updates),
        pd.DataFrame(probes),
        pd.DataFrame(target_templates),
        pd.DataFrame(selection_rows),
        pd.DataFrame(template_lineage_rows),
    )


def summary_frames(phases_df, updates, contamination):
    rows = []
    for (case, method, phase), group in phases_df.groupby(["case", "method", "phase"]):
        item = dict(case=case, method=method, phase=phase)
        for metric in [
            "f1",
            "normal_fpr",
            "recall",
            "fp",
            "fn",
            "benign_injected_fp",
            "known_target_fp",
            "oov_target_fp",
            "injected_oov_fp",
            "injected_known_fp",
        ]:
            item.update(
                {
                    f"{metric}_{k}": v
                    for k, v in stats(group[metric]).items()
                    if not k.startswith("ci95")
                }
            )
        rows.append(item)
    return pd.DataFrame(rows)


def figures(phase_summary, template_metrics, contamination, probe_metrics, folder):
    import matplotlib.pyplot as plt

    outputs = []

    def save(fig, name):
        for ext in ["png", "pdf"]:
            p = folder / f"diagnostics_v1_{name}.{ext}"
            meta = (
                {"Software": "adaptive-lad diagnostics v1"}
                if ext == "png"
                else {
                    "Creator": "adaptive-lad diagnostics v1",
                    "CreationDate": None,
                    "ModDate": None,
                }
            )
            fig.savefig(p, dpi=180, bbox_inches="tight", metadata=meta)
            outputs.append(p)
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))
    for ax, case in zip(axes, ["S3", "S4"], strict=True):
        data = template_metrics[
            (template_metrics.case == case)
            & (template_metrics.phase == "common_recovery")
            & (template_metrics.template_origin == "injected_benign")
        ]
        templates = sorted(data.template_id.unique())
        for i, method in enumerate(["static", "A5", "proposed"]):
            group = (
                data[data.method == method]
                .groupby("template_id")
                .normal_fpr.agg(["mean", "min", "max"])
                .loc[templates]
            )
            ax.bar(
                np.arange(len(templates)) + (i - 1) * 0.25,
                group["mean"],
                width=0.24,
                yerr=np.vstack([group["mean"] - group["min"], group["max"] - group["mean"]]),
                capsize=2,
                label=method,
            )
        ax.set_xticks(range(len(templates)), templates, rotation=35, ha="right", fontsize=8)
        ax.set_ylim(0, 1.12)
        ax.set_ylabel("Benign-template false-positive rate")
        ax.set_title(case)
        ax.grid(axis="y", alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=3, loc="lower center", bbox_to_anchor=(0.5, 0.04))
    fig.text(
        0.5,
        0.01,
        "Common windows 206-259; 5 paired seeds/case, nonempty template supports only. "
        "Bars=mean, whiskers=seed min/max; normal-only template F1 is N/A.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.16, 1, 1))
    save(fig, "emergent_fp")
    stages = [
        "selected",
        "effective_incoming",
        "training_pool",
        "sampled_training_targets",
        "replay_after",
    ]
    case_colors = {"S3": "#1f77b4", "S4": "#ff7f0e", "S7": "#2ca02c", "S8": "#d62728"}
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4))
    for ax, index, title in zip(
        axes, [1, 2], ["First actual update", "Recovery update (stress only)"], strict=True
    ):
        for case in ["S3", "S4", "S7", "S8"]:
            group = contamination[
                (contamination.case == case)
                & (contamination.method == "proposed")
                & (contamination.update_index == index)
            ]
            if len(group):
                ax.plot(
                    range(5),
                    group.groupby("stage").contamination_rate.mean().reindex(stages),
                    marker="o",
                    label=case,
                    color=case_colors[case],
                )
        ax.set_xticks(
            range(5),
            ["selected", "incoming tail", "training pool", "sampled targets", "retained replay"],
            rotation=25,
            ha="right",
            fontsize=8,
        )
        ax.set_ylabel("Mean anomaly fraction; stage denominators differ")
        ax.set_title(title)
        ax.grid(alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=4, loc="lower center", bbox_to_anchor=(0.5, 0.04))
    fig.text(
        0.5,
        0.01,
        "S3/S4 n=5, S7/S8 n=3. Exposure stages overlap; not independent trials. "
        "No-update controls are N/A.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.17, 1, 1))
    save(fig, "training_lineage")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7))
    for ax, case in zip(axes, ["S7", "S8"], strict=True):
        group = probe_metrics[
            (probe_metrics.case == case)
            & (probe_metrics.grouping == "class")
            & (probe_metrics.anomaly_label == 1)
            & (probe_metrics.probe_role == "next")
        ]
        for i, side in enumerate(["before", "after"]):
            means = (
                group[group.snapshot_side == side]
                .groupby("update_index")
                .anomaly_prediction_rate.agg(["mean", "std"])
            )
            ax.bar(
                means.index + (i - 0.5) * 0.3,
                means["mean"],
                width=0.29,
                yerr=means["std"],
                capsize=3,
                label=side,
            )
        ax.set_xticks([1, 2], ["Burst update", "Recovery update"])
        ax.set_ylim(0, 1.1)
        ax.set_title(case)
        ax.set_ylabel("True-anomaly recall")
        ax.grid(axis="y", alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=2, loc="lower center", bbox_to_anchor=(0.5, 0.04))
    fig.text(
        0.5,
        0.01,
        "Identical next-window input, checkpoint-only probes; 3 paired seeds. "
        "Not an oracle-timing policy or a new operator trial.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.16, 1, 1))
    save(fig, "checkpoint_recall")
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    session = parser.parse_args().session.resolve()
    config = load_yaml(ROOT / "configs/experiments/diagnostics_v1.yaml")
    new_raw = verify_matrix(session)
    source_rows = entries(session, config, new_raw)
    raw, phase, template, origin, sources = error_analysis(source_rows, config)
    contamination, updates, probes, training_templates, selection_routes, template_lineage = (
        update_analysis(new_raw, config)
    )
    summary = summary_frames(phase, updates, contamination)
    frames = dict(
        raw_results=raw,
        phase_metrics=phase,
        template_metrics=template,
        origin_metrics=origin,
        phase_summary=summary,
        update_audit=updates,
        probe_metrics=probes,
        training_template_targets=training_templates,
        selection_routes=selection_routes,
        template_lineage=template_lineage,
    )
    outputs = []
    for name, frame in frames.items():
        p = ROOT / f"reports/tables/diagnostics_v1_{name}.csv"
        frame.to_csv(p, index=False, float_format="%.17g")
        outputs.append(p)
    required = ROOT / "reports/tables/contamination_audit.csv"
    contamination.to_csv(required, index=False, float_format="%.17g")
    outputs.append(required)
    outputs += figures(summary, template, contamination, probes, ROOT / "reports/figures")

    def n(x, p=3):
        return "N/A" if pd.isna(x) else f"{x:.{p}f}"

    overview = []
    for r in (
        summary[summary.phase.eq("common_recovery")]
        .sort_values(["case", "method"])
        .itertuples(index=False)
    ):
        share = r.benign_injected_fp_mean / r.fp_mean if r.fp_mean else np.nan
        overview.append(
            [
                r.case,
                r.method,
                r.f1_n,
                f"{n(r.f1_mean)} +/- {n(r.f1_sample_sd)}",
                n(r.normal_fpr_mean, 6),
                n(r.recall_mean),
                n(r.fp_mean, 1),
                n(share),
            ]
        )
    lineage = []
    for (case, index), group in updates.groupby(["case", "update_index"]):
        lineage.append(
            [
                case,
                index,
                len(group),
                n(group.selected_events.mean(), 0),
                n(group.effective_incoming.mean(), 0),
                n(group.training_pool.mean(), 0),
                n(group.training_targets.mean(), 0),
                n(group.target_epoch_exposures.mean(), 0),
                n(group.added_templates.mean(), 1),
            ]
        )
    stage_rows = []
    for (case, index, stage), group in contamination[contamination.method.eq("proposed")].groupby(
        ["case", "update_index", "stage"]
    ):
        stage_rows.append(
            [
                case,
                index,
                stage,
                len(group),
                n(group.event_exposures.mean(), 0),
                n(group.anomaly_exposures.mean(), 1),
                n(group.contamination_rate.mean(), 6),
            ]
        )
    findings = []
    mechanisms = []
    for case in ["S3", "S4"]:
        group = phase[
            (phase.case == case) & (phase.method == "proposed") & (phase.phase == "common_recovery")
        ]
        fraction = (group.benign_injected_fp / group.fp).replace([np.inf, -np.inf], np.nan)
        oov_fraction = (group.injected_oov_fp / group.benign_injected_fp).replace(
            [np.inf, -np.inf], np.nan
        )
        update = updates[updates.case == case]
        for r in group.itertuples(index=False):
            u = update[update.seed.eq(r.seed)].iloc[0]
            routes = selection_routes[
                selection_routes.case.eq(case)
                & selection_routes.seed.eq(r.seed)
                & selection_routes.injected_benign
            ]
            mechanisms.append(
                [
                    case,
                    r.seed,
                    n(r.f1),
                    r.benign_injected_fp,
                    r.injected_oov_fp,
                    r.injected_known_fp,
                    int(u.added_templates),
                    int(routes.rejected.sum()),
                ]
            )
        findings.append(
            f"- **{case}:** mean common-recovery F1 {group.f1.mean():.3f}; "
            f"{fraction.mean():.1%} FP đến từ injected benign templates. Mỗi update thêm "
            f"{update.added_templates.mean():.1f} vocabulary entries; actual sampled targets "
            f"{update.training_targets.mean():.0f}, trong đó anomaly targets "
            f"{update.training_anomaly_targets.mean():.0f}. "
            f"Trong injected benign FP, mean {oov_fraction.mean():.1%} vẫn là OOV. "
            "Xem template-lineage để tách template chưa có trong buffer "
            "khỏi template bị loại bởi eligibility."
        )
    context = dict(
        session_id=session.name,
        findings="\n".join(findings),
        mechanisms=table(
            [
                "Case",
                "Seed",
                "Common F1",
                "Injected benign FP",
                "Still-OOV FP",
                "Known-target FP",
                "Added vocab",
                "Rejected injected candidates",
            ],
            mechanisms,
        ),
        overview=table(
            [
                "Case",
                "Method",
                "Seeds",
                "Common F1 +/- SD",
                "Normal FPR",
                "Anomaly recall",
                "FP mean",
                "Injected benign FP share",
            ],
            overview,
        ),
        lineage=table(
            [
                "Case",
                "Update index",
                "Seeds",
                "Selected",
                "Incoming tail",
                "Training pool",
                "Sampled targets",
                "Epoch exposures",
                "Added vocab",
            ],
            lineage,
        ),
        contamination=table(
            [
                "Case",
                "Update index",
                "Stage",
                "Seeds",
                "Mean exposures",
                "Mean anomaly exposures",
                "Mean contamination",
            ],
            stage_rows,
        ),
        gap_fraction=n(updates.training_gap_context_fraction.mean(), 6),
        inherited=int(updates.inherited_weights_equal.sum()),
        changed_new=int(updates.new_rows_l2.gt(0).sum()),
    )
    template_path = Path(__file__).with_name("templates") / "diagnostic_report_v1.md"
    report = ROOT / "reports/emergence_failure_analysis.md"
    report.write_text(
        template_path.read_text(encoding="utf-8").format_map(context), encoding="utf-8"
    )
    outputs.append(report)
    verification = dict(
        new_test_executions=26,
        validation_executions=4,
        analysis_source_runs=47,
        full_telemetry_reference_matches=16,
        primary_metric_reference_matches=10,
        observed_updates=len(updates),
        probe_anchor_checks=44,
        training_targets_recomputed=int(updates.training_targets.sum()),
        checkpoint_chain_checks=len(updates),
        historical_checkpoint_identity_verified=False,
    )
    write_json(verification, session / "analysis_verification.json")
    write_json(sources, session / "analysis_inputs.json")
    for p in outputs:
        target = session / "analysis" / p.relative_to(ROOT / "reports")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
    write_json(
        dict(
            outputs={p.relative_to(ROOT).as_posix(): sha256_file(p) for p in outputs},
            script_sha256=sha256_file(Path(__file__)),
            template_sha256=sha256_file(template_path),
            dependency_sha256=sha256_file(ROOT / "scripts/build_stress_analysis.py"),
            verification=verification,
        ),
        session / "analysis_manifest.json",
    )
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
