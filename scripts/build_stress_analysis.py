"""Recompute D2-05 minimum results, candidate eligibility and recovery diagnostics."""

from __future__ import annotations

import argparse
import itertools
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from adaptive_lad.adaptation.selection import select_adaptation_candidates
from adaptive_lad.evaluation.metrics import evaluate_run
from adaptive_lad.io import sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]
SEEDS = [1101, 1202, 1303]
CASES = ["S5", "S7", "S8", "S6"]
METHODS = ["static", "periodic", "naive", "proposed"]
ENDS = {"S5": 224, "S7": 229, "S8": 239, "S6": 239}


def stats(values):
    x = pd.Series(values, dtype=float).dropna()
    result = dict(
        n=len(x),
        mean=x.mean(),
        sample_sd=x.std(ddof=1),
        min=x.min(),
        max=x.max(),
        ci95_low=np.nan,
        ci95_high=np.nan,
    )
    if len(x) >= 2:
        indices = np.array(list(itertools.product(range(len(x)), repeat=len(x))))
        means = x.to_numpy()[indices].mean(axis=1)
        result["ci95_low"], result["ci95_high"] = np.quantile(
            means, [0.025, 0.975], method="inverted_cdf"
        )
    return result


def confusion(frame):
    y = frame.anomaly_label.to_numpy(dtype=int)
    p = frame.prediction.to_numpy(dtype=int)
    tp = int(((y == 1) & (p == 1)).sum())
    fp = int(((y == 0) & (p == 1)).sum())
    fn = int(((y == 1) & (p == 0)).sum())
    tn = int(((y == 0) & (p == 0)).sum())
    return dict(
        events=len(frame),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        precision=tp / (tp + fp) if tp + fp else 0.0,
        recall=tp / (tp + fn) if tp + fn else 0.0,
        normal_fpr=fp / (fp + tn) if fp + tn else np.nan,
        anomaly_fraction=(tp + fn) / len(frame) if len(frame) else np.nan,
    )


def close(actual, expected, name):
    if not np.isclose(actual, expected, rtol=0, atol=1e-12, equal_nan=True):
        raise ValueError(f"Recomputation differs: {name}: {actual} != {expected}")


def load(session):
    validation = session / "validation" / "seed101"
    smoke = pd.read_csv(validation / "results_raw.csv")
    expected_smoke = set(itertools.product(["S7", "S8", "S6"], [101], METHODS))
    if (
        json.loads((validation / "completion.json").read_text())["runs"] != 12
        or len(smoke) != 12
        or set(smoke[["case", "seed", "method"]].itertuples(index=False, name=None))
        != expected_smoke
    ):
        raise ValueError("Incomplete validation smoke matrix")
    for done in validation.glob("scenarios/*/completion.json"):
        for name, expected in json.loads(done.read_text())["output_hashes"].items():
            if sha256_file(validation / name) != expected:
                raise ValueError("Validation artifact changed")
    frames = []
    for seed in SEEDS:
        worker = session / "test" / f"seed{seed}"
        if json.loads((worker / "completion.json").read_text())["runs"] != 16:
            raise ValueError("Incomplete worker")
        frames.append(pd.read_csv(worker / "results_raw.csv"))
        for done in worker.glob("scenarios/*/completion.json"):
            for name, expected in json.loads(done.read_text())["output_hashes"].items():
                if sha256_file(worker / name) != expected:
                    raise ValueError(f"Artifact changed: {name}")
    raw = pd.concat(frames, ignore_index=True)
    keys = ["case", "seed", "method"]
    expected = set(itertools.product(CASES, SEEDS, METHODS))
    if (
        len(raw) != 48
        or raw.duplicated(keys).any()
        or set(raw[keys].itertuples(index=False, name=None)) != expected
    ):
        raise ValueError("Incomplete/duplicated 48-run minimum matrix")
    pairing = raw.groupby(["case", "seed"]).agg(
        streams=("stream_sha256", "nunique"),
        checkpoints=("initial_fingerprint", "nunique"),
        methods=("method", "nunique"),
    )
    if not ((pairing.streams == 1) & (pairing.checkpoints == 1) & (pairing.methods == 4)).all():
        raise ValueError("Stream/checkpoint pairing failed")
    controls = raw[raw.case.isin(["S5", "S6"])]
    if len(controls) != 24 or not controls.control_matches_primary.eq(True).all():
        raise ValueError("Control comparisons failed")
    return raw


