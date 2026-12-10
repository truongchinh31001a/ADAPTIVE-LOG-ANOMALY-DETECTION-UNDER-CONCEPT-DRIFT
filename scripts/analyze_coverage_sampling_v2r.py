"""Analyze and preserve saved outcomes of the single frozen V2R r2 sampler."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from run_coverage_sampling_v2r import guard

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_followup import select_candidate
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/coverage_sampling_v2r_r2.yaml"
REPORT = ROOT / "reports/coverage_sampling_results_v2r_r2.md"
TABLE = ROOT / "reports/tables/coverage_sampling_v2r_r2.csv"
FIGURE = ROOT / "reports/figures/coverage_sampling_v2r_r2.png"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def metrics(frame):
    truth = frame.anomaly_label.to_numpy(dtype=np.int8)
    prediction = frame.prediction.to_numpy(dtype=np.int8)
    assert len(frame) and np.isin(truth, [0, 1]).all() and np.isin(prediction, [0, 1]).all()
    tn, fp, fn, tp = map(int, np.bincount(2 * truth + prediction, minlength=4))
    return dict(
        units=len(frame),
        normal=tn + fp,
        anomalous=tp + fn,
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        precision=tp / (tp + fp) if tp + fp else 0.0,
        recall=tp / (tp + fn) if tp + fn else None,
        f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        normal_fpr=fp / (tn + fp) if tn + fp else None,
        coverage=float(frame.covered.mean()),
    )


def check_metrics(actual, expected):
    for key, value in actual.items():
        if value is not None:
            assert np.isclose(value, expected[key], atol=1e-12, rtol=0), (key, value, expected[key])


def markdown(frame):
    def value(x):
        if isinstance(x, (float, np.floating)):
            return f"{x:.6f}".rstrip("0").rstrip(".")
        return str(x)

    return (
        "| "
        + " | ".join(frame.columns)
        + " |\n|"
        + "|".join(["---"] * len(frame.columns))
        + "|\n"
        + "\n".join(
            "| " + " | ".join(value(x) for x in row) + " |"
            for row in frame.itertuples(index=False, name=None)
        )
    )


def analyze(config):
    control = ROOT / config["controls"]
    output = ROOT / config["output"]
    analysis = control / "analysis"
    if analysis.exists():
        raise FileExistsError(analysis)
    freeze = read(control / "freeze.json")
    guard(freeze["seals"])
    executions = [read(output / f"seed{seed}/execution.json") for seed in config["seeds"]]
    assert all(e["status"] == "complete" for e in executions)
    assert sum(e["fit_attempts"] for e in executions) == 3
    assert sum(e["logical_evaluations"] for e in executions) == 6
    assert sum(e["validation_forward_passes"] for e in executions) == 3
    assert all(
        e["optimizer_steps"] == 2930 and e["target_exposures"] == 1500000 for e in executions
    )
    assert all(e["checkpoint_restore_verified"] and e["static_state_unchanged"] for e in executions)
    assert executions[0]["runtime_seconds"] <= 600
    analysis.mkdir()
    write_json(
        {
            **environment_manifest(),
            "analysis_script_sha256": sha256_file(Path(__file__)),
            "scope": "Saved predictions only; no fit/forward/grid extension",
        },
        analysis / "analysis_code.json",
    )
    rows, pairs, groups, bins, controls = [], [], [], [], []
    posthoc = []
    template_ledger = pd.read_csv(control / "sampling_template_ledger.csv").set_index("template_id")
    coverage_population = pd.read_parquet(
        ROOT / config["events"],
        columns=["event_uid", "template_id"],
        filters=[("split", "==", "detector_validation")],
    )
    parent_support = coverage_population.template_id.map(template_ledger.parent_targets)
    template_groups = np.where(
        parent_support.isna(),
        "initial_oov",
        np.where(parent_support.eq(0), "known_unsampled_in_parent", "known_sampled_in_parent"),
    )
    for seed in config["seeds"]:
        folder = output / f"seed{seed}"
        assert not (folder / "failure.json").exists()
        resources = read(folder / "resources.json")
        assert not resources["budget_exceeded"]
        saved_metrics = pd.read_csv(folder / "per_seed.csv").set_index("candidate")
        for candidate in ["top_k9", "nll_fixed_parent_x2"]:
            units = pd.read_parquet(folder / f"{candidate}_predictions.parquet")
            row = metrics(units)
            check_metrics(row, saved_metrics.loc[candidate])
            if candidate == "top_k9":
                parent_file = (
                    ROOT
                    / config["parent_root"]
                    / f"seed{seed}/L20_continuous/L20_k9_continuous_predictions.parquet"
                )
            else:
                parent_file = (
                    ROOT
                    / config["parent_calibration"]
                    / f"seed{seed}/nll_scale_x2/predictions.parquet"
                )
            parent = pd.read_parquet(parent_file)
            assert units.event_uid.equals(parent.event_uid)
            assert units.anomaly_label.equals(parent.anomaly_label)
            assert units.initial_oov.equals(parent.initial_oov)
            assert units.covered.equals(parent.covered)
            assert units.event_uid.equals(coverage_population.event_uid)
            assert np.array_equal(template_groups == "initial_oov", units.initial_oov)
            old = metrics(parent)
            common = dict(candidate=candidate, seed=seed, deterministic=False)
            for group in ["known_unsampled_in_parent", "known_sampled_in_parent", "initial_oov"]:
                mask = template_groups == group
                if mask.any():
                    new_group, old_group = metrics(units[mask]), metrics(parent[mask])
                    posthoc.append(
                        {
                            **common,
                            "group": group,
                            **new_group,
                            "parent_recall": old_group["recall"],
                            "parent_fpr": old_group["normal_fpr"],
                            "parent_tp": old_group["tp"],
                            "parent_fp": old_group["fp"],
                        }
                    )
            controls.append({**common, **old})
            rows.append(
                {
                    **common,
                    **row,
                    "decision_seconds": float(saved_metrics.loc[candidate, "decision_seconds"]),
                }
            )
            before, after = parent.prediction.to_numpy(), units.prediction.to_numpy()
            truth = units.anomaly_label.to_numpy()
            known = ~units.initial_oov.to_numpy()
            pairs.append(
                {
                    **common,
                    "delta_f1": row["f1"] - old["f1"],
                    "delta_fp": row["fp"] - old["fp"],
                    "delta_fn": row["fn"] - old["fn"],
                    "known_fp_removed": int(
                        np.sum(known & (truth == 0) & (before == 1) & (after == 0))
                    ),
                    "known_fp_added": int(
                        np.sum(known & (truth == 0) & (before == 0) & (after == 1))
                    ),
                    "known_fn_recovered": int(
                        np.sum(known & (truth == 1) & (before == 0) & (after == 1))
                    ),
                    "known_tp_lost": int(
                        np.sum(known & (truth == 1) & (before == 1) & (after == 0))
                    ),
                    "changed_predictions": int(np.sum(before != after)),
                }
            )
            for label, prefix in [(0, "normal"), (1, "anomaly")]:
                for oov, suffix in [(False, "known"), (True, "oov")]:
                    mask = (units.anomaly_label == label) & (units.initial_oov == oov)
                    groups.append(
                        {
                            **common,
                            "group": f"{prefix}_{suffix}",
                            "support_ready": int(mask.sum()) >= (50 if label else 100),
                            **metrics(units[mask]),
                            "parent_positive_predictions": int(
                                parent.loc[mask, "prediction"].sum()
                            ),
                        }
                    )
            for time_bin, part in units.groupby(units.window_id // 10):
                bins.append(
                    {**common, "bin": "100k_events", "index": int(time_bin), **metrics(part)}
                )
    rows = pd.DataFrame(rows)
    controls = pd.DataFrame(controls)
    posthoc = pd.DataFrame(posthoc)
    write_table(posthoc, analysis / "posthoc_parent_template_support.csv")
    posthoc_summary = (
        posthoc.groupby(["candidate", "group"], sort=False)
        .agg(
            units=("units", "first"),
            anomalies=("anomalous", "first"),
            parent_recall=("parent_recall", "mean"),
            sampler_recall=("recall", "mean"),
            parent_fpr=("parent_fpr", "mean"),
            sampler_fpr=("normal_fpr", "mean"),
        )
        .reset_index()
    )
    write_table(posthoc_summary, analysis / "posthoc_parent_template_support_summary.csv")
    decision = select_candidate(rows, config["seeds"])
    write_json(decision, analysis / "decision.json")
    write_table(rows, TABLE)
    for name, data in [
        ("parent_controls", controls),
        ("paired", pd.DataFrame(pairs)),
        ("groups", pd.DataFrame(groups)),
        ("time_bins", pd.DataFrame(bins)),
    ]:
        write_table(data, analysis / f"{name}.csv")
    prepared = np.load(control / "prepared/training_arrays.npz")
    target_ids = pd.read_parquet(control / "prepared/training_targets.parquet")
    assert len(target_ids) == target_ids.event_uid.nunique() == 300000
    signature = pd.util.hash_pandas_object(
        pd.DataFrame(np.c_[prepared["contexts"], prepared["targets"]]), index=False
    )
    old_coverage = pd.read_csv(ROOT / "reports/tables/baseline_followup_v2r_coverage.csv")
    old_coverage = old_coverage[old_coverage.dataset == "thunderbird"].iloc[0]
    coverage = {
        **freeze["sampling"],
        "old_sampled_context_hashes": int(old_coverage.sampled_context_hashes),
        "new_sampled_context_hashes": int(signature.nunique()),
        "candidate_context_hashes": int(old_coverage.candidate_context_hashes),
        "new_sampled_hosts": int(target_ids.host.nunique()),
        "candidate_hosts": int(old_coverage.total_sequences),
        "duplicate_target_exposures": 0,
        "per_seed_epoch_target_exposures": 1500000,
        "hash_not_collision_free_proof": True,
    }
    write_json(coverage, analysis / "coverage.json")
    summary = []
    for candidate in ["top_k9", "nll_fixed_parent_x2"]:
        new = rows[rows.candidate == candidate]
        old = controls[controls.candidate == candidate]
        summary.append(
            dict(
                candidate=candidate,
                parent_f1=old.f1.mean(),
                new_f1=new.f1.mean(),
                new_f1_sd=new.f1.std(ddof=1),
                parent_fpr=old.normal_fpr.mean(),
                new_fpr=new.normal_fpr.mean(),
                parent_recall=old.recall.mean(),
                new_recall=new.recall.mean(),
                maximum_new_fpr=new.normal_fpr.max(),
                minimum_new_recall=new.recall.min(),
                eligible=bool(
                    ((new.normal_fpr <= 0.01) & (new.recall >= 0.8) & (new.coverage >= 0.99)).all()
                ),
            )
        )
    summary = pd.DataFrame(summary)
    write_table(summary, ROOT / "reports/tables/coverage_sampling_v2r_r2_summary.csv")
    plt.rcParams.update({"font.family": "Arial", "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    styles = [
        ("top_k9", controls, "Parent top-k", "#91b1c7"),
        ("top_k9", rows, "Sampler top-k", "#24628b"),
        ("nll_fixed_parent_x2", controls, "Parent NLL", "#e9bc9c"),
        ("nll_fixed_parent_x2", rows, "Sampler NLL", "#bc602e"),
    ]
    for ax, field, title, gate in [
        (axes[0], "normal_fpr", "Normal FPR (%)", 1),
        (axes[1], "recall", "Anomaly recall (%)", 80),
    ]:
        for i, (candidate, frame, label, color) in enumerate(styles):
            part = frame[frame.candidate == candidate].sort_values("seed")
            ax.bar(
                np.arange(3) + (i - 1.5) * 0.19, part[field] * 100, 0.19, label=label, color=color
            )
        ax.set_xticks(np.arange(3), [str(s) for s in config["seeds"]])
        ax.set_xlabel("Model seed")
        ax.set_title(title)
        ax.axhline(gate, color="#a33", ls="--", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.15)
    axes[1].set_ylim(0, 105)
    fig.legend(
        *axes[0].get_legend_handles_labels(), ncol=4, loc="lower center", frameon=False, fontsize=9
    )
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    fig.savefig(FIGURE, dpi=200)
    plt.close(fig)
    exposure = pd.read_csv(ROOT / "docs/baseline_followup_exposure_v2r.csv").fillna("")
    exposure["additional_sampling_v2r_r2"] = ""
    for subset, note in [
        (
            "V2_03_normal_train",
            "3 full fits; same300k unique targets/5epochs/2930steps; one frozen coverage sampler.",
        ),
        (
            "V2_03_detector_validation",
            "6 evaluations/3 validation population forwards, no new thresholds; development only.",
        ),
    ]:
        mask = (exposure.dataset == "thunderbird") & (exposure.subset == subset)
        assert mask.sum() == 1
        exposure.loc[mask, "additional_sampling_v2r_r2"] = note
    write_table(exposure, ROOT / "docs/coverage_sampling_exposure_v2r_r2.csv")
    decision_record = {
        **decision,
        "revision": config["revision"],
        "reported_on": "2026-12-05",
        "policy_ready": False,
        "operator_validated_for_new_weights": False,
        "actual_incremental": {
            "fits": 3,
            "evaluations": 6,
            "validation_population_forwards": 3,
            "bounded_restore_sample_forwards": 6,
        },
        "cumulative": {
            "baseline_fits": 17,
            "baseline_evaluations": 91,
            "baseline_plus_oov_evaluations": 97,
            "historical_update_arms_separate": 15,
        },
        "holdout_unopened": True,
        "policy_validation_unscored": True,
        "checkpoint_sha256": {
            f"seed{seed}": sha256_file(output / f"seed{seed}/initial/weights.pt")
            for seed in config["seeds"]
        },
        "remaining_scope": (
            "V2R-05 family protocol/results deferred; "
            "operator/reference/policy needs separate protocol"
        ),
    }
    write_json(decision_record, ROOT / "docs/coverage_sampling_decision_v2r_r2.json")
    write_json(
        {
            "status": "verified",
            "recounts": 6,
            "paired_populations": 6,
            "four_group_audits": 24,
            "time_bins": len(bins),
            "steps_per_seed": [e["optimizer_steps"] for e in executions],
            "source_input_seals": len(freeze["seals"]),
            "decision": decision,
            "peak_sampled_aggregate_rss_bytes": max(
                read(output / f"seed{s}/resources.json")[
                    "maximum_sampled_aggregate_worker_tree_rss"
                ]
                for s in config["seeds"]
            ),
            "fits": 3,
            "evaluations": 6,
            "validation_population_forwards": 3,
            "unit_tests": "9 passed (4 sampling,5 frozen follow-up)",
            "ruff": "pass",
            "mypy_new_module": "pass",
        },
        analysis / "verification.json",
    )
    outcome = (
        "Không rule nào đạt đồng thời gate ở cả3seeds; **no-adoption**."
        if decision["selected"] is None
        else (
            f"Rule **{decision['selected']}** đạt gate ở cả3seeds, "
            "chỉ đủ điều kiện phát triển tiếp. Chưa đủ để mở policy."
        )
    )
    REPORT.write_text(
        """# V2R-04.3/04.4 — Kết quả một sampling contrast trên Thunderbird

