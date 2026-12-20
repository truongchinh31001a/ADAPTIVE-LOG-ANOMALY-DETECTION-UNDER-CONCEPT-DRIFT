"""Audit complete frozen-budget outputs and analyze paired effects without new inference."""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from build_statistical_analysis import exact_paired_bootstrap
from run_ablation import sha

from adaptive_lad.experiments.update_budget import ARMS
from adaptive_lad.io import write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
LABELS = {
    "static_B0": "Static",
    "proposed_cap_B1": "Proposed B1",
    "naive_cap_B1": "Naive B1",
    "periodic_uniform_B1": "Periodic midpoint B1",
    "periodic_cap5_B1": "Periodic first5 B1",
}
COLORS = ["#718096", "#2563a7", "#328568", "#cf861c", "#9565a3"]


def markdown(headers: list[str], rows: list[list[str]]) -> str:
    return "\n".join(
        [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
            *["| " + " | ".join(row) + " |" for row in rows],
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    args = parser.parse_args()
    session = args.session.resolve()
    frozen = json.loads((session / "freeze.json").read_text(encoding="utf-8"))
    config = frozen["config"]
    if not json.loads((session / "test_gate.json").read_text())["completed"]:
        raise ValueError("Test matrix not complete")
    for rel, expected in frozen["sealed_files"].items():
        if sha(ROOT / rel) != expected:
            raise ValueError(f"Sealed source/input changed: {rel}")
    frames = []
    physical_operations = physical_steps = model_windows = 0
    verified_files = 0
    group_seconds = []
    for seed in config["test_seeds"]:
        worker = session / "test" / f"seed{seed}"
        worker_rows = pd.read_csv(worker / "results_raw.csv")
        if len(worker_rows) != 30:
            raise ValueError("Seed worker incomplete")
        for case in config["test_cases"]:
            folder = worker / "scenarios" / case
            done = json.loads((folder / "completion.json").read_text())
            for rel, expected in done["output_hashes"].items():
                if sha(worker / rel) != expected:
                    raise ValueError(f"Output changed: {rel}")
                verified_files += 1
            runtime = done["runtime"]
            group_seconds.append(runtime["wall_seconds"])
            physical_operations += runtime["actual_training_operations"]
            physical_steps += runtime["actual_optimizer_steps"]
            model_windows += runtime["model_window_evaluations"]
            truth = json.loads((folder / "ground_truth.json").read_text())
            valid = set()
            for episode in truth["episodes"]:
                valid.update(
                    range(
                        int(episode["valid_adaptation_start"]),
                        int(episode["valid_adaptation_end"]) + 1,
                    )
                )
            enriched = []
            for _, row in worker_rows[worker_rows.case == case].iterrows():
                run = ROOT / row.source_run
                actions = pd.read_parquet(run / "adaptation_events.parquet")
                predictions = pd.read_parquet(
                    run / "predictions.parquet",
                    columns=["window_id", "anomaly_label", "prediction"],
                )
                granted = actions[actions.decision.astype(bool)]
                successes = actions[actions.successful_update.astype(bool)]
                quota = 0 if row.arm == "static_B0" else 1
                if len(granted) > quota or int(actions.quota_used_after.max()) != len(granted):
                    raise ValueError("Quota recount mismatch")
                if len(successes) != row.successful_updates:
                    raise ValueError("Successful update recount mismatch")
                y = predictions.anomaly_label.astype(int)
                p = predictions.prediction.astype(int)
                counts = [
                    int(((y == a) & (p == b)).sum()) for a, b in [(1, 1), (0, 1), (1, 0), (0, 0)]
                ]
                if counts != [row.tp, row.fp, row.fn, row.tn]:
                    raise ValueError("Confusion counts changed")
                invalid = set(range(190, 260)) - valid
                false = sum(int(w) in invalid for w in granted.window_id)
                if (
                    false != int(row.false_adaptation_count)
                    or abs(false / len(invalid) - row.false_adaptation_rate) > 1e-12
                ):
                    raise ValueError("FAR count/denominator mismatch")
                observed = []
                successful_delays = []
                for episode in truth["episodes"]:
                    a = int(episode["valid_adaptation_start"])
                    b = int(episode["valid_adaptation_end"])
                    requests = [int(w) for w in granted.window_id if a <= int(w) <= b]
                    actual = [int(w) for w in successes.window_id if a <= int(w) <= b]
                    if requests:
                        observed.append(min(requests) - int(episode["drift_start"]))
                    if actual:
                        successful_delays.append(min(actual) - int(episode["drift_start"]))
                data = row.to_dict()
                data.update(
                    far_denominator_windows=len(invalid),
                    valid_interval_windows=len(valid),
                    request_windows=json.dumps([int(w) for w in granted.window_id]),
                    successful_update_windows=json.dumps([int(w) for w in successes.window_id]),
                    ad_status="not_applicable"
                    if not truth["episodes"]
                    else "observed"
                    if observed
                    else "right_censored",
                    ad_observed=float(np.mean(observed)) if observed else np.nan,
                    successful_ad_observed=float(np.mean(successful_delays))
                    if successful_delays
                    else np.nan,
                    budget_spent=len(granted),
                    actual_successes=len(successes),
                    contamination_rate=row.selected_anomalies / row.selected_events
                    if row.selected_events
                    else np.nan,
                )
                enriched.append(data)
            frames.append(pd.DataFrame(enriched))
    results = pd.concat(frames, ignore_index=True).sort_values(["case", "seed", "arm"])
    expected = set(itertools.product(config["test_cases"], config["test_seeds"], ARMS))
    if (
        len(results) != 150
        or set(results[["case", "seed", "arm"]].itertuples(index=False, name=None)) != expected
    ):
        raise ValueError("Expected 150 unique frozen combinations")
    for (_, _), group in results.groupby(["case", "seed"]):
        if group.initial_fingerprint.nunique() != 1 or group.stream_sha256.nunique() != 1:
            raise ValueError("Pairing mismatch")
    fidelity = results[results.arm.isin(["static_B0", "proposed_cap_B1"])]
    if (
        not fidelity.primary_fidelity.notna().all()
        or not fidelity.primary_fidelity.astype(str).str.lower().eq("true").all()
        or len(fidelity) != 60
    ):
        raise ValueError("Primary fidelity anchors failed")
    metrics = [
        "f1",
        "f1_post_drift",
        "normal_fpr",
        "recall",
        "adaptation_count",
        "successful_updates",
        "skipped_updates",
        "false_adaptation_rate",
        "false_adaptation_count",
        "ad_observed",
        "optimizer_steps",
        "training_targets",
        "target_exposures",
        "selected_events",
        "contamination_rate",
    ]
    summaries = []
    for (case, arm), group in results.groupby(["case", "arm"]):
        item = dict(case=case, arm=arm, n_runs=len(group))
        for metric in metrics:
            values = pd.to_numeric(group[metric], errors="raise").dropna()
            item.update(
                {
                    f"{metric}_n": len(values),
                    f"{metric}_mean": values.mean() if len(values) else np.nan,
                    f"{metric}_sd": values.std(ddof=1) if len(values) > 1 else np.nan,
                    f"{metric}_min": values.min() if len(values) else np.nan,
                    f"{metric}_max": values.max() if len(values) else np.nan,
                }
            )
        summaries.append(item)
    summary = pd.DataFrame(summaries)
    effects = []
    raw_effects = []
    for case in config["test_cases"]:
        proposed = results[(results.case == case) & (results.arm == "proposed_cap_B1")].set_index(
            "seed"
        )
        for comparator in [a for a in ARMS if a != "proposed_cap_B1"]:
            other = results[(results.case == case) & (results.arm == comparator)].set_index("seed")
            if set(proposed.index) != set(other.index):
                raise ValueError("Missing paired seed")
            equal_success = proposed.actual_successes == other.actual_successes
            for metric in metrics:
                a = pd.to_numeric(proposed[metric])
                b = pd.to_numeric(other.loc[a.index, metric])
                eligible = a.notna() & b.notna()
                diffs = (a - b)[eligible]
                for seed, delta in diffs.items():
                    raw_effects.append(
                        dict(
                            case=case,
                            seed=seed,
                            comparator=comparator,
                            metric=metric,
                            proposed_minus_comparator=float(delta),
                            actual_success_counts_equal=bool(equal_success.loc[seed]),
                        )
                    )
                bounds = (
                    exact_paired_bootstrap(diffs.to_numpy())
                    if len(diffs) > 1
                    else dict(ci95_low=np.nan, ci95_high=np.nan, bootstrap_resamples=0)
                )
                effects.append(
                    dict(
                        case=case,
                        comparator=comparator,
                        metric=metric,
                        n_total=5,
                        n_eligible=len(diffs),
                        n_excluded=5 - len(diffs),
                        mean=diffs.mean() if len(diffs) else np.nan,
                        sample_sd=diffs.std(ddof=1) if len(diffs) > 1 else np.nan,
                        positive=int((diffs > 0).sum()),
                        negative=int((diffs < 0).sum()),
                        zero=int((diffs == 0).sum()),
                        equal_success_pairs=int(equal_success.sum()),
                        **bounds,
                    )
                )
    effects = pd.DataFrame(effects)
    primary = pd.read_csv(ROOT / "reports/tables/per_seed_results.csv")
    primary_compare = []
    for _, row in results.iterrows():
        original_method = {
            "static_B0": "static",
            "proposed_cap_B1": "proposed",
            "naive_cap_B1": "naive",
            "periodic_uniform_B1": "periodic",
            "periodic_cap5_B1": "periodic",
        }[row.arm]
        old = primary[
            (primary.scenario_id == row.scenario_id)
            & (primary.seed == row.seed)
            & (primary.method == original_method)
        ].iloc[0]
        primary_compare.append(
            dict(
                case=row.case,
                seed=row.seed,
                arm=row.arm,
                original_method=original_method,
                old_f1=old.f1,
                new_f1=row.f1,
                delta_f1=row.f1 - old.f1,
                old_requests=old.adaptation_count,
                new_requests=row.adaptation_count,
                same_f1_atol_1e12=abs(row.f1 - old.f1) < 1e-12,
            )
        )
    outputs = ROOT / "reports/tables"
    for name, frame in [
        ("update_budget_v1_per_seed.csv", results),
        ("update_budget_v1_summary.csv", summary),
        ("update_budget_v1_paired_effects.csv", pd.DataFrame(raw_effects)),
        ("update_budget_v1_effect_summary.csv", effects),
        ("update_budget_v1_primary_comparison.csv", pd.DataFrame(primary_compare)),
    ]:
        write_table(frame, outputs / name)
    figures = ROOT / "reports/figures"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(11, 5), layout="constrained")
    x = np.arange(6)
    for i, arm in enumerate(ARMS):
        data = summary[summary.arm == arm].set_index("case").loc[config["test_cases"]]
        ax.bar(
            x + (i - 2) * 0.16,
            data.f1_mean,
            0.15,
            yerr=data.f1_sd,
            capsize=2,
            color=COLORS[i],
            label=LABELS[arm],
        )
    ax.set(
        xticks=x,
        xticklabels=config["test_cases"],
        ylim=(0, 1.10),
        ylabel="Overall event-F1",
        title=(
            "BGL: common quota of at most one request per adaptive policy\n"
            "Mean ± sample SD over five paired model seeds"
        ),
    )
    ax.legend(ncol=3, frameon=False, loc="upper center")
    ax.grid(axis="y", alpha=0.15)
    for ext in ["png", "pdf"]:
        fig.savefig(figures / f"update_budget_v1_f1.{ext}", dpi=220)
    plt.close(fig)
    fig, axes = plt.subplots(2, 3, figsize=(11, 6), layout="constrained", sharey=True)
    for ax, case in zip(axes.flat, config["test_cases"], strict=True):
        for i, arm in enumerate(ARMS):
            point = summary[(summary.case == case) & (summary.arm == arm)].iloc[0]
            ax.errorbar(
                point.optimizer_steps_mean,
                point.f1_mean,
                yerr=point.f1_sd,
                fmt=["o", "s", "^", "D", "v"][i],
                capsize=2,
                color=COLORS[i],
                label=LABELS[arm],
                alpha=0.8,
            )
        ax.set(title=case, xlabel="Logical Adam steps per run", ylim=(0, 1.08))
        ax.grid(alpha=0.15)
    axes[0, 0].set_ylabel("Overall event-F1")
    axes[1, 0].set_ylabel("Overall event-F1")
    fig.legend(
        *axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncol=3, frameon=False
    )
    for ext in ["png", "pdf"]:
        fig.savefig(figures / f"update_budget_v1_cost.{ext}", dpi=220)
    plt.close(fig)
    audit = dict(
        session=session.relative_to(ROOT).as_posix(),
        logical_test_runs=150,
        validation_runs=15,
        paired_groups=30,
        primary_fidelity_anchors=60,
        output_files_sha256_verified=verified_files,
        physical_model_window_evaluations=model_windows,
        logical_model_window_evaluations=150 * 70,
        physical_training_operations=physical_operations,
        physical_optimizer_steps=physical_steps,
        logical_successful_updates=int(results.successful_updates.sum()),
        logical_optimizer_steps=int(results.optimizer_steps.sum()),
        group_execution_seconds_sum=sum(group_seconds),
        runtime_is_shared_not_isolated_per_arm=True,
        initial_model_fits=0,
        holdout_opened=False,
        full_historical_checkpoint_identity_restored=False,
        analysis_script_sha256=sha(Path(__file__)),
    )
    write_json(audit, session / "analysis_audit.json")
    sidx = summary.set_index(["case", "arm"])
    table = []
    for case in config["test_cases"]:
        table.append(
            [case]
            + [
                f"{sidx.loc[(case, a), 'f1_mean']:.3f} ± {sidx.loc[(case, a), 'f1_sd']:.3f}"
                for a in ARMS
            ]
        )
    delta_rows = []
    for _, r in effects[
        (effects.metric == "f1") & (effects.case.isin(["S1", "S2", "S3", "S4"]))
    ].iterrows():
        delta_rows.append(
            [
                r.case,
                LABELS[r.comparator],
                f"{r['mean']:+.6f}",
                f"[{r.ci95_low:+.6f}, {r.ci95_high:+.6f}]",
                f"{int(r.positive)}/{int(r.negative)}/{int(r.zero)}",
                str(int(r.equal_success_pairs)),
            ]
        )
    cost_rows = []
    for _, r in summary.iterrows():
        cost_rows.append(
            [
                r.case,
                LABELS[r.arm],
                f"{r.adaptation_count_mean:.1f}/{r.successful_updates_mean:.1f}",
                f"{r.optimizer_steps_mean:.1f}",
                f"{r.false_adaptation_rate_mean * 100:.4f}%",
                f"{r.normal_fpr_mean * 100:.4f}%",
                f"{r.recall_mean * 100:.4f}%",
            ]
        )
    report = [
        "# BGL: so sánh cùng request-update budget — supplementary V1",
        "",
        (
            f"Session `{session.name}`. Post-primary/exploratory, same observed BGL scenarios; "
            "không independent confirmation. Đủ150 test executions và15 accepted validation smoke. "
            "Initial models restored from pinned reconstructed checkpoints; state/stream paired, "
            "historical original-state gap vẫn mở. Prior validation attempt retained after an "
            "I/O fidelity-reference fix; scientific hyperparameters unchanged."
        ),
        "",
        "## 1. Thiết kế và acceptance",
        "",
        (
            "Các adaptive arms có quota tối đa1 granted request, kể cả empty selection. "
            "Proposed/naive không buộc tiêu hết budget; Static quota0. Periodic midpoint "
            "chỉ dùng horizon (sau224), capped legacy sau194. Chấm điểm trước update; không"
            " chọn lịch theo GT hoặc outcome. Operator/admission/hyperparameters chung, "
            "actual steps/targets ghi riêng. Prefix sharing chỉ cho trajectories giống hệt,"
            " đã kiểm với independent runner; runtime là group-shared, không per-arm "
            "benchmark."
        ),
        "",
        (
            "Validation15runs/3frozen-policy anchors đạt;100tests đạt trước freeze, "
            "scoped lint/format và mypy đạt. Whole-repo Ruff có7 findings lịch sử trong "
            "report-chart script được bảo toàn; không gán là lỗi mới của experiment. "
            "Test60static/proposed fidelity anchors khớp primary,30pairedstream/state "
            "groups; output hashes/quotas/confusions/FAR và snapshot restores đã kiểm."
        ),
        "",
        "## 2. Overall F1",
        "",
        markdown(["Case", *[LABELS[a] for a in ARMS]], table),
        "",
        (
            "Mean ± sample SD, n5 model seeds/scenario/arm. Event-F1 trên190–259; không gộp"
            " windows thành independent n. S1/S2 frequency, S3/S4 emergence, "
            "S5burst5windows, S6no-injected-drift."
        ),
        "",
        "![Common request quota F1](figures/update_budget_v1_f1.png)",
        "",
        (
            "Figure1. Overall event-F1 mean±sample SD; five paired model seeds, common "
            "maximum request budget1, Static0. Source: update_budget_v1_per_seed/summary; "
            "no plotting-time inference."
        ),
        "",
        "## 3. Paired proposed-minus-comparator effects",
        "",
        markdown(
            [
                "Case",
                "Comparator",
                "ΔF1",
                "Exploratory95% CI",
                "positive/negative/zero",
                "equal-success pairs",
            ],
            delta_rows,
        ),
        "",
        (
            "Paired by seed; exact5^5=3.125 ordered bootstrap resamples, percentile "
            "inverted_cdf. Intervals exploratory, not p-values or domain uncertainty. "
            "Actual-success matching is reported, not achieved by dropping mismatches. "
            "Common post-drift and requestAD effects retained in CSV with "
            "eligibility/exclusions; censored AD is never observed latency."
        ),
        "",
        "## 4. Requests, training cost và safety",
        "",
        markdown(
            ["Case", "Arm", "Requests/successes", "Adam steps", "FAR", "Normal FPR", "Recall"],
            cost_rows,
        ),
        "",
        (
            "Cùng quota không mặc định cùng SGD/targets; đọc measured counts và "
            "target-exposure CSV. FAR uses invalid-window denominator, not event FP "
            "denominator. Controls AD N/A; late beneficial updates can still be false under"
            " adaptation GT. Request cost cannot establish unnecessary learning solely from"
            " count1vs14."
        ),
        "",
        "![Measured logical training cost](figures/update_budget_v1_cost.png)",
        "",
        (
            "Figure2. Overall event-F1 mean±sample SD versus logical actual Adam steps per "
            "arm/run, n5. Points may overlap; shared physical executions are counted "
            "separately in analysis_audit.json. Runtime cannot be read from this plot."
        ),
        "",
        "## 5. S6 và so với unrestricted primary",
        "",
        (
            "[S6 saved-controls explanation](s6_periodic_explanation_2026-12-12.md) reports"
            " the old three-seed FP reduction. The new capped-periodic versus old "
            "unrestricted-periodic per-seed deltas are in "
            "update_budget_v1_primary_comparison.csv. Equality of outcomes is observational"
            " evidence for this fixed cohort/horizon, not a universal proof that the "
            "later13updates are redundant."
        ),
        "",
        "## 6. Giới hạn và trạng thái",
        "",
        (
            "One-request cap is request-count allocation, not a universally optimal budget."
            " Two predeclared periodic schedules cover only two placements; no best-time "
            "oracle. Different timings induce different incoming/replay/reference contexts,"
            " so total policy effect is not pure timing. Existing "
            "generator/control/seed/domain and historical-state limits remain. H2 is "
            "retained with partial-support wording; read every comparator's results, "
            "including adverse/null outcomes, before judging its update-efficiency clause. "
            "No external holdout or V2-06 access."
        ),
        "",
        (
            f"Accounting: {physical_operations} physical shared training operations, "
            f"{int(results.successful_updates.sum())} logical successful updates, "
            f"{model_windows} physical model-window evaluations versus10500logical. "
            f"Source/config/output provenance: `{session.relative_to(ROOT).as_posix()}`."
        ),
        "",
        (
            "Files: [per-seed](tables/update_budget_v1_per_seed.csv), "
            "[summary](tables/update_budget_v1_summary.csv), "
            "[effects](tables/update_budget_v1_effect_summary.csv), [raw paired "
            "effects](tables/update_budget_v1_paired_effects.csv), [primary "
            "comparison](tables/update_budget_v1_primary_comparison.csv)."
        ),
    ]
    report += ["", "## 7. Đọc kết quả theo yêu cầu GVHD", ""]
    for comparator in ["naive_cap_B1", "periodic_uniform_B1", "periodic_cap5_B1"]:
        chosen = effects[
            (effects.metric == "f1")
            & (effects.comparator == comparator)
            & effects.case.isin(["S1", "S2", "S3", "S4"])
        ]
        higher = chosen.loc[chosen["mean"] > 0, "case"].tolist()
        lower = chosen.loc[chosen["mean"] < 0, "case"].tolist()
        same = chosen.loc[chosen["mean"] == 0, "case"].tolist()
        report.append(
            f"- Proposed so {LABELS[comparator]}: mean overall F1 cao hơn ở "
            f"{', '.join(higher) or 'không case nào'}, thấp hơn ở "
            f"{', '.join(lower) or 'không case nào'}, bằng ở "
            f"{', '.join(same) or 'không case nào'}. Đọc paired CI/seed signs ở bảng trên."
        )
    drift_arms = results[results.case.isin(["S1", "S2", "S3", "S4"]) & (results.arm != "static_B0")]
    report += [
        "",
        (
            "S1–S4 adaptive arms: actual successful updates/run min–max "
            f"{int(drift_arms.successful_updates.min())}–"
            f"{int(drift_arms.successful_updates.max())}; actual Adam steps/run min–max "
            f"{int(drift_arms.optimizer_steps.min())}–{int(drift_arms.optimizer_steps.max())}. "
            "Equal counts/steps do not imply identical training targets or contexts."
        ),
    ]
    old_compare = pd.DataFrame(primary_compare)
    s6 = old_compare[(old_compare.case == "S6") & (old_compare.arm == "periodic_cap5_B1")]
    report += [
        "",
        (
            "S6 first-periodic-update-only versus old periodic14requests: same overall F1 "
            f"at1e-12 in {int(s6.same_f1_atol_1e12.sum())}/5 seeds; mean ΔF1 "
            f"{s6.delta_f1.mean():+.6f}. This is cohort/horizon-specific marginal-update "
            "evidence, not universal redundancy or independent confirmation."
        ),
        "",
        "H2 giữ kết luận hỗ trợ một phần: cần nhìn đồng thời timing, actual training cost, "
        "negative-control harm và detection benefit; không suy chỉ từ1vs14request counts.",
    ]
    (ROOT / "reports/update_budget_v1.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(json.dumps(audit, ensure_ascii=True))
    print(
        summary[
            ["case", "arm", "f1_mean", "adaptation_count_mean", "optimizer_steps_mean"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
