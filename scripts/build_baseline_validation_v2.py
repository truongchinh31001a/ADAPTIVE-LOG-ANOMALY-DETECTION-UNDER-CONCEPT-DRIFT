"""Reduce frozen V2-03 evidence, verify metrics/checkpoints and publish decisions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from run_baseline_validation_v2 import path_for, record_metrics
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_validation import (
    block_decisions,
    candidate_summary,
    choose_candidate,
    population_metrics,
)
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_sample_lineage(
    sample: dict,
    events: pd.DataFrame,
    vocabulary: dict,
    length: int,
    *,
    keys: pd.Series,
    offset: int = 0,
) -> None:
    """Independent per-key search, not the production vectorized lag algorithm."""
    groups = (
        pd.Series(np.arange(len(events))).groupby(keys.reset_index(drop=True), sort=False).indices
    )
    templates = events.template_id.to_numpy()
    key_values = keys.to_numpy()
    for position, actual, target in zip(
        sample["positions"], sample["contexts"], sample["targets"], strict=True
    ):
        source_position = int(position) + offset
        indices = groups[key_values[source_position]]
        before = np.searchsorted(indices, source_position, side="left")
        prior = indices[max(0, before - length) : before]
        expected = np.zeros(length, dtype=np.int64)
        if len(prior):
            expected[-len(prior) :] = [vocabulary.get(str(templates[i]), 1) for i in prior]
        assert np.array_equal(expected, actual)
        assert target == vocabulary.get(str(templates[source_position]), 1)


def verify_metric(units: pd.DataFrame, metric: dict, dataset: str) -> None:
    label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
    truth, predicted = units[label], units.prediction
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[0, 1]).ravel()
    for name, value in zip(["tn", "fp", "fn", "tp"], [tn, fp, fn, tp], strict=True):
        assert metric[name] == int(value)
    for name, value in {
        "f1": f1_score(truth, predicted, zero_division=0),
        "precision": precision_score(truth, predicted, zero_division=0),
        "recall": recall_score(truth, predicted, zero_division=0),
        "normal_fpr": fp / (fp + tn),
        "coverage": units.covered.mean(),
    }.items():
        assert np.isclose(metric[name], value, rtol=0, atol=1e-12), (name, metric[name], value)
    assert not units.loc[~units.covered, "prediction"].any()


def group_rows(units: pd.DataFrame, dataset: str, variant: str, seed: int) -> list[dict]:
    label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
    groups = {"all": np.ones(len(units), dtype=bool)}
    for truth, truth_name in [(0, "normal"), (1, "anomaly")]:
        for oov, oov_name in [(False, "known"), (True, "oov")]:
            groups[f"{truth_name}_{oov_name}"] = (units[label] == truth) & (
                units.initial_oov == oov
            )
    if dataset == "hdfs_v1":
        length = units.event_count
        groups.update(
            {
                "length_le10": length <= 10,
                "length_11_20": (length > 10) & (length <= 20),
                "length_21_40": (length > 20) & (length <= 40),
                "length_gt40": length > 40,
            }
        )
    rows = []
    for name, mask in groups.items():
        part = units[mask]
        row = {
            "dataset": dataset,
            "variant": variant,
            "seed": seed,
            "group": name,
            "units": len(part),
        }
        if len(part):
            row.update(
                population_metrics(
                    part[label].to_numpy(), part.prediction.to_numpy(), part.covered.to_numpy()
                )
            )
        row["recall_supported"] = bool(int(part[label].sum()) >= 50)
        row["normal_oov_fpr_supported"] = bool(name == "normal_oov" and len(part) >= 100)
        rows.append(row)
    return rows


def time_rows(units: pd.DataFrame, dataset: str, variant: str, seed: int) -> list[dict]:
    label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
    # TB source window groups; HDFS source-clock hour of retrospective end proxy.
    key = units.window_id if dataset == "thunderbird" else units.end_clock // 3600
    frame = pd.DataFrame(
        {
            "time_bin": key,
            "truth": units[label],
            "prediction": units.prediction,
            "covered": units.covered,
        }
    )
    frame["tp"] = (frame.truth == 1) & (frame.prediction == 1)
    frame["fp"] = (frame.truth == 0) & (frame.prediction == 1)
    frame["fn"] = (frame.truth == 1) & (frame.prediction == 0)
    frame["tn"] = (frame.truth == 0) & (frame.prediction == 0)
    table = (
        frame.groupby("time_bin")
        .agg(
            units=("truth", "size"),
            tp=("tp", "sum"),
            fp=("fp", "sum"),
            fn=("fn", "sum"),
            tn=("tn", "sum"),
            coverage=("covered", "mean"),
        )
        .reset_index()
    )
    table["dataset"], table["variant"], table["seed"] = dataset, variant, seed
    return table.to_dict("records")


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/baseline_validation_v2.yaml")
    control = ROOT / config["controls"]
    assert read_json(control / "batch_completion.json")["status"] == "models_complete"
    parents = read_json(control / "contrast_parents.json")["parents"]
    freeze = read_json(control / "freeze.json")
    for name, digest in freeze["sealed_files"].items():
        assert sha256_file(ROOT / name) == digest, name
    for name, digest in freeze["data"].items():
        assert sha256_file(ROOT / name) == digest, name
    reduction = control / "reductions"
    if reduction.exists():
        raise FileExistsError(reduction)
    reduction.mkdir()
    all_rows, subgroup, temporal, checkpoint_records, context_records = [], [], [], [], []
    population_identity: dict[str, pd.DataFrame] = {}
    training_pool_digests: dict[str, str] = {}
    tb_history = pd.read_parquet(
        ROOT / config["thunderbird"]["events"],
        columns=["host", "template_id", "source_line", "window_id"],
        filters=[("split", "in", ["train", "detector_validation"])],
    )
    assert tb_history.iloc[1999999].source_line == 2000000
    host_support = {
        "train_hosts": int(tb_history.iloc[:2000000].host.nunique()),
        "validation_hosts": int(tb_history.iloc[2000000:].host.nunique()),
        "new_host_targets": int(
            (~tb_history.iloc[2000000:].host.isin(set(tb_history.iloc[:2000000].host))).sum()
        ),
        "source": "all observed train host IDs, not labels or future data",
    }
    assert host_support["new_host_targets"] == 0
    write_json(host_support, control / "host_support.json")
    for dataset in config["datasets"]:
        root = ROOT / config["output"].format(dataset=dataset)
        for folder in sorted(root.glob("seed*/L*")):
            manifest = read_json(folder / "worker_manifest.json")
            assert manifest["status"] == "complete" and manifest["static_state_unchanged"]
            assert not manifest["holdout_accessed"] and not manifest["policy_validation_scored"]
            assert manifest["freeze_sha256"] == sha256_file(control / "freeze.json")
            assert (
                sha256_file(folder / "event_evidence.parquet") == manifest["event_evidence_sha256"]
            )
            seed = manifest["seed"]
            context = read_json(folder / "context_audit.json")
            context_records.append(
                {
                    "dataset": dataset,
                    "seed": seed,
                    "context": manifest["context"],
                    "continuous": manifest["continuous"],
                    **context,
                }
            )
            if not manifest["continuous"]:
                detector_config = read_json(folder / "detector_config.json")
                restored = restore_snapshot(detector_config, folder / "initial")
                fingerprint = state_fingerprint(restored)[0]
                assert fingerprint == manifest["initial_fingerprint"]
                targets = pd.read_parquet(folder / "training_targets.parquet")
                arrays = np.load(folder / "training_arrays.npz")
                assert len(targets) == len(arrays["targets"]) == 300000
                assert not targets.event_uid.duplicated().any()
                pool_digest = hashlib.sha256("\n".join(targets.event_uid).encode()).hexdigest()
                if dataset in training_pool_digests:
                    assert pool_digest == training_pool_digests[dataset]
                training_pool_digests[dataset] = pool_digest
                assert set(targets.columns) == {"event_uid", "timestamp", "host", "template_id"}
                assert np.array_equal(
                    targets.template_id.map(restored.template_to_index).to_numpy(),
                    arrays["targets"],
                )
                if dataset == "thunderbird":
                    train = pd.read_parquet(
                        ROOT / config[dataset]["events"],
                        columns=["event_uid", "anomaly_label", "source_line"],
                        filters=[("split", "==", "train")],
                    )
                    matched = targets[["event_uid"]].merge(
                        train, on="event_uid", validate="one_to_one"
                    )
                    assert len(matched) == 300000 and not matched.anomaly_label.any()
                    assert matched.source_line.max() <= 2000000
                else:
                    assignment = pd.read_parquet(ROOT / config[dataset]["assignment"])
                    normal = set(
                        assignment.loc[
                            (assignment.split == "train") & (assignment.block_anomaly_label == 0),
                            "block_id",
                        ]
                    )
                    assert targets.host.isin(normal).all()
                # Restored weights must reproduce independently saved evaluation sample misses.
                sample = np.load(folder / "evaluation_context_sample.npz")
                evidence = pd.read_parquet(folder / "event_evidence.parquet")
                if dataset == "thunderbird":
                    source = tb_history.iloc[2000000:].reset_index(drop=True)
                    keys = source.host.astype(str) + "@" + source.window_id.astype(str)
                    assert source.source_line.tolist() == evidence.source_line.tolist()
                else:
                    source, keys = evidence, evidence.block_id
                verify_sample_lineage(
                    sample, source, restored.template_to_index, manifest["context"], keys=keys
                )
                for k in config["top_k"]:
                    restored.top_k = k
                    score, prediction = restored._infer_arrays(
                        sample["contexts"], sample["targets"]
                    )
                    assert np.array_equal(
                        prediction, evidence[f"miss_k{k}"].to_numpy()[sample["positions"]]
                    )
                    assert np.allclose(
                        score, evidence.nll.to_numpy()[sample["positions"]], rtol=0, atol=2e-6
                    )
                checkpoint_records.append(
                    {
                        "dataset": dataset,
                        "seed": seed,
                        "context": manifest["context"],
                        "fingerprint": fingerprint,
                        "sampled_normal_targets": len(targets),
                        "optimizer_steps": manifest["optimizer_steps"],
                        "target_exposures": manifest["target_exposures"],
                        "fit_seconds": manifest["fit_seconds"],
                        "restore_and_sample_predictions_verified": True,
                    }
                )
            else:
                parent_folder = ROOT / manifest["parent"]
                parent_manifest = read_json(parent_folder / "worker_manifest.json")
                assert manifest["full_fits"] == 0
                assert manifest["initial_fingerprint"] == parent_manifest["initial_fingerprint"]
                state = read_json(parent_folder / "initial/state.json")["state"]
                sample = np.load(folder / "evaluation_context_sample.npz")
                verify_sample_lineage(
                    sample,
                    tb_history,
                    state["vocabulary"],
                    manifest["context"],
                    keys=tb_history.host,
                    offset=2000000,
                )
            for metric in read_json(folder / "metrics.json"):
                variant = metric["variant"]
                units = pd.read_parquet(folder / f"{variant}_predictions.parquet")
                verify_metric(units, metric, dataset)
                identity = "event_uid" if dataset == "thunderbird" else "block_id"
                label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
                reference = (
                    units[[identity, label, "initial_oov"]]
                    .sort_values(identity)
                    .reset_index(drop=True)
                )
                assert not reference[identity].duplicated().any()
                if dataset not in population_identity:
                    population_identity[dataset] = reference
                else:
                    pd.testing.assert_frame_equal(reference, population_identity[dataset])
                all_rows.append(metric)
                subgroup.extend(group_rows(units, dataset, variant, seed))
                temporal.extend(time_rows(units, dataset, variant, seed))
        # OOV-only uses the exact same population and initial vocabulary, once/domain.
        base = path_for(config, dataset, 101, 10, False)
        units = pd.read_parquet(base / "L10_k9_predictions.parquet")
        vocabulary = set(read_json(base / "initial/state.json")["state"]["vocabulary"])
        identity = "event_uid" if dataset == "thunderbird" else "block_id"
        evidence = pd.read_parquet(
            base / "event_evidence.parquet", columns=[identity, "template_id"]
        )
        # Measure membership and aggregation, excluding source IO for all methods.
        from time import perf_counter

        started = perf_counter()
        evidence["prediction"] = (~evidence.template_id.isin(vocabulary)).astype("int8")
        if dataset == "hdfs_v1":
            evidence = evidence.groupby("block_id", sort=False).prediction.max().reset_index()
        units = units.drop(columns="prediction").merge(
            evidence[[identity, "prediction"]], on=identity, validate="one_to_one"
        )
        elapsed = perf_counter() - started
        assert units.prediction.eq(units.initial_oov.astype("int8")).all()
        label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
        pd.testing.assert_frame_equal(
            units[[identity, label, "initial_oov"]].sort_values(identity).reset_index(drop=True),
            population_identity[dataset],
        )
        units["covered"] = True
        metric = record_metrics(
            dataset, "oov_only", 0, units, elapsed, "deterministic_normal_train_vocab"
        )
        verify_metric(units, metric, dataset)
        write_table(units, reduction / f"{dataset}_oov_only_predictions.parquet")
        all_rows.append(metric)
        subgroup.extend(group_rows(units, dataset, "oov_only", 0))
        temporal.extend(time_rows(units, dataset, "oov_only", 0))
    # HDFS two inference-only contrasts, parent already fixed by all-seed grid rule.
    parent = parents["hdfs_v1"]["parent"]
    length, k = (int(x[1:]) for x in parent.split("_"))
    for seed in config["seeds"]:
        folder = path_for(config, "hdfs_v1", seed, length, False)
        evidence = pd.read_parquet(folder / "event_evidence.parquet")
        base = pd.read_parquet(folder / f"{parent}_predictions.parquet")
        metadata = base[["block_id", "block_anomaly_label", "events", "end_clock"]]
        manifest = read_json(folder / "worker_manifest.json")
        for rule in ["full_context", "fraction_010"]:
            from time import perf_counter

            started = perf_counter()
            units = metadata.merge(
                block_decisions(evidence, f"miss_k{k}", rule), on="block_id", validate="one_to_one"
            )
            reduction_seconds = perf_counter() - started
            assert units.events.eq(units.event_count).all()
            pd.testing.assert_frame_equal(
                units[["block_id", "block_anomaly_label", "initial_oov"]]
                .sort_values("block_id")
                .reset_index(drop=True),
                population_identity["hdfs_v1"],
            )
            variant = f"{parent}_{rule}"
            metric = record_metrics(
                "hdfs_v1",
                variant,
                seed,
                units,
                manifest["inference_seconds"] + reduction_seconds,
                manifest["initial_fingerprint"],
            )
            metric["extra_reduction_seconds"] = reduction_seconds
            verify_metric(units, metric, "hdfs_v1")
            write_table(units, reduction / f"hdfs_v1_seed{seed}_{variant}_predictions.parquet")
            all_rows.append(metric)
            subgroup.extend(group_rows(units, "hdfs_v1", variant, seed))
            temporal.extend(time_rows(units, "hdfs_v1", variant, seed))
    rows = pd.DataFrame(all_rows).drop(columns="covered_only")
    assert len(rows) == 59 and len(checkpoint_records) == 12
    summary = candidate_summary(rows, config["seeds"])
    deltas = []
    for row in rows[rows.variant != "oov_only"].to_dict("records"):
        reference = rows[
            (rows.dataset == row["dataset"])
            & (rows.seed == row["seed"])
            & (rows.variant == "L10_k9")
        ].iloc[0]
        record = {
            "dataset": row["dataset"],
            "variant": row["variant"],
            "seed": row["seed"],
            "reference": "L10_k9",
        }
        for metric in ["f1", "precision", "recall", "normal_fpr", "coverage", "fp", "fn"]:
            record[f"delta_{metric}"] = row[metric] - reference[metric]
        deltas.append(record)
    decisions = {}
    for dataset in config["datasets"]:
        part = summary[summary.dataset == dataset]
        selected = choose_candidate(part)
        diagnostic = choose_candidate(part, require_eligible=False)
        decisions[dataset] = {
            "selected_baseline": selected,
            "diagnostic_best": diagnostic,
            "decision": "adopt_for_further_development" if selected else "no_adoption_gate_failure",
            "fallback_anchor": "L10_k9",
            "independent_confirmatory_claim": False,
            "policy_extension_ready": selected is not None,
            "operator_validation_still_required": True,
        }
    write_json(
        {
            **environment_manifest(),
            "decisions": decisions,
            "parents": parents,
            "selection_split": "detector_validation",
            "unscored_policy_and_holdout": True,
            "seeds": config["seeds"],
            "frozen_config_sha256": sha256_file(
                ROOT / "configs/experiments/baseline_validation_v2.yaml"
            ),
        },
        control / "baseline_decision.json",
    )
    prefix = ROOT / "reports/tables/baseline_validation_v2"
    for suffix, frame in [
        ("per_seed", rows),
        ("summary", summary),
        ("subgroups", pd.DataFrame(subgroup)),
        ("time_bins", pd.DataFrame(temporal)),
        ("training", pd.DataFrame(checkpoint_records)),
        ("contexts", pd.DataFrame(context_records)),
        ("paired_deltas", pd.DataFrame(deltas)),
    ]:
        write_table(frame, Path(str(prefix) + f"_{suffix}.csv"))
    verification = {
        **environment_manifest(),
        "status": "verified",
        "metric_rows": len(rows),
        "independent_sklearn_metric_recount": True,
        "same_population_labels_and_initial_oov": True,
        "actual_checkpoint_restores": len(checkpoint_records),
        "normal_train_targets_verified": True,
        "restored_sample_predictions_verified": True,
        "independent_sample_context_lineage_verified": True,
        "paired_training_target_pool_digests": training_pool_digests,
        "full_fits": 12,
        "grid_logical_evaluations": 48,
        "contrast_logical_evaluations": 9,
        "oov_only_evaluations": 2,
        "full_population_lstm_inference_passes": 15,
        "no_adaptation": True,
        "holdout_unopened": True,
        "policy_validation_unscored": True,
        "hdfs_exploratory_evaluation_unscored": True,
        "hdfs_online_ready": False,
        "decisions": decisions,
    }
    write_json(verification, control / "verification.json")
    write_report(config, summary, rows, decisions, parents, pd.DataFrame(subgroup))
    print(json.dumps(verification, ensure_ascii=False), flush=True)


def write_report(
    config: dict,
    summary: pd.DataFrame,
    rows: pd.DataFrame,
    decisions: dict,
    parents: dict,
    groups: pd.DataFrame,
) -> None:
    lines = [
        "# V2-03 — Baseline detector validation",
        "",
        "Ngày 19/11/2026. Chỉ development; adaptation tắt.",
        "[Protocol](../docs/baseline_validation_protocol_v2.md), "
        "[config](../configs/experiments/baseline_validation_v2.yaml).",
        "",
        "## Population và quyền truy cập",
        "",
        "Thunderbird: fit1.993.410 normal events từ train2m; detector-val2m có156.363 anomalies. "
        "Normal-train filtering tạo history qua các anomaly đã loại, giữ đúng V1. "
        "Policy-val1,72m và holdout [01/12,08/12/2005) UTC không được score/tune.",
        "HDFS: dựng lại575.061 traces từ11.175.629 lines;423.689 retained V1 sequences khớp exact. "
        "Fit108.683 normal train blocks/2.589.194 events; "
        "detector-val114.932 blocks có2.579 anomalies. "
        "Last-time chỉ retrospective proxy; offline exploratory, "
        "không online closure hay independent test. "
        "Policy-validation/exploratory-evaluation không score.",
        "",
        "## Frozen grid và kết quả",
        "",
        "12 fits: context10/20 × seeds101/202/303 ×2 domains; mỗi fit5 epochs,300k "
        "sampled normal targets,2.930 Adam steps,1,5m target exposures. "
        "48 grid evaluations dùng top-k1/3/5/9 chung weights;9 contrast evaluations,2 OOV-only, "
        "tổng59 logical evaluations và15 full-population inference passes. "
        "Không đếm mini-batch calls, train score-scale và "
        "reference/sample checks là full-population "
        "evaluations. OOV-only deterministic chỉ chạy1/domain, "
        "không tăng n bằng lặp lại ba seed. Fixed-V1 anchor là refit hyperparameters L10/k9 trên "
        "new normal train, không gọi zero-shot V1 transfer. "
        "Budget train cố định; frequency baseline deferred.",
    ]
    for dataset in config["datasets"]:
        lines.extend(
            [
                "",
                f"### {dataset}",
                "",
            ]
        )
        decision = decisions[dataset]
        anchor = summary[(summary.dataset == dataset) & (summary.variant == "L10_k9")].iloc[0]
        oov = summary[(summary.dataset == dataset) & (summary.variant == "oov_only")].iloc[0]
        diagnostic = summary[
            (summary.dataset == dataset) & (summary.variant == decision["diagnostic_best"])
        ].iloc[0]
        lines.extend(
            [
                "",
                f"Anchor mean F1={anchor.mean_f1:.6f}; OOV-only F1={oov.mean_f1:.6f}. "
                f"Diagnostic best {diagnostic.variant}: FPR={diagnostic.mean_normal_fpr:.4%}, "
                f"recall={diagnostic.mean_recall:.4%}. "
                "Đây là so sánh cùng population development, không phải với F1 toàn test V1.",
            ]
        )
        known = groups[
            (groups.dataset == dataset)
            & (groups.variant == diagnostic.variant)
            & (groups.group == "anomaly_known")
        ]
        if len(known) and known.units.min() >= 50:
            lines.append(
                f"Trên anomaly-known, diagnostic best mean recall={known.recall.mean():.4%} "
                f"(n={int(known.units.iloc[0])} đơn vị/đánh giá). "
                "OOV-only có recall0 trên nhóm này theo định nghĩa; "
                "metric này cho biết phần detection ngoài novelty."
            )
        parent = parents[dataset]["parent"]
        parent_mean = summary[(summary.dataset == dataset) & (summary.variant == parent)].iloc[0]
        contrasts = summary[
            (summary.dataset == dataset) & summary.variant.str.startswith(parent + "_")
        ]
        for contrast in contrasts.itertuples(index=False):
            delta_fpr_pp = 100 * (contrast.mean_normal_fpr - parent_mean.mean_normal_fpr)
            lines.append(
                f"Contrast {contrast.variant} so parent: "
                f"Δmean F1={contrast.mean_f1 - parent_mean.mean_f1:+.6f}; "
                f"Δnormal FPR={delta_fpr_pp:+.4f}pp; "
                f"min coverage={contrast.minimum_coverage:.4%}."
            )
        lines.extend(
            [
                "",
                "| Variant | Mean F1 | SD seed | Normal FPR | Recall | Min coverage | Eligible |",
                "|---|---:|---:|---:|---:|---:|---|",
            ]
        )
        for row in summary[summary.dataset == dataset].itertuples(index=False):
            sd = "N/A" if pd.isna(row.sd_f1) else f"{row.sd_f1:.6f}"
            lines.append(
                f"| {row.variant} | {row.mean_f1:.6f} | {sd} | {row.mean_normal_fpr:.4%} | "
                f"{row.mean_recall:.4%} | {row.minimum_coverage:.4%} | {row.eligible} |"
            )
        lines.extend(
            [
                "",
                f"Quyết định: **{decision['decision']}**; "
                f"selected={decision['selected_baseline']}. "
                f"Diagnostic best theo rule={decision['diagnostic_best']}; "
                f"contrast parent={parents[dataset]['parent']}.",
            ]
        )
    lines.extend(
        [
            "",
            "## Diễn giải và giới hạn",
            "",
            "Gate giữ nguyên trên từng seed: FPR≤1%, recall≥80%, coverage≥99%. Selection chỉ trên "
            "detector-validation, highest mean F1 trong eligible; "
            "within0.005 ưu tiên FPR, cost, config ID. "
            "Diagnostic best không phải deployment approval "
            "và không được dùng để mở policy nếu gates fail.",
            "Thunderbird continuous contrast giữ nguyên parent weights/train, "
            "warm từ toàn observed train không dùng labels, "
            "history chỉ lấy prior same-host events; báo padding/new-host/window-boundary "
            "và changed context trong context table. "
            "HDFS prefix contrast chỉ bỏ miss known khi thiếu full context; "
            "OOV vẫn flag, short-known blocks abstain với coverage explicit. "
            "Full-population metrics tính abstained anomaly là FN, "
            "covered-only metrics ở JSON. Fraction contrast giữ mọi prefix, "
            "threshold miss fraction≥0,10 hoặc OOV; không đồng thời đổi prefix.",
            "Anomaly-OOV Thunderbird chỉ18 validation events, dưới floor50; "
            "không xác nhận subgroup "
            "recall/admission safety từ kết quả này. Normal-OOV và anomaly-known được báo riêng. "
            "HDFS nhóm OOV là block có OOV, "
            "không coi mọi dòng trong anomalous block là anomalous.",
            "Mean/SD chỉ theo model seed trên cùng population; windows/hours không phải độc lập n. "
            "F1 event và block không so như cùng đơn vị; natural AD/FAR N/A. Không có kết quả "
            "confirmatory hay chứng minh adaptation ở bước này.",
            "",
            "## Evidence",
            "",
            "- `artifacts/v2_plan/03/baseline_validation_v2_r1/`: "
            "freeze, smoke/jobs/resources, grid, "
            "contrast parent, decision, independent verification.",
            "- `artifacts/{dataset}/v2/baseline_validation_v2_r1/development/`: "
            "initial checkpoints, "
            "training target IDs/arrays, inference evidence/context samples, "
            "all variant predictions, runtimes.",
            "- `reports/tables/baseline_validation_v2_*.csv`: "
            "per_seed, summary, subgroups, time_bins, training, contexts.",
            "- Every checkpoint restored; sampled predictions cross-checked; "
            "59 metrics independently recounted "
            "with sklearn, exact population/OOV groups paired. "
            "Quality/backup recorded at stage close.",
            "",
            "Bước tiếp: V2-04 audit novelty/OOV theo baseline decision; V2-06 vẫn cần "
            "baseline/operator gates và availability protocol. Không tự mở holdout hay adaptation.",
        ]
    )
    (ROOT / "reports/baseline_validation_v2.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