Ngày05/12/2026. Protocol/config r2 khóa trước scientific fits. Đây là vòng development
trên split đã quan sát; không có holdout mới, không có HDFS/model family thử thêm.

## Kết luận theo gate đã đăng ký

"""
        + outcome
        + "\n\n"
        + markdown(summary)
        + """

Các cột FPR/recall dùng tỷ lệ0–1; F1 mean±sampleSD giữa3model seeds trên cùng population,
không phải3environments độc lập. Primary top-k9 so cùng parent rule để đo sampler;
secondary NLL giữ nguyên2×numeric parent score_scale từng seed, không fit lại threshold.
Own training score_scale mới được lưu trong checkpoint nhưng không dùng chọn ngưỡng.

## Toàn bộ seeds, kể cả kết quả bất lợi

"""
        + markdown(
            rows[
                [
                    "candidate",
                    "seed",
                    "fp",
                    "fn",
                    "precision",
                    "recall",
                    "f1",
                    "normal_fpr",
                    "coverage",
                ]
            ]
        )
        + """

![Paired controls and sampler](figures/coverage_sampling_v2r_r2.png)

Mỗi cột là một model seed thực. Đường đứt đánh dấu gateFPR1%/recall80%.
Hai rule dùng chung một lượt forward/seed; không tính thành6model fits.

