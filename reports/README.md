# Research reports and saved results

Read the [reviewed English thesis](../output/pdf/thesis_submission_english_final_2026-12-14.pdf)
for the current six-chapter report. It includes the common-budget supplement and preserves
partial support for H2, adverse comparisons and long-anomaly failures. Declarations and
final author/advisor acceptance remain pending.

| Study | Report | Main saved tables |
| --- | --- | --- |
| Primary controlled BGL | [Analysis](analysis.md), [statistics](statistical_analysis.md) | [Per-seed F1](tables/per_seed_results.csv), [summary](tables/scenario_method_summary.csv), [paired effects](tables/paired_effect_summary.csv) |
| Common update budget | [150-execution supplement](update_budget_v1.md), [S6 explanation](s6_periodic_explanation_2026-12-12.md) | [Per-seed results](tables/update_budget_v1_per_seed.csv), [summary](tables/update_budget_v1_summary.csv), [paired effects](tables/update_budget_v1_effect_summary.csv), [primary comparison](tables/update_budget_v1_primary_comparison.csv) |
| Ablation and emergence | [Ablation](ablation_study.md), [emergence diagnostics](emergence_failure_analysis.md) | [Ablation summary](tables/ablation_v1_summary.csv), [diagnostic phases](tables/diagnostics_v1_phase_summary.csv) |
| Duration stress | [Stress study](stress_testing.md) | [Summary](tables/stress_v1_summary.csv), [phase metrics](tables/stress_v1_phase_metrics.csv) |
| External/development limits | [External V1](external_validation_summary_v1.md), [V2/V2R closure](final_validation_v2.md) | [Thunderbird](tables/thunderbird_pilot_v1_summary.csv), [HDFS](tables/hdfs_baseline_v1_summary.csv), [baseline development](tables/baseline_validation_v2_summary.csv), [operator interventions](tables/update_intervention_v2_summary.csv) |

Plots are published under [figures](figures/), including [primary F1](figures/primary_f1.png),
[budget F1](figures/update_budget_v1_f1.png), [measured update cost](figures/update_budget_v1_cost.png)
and [stress recovery](figures/stress_v1_recovery.png). CSVs retain distinct units, intervals,
seed support and study versions; external block-F1 and event-F1 are not interchangeable.

`final_report.md` is an earlier Vietnamese synthesis and `process_report.md` is a historical
working record. They are supporting notes, not replacements for the current English PDF.
`eda_report.md` explains the temporal BGL data and window-size choice.

The [published-file manifest](published_results_manifest.json) records hashes of the
committed final PDF, CSVs, figures, and new budget code/configuration. Text hashes use
Git's normalized stored bytes; binary hashes match the reviewed files. Raw datasets,
full run predictions/checkpoints, local backup payloads and ZIP exports are kept separately.
The [budget reproduction guide](../docs/bgl_update_budget_reproduction_v1.md) identifies
the additional inputs and provenance required for a scientific rerun.
