# V2-02 — Validation design and readiness

No new detector fitting/scoring or model selection occurred in this stage.
Support selection used development labels under the preregistered first-eligible rule.

| Dataset | Partition | Units | Normal | Anomalous | Positive hours | Ready |
|---|---|---:|---:|---:|---:|---|
| thunderbird | train | 2,000,000 | 1,993,410 | 6,590 | 7 | True |
| thunderbird | detector_validation | 2,000,000 | 1,843,637 | 156,363 | 63 | True |
| thunderbird | policy_validation | 1,720,000 | 1,604,078 | 115,922 | 84 | True |
| hdfs_v1 | train | 114,922 | 108,683 | 6,239 | 12 | True |
| hdfs_v1 | detector_validation | 114,932 | 112,353 | 2,579 | 4 | True |
| hdfs_v1 | policy_validation | 115,096 | 112,882 | 2,214 | 3 | True |
| hdfs_v1 | exploratory_evaluation | 230,111 | 224,305 | 5,806 | 8 | True |

## Thunderbird

Read 5,727,981 development source lines; retained 5,720,000 in complete10k windows.
Excluded 7981 partial-window lines; stopped at fixed calendar cutoff.
Train first2m now explicitly reuses old V1 development/test data; normal rows only
will fit later. Detector validation2m–4m, policy validation4m–development end.
Cutoff4m was the first support-eligible candidate, not a choice based on scores.
The original2m prefix bytes and causal parser IDs match V1 exactly. New parser
boundary snapshots and split assignment are in the V2 data namespace.
Anomaly-OOV support is only18 detector-validation and14 policy-validation events
under the new normal-train vocabulary, below the frozen50-event floor. Thus total
support is ready for baseline work, while anomaly-OOV safety/admission claims and
the corresponding OOV selection gate remain unsupported. Do not silently extend
development into the gap/holdout to seek a favorable subgroup. Known-anomaly support
is abundant; its detection quality remains untested before V2-03.

Reserved, unopened holdout UTC [2005-12-01,2005-12-08), linked to the fixed
archive hash before extraction. No labels, scores or support counts from that
region were accessed. Reservation does not certify future positive support;
if inadequate at final access, report limitation rather than find a better test.

## HDFS

All 575,061 block IDs use end-time proxy cutoffs [1226351044, 1226370768, 1226378955].
Ties stay together; availability proxy strictly separates train/detector-validation/
policy-validation/exploratory-evaluation. Source timestamps may overlap between
traces: this is offline complete-recorded-trace classification, NOT online detection.
Raw audit rechecked 11,175,629 lines and zero multi-block memberships.
Candidate closure-marker blocks: 466,649; marker precedes later observations in 465,485 blocks.
Last300s source-edge blocks: 71; retained for the offline task.
No online closure is certified. Last observed timestamp is retrospective; online
availability/censoring protocol remains a V2-06 prerequisite. HDFS has no independent
holdout; changing split/seeds does not make exposed source confirmatory.

All block sequences, including former purged blocks, must be materialized from
raw using the frozen assignment in V2-03 before model fit. That future stage must
verify parser chronology, complete block contexts, input membership and checkpoints.
OOV subgroup readiness on HDFS is pending its new normal-train vocabulary; total
support-ready does not mean its future baseline meets FPR/recall/coverage gates.

## Next-stage contract

Fit normal train only; no validation refit. Development seeds101/202/303. Each
validation needs10k normal,200 anomaly and two hour bins with≥20 anomalies. Group
claims need≥50 anomaly subgroup/100 normal-OOV units; unsupported groups stay N/A.
V2-01 baseline FPR≤1%, recall≥80%, coverage≥99% remain untested selection constraints.
Natural AD/FAR N/A. Detector and policy validation populations are disjoint; no
four-policy evaluation is implied. Data readiness is distinct from model readiness.

Protocol: `docs/validation_protocol_v2.md`; config:
`configs/experiments/validation_design_v2.yaml`; support CSV:
`reports/tables/validation_v2_support.csv`; manifests/reservation/closure audit:
`artifacts/v2_plan/02/validation_design_v2_r1/`. Exposure revision is separate
from the preserved V2-01 ledger. No V1 source/result was overwritten.