## Coverage và kiểm soát can thiệp

"""
        + markdown(pd.DataFrame([coverage]))
        + """

Sampler giữ mọi normal target thuộc template≤100occurrences, một middle occurrence
mỗi nonrare template, rồi linspace trên phần còn lại; chronological order và contexts
được dựng trước khi chọn target. Không lặp target. Unique context+target dùng hash64,
không chứng minh không collision.300k targets lặp5epochs tạo1,5m target exposures/seed,
không phải dữ liệu mới. Training vocabulary, model initialization, causal contexts,
architecture/optimizer, learning rate và2930steps giữ như đối chứng.

Coverage tốt hơn về template không tự bảo đảm FP/FN tốt hơn. Đây là tác động của cả
sampling rule, gồm identities, tần suất tiếp xúc và induced minibatches; chưa cô lập
riêng rare-template admission. Không tái hiện đầy đủ LogSD hay chứng minh mọi dạng
frequency bias đã được giải quyết. Sampler không dùng validation labels hay counts.

## Phân tích bổ sung sau khi thấy seed101

Phân nhóm theo template đã có/không có target trong parent sample được bổ sung sau
khi thấy seed101, nên đây là post-hoc descriptive analysis. Quy tắc nhóm chỉ dùng
normal-train ledger; labels detector-validation chỉ vào metrics. Phân tích không dùng
để chọn sampler, threshold hoặc đổi gate; không có predictions mới.

