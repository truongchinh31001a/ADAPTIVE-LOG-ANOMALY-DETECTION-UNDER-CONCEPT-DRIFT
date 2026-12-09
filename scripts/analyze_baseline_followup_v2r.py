"""Recount already saved V2R outcomes; never fit, forward, or extend the grid."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

from adaptive_lad.io import sha256_file, write_json, write_table

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/v2r/analysis_2026-12-04_r1"
TB = ROOT / "artifacts/thunderbird/v2r/baseline_followup_v2r_r1/calibrate"
HD = ROOT / "artifacts/hdfs_v1/v2r/baseline_followup_v2r_r1/count"
CV = ROOT / "artifacts/training_audit/v2r/baseline_followup_v2r_r1/coverage"
CONTROL = ROOT / "artifacts/v2r/01/baseline_followup_v2r_r1"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def metric(frame, label):
    """Independent sklearn confusion-matrix-free recount of saved binary decisions."""
    truth = frame[label].to_numpy(dtype=np.int8)
    pred = frame.prediction.to_numpy(dtype=np.int8)
    assert len(truth) and np.isin(truth, [0, 1]).all() and np.isin(pred, [0, 1]).all()
    tn, fp, fn, tp = map(int, np.bincount(2 * truth + pred, minlength=4))
    return dict(
        units=len(frame),
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        precision=tp / (tp + fp) if tp + fp else 0.0,
        recall=tp / (tp + fn) if tp + fn else None,
        f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        normal_fpr=fp / (tn + fp) if tn + fp else None,
        coverage=float(frame.covered.mean()),
    )


def matches(actual, expected):
    for key, value in actual.items():
        if value is not None:
            assert np.isclose(value, expected[key], rtol=0, atol=1e-12), (key, value, expected[key])


def parents(dataset):
    result = {}
    for seed in [101, 202, 303]:
        base = ROOT / f"artifacts/{dataset}/v2/baseline_validation_v2_r1/development/seed{seed}"
        file = (
            "L20_continuous/L20_k9_continuous_predictions.parquet"
            if dataset == "thunderbird"
            else "L20/L20_k9_predictions.parquet"
        )
        result[seed] = pd.read_parquet(base / file)
    return result


def markdown(frame):
    cols = list(frame.columns)
    return (
        "| "
        + " | ".join(cols)
        + " |\n|"
        + "|".join(["---"] * len(cols))
        + "|\n"
        + "\n".join(
            "| " + " | ".join(str(row[c]) for c in cols) + " |" for _, row in frame.iterrows()
        )
    )


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    for folder in [TB, HD, CV]:
        assert read(folder / "execution.json")["status"] == "complete", folder
        assert not (folder / "failure.json").exists()
        assert not read(folder / "resources.json")["budget_exceeded"]
    OUT.mkdir(parents=True)
    table_dir = ROOT / "reports/tables"
    figure_dir = ROOT / "reports/figures"
    figure_dir.mkdir(exist_ok=True)
    tb, hd = pd.read_csv(TB / "per_seed.csv"), pd.read_csv(HD / "per_seed.csv")
    assert len(tb) == 18 and len(hd) == 8
    recounts, bins, paired, hdfs_paired, group_recounts = [], [], [], [], []
    for dataset, rows, folder in [("thunderbird", tb, TB), ("hdfs_v1", hd, HD)]:
        controls = parents(dataset)
        uid = "event_uid" if dataset == "thunderbird" else "block_id"
        label = "anomaly_label" if dataset == "thunderbird" else "block_anomaly_label"
        for row in rows.itertuples(index=False):
            if dataset == "thunderbird":
                file = folder / f"seed{row.seed}/{row.candidate}/predictions.parquet"
            else:
                view = row.candidate.split("_q")[0]
                file = folder / view / f"q{row.quantile:g}_predictions.parquet"
            frame = pd.read_parquet(file)
            result = metric(frame, label)
            matches(result, row._asdict())
            common = dict(dataset=dataset, candidate=row.candidate, seed=row.seed)
            recounts.append({**common, **result})
            for truth, prefix in [(0, "normal"), (1, "anomaly")]:
                for oov, suffix in [(False, "known"), (True, "oov")]:
                    part = frame[(frame[label] == truth) & (frame.initial_oov == oov)]
                    group_recounts.append(
                        {
                            **common,
                            "group": f"{prefix}_{suffix}",
                            **metric(part, label),
                            "support_ready": len(part) >= (50 if truth else 100),
                        }
                    )
            if dataset == "thunderbird":
                bin_key = frame.window_id // 10
                bin_name = "10_windows_100k_events"
            else:
                bin_key = pd.cut(
                    frame.events,
                    [0, 10, 20, 40, 80, np.inf],
                    labels=["1-10", "11-20", "21-40", "41-80", "81+"],
                    right=True,
                )
                bin_name = "recorded_trace_length"
            for name, part in frame.groupby(bin_key, observed=True):
                bins.append(
                    {**common, "bin_kind": bin_name, "bin": str(name), **metric(part, label)}
                )
            for seed, parent in controls.items():
                if dataset == "thunderbird" and seed != row.seed:
                    continue
                assert frame[uid].equals(parent[uid]) and frame[label].equals(parent[label])
                assert frame.initial_oov.equals(parent.initial_oov)
                before, after = parent.prediction.to_numpy(), frame.prediction.to_numpy()
                truth = frame[label].to_numpy()
                base = metric(parent, label)
                paired.append(
                    {
                        **common,
                        "parent_seed": seed,
                        "delta_f1": result["f1"] - base["f1"],
                        "delta_fp": result["fp"] - base["fp"],
                        "delta_fn": result["fn"] - base["fn"],
                        "changed_predictions": int(np.sum(before != after)),
                    }
                )
                if dataset == "hdfs_v1":
                    known = ~frame.initial_oov.to_numpy()
                    hdfs_paired.append(
                        {
                            **common,
                            "parent_seed": seed,
                            "known_fn_recovered": int(
                                np.sum(known & (truth == 1) & (before == 0) & (after == 1))
                            ),
                            "known_tp_lost": int(
                                np.sum(known & (truth == 1) & (before == 1) & (after == 0))
                            ),
                            "normal_fp_added": int(
                                np.sum((truth == 0) & (before == 0) & (after == 1))
                            ),
                            "normal_fp_removed": int(
                                np.sum((truth == 0) & (before == 1) & (after == 0))
                            ),
                        }
                    )
    for dataset, folder in [("thunderbird", TB), ("hdfs_v1", HD)]:
        saved = pd.read_csv(folder / "groups.csv").set_index(
            ["dataset", "candidate", "seed", "group"]
        )
        for row in group_recounts:
            if row["dataset"] == dataset:
                key = tuple(row[c] for c in ["dataset", "candidate", "seed", "group"])
                matches(
                    {
                        c: row[c]
                        for c in [
                            "units",
                            "tp",
                            "fp",
                            "fn",
                            "tn",
                            "f1",
                            "recall",
                            "normal_fpr",
                            "coverage",
                        ]
                    },
                    saved.loc[key],
                )
    for name, data in [
        ("recount", recounts),
        ("bins", bins),
        ("paired", paired),
        ("hdfs_known_fn", hdfs_paired),
        ("groups", group_recounts),
    ]:
        write_table(pd.DataFrame(data), OUT / f"{name}.csv")
    summary_rows = []
    for dataset, frame in [("thunderbird", tb), ("hdfs_v1", hd)]:
        for candidate, part in frame.groupby("candidate", sort=False):
            summary_rows.append(
                dict(
                    dataset=dataset,
                    candidate=candidate,
                    runs=len(part),
                    mean_f1=part.f1.mean(),
                    sd_f1=part.f1.std(ddof=1) if len(part) > 1 else None,
                    mean_fpr=part.normal_fpr.mean(),
                    maximum_fpr=part.normal_fpr.max(),
                    mean_recall=part.recall.mean(),
                    minimum_recall=part.recall.min(),
                    coverage=part.coverage.min(),
                    eligible=bool(
                        (
                            (part.normal_fpr <= 0.01)
                            & (part.recall >= 0.8)
                            & (part.coverage >= 0.99)
                        ).all()
                    ),
                )
            )
    summary = pd.DataFrame(summary_rows)
    write_table(summary, table_dir / "baseline_followup_v2r_summary.csv")
    coverage = []
    for dataset in ["thunderbird", "hdfs_v1"]:
        base = CV / dataset
        row = pd.read_csv(base / "summary.csv").iloc[0].to_dict()
        templates = pd.read_csv(base / "template.csv")
        sequences = pd.read_csv(base / "sequence.csv")
        hours = pd.read_csv(base / "hour.csv")
        rare = templates[templates.rare_by_frozen_rule]
        row.update(
            dataset=dataset,
            total_templates=len(templates),
            missed_templates=int((templates.sampled_targets == 0).sum()),
            rare_templates=len(rare),
            rare_templates_missed=int((rare.sampled_targets == 0).sum()),
            rare_candidate_targets=int(rare.candidates.sum()),
            rare_sampled_targets=int(rare.sampled_targets.sum()),
            total_sequences=len(sequences),
            missed_sequences=int((sequences.sampled_targets == 0).sum()),
            total_hours=len(hours),
            missed_hours=int((hours.sampled_targets == 0).sum()),
            sampled_context_fraction=row["sampled_context_hashes"]
            / row["candidate_context_hashes"],
            epoch_target_exposures=int(templates.epoch_target_exposures.sum()),
        )
        coverage.append(row)
    write_table(pd.DataFrame(coverage), table_dir / "baseline_followup_v2r_coverage.csv")
    exposure = pd.read_csv(ROOT / "docs/oov_exposure_v2.csv").fillna("")
    exposure["additional_exposure_v2r_2026_12_04"] = ""
    for dataset in ["thunderbird", "hdfs_v1"]:
        for split, note in [
            ("normal_train", "Training-only coverage audited; no sampler retraining."),
            (
                "detector_validation",
                "18 cached-NLL evaluations, 0 fits/forwards."
                if dataset == "thunderbird"
                else "8 deterministic PCA evaluations from 2 normal-train fits; offline blocks.",
            ),
        ]:
            mask = (exposure.dataset == dataset) & (exposure.subset == f"V2_03_{split}")
            assert mask.sum() == 1
            exposure.loc[mask, "additional_exposure_v2r_2026_12_04"] = (
                note + " Development, no confirmatory claim. Policy/holdout unscored."
            )
    write_table(exposure, ROOT / "docs/baseline_followup_exposure_v2r.csv")
    plt.rcParams.update({"font.family": "Arial", "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax in axes:
        ax.axvline(1, color="#a33", ls="--", lw=1)
        ax.axhline(80, color="#a33", ls="--", lw=1)
        ax.fill_between([0, 1], 80, 102, color="#438448", alpha=0.08)
        ax.set_ylim(-2, 104)
        ax.set_xlabel("Normal FPR (%)")
        ax.set_ylabel("Anomaly recall (%)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.12)
    for seed, part in tb.groupby("seed"):
        part = part.sort_values("multiplier")
        axes[0].plot(part.normal_fpr * 100, part.recall * 100, "o-", ms=4, label=f"seed {seed}")
    axes[0].set_title("Thunderbird: frozen NLL grid")
    axes[0].legend(fontsize=8)
    for view in ["relative_count", "relative_count_plus_log_length"]:
        part = hd[hd.candidate.str.startswith(view + "_q")].sort_values("quantile")
        axes[1].plot(
            part.normal_fpr * 100,
            part.recall * 100,
            "o-",
            ms=4,
            label="Composition" if view == "relative_count" else "Composition + length",
        )
    axes[1].set_title("HDFS: train-quantile PCA grid")
    axes[1].legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(figure_dir / "baseline_followup_v2r_frontier.png", dpi=200)
    plt.close(fig)
    peak = max(
        read(f / "resources.json")["maximum_sampled_aggregate_worker_tree_rss"]
        for f in [TB, HD, CV]
    )
    verification = dict(
        status="verified",
        metric_recounts=26,
        paired_population_checks=len(paired),
        subgroup_recounts=len(group_recounts),
        additional_scientific_fits=2,
        additional_logical_evaluations=26,
        tb_new_forward_passes=0,
        training_only_audit_jobs=2,
        analysis_recounts_are_not_new_predictions=True,
        peak_sampled_aggregate_rss_bytes=peak,
        holdout_unopened=True,
        policy_validation_unscored=True,
        decisions={
            "thunderbird": read(TB / "decision.json")["decision"],
            "hdfs_v1": read(HD / "decision.json")["decision"],
        },
        checksums={
            str(f.relative_to(ROOT)): sha256_file(f)
            for f in [TB / "per_seed.csv", HD / "per_seed.csv", CV / "execution.json"]
        },
    )
    write_json(verification, OUT / "verification.json")
    write_json(
        {
            "reported_on": "2026-12-04",
            "basis": (
                "User reports advisor permission in chat; "
                "continue previously proposed NLL/PCA/coverage scope."
            ),
            "does_not_infer": (
                "No revised gates, new sampler/model family, policy validation, or holdout access."
            ),
            "scope": [
                "V2R-02",
                "V2R-03",
                "V2R-04 training-only audit",
                "local analysis/report/preservation",
            ],
        },
        OUT / "dispatch_basis.json",
    )
    display = summary[
        [
            "dataset",
            "candidate",
            "runs",
            "mean_f1",
            "mean_fpr",
            "maximum_fpr",
            "mean_recall",
            "eligible",
        ]
    ].copy()
    for col in ["mean_f1", "mean_fpr", "maximum_fpr", "mean_recall"]:
        display[col] = display[col].map(lambda x: f"{x:.6f}")
    best = tb[tb.multiplier == 2].sort_values("seed")
    report = """# V2R-02/03/04 — Baseline follow-up results

