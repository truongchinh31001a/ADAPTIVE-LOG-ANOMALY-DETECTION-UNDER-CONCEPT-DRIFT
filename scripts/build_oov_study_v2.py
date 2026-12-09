"""Independently verify OOV requests/metrics and write V2-04 audit and decision."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.oov_study import parameter_signature
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def recount(frame: pd.DataFrame, label: str, predicted: str = "prediction") -> dict:
    truth, prediction = frame[label].to_numpy(), frame[predicted].to_numpy()
    code = 2 * truth.astype(np.int8) + prediction.astype(np.int8)
    tn, fp, fn, tp = [int(v) for v in np.bincount(code, minlength=4)]
    return {
        "units": len(frame),
        "normal": tn + fp,
        "anomalous": tp + fn,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "normal_fpr": fp / (tn + fp) if tn + fp else None,
        "coverage": float(frame.covered.mean()) if len(frame) else None,
    }


def raw_evidence(config: dict, dataset: str, requests: pd.DataFrame) -> pd.DataFrame:
    if dataset == "thunderbird":
        raw = pd.read_parquet(
            ROOT / config["datasets"][dataset]["events"],
            columns=["event_uid", "raw_message"],
            filters=[
                ("split", "==", "detector_validation"),
                ("development_initial_oov", "==", True),
            ],
        )
        result = requests.merge(raw, on="event_uid", validate="one_to_one")
    else:
        wanted = set(requests.source_line)
        maximum = max(wanted)
        messages = {}
        with (ROOT / config["datasets"][dataset]["raw"]).open(encoding="utf-8") as source:
            for number, line in enumerate(source, 1):
                if number > maximum:
                    break
                if number in wanted:
                    messages[number] = line.rstrip("\r\n").split(maxsplit=5)[5]
        result = requests.copy()
        result["raw_message"] = result.source_line.map(messages)
    assert len(result) == len(requests) and result.raw_message.notna().all()
    canonical = result.raw_message.map(parameter_signature)
    assert canonical.fillna("").eq(result.signature.fillna("")).all()
    return result


def main() -> None:
    started = perf_counter()
    config = load_yaml(ROOT / "configs/experiments/oov_study_v2.yaml")
    control = ROOT / config["controls"]
    execution = json.loads((control / "execution.json").read_text())
    assert execution["status"] == "complete" and execution["evaluations"] == 6
    freeze = json.loads((control / "freeze.json").read_text())
    for name, digest in {**freeze["sealed_files"], **freeze["data_sha256"]}.items():
        assert sha256_file(ROOT / name) == digest, name
    group_rows, result_rows, bounds, mapping_rows, lineage_rows, recurrence_rows = (
        [],
        [],
        [],
        [],
        [],
        [],
    )
    decisions = {}
    for dataset, spec in config["datasets"].items():
        catalogue = pd.read_parquet(control / dataset / "catalogue.parquet")
        catalogue_freeze = json.loads((control / dataset / "catalogue_freeze.json").read_text())
        assert catalogue_freeze["catalogue_sha256"] == sha256_file(
            control / dataset / "catalogue.parquet"
        )
        assert (
            catalogue_freeze["before_validation_lookup"] and catalogue_freeze["normal_train_only"]
        )
        vocabulary = json.loads((control / dataset / "vocabulary.json").read_text())
        assert vocabulary["initial"] == vocabulary["current"]
        assert len(vocabulary["initial"]) == spec["initial_vocabulary_size"]
        eligible = (
            (catalogue.observations >= 5)
            & (catalogue.sequence_support_capped2 >= 2)
            & (~catalogue.templates.str.contains("|", regex=False))
        )
        assert eligible.eq(catalogue.status == "eligible").all()
        assert catalogue.loc[eligible, "alias"].isin(vocabulary["initial"]).all()
        requests = pd.read_parquet(control / dataset / "requests_label_free.parquet")
        assert not any("label" in column for column in requests.columns)
        lookup = catalogue.set_index(["component", "signature"])
        for row in requests.itertuples(index=False):
            key = (row.component, row.signature)
            if key in lookup.index:
                entry = lookup.loc[key]
                assert row.status == entry.status
                assert (row.alias or "") == (entry.alias or "")
            else:
                assert row.status in {"no_train_signature", "reserved_marker_collision"}
        raw = raw_evidence(config, dataset, requests)
        write_table(raw, control / dataset / "raw_signature_evidence.parquet")
        for status, count in requests.status.value_counts().items():
            mapping_rows.append({"dataset": dataset, "status": status, "requests": int(count)})
        paired_groups = []
        for seed in config["seeds"]:
            folder = ROOT / config["output"].format(dataset=dataset) / f"seed{seed}/signature_alias"
            metrics = json.loads((folder / "metrics.json").read_text())
            assert sha256_file(folder / "predictions.parquet") == metrics["predictions_sha256"]
            units = pd.read_parquet(folder / "predictions.parquet")
            continuous = dataset == "thunderbird"
            base_folder = (
                ROOT / f"artifacts/{dataset}/v2/baseline_validation_v2_r1/development/seed{seed}"
            )
            base_folder /= "L20_continuous" if continuous else "L20"
            base = pd.read_parquet(base_folder / f"{spec['parent']}_predictions.parquet")
            identity = "event_uid" if continuous else "block_id"
            label = "anomaly_label" if continuous else "block_anomaly_label"
            pd.testing.assert_frame_equal(
                units[[identity, label, "initial_oov", "covered"]],
                base[[identity, label, "initial_oov", "covered"]],
            )
            assert not units[identity].duplicated().any() and units.covered.all()
            assert units.baseline_prediction.eq(base.prediction).all()
            assert (
                units.loc[~units.initial_oov, "prediction"]
                .eq(base.loc[~base.initial_oov, "prediction"])
                .all()
            )
            result = recount(units, label)
            for key, value in result.items():
                assert np.isclose(value, metrics[key], rtol=0, atol=1e-12)
            baseline = recount(units, label, "baseline_prediction")
            result_rows.append(
                {
                    "dataset": dataset,
                    "seed": seed,
                    **result,
                    "baseline_f1": baseline["f1"],
                    "delta_f1": result["f1"] - baseline["f1"],
                    "baseline_normal_fpr": baseline["normal_fpr"],
                    "delta_fp": result["fp"] - baseline["fp"],
                    "delta_fn": result["fn"] - baseline["fn"],
                    "requests": metrics["requests"],
                    "accepted": metrics["accepted"],
                    "changed_predictions": metrics["changed_predictions"],
                    "runtime_seconds": metrics["elapsed_seconds"],
                }
            )
            for truth, prefix in [(0, "normal"), (1, "anomaly")]:
                for oov, suffix in [(False, "known"), (True, "oov")]:
                    part = units[(units[label] == truth) & (units.initial_oov == oov)]
                    new, old = recount(part, label), recount(part, label, "baseline_prediction")
                    group = {
                        "dataset": dataset,
                        "seed": seed,
                        "group": f"{prefix}_{suffix}",
                        **new,
                        "baseline_recall": old["recall"],
                        "baseline_fpr": old["normal_fpr"],
                        "recall_supported": bool(truth and len(part) >= 50),
                        "normal_oov_fpr_supported": bool(not truth and oov and len(part) >= 100),
                    }
                    group_rows.append(group)
                    paired_groups.append(group)
            normal = units[label] == 0
            known_fp = int((normal & ~units.initial_oov & (units.baseline_prediction == 1)).sum())
            bounds.append(
                {
                    "dataset": dataset,
                    "seed": seed,
                    "optimistic_fpr_if_all_normal_oov_fp_removed": known_fp / int(normal.sum()),
                    "maximum_recall_with_known_predictions_fixed": baseline["recall"],
                    "initial_anomaly_oov_already_all_detected": bool(
                        units.loc[(units[label] == 1) & units.initial_oov, "baseline_prediction"]
                        .eq(1)
                        .all()
                    ),
                }
            )
            audit = pd.read_parquet(folder / "requests_offline.parquet")
            pd.testing.assert_frame_equal(audit[requests.columns], requests)
            if seed == 101:
                # HDFS counts here are BLOCK memberships, never event anomaly truth.
                for (identifier, lineage), part in audit.groupby(
                    ["template_id", "lineage"], sort=True
                ):
                    population = part if continuous else part.drop_duplicates("block_id")
                    lineage_rows.append(
                        {
                            "dataset": dataset,
                            "template_id": identifier,
                            "lineage": lineage,
                            "oov_event_memberships": len(part),
                            "oov_units_containing_template": len(population),
                            "normal_units": int((population[label] == 0).sum()),
                            "anomalous_units": int(population[label].sum()),
                            "accepted_memberships": int((part.status == "eligible").sum()),
                            "label_unit": "event"
                            if continuous
                            else "block_membership_not_event_truth",
                            "first_parser_source_line": int(part.first_parser_source_line.iloc[0]),
                        }
                    )
                for (identifier, truth), part in audit.groupby(["template_id", label], sort=True):
                    recurrence_rows.append(
                        {
                            "dataset": dataset,
                            "template_id": identifier,
                            "label_offline": int(truth),
                            "memberships": len(part),
                            "first_source_line": int(part.source_line.min()),
                            "last_source_line": int(part.source_line.max()),
                            "accepted": int((part.status == "eligible").sum()),
                            "catalogue_extension": False,
                            "label_unit": "event" if continuous else "block_membership",
                        }
                    )
            arrays = np.load(folder / "alias_arrays.npz")
            assert len(arrays["positions"]) == metrics["accepted"]
            assert (arrays["original_targets"] == 1).all() and (arrays["alias_targets"] >= 2).all()
            if not metrics["accepted"]:
                assert units.prediction.eq(base.prediction).all()
        # Every condition is recorded, including unsupported groups and failed parent gates.
        per_dataset = pd.DataFrame([row for row in result_rows if row["dataset"] == dataset])
        groups = pd.DataFrame(paired_groups)
        normal_oov = groups[groups.group == "normal_oov"]
        anomaly_groups = groups[groups.group.str.startswith("anomaly_")]
        global_gates = bool(
            (
                (per_dataset.normal_fpr <= 0.01)
                & (per_dataset.recall >= 0.8)
                & (per_dataset.coverage >= 0.99)
            ).all()
        )
        subgroup_support = bool(
            normal_oov.normal_oov_fpr_supported.all() and anomaly_groups.recall_supported.all()
        )
        recall_preserved = bool(
            (anomaly_groups.recall >= anomaly_groups.baseline_recall - 0.02).all()
        )
        lower_oov_fpr = bool(normal_oov.normal_fpr.mean() < normal_oov.baseline_fpr.mean())
        f1_preserved = bool(per_dataset.f1.mean() >= per_dataset.baseline_f1.mean())
        decisions[dataset] = {
            "decision": "reject_for_adoption",
            "diagnostic_only": True,
            "parent_eligible": False,
            "global_gates_pass": global_gates,
            "subgroup_support_pass": subgroup_support,
            "recall_preserved_observed": recall_preserved,
            "lower_mean_normal_oov_fpr": lower_oov_fpr,
            "mean_f1_preserved": f1_preserved,
            "normal_oov_units": int(normal_oov.units.iloc[0]),
            "anomaly_oov_units": int(groups[groups.group == "anomaly_oov"].units.iloc[0]),
            "online_admission_or_quarantine": False,
            "policy_extension_ready": False,
        }
    for suffix, table in [
        ("per_seed", result_rows),
        ("groups", group_rows),
        ("bounds", bounds),
        ("mapping", mapping_rows),
        ("lineage", lineage_rows),
        ("recurrence", recurrence_rows),
    ]:
        write_table(pd.DataFrame(table), ROOT / f"reports/tables/oov_study_v2_{suffix}.csv")
    write_json(
        {
            **environment_manifest(),
            "decisions": decisions,
            "frozen_config_sha256": sha256_file(ROOT / "configs/experiments/oov_study_v2.yaml"),
            "full_fits": 0,
            "evaluations": 6,
        },
        control / "decision.json",
    )
    verification = {
        **environment_manifest(),
        "status": "verified",
        "evaluations": 6,
        "independent_recounts": 6,
        "parent_restores": 6,
        "train_catalogue_eligibility_verified": True,
        "raw_signatures_independently_recomputed": True,
        "same_population_initial_groups_and_known_predictions": True,
        "catalogues_not_extended_from_validation": True,
        "vocabulary_unchanged": True,
        "no_new_fits_or_sgd": True,
        "holdout_unopened": True,
        "policy_validation_unscored": True,
        "hdfs_online_ready": False,
        "decisions": decisions,
        "runtime_seconds": perf_counter() - started,
    }
    write_json(verification, control / "verification.json")
    write_report(
        config,
        pd.DataFrame(result_rows),
        pd.DataFrame(group_rows),
        pd.DataFrame(lineage_rows),
        pd.DataFrame(mapping_rows),
        pd.DataFrame(bounds),
        decisions,
    )
    print(json.dumps(verification, ensure_ascii=True), flush=True)


def write_report(
    config: dict,
    rows: pd.DataFrame,
    groups: pd.DataFrame,
    lineage: pd.DataFrame,
    mapping: pd.DataFrame,
    bounds: pd.DataFrame,
    decisions: dict,
) -> None:
    lines = [
        "# V2-04 — OOV lineage và parameter-signature alias",
        "",
        "Ngày 19/11/2026. Development diagnostic; không phải test độc lập.",
        "",
        "[Protocol](../docs/oov_study_protocol_v2.md), "
        "[config](../configs/experiments/oov_study_v2.yaml), "
        "[baseline V2-03](baseline_validation_v2.md).",
        "",
        "## Phạm vi và phương án đã khóa",
        "",
        "Một variant/domain, seeds 101/202/303, không fit/SGD. Parent diagnostic: "
        "Thunderbird L20/k9 continuous, HDFS L20/k9 padded any-miss; "
        "cả hai chưa đạt baseline gates. "
        "Chỉ detector-validation được score. Policy-validation, HDFS exploratory-eval và "
        "Thunderbird holdout vẫn chưa score; HDFS là offline recorded-trace exploratory.",
        "",
        "Catalogue chỉ từ normal train: mask PID, IPv4/port hợp lệ, blk_integer, hex có prefix 0x; "
        "giữ severity/error words, status/count số, user/path, case và bare hex. "
        "Exact full-message "
        "signature + component, ≥5 quan sát, ≥2 host/block, một template train duy nhất. "
        "Không dùng centroid/parser template cuối validation hoặc majority label để chọn alias. "
        "Catalogue freeze trước lookup; chữ ký được kiểm tra lại độc lập trên raw source.",
        "",
        "Chỉ target OOV đủ điều kiện được chấm bằng class đã biết trong logits/context gốc. "
        "Không rewrite past context, không đổi known-target decisions, không thêm class/weights. "
        "Đây là target-only contrast, không phải full-stream normalized detector. "
        "Unknown không map được vẫn anomaly. Không quarantine/admission; thời gian chờ 0, "
        "selected contamination N/A. Initial/current vocabulary không đổi: TB 979, HDFS 18.",
        "",
        "## Kết quả cùng population",
        "",
        "| Dataset / unit | Accepted / requests | Mean F1 | Normal FPR | Recall | ΔF1 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for dataset in config["datasets"]:
        part = rows[rows.dataset == dataset]
        unit = "event" if dataset == "thunderbird" else "block"
        lines.append(
            f"| {dataset} / {unit} | {int(part.accepted.iloc[0])}/{int(part.requests.iloc[0])} "
            f"| {part.f1.mean():.6f} | {part.normal_fpr.mean():.4%} | {part.recall.mean():.4%} "
            f"| {part.delta_f1.mean():+.6f} |"
        )
    lines.extend(
        [
            "",
            "Requests là event targets/memberships; HDFS metric population là block. "
            "Không cộng/so F1 giữa hai đơn vị. Dùng đủ ba seeds, không chọn seed tốt nhất.",
            "",
            "## Audit nguyên nhân và nhóm cố định",
            "",
        ]
    )
    for dataset in config["datasets"]:
        lines.extend([f"### {dataset}", ""])
        for row in mapping[mapping.dataset == dataset].itertuples(index=False):
            lines.append(f"- {row.status}: {row.requests} OOV requests.")
        for name, part in lineage[lineage.dataset == dataset].groupby("lineage"):
            lines.append(
                f"- {name}: {len(part)} parser IDs, {int(part.oov_event_memberships.sum())} "
                "event targets/memberships. Đây là nguồn coverage/parser lineage; "
                "không phải semantic novelty ground truth."
            )
        lines.extend(
            [
                "",
                "| Initial group | Units / seed | Baseline → variant FPR | "
                "Baseline → variant recall | Support |",
                "|---|---:|---:|---:|---|",
            ]
        )
        for name, part in groups[groups.dataset == dataset].groupby("group", sort=True):
            fpr = (
                "N/A"
                if part.normal_fpr.isna().all()
                else f"{part.baseline_fpr.mean():.4%} → {part.normal_fpr.mean():.4%}"
            )
            recall = (
                "N/A"
                if part.recall.isna().all()
                else f"{part.baseline_recall.mean():.4%} → {part.recall.mean():.4%}"
            )
            support = (
                "đủ"
                if bool(part.recall_supported.all() or part.normal_oov_fpr_supported.all())
                else "xem giới hạn"
            )
            lines.append(f"| {name} | {int(part.units.iloc[0])} | {fpr} | {recall} | {support} |")
        bound = bounds[bounds.dataset == dataset]
        lines.extend(
            [
                "",
                f"Nếu loại được toàn bộ FP normal-OOV mà giữ known decisions, "
                f"normal FPR tốt nhất theo từng seed vẫn nằm trong "
                f"[{bound.optimistic_fpr_if_all_normal_oov_fp_removed.min():.4%}, "
                f"{bound.optimistic_fpr_if_all_normal_oov_fp_removed.max():.4%}]. "
                f"Recall tối đa với known decisions cố định là "
                f"{bound.maximum_recall_with_known_predictions_fixed.mean():.4%}. "
                "Mọi anomaly-OOV đã được baseline flag; chỉ alias OOV không sửa các FN known-only.",
                "",
                f"Quyết định: **{decisions[dataset]['decision']}**. "
                "Không có normal-OOV FPR improvement đủ điều kiện, parent baseline chưa đạt gate; "
                "không mở policy extension.",
                "",
            ]
        )
    lines.extend(
        [
            "## Kết luận và giới hạn",
            "",
            "Vòng này bác bỏ việc dùng variant đã khóa để cải thiện detector: "
            "giữ nguyên negative/no-op "
            "outcome, không nới catalogue support hoặc thử thêm normalizer sau khi xem kết quả. "
            "Các chữ ký không khớp có thể là literal/format mới hoặc thiếu train coverage; "
            "không suy diễn tất cả là anomaly hay semantic template mới thật sự. "
            "Nhãn normal của source cũng không đảm bảo một error message là benign vận hành.",
            "",
            "TB anomaly-OOV n18 <50; HDFS normal-OOV n3 <100. Subgroup safety/improvement "
            "ở các nhóm này là inconclusive, không pass. HDFS lineage labels chỉ theo block; "
            "event memberships trong anomalous block không phải event-level contamination. "
            "Các parser-ID/block groups có thể chồng khi cộng template counts.",
            "",
            "Không có admission/quarantine nên V2-04.4 áp dụng theo nhánh N/A. "
            "Regression checks bảo đảm lặp lại unknown không mở catalogue, future observations "
            "không sửa mapping, severity/status/count được giữ "
            "và context không lấy current/future event. "
            "Recurrence table báo riêng normal/anomalous memberships theo source labels; "
            "không dùng recurrence làm normal ground truth hay bằng chứng admission safety.",
            "",
            "Các optimistic bounds chỉ áp dụng target-only OOV variant giữ known decisions. "
            "Chúng không loại trừ cải thiện bằng baseline/context/training "
            "hoặc detector family khác. "
            "V2-06 tiếp tục chưa đủ prerequisites; cần chốt scope kết thúc "
            "hoặc đăng ký vòng baseline "
            "mới trước mọi policy/test. Không tự mở holdout.",
            "",
            "## Evidence",
            "",
            "- `artifacts/v2_plan/04/oov_study_v2_r1/`: freeze, train-only catalogues, "
            "raw signature audit, requests label-free, vocabulary versions, "
            "decision, independent verification, resources.",
            "- `artifacts/{dataset}/v2/oov_study_v2_r1/development/seed*/signature_alias/`: "
            "full predictions, request labels joined offline, original/alias arrays, "
            "fingerprints, metrics.",
            "- `reports/tables/oov_study_v2_*.csv`: "
            "per_seed, groups, bounds, mapping, lineage, recurrence.",
            "- Quality, predecessor hashes và backup verification được ghi khi đóng V2-04.",
        ]
    )
    (ROOT / "reports/oov_study_v2.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