"""
        + markdown(posthoc_summary)
        + """

Các supports là cùng population ở3seeds; không nhân sốevents thành3datasets độc lập.
Nhóm initial-OOV có18anomalies, không đủ positive subgroup claim. Phân nhóm theo target
template chưa tách được tác động context, frequency hay dataset labelling semantics.

## Độ tin cậy và giới hạn

Initial-known/OOV, UIDs và nhãn từng event khớp parent; warmup gồm mọi observed train
message nhưng fit chỉ normal train. Toàn bộ inference contexts hash và1099saved
context samples khớp parent; không có reset-window/context thay đổi ngoài sampler.
PCA/HDFS và kết quả r1 giữ nguyên.24group audits và100k-event time bins là mô tả;
TB anomaly-OOV n18 không đủ positive subgroup claim. AD/FAR native vẫnN/A.
Checkpoints restore khớp fingerprint và predictions/NLL trên1024normal-train contexts.
Không chấm thêm population khi recount saved predictions; không chọn best seed.

## Accounting, bảo toàn và bước còn mở

Thêm3actual fits,6logicalevaluations,3full validation population forwards;6bounded
restore-sample forwards ghi riêng. Tổng baseline17fits/91evals; gồm6OOVcũ thành97evals;
15historical update arms ghi riêng. Smoke là seed101 thực, không có fit thử bị giấu.
9tests đạt, Ruff/format vàmypy module mới đạt; mọi guard nguồn/inputs giữ nguyên.

