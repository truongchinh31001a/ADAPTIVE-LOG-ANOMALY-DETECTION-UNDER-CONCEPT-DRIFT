"""Summarize the complete paired D2-04 matrix without selecting a winning variant."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from adaptive_lad.evaluation.metrics import evaluate_run

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = [f"A{i}" for i in range(6)]
SEEDS = [1101, 1202, 1303, 1404, 1505]


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def statistics(values: Any) -> dict[str, Any]:
    values = pd.Series(values, dtype=float).dropna()
    result = {
        "n": len(values),
        "mean": values.mean(),
        "sample_sd": values.std(ddof=1),
        "min": values.min(),
        "max": values.max(),
        "ci95_low": np.nan,
        "ci95_high": np.nan,
    }
    if len(values) >= 2:
        indices = np.array(list(itertools.product(range(len(values)), repeat=len(values))))
        means = values.to_numpy()[indices].mean(axis=1)
        result["ci95_low"], result["ci95_high"] = np.quantile(
            means, [0.025, 0.975], method="inverted_cdf"
        )
    return result


def verify_and_load(session: Path) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, Any]]:
    frames = []
    runtime_rows = []
    equivalence = []
    checks = 0
    for seed in SEEDS:
        worker = session / "test" / f"seed{seed}"
        completion = json.loads((worker / "completion.json").read_text())
        if completion["logical_runs"] != 36:
            raise ValueError("Incomplete seed")
        frames.append(pd.read_csv(worker / "results_raw.csv"))
        for name in [f"BGL_TEST_S{i}" for i in range(1, 7)]:
            folder = worker / "scenarios" / name
            done = json.loads((folder / "completion.json").read_text())
            for path, expected in done["output_hashes"].items():
                if sha(worker / path) != expected:
                    raise ValueError(f"Output checksum mismatch: {worker / path}")
            runtime = done["runtime"]
            if not runtime["a0_matches_primary_metrics_and_stream"]:
                raise ValueError("Reference A0 mismatch")
            checks += runtime["a0_a3_window_checks"]
            runtime_rows.append(runtime)
            magnitude = 0 if name.endswith("S6") else 0.25
            a0 = worker / "runs" / f"{name}_seed{seed}_mag{magnitude:.2f}_A0"
            a3 = worker / "runs" / f"{name}_seed{seed}_mag{magnitude:.2f}_A3"
            first = pd.read_parquet(a0 / "adaptation_events.parquet")
            second = pd.read_parquet(a3 / "adaptation_events.parquet")
            columns = [col for col in first.columns if col not in {"variant", "reason"}]
            pd.testing.assert_frame_equal(first[columns], second[columns])
            if sha(a0 / "predictions.parquet") != sha(a3 / "predictions.parquet"):
                raise ValueError("A0/A3 prediction files differ")
            equivalence.append(
                {
                    "scenario_id": name,
                    "seed": seed,
                    "action_and_audit_equal": True,
                    "predictions_byte_identical": True,
                }
            )
    raw = pd.concat(frames, ignore_index=True)
    keys = ["scenario_id", "seed", "variant"]
    expected = {
        (f"BGL_TEST_S{s}", seed, v) for s in range(1, 7) for seed in SEEDS for v in VARIANTS
    }
    if (
        len(raw) != 180
        or set(raw[keys].itertuples(index=False, name=None)) != expected
        or raw.duplicated(keys).any()
    ):
        raise ValueError("Full 180-combination ablation matrix required")
    pairing = raw.groupby(["scenario_id", "seed"]).agg(
        streams=("stream_sha256", "nunique"),
        checkpoints=("initial_fingerprint", "nunique"),
        variants=("variant", "nunique"),
    )
    if not ((pairing.streams == 1) & (pairing.checkpoints == 1) & (pairing.variants == 6)).all():
        raise ValueError("Ablation pairing failed")
    if checks != 2100:
        raise ValueError("Expected 30 paired streams × 70 A0/A3 window checks")
    verification = {
        "logical_runs": 180,
        "paired_groups": 30,
        "a0_primary_comparisons_passed": 30,
        "a0_a3_window_state_checks": checks,
        "a0_a3_pairs": equivalence,
        "historical_checkpoint_identity_verified": False,
    }
    return raw, runtime_rows, verification


def enrich(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    records = []
    action_records = []
    for row in raw.itertuples(index=False):
        folder = ROOT / row.source_run
        truth = json.loads((folder / "ground_truth.json").read_text())
        actions = pd.read_parquet(folder / "adaptation_events.parquet")
        predictions = pd.read_parquet(folder / "predictions.parquet")
        actual = evaluate_run(predictions, actions, truth, evaluation_windows=list(range(190, 260)))
        for name, value in actual.items():
            expected = getattr(row, name)
            if value is None and pd.isna(expected):
                continue
            if value is None or not np.isclose(value, expected, rtol=0, atol=1e-12):
                raise ValueError(f"Recomputed ablation metric differs: {row.source_run}/{name}")
        counts = {
            "successful_updates": int(actions.successful_update.sum()),
            "skipped_updates": int((actions.action == "skipped_empty_update").sum()),
            "selected_events": int(actions.adaptation_selected_count.sum()),
            "selected_true_anomalies_offline": int(actions.selected_true_anomalies_offline.sum()),
        }
        for name, count in counts.items():
            if getattr(row, name) != count:
                raise ValueError(f"Action-count aggregate differs: {row.source_run}/{name}")
        if not (
            (
                actions.adaptation_selected_count + actions.adaptation_rejected_count
                == actions.adaptation_observed_count
            ).all()
            and (actions.selected_true_anomalies_offline >= 0).all()
            and (actions.selected_true_anomalies_offline <= actions.adaptation_selected_count).all()
        ):
            raise ValueError("Invalid action selection accounting")
        selected = actions.adaptation_selected_count.to_numpy(dtype=float)
        contamination = np.divide(
            actions.selected_true_anomalies_offline.to_numpy(dtype=float),
            selected,
            out=np.full(len(actions), np.nan),
            where=selected > 0,
        )
        if not np.allclose(
            contamination, actions.selected_contamination_rate, rtol=0, atol=1e-12, equal_nan=True
        ):
            raise ValueError("Invalid per-action contamination denominator")
        expected_rate = (
            counts["selected_true_anomalies_offline"] / counts["selected_events"]
            if counts["selected_events"]
            else np.nan
        )
        if not np.isclose(
            expected_rate, row.selected_contamination_rate, rtol=0, atol=1e-12, equal_nan=True
        ):
            raise ValueError("Invalid per-run contamination denominator")
        episodes = truth["episodes"]
        windows = set(range(190, 260))
        valid = set().union(
            *[
                set(range(ep["valid_adaptation_start"], ep["valid_adaptation_end"] + 1))
                for ep in episodes
            ]
        )
        denominator = len(windows - valid)
        if not np.isclose(
            row.false_adaptation_rate, row.false_adaptation_count / denominator, rtol=0, atol=1e-12
        ):
            raise ValueError("FAR denominator mismatch")
        item = row._asdict()
        item.update(
            ad_observed=row.adaptation_delay if episodes and not row.missed_adaptations else np.nan,
            ad_status="not_applicable"
            if not episodes
            else "right_censored"
            if row.missed_adaptations
            else "observed",
            censor_horizon_windows=episodes[0]["valid_adaptation_end"] - episodes[0]["drift_start"]
            if episodes
            else np.nan,
            far_denominator_windows=denominator,
        )
        records.append(item)
        if episodes:
            start = episodes[0]["drift_end"] + 1
            subset = predictions[predictions.window_id.between(start, 259)]
            tp = int(((subset.anomaly_label == 1) & (subset.prediction == 1)).sum())
            fp = int(((subset.anomaly_label == 0) & (subset.prediction == 1)).sum())
            fn = int(((subset.anomaly_label == 1) & (subset.prediction == 0)).sum())
            score = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0
            if not np.isclose(score, row.f1_post_drift, rtol=0, atol=1e-12):
                raise ValueError("Common interval mismatch")
        for action in actions[actions.decision].itertuples(index=False):
            action_records.append(
                {
                    "scenario_id": row.scenario_id,
                    "seed": row.seed,
                    "variant": row.variant,
                    "window_id": action.window_id,
                    "action": action.action,
                    "observed": action.adaptation_observed_count,
                    "selected": action.adaptation_selected_count,
                    "rejected": action.adaptation_rejected_count,
                    "selected_true_anomalies_offline": action.selected_true_anomalies_offline,
                    "contamination_rate": action.selected_contamination_rate,
                    "successful_update": action.successful_update,
                }
            )
    return pd.DataFrame(records), pd.DataFrame(action_records)


def summaries(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    summary = []
    for (scenario, variant), group in raw.groupby(["scenario_id", "variant"]):
        item = {
            "scenario_id": scenario,
            "variant": variant,
            "n_runs": len(group),
            "missed_episodes": int(group.missed_adaptations.sum()),
            "selected_event_exposures": int(group.selected_events.sum()),
            "selected_anomaly_exposures": int(group.selected_true_anomalies_offline.sum()),
        }
        for metric in [
            "f1",
            "f1_post_adaptation",
            "f1_post_drift",
            "ad_observed",
            "false_adaptation_rate",
            "adaptation_count",
            "successful_updates",
            "skipped_updates",
            "selected_contamination_rate",
        ]:
            item.update(
                {
                    f"{metric}_{key}": value
                    for key, value in statistics(group[metric]).items()
                    if not key.startswith("ci95")
                }
            )
        summary.append(item)
    effects = []
    for scenario, group in raw.groupby("scenario_id"):
        reference = group[group.variant == "A0"].set_index("seed")
        for variant in VARIANTS[1:]:
            candidate = group[group.variant == variant].set_index("seed").loc[reference.index]
            for metric in [
                "f1",
                "f1_post_drift",
                "ad_observed",
                "false_adaptation_rate",
                "adaptation_count",
                "missed_adaptations",
                "selected_contamination_rate",
            ]:
                values = (candidate[metric] - reference[metric]).dropna()
                effects.append(
                    {
                        "scenario_id": scenario,
                        "variant": variant,
                        "metric": metric,
                        **statistics(values),
                        "comparison": "variant_minus_A0",
                    }
                )
    return pd.DataFrame(summary), pd.DataFrame(effects)


def figures(summary: pd.DataFrame, effects: pd.DataFrame, folder: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    outputs = []
    palette = ["#222222", "#d68400", "#2985ab", "#8063a8", "#c44e52", "#008766"]
    indexed = summary.set_index(["scenario_id", "variant"])

    def save(fig: Any, name: str) -> None:
        for ext in ["png", "pdf"]:
            p = folder / f"ablation_v1_{name}.{ext}"
            metadata = (
                {"Software": "adaptive-lad ablation v1"}
                if ext == "png"
                else {"Creator": "adaptive-lad ablation v1", "CreationDate": None, "ModDate": None}
            )
            fig.savefig(p, dpi=200, bbox_inches="tight", metadata=metadata)
            outputs.append(p)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(13.5, 5.8))
    for i, v in enumerate(VARIANTS):
        group = summary[summary.variant == v].sort_values("scenario_id")
        ax.bar(
            np.arange(6) + (i - 2.5) * 0.135,
            group.f1_mean,
            width=0.13,
            yerr=group.f1_sample_sd,
            capsize=2,
            label=v,
            color=palette[i],
        )
    ax.set_xticks(range(6), [f"S{i}" for i in range(1, 7)])
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("Overall F1, mean +/- sample SD")
    ax.set_title("Component ablation: all variants, all scenarios")
    ax.legend(ncols=6, loc="upper center", bbox_to_anchor=(0.5, -0.08))
    ax.grid(axis="y", alpha=0.2)
    fig.text(
        0.5,
        0.01,
        "5 paired seeds/scenario; A0 is freshly reconstructed full V1. "
        "Variants are post-primary exploratory comparisons.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    save(fig, "f1")
    chosen = effects[effects.metric == "f1"]
    bound = max(abs(chosen.ci95_low.min()), abs(chosen.ci95_high.max())) + 0.05
    fig, axes = plt.subplots(1, 5, figsize=(15, 5.6), sharex=True, sharey=True)
    for ax, v in zip(axes, VARIANTS[1:], strict=True):
        group = chosen[chosen.variant == v].sort_values("scenario_id")
        ax.errorbar(
            group["mean"],
            range(6),
            xerr=np.vstack([group["mean"] - group.ci95_low, group.ci95_high - group["mean"]]),
            fmt="o",
            capsize=3,
            color=palette[VARIANTS.index(v)],
        )
        ax.axvline(0, color="#777777", ls="--", lw=1)
        ax.set_xlim(-bound, bound)
        ax.set_yticks(range(6), [f"S{i}" for i in range(1, 7)])
        ax.set_title(f"{v} minus A0")
        ax.grid(axis="x", alpha=0.2)
        ax.set_xlabel("Paired F1 difference")
    axes[0].invert_yaxis()
    fig.suptitle("Paired effects of removing each component")
    fig.text(
        0.5,
        0.015,
        "n=5/scenario; 95% exhaustive paired-seed percentile bootstrap, "
        "3,125 resamples. Exploratory intervals.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 0.94))
    save(fig, "paired_effects")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    for ax, metric, title in zip(
        axes,
        ["adaptation_count_mean", "false_adaptation_rate_mean"],
        ["Mean update requests", "Mean FAR"],
        strict=True,
    ):
        matrix = np.array(
            [[indexed.loc[(f"BGL_TEST_S{s}", v), metric] for s in range(1, 7)] for v in VARIANTS]
        )
        im = ax.imshow(matrix, cmap="YlGnBu", aspect="auto", vmin=0)
        ax.set_xticks(range(6), [f"S{s}" for s in range(1, 7)])
        ax.set_yticks(range(6), VARIANTS)
        ax.set_title(title)
        for y, x in np.ndindex(matrix.shape):
            ax.text(
                x,
                y,
                f"{matrix[y, x]:.3f}" if "rate" in metric else f"{matrix[y, x]:.1f}",
                ha="center",
                va="center",
                color="white" if matrix[y, x] > matrix.max() * 0.55 else "#222222",
                fontsize=9,
            )
        fig.colorbar(im, ax=ax, shrink=0.85)
    fig.suptitle("Safety and update cost by component")
    fig.text(
        0.5,
        0.01,
        "Cell means over 5 seeds; FAR uses scenario-specific invalid-window exposure. "
        "A request can be skipped if selection is empty.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.94))
    save(fig, "requests_far")
    return outputs


def table(headers: list[str], rows: list[list[Any]]) -> str:
    return "\n".join(
        [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
            *["| " + " | ".join(map(str, row)) + " |" for row in rows],
        ]
    )


def interpretation(raw: pd.DataFrame, summary: pd.DataFrame, effects: pd.DataFrame) -> str:
    """Describe observed interventions without selecting a replacement policy."""
    indexed = summary.set_index(["scenario_id", "variant"])
    paired = effects.set_index(["scenario_id", "variant", "metric"])
    parts = []
    for scenario in [f"BGL_TEST_S{i}" for i in range(1, 5)]:
        f1 = paired.loc[(scenario, "A1", "f1"), "mean"]
        delay = paired.loc[(scenario, "A1", "ad_observed"), "mean"]
        far = paired.loc[(scenario, "A1", "false_adaptation_rate"), "mean"]
        parts.append(
            f"{scenario.rsplit('_', 1)[-1]}: ΔF1={f1:+.3f}, ΔAD={delay:+.1f}, ΔFAR={far:+.6f}"
        )
    text = ["- **A1, bỏ riêng persistence gate:** " + "; ".join(parts) + "."]
    text.append(
        "  AD thấp hơn không tự bảo đảm F1 tốt hơn. Trigger sớm hơn cũng thay đổi thời điểm "
        "và dữ liệu có sẵn cho selection/update; không diễn giải intervention này như chỉ "
        "thay một con số delay trong khi giữ mẫu cập nhật cố định."
    )
    for variant in ["A2", "A4"]:
        metrics = [
            "f1",
            "f1_post_drift",
            "adaptation_delay",
            "false_adaptation_rate",
            "adaptation_count",
            "missed_adaptations",
            "successful_updates",
        ]
        base = raw[raw.variant == "A0"].set_index(["scenario_id", "seed"])
        candidate = raw[raw.variant == variant].set_index(["scenario_id", "seed"]).loc[base.index]
        equal = np.allclose(base[metrics], candidate[metrics], atol=1e-12, rtol=0, equal_nan=True)
        if equal:
            text.append(
                f"- **{variant}:** F1/common-interval F1, AD, FAR, requests, misses và "
                "successful updates bằng A0 trên cả 30 scenario/seed pairs. Đây là null "
                "effect trong protocol này; không suy rộng sang stress/domain khác."
            )
        else:
            changes = [
                f"S{i}: ΔF1={paired.loc[(f'BGL_TEST_S{i}', variant, 'f1'), 'mean']:+.3f}"
                for i in range(1, 7)
            ]
            text.append(f"- **{variant}:** " + "; ".join(changes) + ".")
    text.append(
        "- **A3:** equivalence được kiểm bằng decisions/state từng window và saved "
        "actions/predictions, không chỉ dựa vào aggregate metrics (chi tiết mục 4)."
    )
    changes = []
    for i in [3, 4]:
        base = indexed.loc[(f"BGL_TEST_S{i}", "A0")]
        candidate = indexed.loc[(f"BGL_TEST_S{i}", "A5")]
        changes.append(
            f"S{i}: common post-drift F1 {base.f1_post_drift_mean:.3f} → "
            f"{candidate.f1_post_drift_mean:.3f}; successful updates/run "
            f"{base.successful_updates_mean:.1f} → {candidate.successful_updates_mean:.1f}; "
            f"selected exposures {int(base.selected_event_exposures)} → "
            f"{int(candidate.selected_event_exposures)}"
        )
    text.append(
        "- **A5, bỏ recurrent high-score eligibility:** "
        + "; ".join(changes)
        + ". Đọc cùng contamination numerator/denominator ở mục 5; selection rỗng "
        "không có contamination rate quan sát được."
    )
    for i in [5, 6]:
        group = summary[summary.scenario_id == f"BGL_TEST_S{i}"]
        requests = ", ".join(
            f"{r.variant}={r.adaptation_count_mean:.1f}" for r in group.itertuples(index=False)
        )
        base = indexed.loc[(f"BGL_TEST_S{i}", "A0")]
        candidate = indexed.loc[(f"BGL_TEST_S{i}", "A1")]
        rate = candidate.selected_contamination_rate_mean
        rate_text = f"{rate:.6f}" if pd.notna(rate) else "N/A"
        text.append(
            f"- **Control S{i}:** mean requests/run {requests}. A0 → A1 F1 "
            f"{base.f1_mean:.3f} → {candidate.f1_mean:.3f}; A1 FAR "
            f"{candidate.false_adaptation_rate_mean:.6f}, selected anomaly exposures "
            f"{int(candidate.selected_anomaly_exposures)}/"
            f"{int(candidate.selected_event_exposures)}, mean per-run contamination "
            f"{rate_text}. S5 chỉ là burst 5 windows, chưa thay được S7/S8 anomaly dài."
        )
    return "\n".join(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    args = parser.parse_args()
    session = args.session.resolve()
    raw, runtimes, verification = verify_and_load(session)
    raw, actions = enrich(raw)
    summary, effects = summaries(raw)
    runtime = pd.DataFrame(runtimes)
    tables = ROOT / "reports/tables"
    plots = ROOT / "reports/figures"
    frames = {
        "raw_results": raw,
        "summary": summary,
        "paired_effects": effects,
        "contamination_actions": actions,
        "runtime": runtime,
    }
    outputs = []
    for name, frame in frames.items():
        path = tables / f"ablation_v1_{name}.csv"
        frame.to_csv(path, index=False, float_format="%.17g")
        outputs.append(path)
    outputs.extend(figures(summary, effects, plots))

    def n(v, precision=3):
        return "N/A" if pd.isna(v) else f"{v:.{precision}f}"

    rows = []
    contamination = []
    for row in summary.itertuples(index=False):
        rows.append(
            [
                row.scenario_id.rsplit("_", 1)[-1],
                row.variant,
                f"{n(row.f1_mean)} +/- {n(row.f1_sample_sd)}",
                n(row.ad_observed_mean, 1),
                row.ad_observed_n,
                row.missed_episodes,
                n(row.false_adaptation_rate_mean, 6),
                n(row.adaptation_count_mean, 1),
            ]
        )
        contamination.append(
            [
                row.scenario_id.rsplit("_", 1)[-1],
                row.variant,
                n(row.f1_post_adaptation_mean),
                row.selected_event_exposures,
                row.selected_anomaly_exposures,
                n(row.selected_contamination_rate_mean, 6),
                row.selected_contamination_rate_n,
            ]
        )
    paired_rows = [
        [
            r.scenario_id.rsplit("_", 1)[-1],
            r.variant,
            n(r.mean),
            f"[{n(r.ci95_low)}, {n(r.ci95_high)}]",
            r.n,
        ]
        for r in effects[effects.metric == "f1"].itertuples(index=False)
    ]
    worker_rows = []
    for seed in SEEDS:
        completion_path = session / "test" / f"seed{seed}" / "completion.json"
        completion = json.loads(completion_path.read_text())
        worker_rows.append(
            [
                seed,
                36,
                f"{completion['wall_seconds']:.1f}",
                f"{completion['fit_or_restore_seconds']:.1f}",
            ]
        )
    context = {
        "session_id": session.name,
        "interpretation": interpretation(raw, summary, effects),
        "overview": table(
            [
                "Scenario",
                "Variant",
                "F1 mean +/- SD",
                "Observed AD",
                "AD n",
                "Missed",
                "FAR mean",
                "Requests mean",
            ],
            rows,
        ),
        "paired": table(
            [
                "Scenario",
                "Variant minus A0",
                "Mean F1 difference",
                "Exploratory 95% interval",
                "Pairs",
            ],
            paired_rows,
        ),
        "contamination": table(
            [
                "Scenario",
                "Variant",
                "Post-update F1",
                "Selected exposures",
                "Selected anomalies offline",
                "Mean per-run contamination",
                "Adapting runs",
            ],
            contamination,
        ),
        "runtime": table(
            ["Seed", "Logical runs", "Worker wall seconds", "Fit/restore seconds"],
            worker_rows,
        ),
        "model_windows": int(runtime.model_window_evaluations.sum()),
        "logical_windows": int(runtime.logical_policy_evaluations.sum()),
        "a0_a3_checks": verification["a0_a3_window_state_checks"],
    }
    template = Path(__file__).with_name("templates") / "ablation_report_v1.md"
    report = ROOT / "reports/ablation_study.md"
    report.write_text(template.read_text(encoding="utf-8").format_map(context), encoding="utf-8")
    outputs.append(report)
    write = json.dumps(verification, indent=2) + "\n"
    (session / "analysis_verification.json").write_text(write, encoding="utf-8")
    package = session / "analysis"
    package.mkdir(exist_ok=True)
    for path in outputs:
        target = package / path.relative_to(ROOT / "reports")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    (session / "analysis_manifest.json").write_text(
        json.dumps(
            {
                "outputs": {p.relative_to(ROOT).as_posix(): sha(p) for p in outputs},
                "script_sha256": sha(Path(__file__)),
                "template_sha256": sha(template),
                "verification": verification,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "runs": len(raw),
                "a0_a3_window_checks": verification["a0_a3_window_state_checks"],
                "outputs": len(outputs),
                "session": str(session),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