Ngày 04/12/2026. Thực hiện sau khi người dùng thông báo đã được thầy cho phép.
Thiết kế r1 ngày19/11 giữ nguyên. **Cả hai domain: no-adoption trong grid đã đăng ký.**
Kết quả vẫn development/exploratory; không dùng làm xác nhận holdout hoặc bằng chứng adaptation.

## Thunderbird: NLL cải thiện chất lượng, chưa vượt gate từng seed

NLL×2: F1 mean **0,947326**, so parent top-k9 continuous **0,844339**.
Mean FPR **0,8960%**, recall **98,9177%** (xem bảng từng seed bên dưới để lấy giá trị chính xác).
Mean dưới1% chưa đủ: seed101 FPR **1,0370%**, seed202 **1,0107%**;
chỉ seed303 (**0,6403%**) đạt FPR gate, nên config×2 không eligible.
Không mở grid nhỏ hơn hoặc chọn seed đẹp sau khi xem outcomes. Ngưỡng×4/8/16 làm mất
phần lớn anomaly recall; OOV vẫn forced alert ở mọi candidate.

"""
    # Derive all displayed values directly, avoiding hand-transcribed recall.
    report = report.replace("98,9177%", f"{best.recall.mean() * 100:.4f}%".replace(".", ","))
    report += markdown(best[["seed", "threshold", "fp", "fn", "f1", "normal_fpr", "recall"]])
    report += """