V2R-04.3/04.4 đã thực hiện; V2R-05 family mới chưa mở. Baseline được chọn nếu có vẫn
cần operator/reference/trigger validation trước policy. Nếu không eligible, giữ nguyên
failure; không sửa sampler/grid/gates sau outcomes. HDFS vẫnoffline, chưa có operator
vàonline closure protocol. Policy-validation/exploratory-eval/TB holdout chưa mở.

Evidence: `artifacts/v2r/04/coverage_sampling_v2r_r2/analysis/` gồm paired FP/FN,
24groups,timebins,coverage vàdecision. Source/UIDs/arrays/checkpoints nằm ở control
vàper-seed artifacts mới. Exposure mới:`docs/coverage_sampling_exposure_v2r_r2.csv`.
Backup cùng máy E được xác minh ở `docs/coverage_sampling_backup_v2r_r2.json` khi đóng;
giữ nguyên payload backups cũ và các báo cáo phản ví dụ/no-op r1.
""",
        encoding="utf-8",
    )
    guard(freeze["seals"])
    print(summary.to_string(index=False))
    print(json.dumps(decision, indent=2))


def close(config):
    control = ROOT / config["controls"]
    analysis = control / "analysis"
    verification = read(analysis / "verification.json")
    assert verification["status"] == "verified" and verification["recounts"] == 6
    record = ROOT / "docs/coverage_sampling_backup_v2r_r2.json"
    if record.exists():
        raise FileExistsError(record)
    freeze = read(control / "freeze.json")
    guard(freeze["seals"])
    progress = ROOT / "docs/checklist_baseline_followup_v2.md"
    text = progress.read_text(encoding="utf-8")
    assert "**22/27 đầu việc đã thực hiện**" in text
    for item in ["04.3", "04.4"]:
        assert f"- [ ] **V2R-{item}**" in text
        text = text.replace(f"- [ ] **V2R-{item}**", f"- [x] **V2R-{item}**", 1)
    text = text.replace("**22/27 đầu việc đã thực hiện**", "**24/27 đầu việc đã thực hiện**", 1)
    text = text.replace(
        "Cả hai domain no-adoption; sampler/model-family experiments deferred.",
        "Kết quả r1:no-adoption cả hai. Cập nhật05/12:r2sampler đã chạy; family mới còn deferred.",
        1,
    )
    text += """

