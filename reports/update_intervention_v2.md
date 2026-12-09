# V2-05 — Thunderbird update intervention

15 fixed-input diagnostic arms (A–E x3 V1 seeds). No V2 operator was selected.
C reproduced V1 exactly before other arms ran; A matches static V1. All15 saved
checkpoints restored. Predictions/counts independently recounted on common units.

Future horizon: windows86–199 (1,140,000 events); old normal probe40–79
(400,000 events). V1 context resets/top-k retained; no additional triggers/updates.

| Arm | Future F1 mean ± SD | Future normal FPR | Recall | Mean FP | Old-probe FPR |
|---|---:|---:|---:|---:|---:|
| A | 0.025697 ± 0.000404 | 44.0976% | 100.0000% | 499,807 | 22.0327% |
| B | 0.025697 ± 0.000404 | 44.0976% | 100.0000% | 499,807 | 22.0327% |
| C | 0.018997 ± 0.000752 | 60.1133% | 100.0000% | 681,330 | 18.6488% |
| D | 0.021393 ± 0.002924 | 53.8431% | 100.0000% | 610,263 | 19.2602% |
| E | 0.027556 ± 0.000835 | 41.0628% | 100.0000% | 465,410 | 19.4249% |

## Controls and actual data

A=no update; B=vocabulary-only; C=V1 five epochs; D=one epoch with C's arrays;
E=same budget/epochs, representative known-to-M0 normal-train replay.
Vocabulary remains871 for ALL arms: B is exactly A, not an expanded-head remedy.
C/D/E receive20k incoming and20k old replay,40k targets. Five epochs=200k target
exposures/395 Adam steps; one epoch=40k/79 steps. D weights equal C epoch1 exactly.
Selected29,064/29,089/29,122 events are cropped by the unchanged incoming-tail rule.
All actual pools have zero source-labeled anomaly targets, joined offline only.

| Arm | Old replay templates (min–max) | Added vocabulary |
|---|---:|---:|
| C | 233–233 | 0 |
| D | 233–233 | 0 |
| E | 871–871 | 0 |

## Interpretation

The C-vs-A change is a fixed-time operator effect in this stream, not an effect
of choosing a different trigger. No vocabulary expansion occurred, ruling out
expanded random output rows as the cause in this specific case. C/D comparisons
isolate training intensity with matching first-epoch weights and identical arrays.
Representative replay E improves future F1 versus A in 3/3 seeds.
E changes replay identities and the contexts induced by the same construction rule;
this does not isolate coverage, frequency balance and context mediation separately.

All future anomaly targets are initially OOV and remain OOV, so recall100%
is forced by the unknown-target rule. Anomaly-known support is zero. Normal-OOV
FP cannot be repaired by these unchanged-vocabulary interventions. Old probe has
no alerts: recall/F1 N/A. Relative gains do not meet the1% normal-FPR baseline gate.

No extra crop/context follow-up is opened in this minimum scope: the measured
replay/intensity differences are documented and further effects require their own
protocol. Operator adoption remains pending independent development validation;
no winner is chosen on this already observed V1 test. AD/FAR remain N/A.

Protocol/config: `docs/update_intervention_protocol_v2.md` and
`configs/experiments/thunderbird_update_intervention_v2.yaml`. Evidence is under
`artifacts/thunderbird/v2/update_intervention/diagnostic/`; CSV prefix is
`reports/tables/update_intervention_v2_`. V1 data/code/results are preserved.