## HDFS: composition bắt thêm FN nhưng tăng FP

q0,95: cả hai feature views cho F1 **0,611785**, recall **97,8286%**, FPR **2,8001%**;
không đạt FPR≤1%. q0,99 có FPR~0,795–0,797% nhưng recall~47,93–49,24%.
q0,995/0,999 tiếp tục giảm FPR và recall. Thêm log-length không tạo operating point
đạt đồng thời các gate. Tất cả114.932 blocks, kể cả trace ngắn, vẫn được chấm; coverage100%.
Đây là2 actual deterministic PCA fits, không phải3-seed replication.

So L20/k9 F1 mean0,662889, count PCA chưa cho baseline thay thế theo gate. Bảng paired
ghi riêng known FN được bắt thêm và known TP bị mất với từng DeepLog parent seed;
không gộp3 parent comparisons thành3 PCA fits. HDFS tiếp tục là offline complete
recorded-trace classification; không có online block-closure claim.

## Toàn bộ candidates (FPR/recall dưới dạng tỷ lệ0–1)

""" + markdown(display)
    report += "\n\n## Coverage train-only\n\n" + markdown(
        pd.DataFrame(coverage)[
            [
                "dataset",
                "candidate_targets",
                "sampled_targets",
                "candidate_context_hashes",
                "sampled_context_hashes",
                "total_templates",
                "missed_templates",
                "rare_templates",
                "rare_templates_missed",
                "total_sequences",
                "missed_sequences",
            ]
        ]
    )
    report += """