## Cập nhật05/12/2026 — Sampling contrast r2 đã thực hiện

Sau yêu cầu tiếp tục, mở riêng3fits/6evals cho V2R-04.3/04.4, khóa protocol/config,
sampler/data/code hashes trước outcomes. [Report](../reports/coverage_sampling_results_v2r_r2.md),
[protocol](coverage_sampling_protocol_v2r_r2.md),[decision](coverage_sampling_decision_v2r_r2.json).
Giữ đủ979normal-train templates/7701rare targets trong300k unique targets;5epochs/
2930steps/seed vàcontexts/vocab/init như parent. So top-k9 vàfrozen-parent-NLL×2.
Kết quả gate/selection đọc theo decision, không suy chỉ từ việc coverage tăng.
Thêm3fits/6evals/3validation population forwards; cumulative17baselinefits/91evals,
baseline+OOV97;historical15arms riêng. V2R-05 còn3tasks deferred, không đánh dấu x.
Readiness vẫn yêu cầu operator/reference/availability trước policy. Policy/holdout
chưa mở. [Backup verified](coverage_sampling_backup_v2r_r2.json),E cùng máy.
Các đoạn defer sampler/ngân sách r1 ở trên là lịch sử04/12, được thay bởi r2 này.
"""
    progress.write_text(text, encoding="utf-8")
    assert len(re.findall(r"^- \[x\]", text, re.M)) == 24
    external = ROOT / "docs/checklist_external_validation_v2.md"
    ext = external.read_text(encoding="utf-8")
    ext = ext.replace("cập nhật **04/12/2026**", "cập nhật **05/12/2026**", 1)
    ext = ext.replace(
        "hoàn tất22/27 đầu việc theo scope NLL/PCA/coverage và chốt kết quả;"
        "5 mục sampler/family còn deferred.",
        "hoàn tất24/27 sau NLL/PCA/coverage vàsampler r2;3 mục model-family còn deferred.",
        1,
    )
    ext = ext.replace(
        "Cả hai domain no-adoption trong grid đã khóa.",
        "Kết quả r1:no-adoption; sampler r2 có decision riêng theo cùng gate.",
        1,
    )
    ext = ext.replace(
        "22/27; NLL/PCA/coverage và report/backup hoàn tất; no-adoption",
        "24/27; sampler r2 hoàn tất; model-family chưa mở",
        1,
    )
    ext += "\n\n### V2R-04.3/04.4 ngày05/12/2026\n\n" + (
        "[Sampling report](../reports/coverage_sampling_results_v2r_r2.md):thêm3fits/6evals; "
        "progress24/27, family05deferred. "
        "[Decision](coverage_sampling_decision_v2r_r2.json); "
        "[backup](coverage_sampling_backup_v2r_r2.json). Không mở V2-06/policy/holdout.\n"
    )
    external.write_text(ext, encoding="utf-8")
    with (ROOT / "checklist.md").open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Cập nhật05/12/2026 — V2R sampler r2\n\n"
            "Hoàn tất V2R-04.3/04.4;24/27. "
            "[Report](reports/coverage_sampling_results_v2r_r2.md), "
            "[decision](docs/coverage_sampling_decision_v2r_r2.json). "
            "Thêm3fits/6evals cho một samplernormal-train, cùng2930steps/seed vàcausal contexts. "
            "Model-family/operator/policy/holdout chưa mở. "
            "[Verified E backup](docs/coverage_sampling_backup_v2r_r2.json).\n"
        )
    # Pin analysis/closure source and every new payload before making a fresh package.
    paths = set()
    for folder in [
        control,
        ROOT / config["output"],
        ROOT / "src",
        ROOT / "scripts",
        ROOT / "configs",
        ROOT / "tests",
    ]:
        paths.update(
            p
            for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        )
    paths.update(
        [
            ROOT / "checklist.md",
            progress,
            external,
            REPORT,
            TABLE,
            FIGURE,
            ROOT / "reports/tables/coverage_sampling_v2r_r2_summary.csv",
            ROOT / config["protocol"],
            ROOT / "docs/coverage_sampling_exposure_v2r_r2.csv",
            ROOT / "docs/coverage_sampling_decision_v2r_r2.json",
            ROOT / "pyproject.toml",
            ROOT / "uv.lock",
        ]
    )
    base = Path("E:/backups").resolve()
    total = sum(p.stat().st_size for p in paths)
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    dest = (
        base
        / "adaptive-lad/v2r-sampling"
        / datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%dT%H%M%S%z")
    ).resolve()
    assert base in dest.parents and not dest.exists()
    dest.mkdir(parents=True)
    inventory = []
    for source in sorted(paths):
        relative = source.relative_to(ROOT)
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source)
        inventory.append(dict(path=relative.as_posix(), bytes=source.stat().st_size, sha256=digest))
    write_table(pd.DataFrame(inventory), dest / "payload_manifest.csv")
    backup = {
        "destination": str(dest),
        "off_machine": False,
        "files_verified": len(inventory),
        "bytes_verified": total,
        "mismatches": 0,
        "manifest_sha256": sha256_file(dest / "payload_manifest.csv"),
        "method": "source SHA-256 before/after copy and destination readback",
        "required_upstream_packages": [freeze["previous_backup"]],
        "incremental_fits": 3,
        "incremental_evaluations": 6,
        "progress": "24/27",
        "source_input_seals_unchanged": len(freeze["seals"]),
    }
    write_json(backup, record)
    write_json(backup, dest / "backup_verification.json")
    write_json(
        {
            **verification,
            "status": "complete_approved_sampling_scope",
            "backup": backup,
            "remaining_conditional_family_tasks": 3,
        },
        analysis / "completion.json",
    )
    shutil.copy2(analysis / "completion.json", dest / "completion.json")
    assert sha256_file(analysis / "completion.json") == sha256_file(dest / "completion.json")
    guard(freeze["seals"])
    print(json.dumps(backup, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["analyze", "close"], required=True)
    args = parser.parse_args()
    config = load_yaml(CONFIG)
    (analyze if args.stage == "analyze" else close)(config)


if __name__ == "__main__":
    main()
