"""D2-03: paired-seed statistics from audited, immutable primary V1 artifacts."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import itertools
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEEDS = [1101, 1202, 1303, 1404, 1505]
METHODS = ["static", "periodic", "naive", "proposed"]
BASELINES = METHODS[:3]
KEYS = ["phase", "scenario_id", "seed", "drift_magnitude", "method"]
PRIMARY_SHA256 = "9e78bbe5399c8a5543a94d7c2cf71988e0038468a89dff022ae97af707045f72"
EFFECT_METRICS = {
    "f1": ("absolute F1", "higher"),
    "f1_common_post_drift": ("absolute F1", "higher"),
    "false_adaptation_rate": ("actions / invalid window", "lower"),
    "adaptation_count": ("requests / run", "context_dependent"),
    "false_adaptation_count": ("false requests / run", "lower"),
    "missed_adaptations": ("missed episodes / run", "lower"),
    "ad_observed": ("windows, both observed only", "lower"),
}
SUMMARY_METRICS = [
    "f1",
    "f1_post_adaptation",
    "f1_common_post_drift",
    "ad_observed",
    "ad_v1_stored",
    "false_adaptation_rate",
    "false_adaptation_count",
    "adaptation_count",
    "missed_adaptations",
]
COLORS = {"static": "#666666", "periodic": "#d68400", "naive": "#2885ab", "proposed": "#006b50"}


def sample_summary(values: Any) -> dict[str, Any]:
    series = pd.Series(values, dtype=float).dropna()
    if not np.isfinite(series).all():
        raise ValueError("Non-finite metric values")
    return {
        "n": len(series),
        "mean": series.mean(),
        "sample_sd": series.std(ddof=1),
        "min": series.min(),
        "max": series.max(),
    }


def exact_paired_bootstrap(values: Any) -> dict[str, Any]:
    """Enumerate paired-difference resamples; no window pooling or Monte Carlo RNG."""
    data = np.asarray(values, dtype=float)
    if data.ndim != 1 or not np.isfinite(data).all():
        raise ValueError("Bootstrap needs a finite one-dimensional eligible pair vector")
    n = len(data)
    if n < 2:
        return {"ci95_low": np.nan, "ci95_high": np.nan, "bootstrap_resamples": 0}
    if n > 6:
        raise ValueError("Exact enumeration is limited to six pairs; define a new protocol")
    indices = np.asarray(list(itertools.product(range(n), repeat=n)), dtype=int)
    means = data[indices].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975], method="inverted_cdf")
    return {"ci95_low": float(low), "ci95_high": float(high), "bootstrap_resamples": n**n}


def validate_primary(frame: pd.DataFrame) -> None:
    expected = {
        ("test", f"BGL_TEST_S{s}", seed, 0.0 if s == 6 else 0.25, method)
        for s in range(1, 7)
        for seed in SEEDS
        for method in METHODS
    }
    actual = set(frame[KEYS].itertuples(index=False, name=None))
    if len(frame) != 120 or actual != expected or frame.duplicated(KEYS).any():
        raise ValueError("Primary must have exactly 120 expected unique combinations")


def derive_protocol_fields(row: Any, truth: dict[str, Any]) -> dict[str, Any]:
    config = truth["scenario"]
    evaluation = set(range(config["evaluation_start_window"], config["evaluation_end_window"] + 1))
    if len(evaluation) != row["evaluation_window_count"]:
        raise ValueError("Evaluation horizon differs from the recorded metric")
    episodes = truth["episodes"]
    if len(episodes) > 1:
        raise ValueError("V1 statistical protocol does not aggregate multiple episodes")
    valid = set().union(
        *[
            set(range(ep["valid_adaptation_start"], ep["valid_adaptation_end"] + 1))
            for ep in episodes
        ]
    )
    denominator = len(evaluation - valid)
    expected_far = row["false_adaptation_count"] / denominator if denominator else 0.0
    if not np.isclose(expected_far, row["false_adaptation_rate"], rtol=0, atol=1e-12):
        raise ValueError("FAR does not match false-action count / invalid-window exposure")
    missed = int(row["missed_adaptations"])
    stored = row["adaptation_delay"]
    if missed < 0 or missed > len(episodes):
        raise ValueError("Invalid missed-episode count")
    result = {
        "episode_count": len(episodes),
        "detected_episode_count": len(episodes) - missed,
        "far_denominator_windows": denominator,
        "valid_interval_evaluation_windows": len(evaluation & valid),
        "ad_v1_stored": stored,
        "ad_observed": np.nan,
        "censor_horizon_windows": np.nan,
        "common_interval_start": np.nan,
        "common_interval_end": np.nan,
        "common_interval_windows": 0,
        "f1_common_post_drift": np.nan,
    }
    if not episodes:
        if not pd.isna(stored) or not pd.isna(row["f1_post_drift"]):
            raise ValueError("Control AD and drift-phase F1 must remain N/A")
        result["ad_status"] = "not_applicable"
        return result
    episode = episodes[0]
    horizon = episode["valid_adaptation_end"] - episode["drift_start"]
    start = episode["drift_end"] + 1
    end = config["evaluation_end_window"]
    if start > end or not np.isfinite(row["f1_post_drift"]):
        raise ValueError("Missing common post-drift metric or empty common interval")
    if pd.isna(stored) or not 0 <= stored <= horizon:
        raise ValueError("Invalid adaptation delay")
    if missed and stored != horizon:
        raise ValueError("Missed adaptation must have the V1 censor horizon")
    result.update(
        ad_status="right_censored" if missed else "observed",
        ad_observed=np.nan if missed else stored,
        censor_horizon_windows=horizon,
        common_interval_start=start,
        common_interval_end=end,
        common_interval_windows=end - start + 1,
        f1_common_post_drift=row["f1_post_drift"],
    )
    return result


def paired_effects(frame: pd.DataFrame) -> pd.DataFrame:
    records = []
    for (scenario, magnitude), group in frame.groupby(["scenario_id", "drift_magnitude"]):
        proposed = group[group.method == "proposed"].set_index("seed")
        for baseline in BASELINES:
            other = group[group.method == baseline].set_index("seed")
            if not proposed.index.is_unique or not other.index.is_unique:
                raise ValueError("Duplicate paired seed")
            if set(proposed.index) != set(other.index):
                raise ValueError("Paired seed sets differ")
            for seed in sorted(proposed.index):
                a, b = proposed.loc[seed], other.loc[seed]
                if a.stream_sha256 != b.stream_sha256:
                    raise ValueError("Cannot pair methods with different streams")
                for metric, (unit, direction) in EFFECT_METRICS.items():
                    av, bv = a[metric], b[metric]
                    reason = ""
                    if metric == "ad_observed" and (
                        a.ad_status != "observed" or b.ad_status != "observed"
                    ):
                        reason = f"both_observed_required:{a.ad_status}/{b.ad_status}"
                    elif metric == "f1_common_post_drift" and not a.episode_count:
                        reason = "no_ground_truth_drift_episode"
                    elif metric == "false_adaptation_rate" and (
                        not a.far_denominator_windows or not b.far_denominator_windows
                    ):
                        reason = "no_invalid_window_exposure"
                    elif pd.isna(av) or pd.isna(bv):
                        reason = "missing_metric"
                    records.append(
                        {
                            "scenario_id": scenario,
                            "seed": seed,
                            "drift_magnitude": magnitude,
                            "comparator": baseline,
                            "metric": metric,
                            "unit": unit,
                            "favorable_direction": direction,
                            "proposed_value": av,
                            "comparator_value": bv,
                            "eligible": not reason,
                            "exclusion_reason": reason,
                            "difference": np.nan if reason else av - bv,
                            "stream_sha256": a.stream_sha256,
                        }
                    )
    return pd.DataFrame(records)


def effect_summary(effects: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for keys, group in effects.groupby(["scenario_id", "comparator", "metric"], sort=True):
        values = group.loc[group.eligible, "difference"].to_numpy(dtype=float)
        rows.append(
            {
                "scenario_id": keys[0],
                "comparator": keys[1],
                "metric": keys[2],
                "n_total_pairs": len(group),
                "n_excluded": int((~group.eligible).sum()),
                **sample_summary(values),
                **exact_paired_bootstrap(values),
                "positive_pairs": int((values > 0).sum()),
                "negative_pairs": int((values < 0).sum()),
                "zero_pairs": int((values == 0).sum()),
                "unit": group.unit.iloc[0],
            }
        )
    return pd.DataFrame(rows)


def method_summary(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (scenario, method), group in frame.groupby(["scenario_id", "method"], sort=True):
        row = {
            "scenario_id": scenario,
            "method": method,
            "n_runs": len(group),
            "episodes": int(group.episode_count.sum()),
            "detected_episodes": int(group.detected_episode_count.sum()),
            "missed_episodes": int(group.missed_adaptations.sum()),
            "far_denominator_windows_per_run": int(group.far_denominator_windows.iloc[0]),
            "censor_horizon_windows": group.censor_horizon_windows.iloc[0],
        }
        for metric in SUMMARY_METRICS:
            row.update(
                {f"{metric}_{key}": value for key, value in sample_summary(group[metric]).items()}
            )
        rows.append(row)
    return pd.DataFrame(rows)


def static_drift_effects(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    control = frame[(frame.method == "static") & (frame.scenario_id == "BGL_TEST_S6")].set_index(
        "seed"
    )
    rows = []
    for row in frame[(frame.method == "static") & (frame.episode_count > 0)].itertuples():
        rows.append(
            {
                "scenario_id": row.scenario_id,
                "seed": row.seed,
                "static_drift_f1": row.f1,
                "static_control_f1": control.loc[row.seed, "f1"],
                "difference": row.f1 - control.loc[row.seed, "f1"],
                "comparison": "static_drift_minus_static_S6_same_seed_different_stream",
            }
        )
    effects = pd.DataFrame(rows)
    summaries = []
    for scenario, group in effects.groupby("scenario_id"):
        values = group.difference.to_numpy()
        summaries.append(
            {"scenario_id": scenario, **sample_summary(values), **exact_paired_bootstrap(values)}
        )
    return effects, pd.DataFrame(summaries)


class Inputs:
    def __init__(self, root: Path, audit: Path):
        self.root, self.audit = root, audit
        self.hashes: dict[str, str] = {}
        baseline_meta = json.loads((root / "docs/baseline_snapshot.json").read_text())
        if self.sha(root / "docs/baseline_inventory.csv") != baseline_meta["inventory_sha256"]:
            raise ValueError("Baseline inventory differs from the recorded capture")
        audit_meta = json.loads((root / "docs/d2_02_backup_verification.json").read_text())
        if self.sha(audit / "audit_backup_inventory.csv") != audit_meta["manifest_sha256"]:
            raise ValueError("D2-02 inventory differs from its verified backup record")
        self.baseline = pd.read_csv(root / "docs/baseline_inventory.csv").set_index("relative_path")
        self.audit_inventory = pd.read_csv(audit / "audit_backup_inventory.csv").set_index(
            "relative_path"
        )
        for name in [
            "audit_outcome.json",
            "run_artifact_audit.csv",
            "reproduction_comparison.json",
        ]:
            if self.sha(audit / name) != self.audit_inventory.loc[name, "source_sha256"]:
                raise ValueError(f"D2-02 evidence changed: {name}")

    def sha(self, path: Path) -> str:
        key = str(path.resolve())
        if key not in self.hashes:
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            self.hashes[key] = digest.hexdigest()
        return self.hashes[key]

    def historical_json(self, relative: str) -> dict[str, Any]:
        path = self.root / relative
        if self.sha(path) != self.baseline.loc[relative, "sha256"]:
            raise ValueError(f"Historical input changed since D2-01: {relative}")
        return json.loads(path.read_text(encoding="utf-8"))


def load_per_seed(inputs: Inputs) -> pd.DataFrame:
    primary = inputs.root / "artifacts/bgl/test_primary_fixed/results_raw.csv"
    if inputs.sha(primary) != PRIMARY_SHA256:
        raise ValueError("Primary CSV differs from the audited V1 input")
    frame = pd.read_csv(primary)
    validate_primary(frame)
    audited = pd.read_csv(inputs.audit / "run_artifact_audit.csv")
    audited = audited[audited.dataset == "test_primary_fixed"].set_index(
        ["scenario_id", "seed", "method"]
    )
    rows = []
    for _, row in frame.sort_values(["scenario_id", "method", "seed"]).iterrows():
        evidence = audited.loc[(row.scenario_id, row.seed, row.method)]
        source = str(evidence.source)
        truth_path = f"{source}/ground_truth.json"
        truth = inputs.historical_json(truth_path)
        metrics_path = f"{source}/metrics.json"
        metrics = inputs.historical_json(metrics_path)
        for metric, value in metrics.items():
            if value is None and pd.isna(row[metric]):
                continue
            if value is None or not np.isclose(row[metric], value, rtol=0, atol=1e-12):
                raise ValueError(f"Source metric differs: {source}/{metric}")
        if truth["stream_sha256"] != evidence.stream_sha256:
            raise ValueError("Ground-truth hash differs from audited stream hash")
        rows.append(
            {
                **row.to_dict(),
                **derive_protocol_fields(row, truth),
                "stream_sha256": truth["stream_sha256"],
                "source_run": source,
                "source_metrics_path": metrics_path,
                "ground_truth_path": truth_path,
                "source_metrics_sha256": inputs.sha(inputs.root / metrics_path),
                "ground_truth_sha256": inputs.sha(inputs.root / truth_path),
                "primary_csv_path": primary.relative_to(inputs.root).as_posix(),
            }
        )
    return pd.DataFrame(rows)


def validate_common_intervals(frame: pd.DataFrame, inputs: Inputs) -> pd.DataFrame:
    rows = []
    for row in frame.itertuples():
        record = {
            "scenario_id": row.scenario_id,
            "seed": row.seed,
            "method": row.method,
            "common_interval_start": row.common_interval_start,
            "common_interval_end": row.common_interval_end,
            "stored_common_f1": row.f1_common_post_drift,
            "recomputed_common_f1": np.nan,
            "prediction_source": "",
            "prediction_path": "",
            "status": "not_applicable",
        }
        if not row.episode_count:
            rows.append(record)
            continue
        run_id = f"{row.scenario_id}_seed{row.seed}_mag{row.drift_magnitude:.2f}_{row.method}"
        path = inputs.root / row.source_run / "predictions.parquet"
        provenance = "historical_primary"
        if not path.exists() and row.seed == 1101 and row.method == "proposed":
            diagnostic = (
                "test_diagnostics_frequency_fixed_seed1101"
                if row.scenario_id.endswith(("S1", "S2"))
                else "test_diagnostics_seed1101"
            )
            path = (
                inputs.root / "artifacts/bgl" / diagnostic / "runs" / run_id / "predictions.parquet"
            )
            provenance = "historical_diagnostic"
        if not path.exists():
            path = inputs.audit / "reproduction/hashseed_0/runs" / run_id / "predictions.parquet"
            provenance = "verified_reproduction_not_historical"
        if not path.exists():
            record["status"] = "raw_metric_only_no_detailed_predictions"
            rows.append(record)
            continue
        actual = inputs.sha(path)
        if provenance == "verified_reproduction_not_historical":
            expected = inputs.audit_inventory.loc[
                path.relative_to(inputs.audit).as_posix(), "source_sha256"
            ]
        else:
            expected = inputs.baseline.loc[path.relative_to(inputs.root).as_posix(), "sha256"]
        if actual != expected:
            raise ValueError("Detailed prediction input changed since the audited snapshot")
        predictions = pd.read_parquet(path, columns=["window_id", "anomaly_label", "prediction"])
        subset = predictions[
            predictions.window_id.between(row.common_interval_start, row.common_interval_end)
        ]
        if subset.window_id.nunique() != row.common_interval_windows:
            raise ValueError("Detailed prediction common-interval coverage differs")
        tp = int(((subset.anomaly_label == 1) & (subset.prediction == 1)).sum())
        fp = int(((subset.anomaly_label == 0) & (subset.prediction == 1)).sum())
        fn = int(((subset.anomaly_label == 1) & (subset.prediction == 0)).sum())
        denominator = 2 * tp + fp + fn
        score = 2 * tp / denominator if denominator else 0.0
        if not np.isclose(score, row.f1_common_post_drift, rtol=0, atol=1e-12):
            raise ValueError("Common fixed-interval F1 differs from stored primary metric")
        record.update(
            status="recomputed_matches",
            recomputed_common_f1=score,
            prediction_source=provenance,
            prediction_path=path.relative_to(inputs.root).as_posix(),
        )
        rows.append(record)
    return pd.DataFrame(rows)


def build_figures(
    summary: pd.DataFrame, effects: pd.DataFrame, per_seed: pd.DataFrame, folder: Path
) -> list[Path]:
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    from matplotlib.lines import Line2D

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    outputs = []

    def save(figure: Any, name: str) -> None:
        for extension in ["png", "pdf"]:
            path = folder / f"statistics_{name}.{extension}"
            metadata = (
                {"Software": "adaptive-lad statistics v1"}
                if extension == "png"
                else {
                    "Creator": "adaptive-lad statistics v1",
                    "CreationDate": None,
                    "ModDate": None,
                }
            )
            figure.savefig(path, dpi=200, bbox_inches="tight", metadata=metadata)
            outputs.append(path)
        plt.close(figure)

    selected = effects[effects.metric == "f1"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.8), sharex=True, sharey=True)
    bound = max(abs(selected.ci95_low.min()), abs(selected.ci95_high.max())) + 0.06
    for ax, comparator in zip(axes, BASELINES, strict=True):
        group = selected[selected.comparator == comparator].sort_values("scenario_id")
        y = np.arange(len(group))
        ax.axvline(0, color="#777777", lw=1, ls="--")
        ax.errorbar(
            group["mean"],
            y,
            xerr=np.vstack([group["mean"] - group.ci95_low, group.ci95_high - group["mean"]]),
            fmt="o",
            capsize=3,
            color=COLORS["proposed"],
            markersize=5,
        )
        ax.set_yticks(y, [s.rsplit("_", 1)[-1] for s in group.scenario_id])
        ax.set_title(f"Proposed minus {comparator}")
        ax.set_xlabel("Paired overall-F1 difference")
        ax.set_xlim(-bound, bound)
        ax.grid(axis="x", alpha=0.2)
    axes[0].invert_yaxis()
    fig.suptitle("Overall F1 effects within each scenario", fontsize=14)
    fig.text(
        0.5,
        0.015,
        "5 paired seeds/scenario; 95% exhaustive paired-seed percentile bootstrap "
        "(3,125 resamples). Exploratory intervals.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.055, 1, 0.94))
    save(fig, "paired_f1")

    indexed = summary.set_index(["scenario_id", "method"])
    scenarios = [f"BGL_TEST_S{s}" for s in range(1, 7)]
    fig, ax = plt.subplots(figsize=(12, 5.4))
    x = np.arange(6)
    for i, method in enumerate(METHODS):
        points = [indexed.loc[(s, method)] for s in scenarios]
        positions = x + (i - 1.5) * 0.19
        ax.bar(
            positions,
            [p.adaptation_count_mean for p in points],
            width=0.18,
            yerr=[p.adaptation_count_sample_sd for p in points],
            capsize=2,
            color=COLORS[method],
            alpha=0.8,
            label=method,
        )
        for position, scenario in zip(positions, scenarios, strict=True):
            values = per_seed[
                (per_seed.scenario_id == scenario) & (per_seed.method == method)
            ].sort_values("seed")
            ax.scatter(
                position + np.linspace(-0.045, 0.045, len(values)),
                values.adaptation_count,
                s=10,
                c="#222222",
                zorder=3,
            )
    ax.set_xticks(x, [f"S{s}" for s in range(1, 7)])
    ax.set_ylabel("Adaptation requests per run")
    ax.set_ylim(-0.25, 15.5)
    ax.set_title("Update cost by policy and scenario")
    ax.legend(ncols=4, loc="upper center", bbox_to_anchor=(0.5, -0.08))
    ax.grid(axis="y", alpha=0.2)
    fig.text(
        0.5,
        0.01,
        "Bars: mean +/- sample SD; dots: all 5 seeds. "
        "V1 counts decision requests, including any skipped update.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    save(fig, "update_counts")

    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2))
    markers = {"static": "^", "periodic": "D", "naive": "s", "proposed": "o"}
    normalizer = Normalize(vmin=0, vmax=0.21)
    cmap = plt.get_cmap("viridis")
    for s, ax in enumerate(axes.flat, start=1):
        for method in METHODS:
            row = indexed.loc[(f"BGL_TEST_S{s}", method)]
            censored = method == "static"
            delay = row.censor_horizon_windows if censored else row.ad_observed_mean
            ax.errorbar(
                delay,
                row.f1_mean,
                xerr=0 if censored else row.ad_observed_sample_sd,
                yerr=row.f1_sample_sd,
                color="#777777",
                capsize=2,
                alpha=0.7,
                fmt="none",
            )
            ax.scatter(
                delay,
                row.f1_mean,
                marker=markers[method],
                s=90,
                facecolors="white"
                if censored
                else cmap(normalizer(row.false_adaptation_rate_mean)),
                edgecolors="#333333",
                zorder=4,
            )
        horizon = indexed.loc[(f"BGL_TEST_S{s}", "static"), "censor_horizon_windows"]
        ax.set_xlim(-0.7, horizon + 1.5)
        ax.set_ylim(0, 1.18)
        ax.set_title(f"S{s}; static misses 5/5 episodes")
        ax.set_xlabel("Observed mean AD / triangle: censor horizon (windows)")
        ax.set_ylabel("Overall F1, mean +/- sample SD")
        ax.grid(alpha=0.2)
    handles = [
        Line2D(
            [],
            [],
            marker=markers[m],
            color="none",
            markeredgecolor="#333333",
            markerfacecolor="white" if m == "static" else "#777777",
            markersize=7,
            label=m + (" (censored)" if m == "static" else ""),
        )
        for m in METHODS
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.48, 0.955), ncols=4)
    cax = fig.add_axes((0.925, 0.23, 0.018, 0.53))
    fig.colorbar(
        plt.cm.ScalarMappable(norm=normalizer, cmap=cmap),
        cax=cax,
        label="Mean FAR (observed methods)",
    )
    fig.suptitle("Detection quality, latency and false-adaptation trade-off", fontsize=14)
    fig.text(
        0.48,
        0.015,
        "5 seeds/scenario. Static triangles are right-censored horizons, "
        "not observed delays. S5/S6 AD is N/A.",
        ha="center",
        fontsize=9,
    )
    fig.subplots_adjust(left=0.07, right=0.88, bottom=0.11, top=0.86, hspace=0.39, wspace=0.24)
    save(fig, "tradeoff")

    fig, axes = plt.subplots(2, 2, figsize=(13, 8.7))
    interval_metrics = [
        ("f1", "Overall: 190-259", "#666666"),
        ("f1_common_post_drift", "Fixed post-drift interval", "#0076a8"),
        ("f1_post_adaptation", "Post-update: policy-specific interval", "#d68400"),
    ]
    for s, ax in enumerate(axes.flat, start=1):
        scenario = f"BGL_TEST_S{s}"
        for j, (metric, _, color) in enumerate(interval_metrics):
            for i, method in enumerate(METHODS):
                row = indexed.loc[(scenario, method)]
                value = row[f"{metric}_mean"]
                position = i + (j - 1) * 0.24
                if pd.isna(value):
                    ax.text(
                        position, 0.02, "N/A", ha="center", va="bottom", rotation=90, fontsize=8
                    )
                else:
                    ax.bar(
                        position,
                        value,
                        width=0.22,
                        yerr=row[f"{metric}_sample_sd"],
                        capsize=2,
                        color=color,
                    )
        interval = per_seed[per_seed.scenario_id == scenario].iloc[0]
        ax.set_title(
            f"S{s}: common interval "
            f"{int(interval.common_interval_start)}-{int(interval.common_interval_end)}"
        )
        ax.set_xticks(range(4), METHODS)
        ax.set_ylim(0, 1.18)
        ax.set_ylabel("F1, mean +/- sample SD")
        ax.grid(axis="y", alpha=0.2)
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=color, label=label)
        for _, label, color in interval_metrics
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.95), ncols=3)
    fig.suptitle("Separate timing exposure from recovery after an update", fontsize=14)
    fig.text(
        0.5,
        0.015,
        "n=5 for finite cells. Post-update intervals differ by policy; "
        "fixed intervals include latency and recovery. SD bars may exceed [0,1].",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.055, 1, 0.89))
    save(fig, "common_interval")
    return outputs


def number(value: Any, decimals: int = 3) -> str:
    return "N/A" if pd.isna(value) else f"{value:.{decimals}f}"


def markdown_table(headers: list[str], rows: list[list[Any]]) -> str:
    return "\n".join(
        [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
            *["| " + " | ".join(str(v) for v in row) + " |" for row in rows],
        ]
    )


def build_report(
    per_seed: pd.DataFrame,
    summary: pd.DataFrame,
    effects: pd.DataFrame,
    rq1: pd.DataFrame,
    coverage: pd.DataFrame,
    sensitivity: pd.Series,
    session_id: str,
) -> str:
    indexed = summary.set_index(["scenario_id", "method"])
    overview = []
    for s in range(1, 7):
        scenario = f"BGL_TEST_S{s}"
        proposed = indexed.loc[(scenario, "proposed")]
        static = indexed.loc[(scenario, "static")]
        overview.append(
            [
                f"S{s}",
                number(static.f1_mean),
                f"{number(proposed.f1_mean)} +/- {number(proposed.f1_sample_sd)}",
                f"{number(proposed.f1_post_adaptation_mean)} +/- "
                f"{number(proposed.f1_post_adaptation_sample_sd)}"
                if proposed.f1_post_adaptation_n
                else "N/A",
                number(proposed.ad_observed_mean, 1),
                f"{int(proposed.detected_episodes)}/{int(proposed.episodes)}"
                if proposed.episodes
                else "N/A",
                number(proposed.false_adaptation_rate_mean),
                number(proposed.adaptation_count_mean, 1),
            ]
        )
    paired_rows = []
    for s in range(1, 7):
        for baseline in BASELINES:
            row = effects[
                (effects.scenario_id == f"BGL_TEST_S{s}")
                & (effects.comparator == baseline)
                & (effects.metric == "f1")
            ].iloc[0]
            paired_rows.append(
                [
                    f"S{s}",
                    baseline,
                    number(row["mean"]),
                    f"[{number(row.ci95_low)}, {number(row.ci95_high)}]",
                    f"{number(row['min'])} / {number(row['max'])}",
                    f"{int(row.positive_pairs)}/{int(row.negative_pairs)}/{int(row.zero_pairs)}",
                ]
            )
    delay_rows = []
    common_rows = []
    for s in range(1, 5):
        scenario = f"BGL_TEST_S{s}"
        for method in METHODS:
            row = indexed.loc[(scenario, method)]
            interval = per_seed[
                (per_seed.scenario_id == scenario) & (per_seed.method == method)
            ].iloc[0]
            delay_rows.append(
                [
                    f"S{s}",
                    method,
                    f"{int(row.detected_episodes)}/5",
                    int(row.missed_episodes),
                    number(row.ad_observed_mean, 1),
                    int(row.ad_observed_n),
                    int(row.censor_horizon_windows),
                    f"{number(row.ad_observed_min, 1)} / {number(row.ad_observed_max, 1)}",
                ]
            )
            common_rows.append(
                [
                    f"S{s}",
                    method,
                    f"{int(interval.common_interval_start)}-{int(interval.common_interval_end)}",
                    number(row.f1_mean),
                    number(row.f1_common_post_drift_mean),
                    number(row.f1_post_adaptation_mean),
                    int(row.f1_post_adaptation_n),
                ]
            )
    far_rows = []
    for s in range(1, 7):
        for method in METHODS:
            group = per_seed[
                (per_seed.scenario_id == f"BGL_TEST_S{s}") & (per_seed.method == method)
            ]
            far_rows.append(
                [
                    f"S{s}",
                    method,
                    int(group.far_denominator_windows.iloc[0]),
                    number(group.false_adaptation_count.mean(), 1),
                    number(group.false_adaptation_rate.mean(), 6),
                    number(group.adaptation_count.mean(), 1),
                ]
            )
    rq1_rows = [
        [
            row.scenario_id.rsplit("_", 1)[-1],
            number(row.mean),
            f"[{number(row.ci95_low)}, {number(row.ci95_high)}]",
            f"{number(row.min)} / {number(row.max)}",
        ]
        for row in rq1.itertuples(index=False)
    ]
    n_recomputed = int((coverage.status == "recomputed_matches").sum())
    ad_static = effects[(effects.comparator == "static") & (effects.metric == "ad_observed")]
    assert ad_static.n.sum() == 0
    context = {
        "session_id": session_id,
        "git_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "overview_table": markdown_table(
            [
                "Scenario",
                "Static F1 mean",
                "Proposed F1 mean +/- SD",
                "Proposed post-update F1 +/- SD",
                "Observed AD mean",
                "Detected episodes",
                "FAR mean",
                "Updates mean",
            ],
            overview,
        ),
        "primary_sha256": PRIMARY_SHA256,
        "rq1_table": markdown_table(
            ["Scenario", "Mean F1 difference vs S6", "Exploratory 95% interval", "Min / max"],
            rq1_rows,
        ),
        "paired_table": markdown_table(
            [
                "Scenario",
                "Comparator",
                "Overall F1 mean difference",
                "Exploratory 95% interval",
                "Min / max",
                "+ / - / 0 seeds",
            ],
            paired_rows,
        ),
        "delay_table": markdown_table(
            [
                "Scenario",
                "Method",
                "Detected",
                "Missed",
                "Observed AD mean",
                "Observed n",
                "Censor horizon",
                "Observed min / max",
            ],
            delay_rows,
        ),
        "common_table": markdown_table(
            [
                "Scenario",
                "Method",
                "Fixed interval",
                "Overall F1",
                "Fixed-interval F1",
                "Post-update F1",
                "Post-update n",
            ],
            common_rows,
        ),
        "n_recomputed": n_recomputed,
        "far_table": markdown_table(
            [
                "Scenario",
                "Method",
                "Invalid windows/run",
                "Mean false actions",
                "Mean FAR",
                "Mean update requests",
            ],
            far_rows,
        ),
        "sensitivity_updates": int(sensitivity.adaptation_count),
        "sensitivity_ad": number(sensitivity.adaptation_delay, 1),
        "sensitivity_far": number(sensitivity.false_adaptation_rate),
    }
    template_path = Path(__file__).with_name("templates") / "statistical_analysis_report_v1.md"
    return template_path.read_text(encoding="utf-8").format_map(context)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-dir", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--reports-root", type=Path, default=ROOT / "reports")
    parser.add_argument("--overwrite-derived", action="store_true")
    args = parser.parse_args()
    audit, run_dir, reports = (
        args.audit_dir.resolve(),
        args.run_dir.resolve(),
        args.reports_root.resolve(),
    )
    table_names = [
        "per_seed_results",
        "scenario_method_summary",
        "paired_effects",
        "paired_effect_summary",
        "static_drift_effects",
        "static_drift_effect_summary",
        "common_interval_validation",
    ]
    table_paths = [reports / "tables" / f"{name}.csv" for name in table_names]
    figure_paths = [
        reports / "figures" / f"statistics_{name}.{ext}"
        for name in ["paired_f1", "update_counts", "tradeoff", "common_interval"]
        for ext in ["png", "pdf"]
    ]
    report_path = reports / "statistical_analysis.md"
    if run_dir.exists():
        raise FileExistsError("Use a fresh run directory to preserve analysis provenance")
    if not args.overwrite_derived and any(
        p.exists() for p in [*table_paths, *figure_paths, report_path]
    ):
        raise FileExistsError(
            "Derived output exists; use a new reports root or --overwrite-derived"
        )
    outcome = json.loads((audit / "audit_outcome.json").read_text(encoding="utf-8"))
    reproduction = json.loads((audit / "reproduction_comparison.json").read_text(encoding="utf-8"))
    if not outcome["quality_gates_all_exit_zero"] or reproduction["status"] != "PASS":
        raise ValueError("D2-02 prerequisites are not satisfied")
    inputs = Inputs(ROOT, audit)
    started = datetime.now(timezone(timedelta(hours=7))).isoformat()
    inputs.sha(ROOT / "docs/statistical_analysis_protocol_v1.md")
    template_path = Path(__file__).with_name("templates") / "statistical_analysis_report_v1.md"
    inputs.sha(template_path)
    per_seed = load_per_seed(inputs)
    summary = method_summary(per_seed)
    pairs = paired_effects(per_seed)
    effects = effect_summary(pairs)
    drift_pairs, drift_summary = static_drift_effects(per_seed)
    coverage = validate_common_intervals(per_seed, inputs)
    sensitivity_path = ROOT / "artifacts/bgl/test_sensitivity_fixed_seed1101/results_raw.csv"
    inputs.sha(sensitivity_path)
    sensitivity = (
        pd.read_csv(sensitivity_path)
        .query("scenario_id == 'BGL_TEST_S2' and method == 'proposed' and drift_magnitude == 0.4")
        .iloc[0]
    )
    for name in [
        "configs/experiments/frozen_test_v1.yaml",
        "src/adaptive_lad/evaluation/metrics.py",
        "uv.lock",
        "pyproject.toml",
    ]:
        if inputs.sha(ROOT / name) != inputs.baseline.loc[name, "sha256"]:
            raise ValueError(f"Protected primary dependency changed: {name}")
    run_dir.mkdir(parents=True)
    for folder in [reports / "tables", reports / "figures"]:
        folder.mkdir(parents=True, exist_ok=True)
    frames = [per_seed, summary, pairs, effects, drift_pairs, drift_summary, coverage]
    for path, data in zip(table_paths, frames, strict=True):
        data.to_csv(path, index=False, float_format="%.17g")
    figures = build_figures(summary, effects, per_seed, reports / "figures")
    report_path.write_text(
        build_report(
            per_seed, summary, effects, drift_summary, coverage, sensitivity, run_dir.name
        ),
        encoding="utf-8",
    )
    outputs = [*table_paths, *figures, report_path]
    for path in outputs:
        target = run_dir / "outputs" / path.relative_to(reports)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    shutil.copy2(__file__, run_dir / "build_statistical_analysis.py")
    (run_dir / "templates").mkdir()
    shutil.copy2(template_path, run_dir / "templates" / template_path.name)
    shutil.copy2(
        ROOT / "docs/statistical_analysis_protocol_v1.md",
        run_dir / "statistical_analysis_protocol_v1.md",
    )
    manifest = {
        "started_at_bangkok": started,
        "completed_at_bangkok": datetime.now(timezone(timedelta(hours=7))).isoformat(),
        "analysis_kind": "post-primary supplementary; exploratory uncertainty",
        "command": [sys.executable, *sys.argv],
        "source_audit": str(audit),
        "reports_root": str(reports),
        "baseline_commit": outcome.get(
            "baseline_commit",
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        ),
        "script_sha256": inputs.sha(Path(__file__)),
        "python": sys.version,
        "packages": {
            p: importlib.metadata.version(p) for p in ["numpy", "pandas", "matplotlib", "pyarrow"]
        },
        "bootstrap": {
            "unit": "paired seed within scenario",
            "resampling": "exhaustive n^n",
            "quantile": "inverted_cdf",
            "confidence": 0.95,
            "rng_seed": None,
        },
        "primary_runs": len(per_seed),
        "paired_effect_rows": len(pairs),
        "eligible_effect_rows": int(pairs.eligible.sum()),
        "effect_summary_rows": len(effects),
        "common_interval_validation": coverage.status.value_counts().to_dict(),
        "historical_checkpoint_identity_verified": False,
        "input_hashes": inputs.hashes.copy(),
        "output_hashes": {str(p.relative_to(reports)): inputs.sha(p) for p in outputs},
    }
    (run_dir / "statistical_analysis_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "run_dir": str(run_dir),
                "primary_runs": len(per_seed),
                "effect_rows": len(pairs),
                "eligible_effect_rows": int(pairs.eligible.sum()),
                "outputs": len(outputs),
                "common_interval_validation": manifest["common_interval_validation"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