Audit tái dựng normal-filtered causal contexts L20 theo cách nối cũ, xác minh UIDs
của300k sampled targets cùng thứ tự ở3 seeds và đúng linspace sampling. Hash64 là
chỉ báo coverage, không chứng minh uniqueness không collision.5 epochs là lặp tiếp xúc,
không phải1,5 triệu targets độc lập. Thiếu coverage chưa xác lập nguyên nhân gây FP/FN.
Không tự mở sampler retraining: revision này không có ngân sách cho nhánh đó; phải
đăng ký riêng rule lấy mẫu, giữ steps/epochs/control và tích lũy budget trước outcomes.

## Điều kiện tiếp tục và phạm vi chưa chạy

- V2R-02/03 hoàn tất. V2R-04.1 audit hoàn tất;04.2 quyết định chưa mở retraining r1.
-04.3/04.4 sampler experiment và05 family mới deferred; chưa có predictions/fits cho chúng.
- Không chọn baseline mới; gates mỗi run vẫn FPR≤1%, recall≥80%, coverage≥99%.
- Chưa chọn operator, chưa hiệu chỉnh policy/reference/trigger cho score mới.
- Policy-validation, HDFS exploratory-evaluation và TB holdout chưa score/mở.
- TB anomaly-OOV n18/HDFS normal-OOV n3 vẫn không đủ positive subgroup claims.
- AD/FAR native vẫn N/A; FPR phát hiện khác FAR quyết định thích nghi.