def recompute(raw):
    records, phases, windows, action_rows = [], [], [], []
    requests_checked = 0
    candidates_checked = 0
    for row in raw.itertuples(index=False):
        folder = ROOT / row.source_run
        pred = pd.read_parquet(folder / "predictions.parquet")
        actions = pd.read_parquet(folder / "adaptation_events.parquet")
        candidates = pd.read_parquet(folder / "candidate_audit.parquet")
        truth = json.loads((folder / "ground_truth.json").read_text())
        manifest = json.loads((folder / "run_manifest.json").read_text())
        coverage = pred.groupby("window_id").size()
        if set(coverage.index) != set(range(190, 260)) or not coverage.eq(10000).all():
            raise ValueError("Incomplete event/window evaluation coverage")
        scenario = manifest["scenario"]
        if row.case != "S6" and (
            scenario["start_window"] != 220 or scenario["end_window"] != ENDS[row.case]
        ):
            raise ValueError("Recovery interval differs from sealed scenario")
        if truth["requires_adaptation"] or truth["episodes"]:
            raise ValueError("Changed adaptation target")
        actual = evaluate_run(pred, actions, truth, evaluation_windows=list(range(190, 260)))
        for name, value in actual.items():
            close(np.nan if value is None else value, getattr(row, name), name)
        close(row.false_adaptation_rate, row.adaptation_count / 70, "FAR exposure")
        if not pd.isna(row.adaptation_delay) or row.missed_adaptations:
            raise ValueError("Negative-target AD must be N/A, no missed true episodes")
        if pred.event_uid.duplicated().any():
            raise ValueError("Duplicate prediction UIDs")
        labels = pred.set_index("event_uid")
        if len(candidates):
            if not np.array_equal(
                labels.loc[candidates.event_uid, "anomaly_label"].to_numpy(),
                candidates.anomaly_label_offline.to_numpy(),
            ):
                raise ValueError("Offline label join mismatch")
            if not np.array_equal(
                labels.loc[candidates.event_uid, "prediction"].to_numpy(),
                candidates._prediction.to_numpy(),
            ):
                raise ValueError("Buffered prediction mismatch")
            if not (
                candidates.window_id.le(candidates.decision_window_id)
                & candidates.window_id.ge(candidates.decision_window_id - 2)
            ).all():
                raise ValueError("Noncausal adaptation buffer")
            if not np.array_equal(candidates._prediction, candidates._normalized_anomaly_score):
                raise ValueError("DeepLog binary score calibration differs")
        count = 0
        for window_id, group in candidates.groupby("decision_window_id", sort=True):
            count += 1
            buffered = group.drop(
                columns=["selected", "anomaly_label_offline", "decision_window_id"]
            )
            policy = manifest["policy_config"]
            selection = select_adaptation_candidates(
                buffered,
                maximum_normalized_score=policy["adaptation_maximum_normalized_score"],
                minimum_recurrent_template_windows=policy[
                    "adaptation_minimum_recurrent_template_windows"
                ],
                minimum_recurrent_template_events=policy[
                    "adaptation_minimum_recurrent_template_events"
                ],
            )
            selected = group[group.selected.astype(bool)]
            if selection.events.event_uid.tolist() != selected.event_uid.tolist():
                raise ValueError("Saved selection eligibility differs from V1")
            action = actions[actions.window_id == window_id].iloc[0]
            if not action.decision:
                raise ValueError("Candidate audit without a request")
            for value, name in [
                (len(group), "adaptation_observed_count"),
                (len(selected), "adaptation_selected_count"),
                (len(group) - len(selected), "adaptation_rejected_count"),
                (int(selected.anomaly_label_offline.sum()), "selected_true_anomalies_offline"),
            ]:
                close(value, getattr(action, name), name)
            close(
                action.selected_contamination_rate,
                selected.anomaly_label_offline.mean() if len(selected) else np.nan,
                "Per-action contamination",
            )
            if action.successful_update != bool(len(selected)):
                raise ValueError("Successful update accounting differs")
            action_rows.append(
                {"case": row.case, "seed": row.seed, "method": row.method, **action.to_dict()}
            )
        close(count, row.adaptation_count, "Request audits")
        requests_checked += count
        candidates_checked += len(candidates)
        selected = candidates[candidates.selected.astype(bool)]
        close(len(selected), row.selected_events, "Selected exposure aggregate")
        close(
            selected.anomaly_label_offline.sum(),
            row.selected_true_anomalies_offline,
            "Anomaly exposure aggregate",
        )
        close(
            selected.anomaly_label_offline.mean() if len(selected) else np.nan,
            row.selected_contamination_rate,
            "Per-run contamination",
        )
        close(actions.successful_update.sum(), row.successful_updates, "Successful updates")
        close((actions.action == "skipped_empty_update").sum(), row.skipped_updates, "Skipped")
        item = row._asdict()
        end = ENDS[row.case]
        in_burst = actions.decision & actions.window_id.between(220, end)
        item.update(
            pre_event_requests=int((actions.decision & actions.window_id.lt(220)).sum()),
            event_requests=int(in_burst.sum()) if row.case != "S6" else np.nan,
            recovery_requests=int((actions.decision & actions.window_id.gt(end)).sum()),
            first_burst_request_delay=int(actions.loc[in_burst, "window_id"].min()) - 220
            if in_burst.any() and row.case != "S6"
            else np.nan,
        )
        common = confusion(pred[pred.window_id.between(240, 259)])
        item.update(common_recovery_f1=common["f1"], common_recovery_fpr=common["normal_fpr"])
        for name, lo, hi in [
            ("pre_event", 190, 219),
            ("burst" if row.case != "S6" else "aligned_control", 220, end),
            ("immediate_recovery", end + 1, 259),
            ("common_recovery", 240, 259),
        ]:
            metrics = confusion(pred[pred.window_id.between(lo, hi)])
            phases.append(
                {
                    "case": row.case,
                    "seed": row.seed,
                    "method": row.method,
                    "phase": name,
                    "start_window": lo,
                    "end_window": hi,
                    **metrics,
                }
            )
            if name == "burst":
                item.update(burst_f1=metrics["f1"], burst_recall=metrics["recall"])
        for window_id, group in pred.groupby("window_id", sort=True):
            windows.append(
                {
                    "case": row.case,
                    "seed": row.seed,
                    "method": row.method,
                    "window_id": window_id,
                    **confusion(group),
                }
            )
        records.append(item)
    return (
        pd.DataFrame(records),
        pd.DataFrame(phases),
        pd.DataFrame(windows),
        pd.DataFrame(action_rows),
        dict(
            requests_recomputed=requests_checked, candidate_exposures_recomputed=candidates_checked
        ),
    )


