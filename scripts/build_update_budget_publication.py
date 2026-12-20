"""Prepare a reviewable English Docs supplement from the accepted paired analysis."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "artifacts/bgl/update_budget_v1/20261212T172404+0700"
ARMS = ["static_B0", "proposed_cap_B1", "naive_cap_B1", "periodic_uniform_B1", "periodic_cap5_B1"]
LABELS = ["Static", "Proposed B1", "Naive B1", "Periodic midpoint B1", "Periodic first5 B1"]


def main() -> None:
    audit = json.loads((SESSION / "analysis_audit.json").read_text())
    if audit["logical_test_runs"] != 150 or audit["primary_fidelity_anchors"] != 60:
        raise ValueError("Complete accepted audit required")
    summary = pd.read_csv(ROOT / "reports/tables/update_budget_v1_summary.csv")
    results = pd.read_csv(ROOT / "reports/tables/update_budget_v1_per_seed.csv")
    effects = pd.read_csv(ROOT / "reports/tables/update_budget_v1_effect_summary.csv")
    primary = pd.read_csv(ROOT / "reports/tables/update_budget_v1_primary_comparison.csv")
    idx = summary.set_index(["case", "arm"])
    if len(summary) != 30 or len(results) != 150 or not idx.index.is_unique:
        raise ValueError("Incomplete tables")
    blocks: list[tuple[str, str | tuple[list[str], list[list[str]]]]] = []

    def paragraph(text: str) -> None:
        blocks.append(("p", text))

    def heading(text: str) -> None:
        blocks.append(("h2", text))

    def table(headers: list[str], rows: list[list[str]]) -> None:
        blocks.append(("table", (headers, rows)))

    blocks.append(("h1", "Supplement: BGL Comparison under a Common Update Budget"))
    paragraph(
        "Prepared 12 December 2026 in response to the advisor's requested additional experiment. "
        "This English supplement is ready for integration into Chapter 5 of the revised "
        "six-chapter "
        "thesis. The preceding Vietnamese working draft has been preserved; appending this section "
        "does not complete the full template migration."
    )
    heading("1. Design and acceptance")
    paragraph(
        "The experiment contains S1–S6 × five paired model seeds × five arms, giving 150 logical "
        "test executions. Each adaptive arm has a maximum budget of one granted update request, "
        "including requests with empty selection; Static has a zero budget. Proposed and Naive "
        "are not forced to spend their budget in negative controls. Periodic midpoint requests "
        "one update after evaluation window 224; Periodic first5 retains the first legacy "
        "interval-five update after window 194 and then stops. Both schedules were fixed before "
        "the accepted execution and use no drift ground truth or observed outcome. Scoring "
        "precedes each update. The selector, operator, learning settings and replay rules "
        "are shared."
    )
    paragraph(
        "Initial states were restored from six pinned reconstructed checkpoints, not refitted. "
        "Fifteen accepted validation-smoke executions passed before release of the test matrix. "
        "An earlier smoke attempt was retained after a reference-file lookup failure; correcting "
        "that I/O lookup did not change scientific settings. The full smoke was repeated, so the "
        "earlier attempt is not an independent replicate. All 60 Static/Proposed test fidelity "
        "anchors match the existing primary results. Input, output and paired state/stream hashes "
        "were audited; 100 tests passed before execution. The original historical-state identity "
        "gap remains. No external holdout or V2-06 policy matrix was opened."
    )
    heading("2. Overall detection quality")
    paragraph(
        "Table S1. Overall event-F1, mean ± sample standard deviation over five paired model "
        "seeds. Scenarios and seeds are not independent new environments. B1 denotes the common "
        "maximum of one granted request, not a guarantee that every policy requests an update."
    )
    table(
        ["Case", *LABELS],
        [
            [
                case,
                *[
                    f"{idx.loc[(case, arm), 'f1_mean']:.3f} ± {idx.loc[(case, arm), 'f1_sd']:.3f}"
                    for arm in ARMS
                ],
            ]
            for case in ["S1", "S2", "S3", "S4", "S5", "S6"]
        ],
    )
    for comparator, label in zip(ARMS[2:], LABELS[2:], strict=True):
        chosen = effects[
            (effects.metric == "f1")
            & (effects.comparator == comparator)
            & effects.case.isin(["S1", "S2", "S3", "S4"])
        ]
        higher = ", ".join(chosen.loc[chosen["mean"] > 0, "case"]) or "none"
        lower = ", ".join(chosen.loc[chosen["mean"] < 0, "case"]) or "none"
        paragraph(
            f"Relative to {label}, Proposed has higher mean F1 in {higher} and lower "
            f"mean F1 in {lower}. Table S2 preserves all paired outcomes."
        )
    paragraph(
        "Table S2. Proposed minus comparator in overall event-F1. Intervals use exhaustive "
        "paired bootstrap resampling of the five model seeds, 95% percentile with inverted_cdf. "
        "They are exploratory model-seed uncertainty intervals, without multiplicity correction "
        "or a population-level causal interpretation. The seed index also controls synthetic "
        "stream generation, so these intervals do not isolate model-initialization variance. "
        "Signs give positive/negative/zero pairs."
    )
    rows = []
    for case in ["S1", "S2", "S3", "S4"]:
        for comparator, label in zip(ARMS[2:], LABELS[2:], strict=True):
            row = effects[
                (effects.case == case)
                & (effects.metric == "f1")
                & (effects.comparator == comparator)
            ].iloc[0]
            rows.append(
                [
                    case,
                    label,
                    f"{row['mean']:+.4f}",
                    f"[{row.ci95_low:+.4f}, {row.ci95_high:+.4f}]",
                    f"{int(row.positive)}/{int(row.negative)}/{int(row.zero)}",
                ]
            )
    table(["Case", "Comparator", "Mean ΔF1", "95% paired interval", "+ / − / ="], rows)
    heading("3. Realized update cost and negative controls")
    drift = results[results.case.isin(["S1", "S2", "S3", "S4"]) & (results.arm != "static_B0")]
    paragraph(
        f"Across S1–S4, adaptive arms performed {int(drift.successful_updates.min())}–"
        f"{int(drift.successful_updates.max())} successful updates and "
        f"{int(drift.optimizer_steps.min())}–{int(drift.optimizer_steps.max())} actual Adam "
        "steps per run. Equal request limits alone do not establish equal computation: "
        "successful updates, effective targets, target exposures and optimizer steps were "
        "measured separately. Equal counts/steps still allow different selected samples, "
        "training contexts, vocabulary sizes and reference states; equal steps are not an "
        "exact FLOP or wall-time match. Thus the contrasts measure total policy "
        "effects under the common operator, not a pure timing mechanism."
    )
    paragraph(
        "Table S3. Mean realized requests/successful updates, actual Adam steps, overall F1 "
        "and normal FPR in S5–S6. These controls contain no valid adaptation episode: every "
        "granted request is false under the adaptation ground truth, while detector quality "
        "can still improve. Native adaptation delay is not applicable to these controls."
    )
    table(
        ["Case", "Arm", "Req/success", "Adam steps", "F1", "Normal FPR"],
        [
            [
                case,
                label,
                f"{idx.loc[(case, arm), 'adaptation_count_mean']:.1f}/"
                f"{idx.loc[(case, arm), 'successful_updates_mean']:.1f}",
                f"{idx.loc[(case, arm), 'optimizer_steps_mean']:.0f}",
                f"{idx.loc[(case, arm), 'f1_mean']:.3f}",
                f"{100 * idx.loc[(case, arm), 'normal_fpr_mean']:.4f}%",
            ]
            for case in ["S5", "S6"]
            for arm, label in zip(ARMS, LABELS, strict=True)
        ],
    )
    s6 = primary[(primary.case == "S6") & (primary.arm == "periodic_cap5_B1")]
    same = s6.same_f1_atol_1e12.astype(str).str.lower().eq("true").sum()
    paragraph(
        "The saved S6 three-seed controls explained the earlier F1 increase from about 0.965 "
        "to 0.997: both arms retained all 3,500 anomalies, while normal false positives fell "
        "from 281/280/211 to 20/20/15. Periodic updates can refine a detector on normal "
        "observations without injected drift. This does not establish that drift was present, "
        "nor isolate SGD, replay, vocabulary or reference rebasing as the sole cause."
    )
    paragraph(
        f"In the new five-seed S6 contrast, retaining only the first periodic update matches "
        f"the old 14-request periodic overall F1 within 1e-12 in {int(same)}/5 seeds "
        f"(mean ΔF1 {s6.delta_f1.mean():+.6f}). This evaluates the marginal value of the "
        "later requests on this fixed cohort and horizon. It is not a universal proof that "
        "the later updates are redundant or independent confirmation on fresh data."
    )
    heading("4. Hypothesis assessment and limitations")
    paragraph(
        "H2 is retained and remains partially supported. The primary study shows a quality/cost "
        "trade-off against unrestricted periodic updates, while the common-budget results above "
        "show that the preferred policy depends on scenario and comparator. Lower request counts "
        "alone do not prove that all avoided updates were unnecessary. Sustained anomalies remain "
        "a failure mode. The experiment does not tune a best-time oracle or validate an optimal "
        "update intensity, retraining selector or transfer policy."
    )
    paragraph(
        "The comparison is post-primary and supplementary on already observed controlled BGL "
        "scenarios. Only two predeclared periodic placements were tested. Five model seeds "
        "describe "
        "seed variability, not independent datasets. Full per-seed confusion counts, normal FPR, "
        "recall, common post-drift F1, observed/right-censored delay status, false-request "
        "denominators, target lineage and actual update costs remain in the local audited package. "
        "Shared execution is used only for identical state trajectories; its group runtime is "
        "not an isolated per-arm timing benchmark."
    )
    heading("5. Sources and integration status")
    paragraph(
        "Execution protocol: docs/bgl_equal_update_budget_protocol_v1.md. Accepted session: "
        "artifacts/bgl/update_budget_v1/20261212T172404+0700. Report: reports/update_budget_v1.md. "
        "Tables: reports/tables/update_budget_v1_*.csv. Figures: "
        "reports/figures/update_budget_v1_f1.png and update_budget_v1_cost.png, with vector PDFs. "
        "The English transfer-limitations section and detailed appendix are prepared separately. "
        "Full six-chapter English/template integration, final citations/cross-references and "
        "pagination remain unfinished. Figures are local deliverables until insertion into "
        "the document is verified. The anonymous Docs editor explicitly requires sign-in "
        "before image upload; the attempted PNG paste was undone and original text preserved."
    )
    html, plain = [], []
    for kind, content in blocks:
        if kind == "table":
            headers, data = content
            html.append('<table style="border-collapse:collapse;width:100%;font-size:10pt">')
            for i, row in enumerate([headers, *data]):
                html.append(
                    "<tr>"
                    + "".join(
                        '<td style="border:1px solid #999;padding:4pt;vertical-align:top">'
                        + ("<b>" if i == 0 else "")
                        + escape(value)
                        + ("</b>" if i == 0 else "")
                        + "</td>"
                        for value in row
                    )
                    + "</tr>"
                )
            html.append("</table>")
            plain.extend("\t".join(row) for row in [headers, *data])
        else:
            size = {"h1": "20", "h2": "14", "p": "12"}[kind]
            html.append(
                f'<{kind} style="font-family:Times New Roman;font-size:{size}pt">'
                f"{escape(content)}</{kind}>"
            )
            plain.append(content)
    folder = ROOT / "artifacts/draft2/10/update_budget_publication_2026-12-12"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "supplement.html").write_text(
        '<!doctype html><html><head><meta charset="utf-8">'
        "<title>BGL Update Budget Supplement</title></head><body>"
        + "\n".join(html)
        + "</body></html>",
        encoding="utf-8",
    )
    (folder / "supplement.txt").write_text("\n\n".join(plain) + "\n", encoding="utf-8")
    contrast_sentences = []
    for comparator, label in zip(ARMS[2:], LABELS[2:], strict=True):
        chosen = effects[
            (effects.metric == "f1")
            & (effects.comparator == comparator)
            & effects.case.isin(["S1", "S2", "S3", "S4"])
        ]
        higher = ", ".join(chosen.loc[chosen["mean"] > 0, "case"]) or "none"
        lower = ", ".join(chosen.loc[chosen["mean"] < 0, "case"]) or "none"
        contrast_sentences.append(
            f"At the common budget, Proposed has higher mean F1 than {label} in {higher}, "
            f"and lower mean F1 in {lower}."
        )
    conclusion = (
        "Revised H2 Assessment and Conclusion - Integration Source\n\n"
        "H2 is retained without post-result alteration and is partially supported. Controlled "
        "BGL demonstrates conditional benefit over Static, while unrestricted Periodic has "
        "higher overall F1 in S1-S4 and uses 14 requests rather than Proposed's one. The "
        "supplementary common-budget experiment adds 150 logical test executions over five "
        "paired model seeds, with each adaptive arm limited to one granted request. "
        + " ".join(contrast_sentences)
        + "\n\n"
        "These heterogeneous outcomes do not establish that Proposed dominates fixed schedules "
        "or that every avoided update is unnecessary. Actual successes, training targets and "
        "Adam steps are reported independently of the request limit. Changing request timing "
        "also changes admitted samples, replay/context and reference state, so this is a total "
        "policy contrast rather than a pure timing effect. Negative controls demonstrate both "
        "avoidable detector harm and useful refinement without injected drift. Sustained "
        "anomalies remain a direct failure mode of the admission/update design.\n\n"
        "The study evaluates whether and when to update using one fixed operator. A separate "
        "lightweight-update/full-retraining action selector is outside the revised scope, "
        "representing an adjustment to the action alternatives envisaged in the proposal. "
        "The fixed-time A-E intervention provides initial diagnostic evidence, not a validated "
        "optimal action-intensity selector. Thunderbird/HDFS and V2/V2R delimit transfer and "
        "readiness; no new baseline/operator is adopted and V2-06 remains unrun. All new budget "
        "results are post-primary and exploratory on already observed BGL scenarios.\n\n"
        "Integration status: this source has not replaced the old abstract/introduction/"
        "conclusion automatically. Those sections must be reconciled together in the full "
        "six-chapter English migration, retaining the original H2 wording, stress failure "
        "and external-development exposure limitations.\n"
    )
    (ROOT / "docs/thesis_draft2/en/h2_conclusion_revision_2026-12-12.txt").write_text(
        conclusion, encoding="utf-8"
    )
    print(
        json.dumps(
            dict(
                html=str(folder / "supplement.html"),
                tables=3,
                characters=sum(len(s) for s in plain),
            )
        )
    )


if __name__ == "__main__":
    main()