## Accounting và bằng chứng

Actual thêm2 detector fits +26 logical evaluations (18TB,8HDFS),0TB new model forwards,
2training-only coverage jobs. Cumulative baseline14fits/85evals; gồm6OOV cũ thành91evals.
15historical update arms ghi riêng. Recount từ saved predictions không tạo thí nghiệm mới.
PCA restore equivalence đã được runner kiểm tra. Postprocess độc lập kiểm đếm26 metrics,
104subgroups,42paired populations; time/length bins chỉ mô tả, không là independent n.
Nguồn hash trước/sau runner giữ nguyên; preservation/backup được ghi riêng sau khi đóng.

Tables: `reports/tables/baseline_followup_v2r_summary.csv`, `baseline_followup_v2r_coverage.csv`.
Audit: `artifacts/v2r/analysis_2026-12-04_r1/` (recount, groups, paired, hdfs_known_fn, bins).
Exposure revision mới: `docs/baseline_followup_exposure_v2r.csv`; giữ r4 upstream nguyên trạng.

![FPR–recall frontier, fixed grid](figures/baseline_followup_v2r_frontier.png)

Hình: các cấu hình thực chạy trên cùng detector-validation. Vùng tô nhẹ là FPR≤1% và
recall≥80%. Đường nối chỉ để đọc các điểm grid, không hàm ý đã đánh giá ngưỡng trung gian.
PCA nối các train quantiles; TB nối six multipliers riêng từng model seed.
"""
    (ROOT / "reports/baseline_followup_results_v2r.md").write_text(report, encoding="utf-8")
    print(json.dumps(verification, indent=2))
    print(pd.DataFrame(coverage).to_string(index=False))


if __name__ == "__main__":
    main()