def summarize(raw):
    summaries = []
    for (case, method), group in raw.groupby(["case", "method"]):
        item = dict(
            case=case,
            method=method,
            n_runs=len(group),
            selected_exposures=int(group.selected_events.sum()),
            selected_anomaly_exposures=int(group.selected_true_anomalies_offline.sum()),
        )
        for metric in [
            "f1",
            "common_recovery_f1",
            "common_recovery_fpr",
            "burst_f1",
            "burst_recall",
            "false_adaptation_rate",
            "adaptation_count",
            "successful_updates",
            "skipped_updates",
            "selected_contamination_rate",
            "first_burst_request_delay",
            "recovery_requests",
            "execution_seconds_including_audit",
        ]:
            item.update(
                {
                    f"{metric}_{k}": v
                    for k, v in stats(group[metric]).items()
                    if not k.startswith("ci95")
                }
            )
        summaries.append(item)
    effects = []
    for case, group in raw.groupby("case"):
        reference = group[group.method == "static"].set_index("seed")
        for method in METHODS[1:]:
            candidate = group[group.method == method].set_index("seed").loc[reference.index]
            for metric in [
                "f1",
                "common_recovery_f1",
                "common_recovery_fpr",
                "false_adaptation_rate",
                "successful_updates",
            ]:
                effects.append(
                    dict(
                        case=case,
                        method=method,
                        metric=metric,
                        comparison="method_minus_static",
                        **stats(candidate[metric] - reference[metric]),
                    )
                )
    return pd.DataFrame(summaries), pd.DataFrame(effects)


def figures(summary, windows, actions, folder):
    import matplotlib.pyplot as plt

    outputs = []
    colors = dict(zip(METHODS, ["#555555", "#d68400", "#2985ab", "#008766"], strict=True))

    def save(fig, name):
        for ext in ["png", "pdf"]:
            path = folder / f"stress_v1_{name}.{ext}"
            meta = (
                {"Software": "adaptive-lad stress v1"}
                if ext == "png"
                else {"Creator": "adaptive-lad stress v1", "CreationDate": None, "ModDate": None}
            )
            fig.savefig(path, dpi=180, bbox_inches="tight", metadata=meta)
            outputs.append(path)
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.3))
    for ax, metric, title in zip(
        axes,
        ["f1", "common_recovery_f1"],
        ["Overall F1", "Common recovery F1: windows 240-259"],
        strict=True,
    ):
        for i, method in enumerate(METHODS):
            group = summary[summary.method == method].set_index("case").loc[CASES]
            ax.bar(
                np.arange(4) + (i - 1.5) * 0.2,
                group[f"{metric}_mean"],
                width=0.19,
                yerr=group[f"{metric}_sample_sd"],
                capsize=2,
                label=method,
                color=colors[method],
            )
        ax.set_xticks(range(4), CASES)
        ax.set_ylim(0, 1.1)
        ax.set_title(title)
        ax.set_ylabel("Mean +/- sample SD")
        ax.grid(axis="y", alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=4, loc="lower center", bbox_to_anchor=(0.5, 0.045))
    fig.text(
        0.5,
        0.01,
        "3 paired seeds/case. S5=5, S7=10, S8=20 burst windows; S6 has no burst. Exploratory.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.15, 1, 1))
    save(fig, "quality")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, metric, title in zip(
        axes,
        ["adaptation_count", "selected_contamination_rate"],
        [
            "False requests/run (all requests are false)",
            "Selected contamination (only adapting runs)",
        ],
        strict=True,
    ):
        for i, method in enumerate(METHODS):
            group = summary[summary.method == method].set_index("case").loc[CASES]
            ax.bar(
                np.arange(4) + (i - 1.5) * 0.2,
                group[f"{metric}_mean"],
                width=0.19,
                label=method,
                color=colors[method],
            )
        ax.set_xticks(range(4), CASES)
        ax.set_title(title, fontsize=10)
        ax.grid(axis="y", alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncols=4, loc="lower center", bbox_to_anchor=(0.5, 0.045))
    axes[1].set_ylabel("Mean per-run fraction; no-selection is N/A")
    fig.text(
        0.5,
        0.01,
        "n=3/case/method. FAR = false requests / 70. Counts include skipped-empty requests.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.15, 1, 1))
    save(fig, "safety")
    fig, axes = plt.subplots(3, 4, figsize=(15, 9), sharex=True)
    for col, case in enumerate(CASES):
        for row, (metric, title) in enumerate(
            [("f1", "Window F1"), ("recall", "Anomaly recall"), ("normal_fpr", "Normal FPR")]
        ):
            ax = axes[row, col]
            for method in ["static", "proposed"]:
                group = windows[(windows.case == case) & (windows.method == method)]
                means = group.groupby("window_id")[metric].mean()
                ax.plot(means.index, means, label=method, color=colors[method], lw=1.5)
            if case != "S6":
                ax.axvspan(220, ENDS[case] + 1, color="#777777", alpha=0.13)
            ax.axvline(240, color="#888888", ls=":", lw=1)
            actual = actions[(actions.case == case) & (actions.method == "proposed")]
            for window_id in actual.window_id.unique():
                ax.axvline(window_id, color="#b33b3b", alpha=0.35, lw=0.7)
            if metric != "normal_fpr":
                ax.set_ylim(-0.02, 1.02)
            ax.grid(alpha=0.15)
            if col == 0:
                ax.set_ylabel(title)
            if row == 0:
                ax.set_title(case)
            if row == 2:
                ax.set_xlabel("Event window")
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Long-burst recovery: proposed versus paired static")
    fig.text(
        0.5,
        0.01,
        "Mean of 3 seed-specific metrics/window; gray=burst, dotted=common recovery start; "
        "red=any proposed request window across seeds. Not independent window samples.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    save(fig, "recovery")
    return outputs


def table(headers, rows):
    return "\n".join(
        [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
            *["| " + " | ".join(map(str, row)) + " |" for row in rows],
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    session = parser.parse_args().session.resolve()
    raw, phases, windows, actions, verification = recompute(load(session))
    summary, effects = summarize(raw)
    verification.update(
        test_runs=48,
        paired_groups=12,
        control_comparisons_passed=24,
        validation_runs=12,
        historical_checkpoint_identity_verified=False,
        excluded_extensions=["S9", "S10", "S11"],
    )
    outputs = []
    for name, frame in dict(
        raw_results=raw,
        summary=summary,
        paired_effects=effects,
        phase_metrics=phases,
        window_metrics=windows,
        action_audit=actions,
    ).items():
        path = ROOT / f"reports/tables/stress_v1_{name}.csv"
        frame.to_csv(path, index=False, float_format="%.17g")
        outputs.append(path)
    outputs.extend(figures(summary, windows, actions, ROOT / "reports/figures"))

    def n(value, decimals=3):
        return "N/A" if pd.isna(value) else f"{value:.{decimals}f}"

    overview = []
    for r in summary.sort_values(["case", "method"]).itertuples(index=False):
        overview.append(
            [
                r.case,
                r.method,
                f"{n(r.f1_mean)} +/- {n(r.f1_sample_sd)}",
                n(r.common_recovery_f1_mean),
                n(r.common_recovery_fpr_mean, 6),
                n(r.adaptation_count_mean, 1),
                n(r.successful_updates_mean, 1),
                n(r.false_adaptation_rate_mean, 6),
                f"{r.selected_anomaly_exposures}/{r.selected_exposures}",
                n(r.selected_contamination_rate_mean, 6),
            ]
        )
    proposed_rows = []
    for r in raw[raw.method == "proposed"].sort_values(["case", "seed"]).itertuples(index=False):
        updates = (
            actions[
                (actions.case == r.case) & (actions.seed == r.seed) & (actions.method == "proposed")
            ]
            .window_id.astype(int)
            .tolist()
        )
        proposed_rows.append(
            [
                r.case,
                r.seed,
                ", ".join(map(str, updates)) or "none",
                n(r.first_burst_request_delay, 0),
                f"{r.selected_true_anomalies_offline}/{r.selected_events}",
                n(r.burst_recall),
                n(r.common_recovery_f1),
                n(r.common_recovery_fpr, 6),
            ]
        )
    findings = []
    indexed = summary.set_index(["case", "method"])
    for case in ["S7", "S8"]:
        group = raw[(raw.case == case) & (raw.method == "proposed")]
        proposed = indexed.loc[(case, "proposed")]
        static = indexed.loc[(case, "static")]
        findings.append(
            f"- **{case}:** proposed có false requests ở "
            f"{int(group.adaptation_count.gt(0).sum())}/3 seeds; "
            f"mean requests {proposed.adaptation_count_mean:.1f}, FAR "
            f"{proposed.false_adaptation_rate_mean:.6f}. Selected anomalies "
            f"{int(proposed.selected_anomaly_exposures)}/{int(proposed.selected_exposures)} "
            f"exposures; mean contamination {n(proposed.selected_contamination_rate_mean, 6)}. "
            f"Burst recall static {static.burst_recall_mean:.3f} → proposed "
            f"{proposed.burst_recall_mean:.3f}; "
            f"Common recovery F1 static {static.common_recovery_f1_mean:.3f} → proposed "
            f"{proposed.common_recovery_f1_mean:.3f}."
        )
    paired_rows = [
        [r.case, r.method, r.metric, n(r.mean), f"[{n(r.ci95_low)}, {n(r.ci95_high)}]", r.n]
        for r in effects[effects.metric.isin(["f1", "common_recovery_f1"])].itertuples(index=False)
    ]
    timing_rows = []
    for seed in SEEDS:
        done = json.loads((session / "test" / f"seed{seed}" / "completion.json").read_text())
        timing_rows.append(
            [
                seed,
                n(done["wall_seconds"], 1),
                n(done["checkpoint_restore_seconds"], 1),
                n(done["backbone_seconds"], 1),
            ]
        )
    context = dict(
        session_id=session.name,
        findings="\n".join(findings),
        overview=table(
            [
                "Case",
                "Method",
                "F1 mean +/- SD",
                "Common recovery F1",
                "Recovery FPR",
                "Requests",
                "Successful",
                "FAR",
                "Selected anomalies/exposures",
                "Contam mean",
            ],
            overview,
        ),
        proposed=table(
            [
                "Case",
                "Seed",
                "False request windows",
                "First in-burst delay",
                "Selected anomalies/exposures",
                "Burst recall",
                "Common recovery F1",
                "Recovery FPR",
            ],
            proposed_rows,
        ),
        paired=table(
            [
                "Case",
                "Method minus static",
                "Metric",
                "Mean difference",
                "Exploratory 95% interval",
                "Pairs",
            ],
            paired_rows,
        ),
        timing=table(
            ["Seed", "Worker seconds", "Restore seconds", "Backbone seconds"], timing_rows
        ),
        requests_checked=verification["requests_recomputed"],
        candidates_checked=verification["candidate_exposures_recomputed"],
    )
    template = Path(__file__).with_name("templates") / "stress_report_v1.md"
    report = ROOT / "reports/stress_testing.md"
    report.write_text(template.read_text(encoding="utf-8").format_map(context), encoding="utf-8")
    outputs.append(report)
    write_json(verification, session / "analysis_verification.json")
    for path in outputs:
        target = session / "analysis" / path.relative_to(ROOT / "reports")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    write_json(
        dict(
            outputs={p.relative_to(ROOT).as_posix(): sha256_file(p) for p in outputs},
            script_sha256=sha256_file(Path(__file__)),
            template_sha256=sha256_file(template),
            verification=verification,
        ),
        session / "analysis_manifest.json",
    )
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
