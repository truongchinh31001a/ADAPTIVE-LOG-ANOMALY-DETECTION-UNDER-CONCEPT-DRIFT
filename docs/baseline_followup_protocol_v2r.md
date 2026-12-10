# V2R r1 — Baseline follow-up protocol

Registered 19/11/2026 under V2R-01, before any real-data threshold sweep, PCA fit or
coverage analysis. Config: `configs/experiments/baseline_followup_v2r.yaml`.
V2R-01 implements and freezes the execution engine, audits existing inputs/restores,
and snapshots evidence; **it does not execute V2R-02/03/04**. Each later stage is
dispatched only when requested. Preserve V1/V2 r1 outcomes and their exposure.

## Questions and falsifiable outcomes

| Hypothesis | Fixed control | New factor | Rejection/failure outcome |
|---|---|---|---|
| H-NLL: a continuous operating point reduces TB known FP while preserving useful recall | Three actual L20/k9 continuous parent runs, same cached logits-derived NLL/population | One shared scale multiplier config across seeds | No multiplier meets each-seed gates; no automatic finer sweep |
| H-COUNT: complete-block composition/size catches HDFS known-only FN | L20/k9 and OOV-only predictions already observed | Two fixed feature views, same deterministic PCA family | Neither view meets gates; report additional/missed known-only anomalies |
| H-COVER: the 300k target cap omits less frequent normal targets/contexts | All normal train plus actual saved sampled target UIDs/arrays | Audit only, no sampler change | No material missing support; or deficits exist but do not establish causal attribution |

Audit results do not prove that a balanced sampler fixes detection. Sampling retraining
and semantic/LogSD/RF/LogRobust extensions are outside this revision and require a
new frozen protocol/budget. No admission, online updates or policy matrix here.

## Data access and units

Use V2 frozen train and detector-validation only. TB: physical train lines1–2m,
normal inputs1,993,410; detector-val lines2,000,001–4m,2m events/156,363 anomalies.
HDFS:108,683 normal train blocks; detector-val114,932 blocks/2,579 anomalies and
2,413,445 source memberships. Keep all short blocks. Label-free projections feed
feature/model functions; truth is joined only for evaluation. Block truth is never
event truth. No balancing of validation prevalence, new split or validation refit.

Policy-validation and HDFS exploratory-eval remain unscored; reserved TB UTC
[2005-12-01,2005-12-08) remains unopened. Hashing a whole source file is not label
or score access. HDFS block assignments use retrospective end-time availability,
not an online completion detector. Native AD/FAR stay N/A. Existing detector-val
scores/labels have been repeatedly observed; all outcomes remain exploratory.

V2R-01 verifies whole-file hashes against predecessor snapshots; score/event/block
UIDs, split and truth alignment; finite nonnegative NLL; original known/OOV flags;
positive train-only score scales; chronology and source memberships; and six actual
source plus six upstream-backup checkpoint restores without a forward pass. This
is input validation, not another model evaluation or threshold selection.

## Thunderbird — six fixed multipliers, three seeds

Parent weights/context remain L20/k9 continuous, with all observed train events as
causal same-host warmup. Source initial vocabulary979. Read existing NLL and initial
OOV flags; do not run inference again. For m∈{0.5,1,2,4,8,16}, threshold τ(seed,m)
is m times that checkpoint's `score_scale`, the original95th percentile of sampled
normal-training NLL. Scales are model-specific but use no new validation fitting;
**m is the common candidate config**, not a best threshold separately chosen per seed.

Prediction = initial_OOV OR NLL>τ. Strict comparison, no abstention. Unknowns remain
alerts even if τ exceeds their fixed NLL. Group denominators use original vocabulary.
Six candidates ×3 seeds =18 logical evaluations,0 fits,0 full-population forwards.
Save every candidate/seed outcome and predictions, threshold and source hashes,
FPR–recall frontier/time bins, four groups and the feasible/no-feasible decision.
No expansion if this finite grid misses another potentially feasible threshold.

## HDFS — one PCA family, two feature views

Raw block length is the sum of raw template counts, so adding length to unnormalized
counts does not add information. To make the proposed contrast interpretable, freeze:

1. `relative_count`: count of each normal-train template divided by block length.
2. `relative_count_plus_log_length`: the same relative frequencies plus log1p(length).

This compares composition versus composition plus explicit size, **not a raw-count
reproduction of LogAnomaly**. Vocabulary is the existing18 normal-train classes in
stable sorted order plus OTHER; no future feature columns. All nonempty recorded
blocks enter the denominator. OOV is block presence outside initial18, unchanged.

For each feature view, fit StandardScaler on normal train, then full-SVD PCA retaining
95% training variance. No randomness, labels, contamination parameter or alternate
detector grid. Score is the mean squared reconstruction residual in standardized
space. For q∈{0.95,0.99,0.995,0.999}, τ=max(quantile_linear(normal_train_score,q),1e-12).
Prediction = initial_OOV_block OR score>τ. Four quantiles ×2 views =8 evaluations,
2 actual detector fits,2 train/eval population scoring passes. Scaler/PCA are logged
as fitted components within each detector fit. Save numeric fitted arrays and verify
restore produces the same scores. Deterministic seed0 is bookkeeping, not a fourth
training replicate; do not duplicate the same predictions for seeds101/202/303.

Count-only and count+length share exactly the same block population and train-only
fit boundary. Compare their known-only FN/FP and length bins, plus all three historical
L20/k9 controls descriptively without pretending the single PCA run is three runs.

## Coverage audit — training only

Freeze implementation now; run later under V2R-04.1. Reconstruct normal-training
candidate contexts with original normal filtering/stitching, length20 and initial
vocabulary. Verify actual saved300k target UID order agrees across all three seeds
and matches linspace sampling. Audit template/host-or-block/hour coverage, unique
and duplicate target exposures,5 epochs, and rare templates with≤100 training events.
Summarize original-context+target signatures using a64-bit hash, explicitly not a
proof of collision-free uniqueness. Preserve actual arrays for representative checks.
Two domain audit jobs,0 detector fits,0 validation evaluations. No new sampler or
validation-directed balancing in this audit.

## Selection, support and budget

Each actual seed/run: normal FPR≤1%, anomaly recall≥80%, coverage≥99%. A TB multiplier
must pass every development seed101/202/303. Deterministic PCA gates apply to its one
actual outcome. Per domain choose eligible max mean F1, then among candidates within
0.005 prefer lower mean FPR, lower mean decision seconds, lexical candidate ID. Never
choose a best seed. If none eligible, preserve failure and no-adoption. Do not change
threshold grids, normalizers, split or gates after outcomes in this revision.

Anomaly subgroup recall needs≥50 positives, normal-OOV FPR needs≥100 normals. TB
anomaly-OOV18 and HDFS normal-OOV3 remain unsupported for positive safety claims.
All primary metrics include every event/block; report uncertainty across model seeds
separately from time variation. Pure calibration does not establish adaptation safety.

Previous V2:12 baseline detector fits,59 baseline evaluations,6 OOV evaluations/0
fits,15 historical operator arms including9 SGD interventions (not full fits).
Incremental allowance: **2 detector fits,26 logical evaluations**. Baseline cumulative
caps become14 fits/85 evaluations; baseline+OOV evaluations91. Historical operator
arms are accounted separately. No comparison merges different metric populations.
Coverage adds2 train-only audit jobs. These are explicit additive caps, not an unused
remainder of the old18/60 scope. No allowance for retraining or another model family.

At most2 CPU workers,1 Torch/BLAS thread per worker,22GiB aggregate actual worker-tree
RSS. Dfree≥15GiB,Efree≥20GiB; additional workspace≤12GiB from this freeze inventory;
smoke≤10min,logical job≤30min,stage≤2h. The first actual candidate/evaluation can be
retained as smoke instead of duplicated. Stop affected work on integrity, resource,
timeout, label leakage or pairing failure; preserve failed attempts, no overwrite.
Any extension needs a new version with rationale and cumulative accounting before
further outcomes. Execution source/config/data must match the freeze before/after.

## Artifacts and next steps

Control: `artifacts/v2r/01/baseline_followup_v2r_r1/`. New outputs:
`artifacts/{dataset}/v2r/baseline_followup_v2r_r1/{stage}/`; never V2 r1 roots.
Pin executable engine, runner, verifier, tests, dependencies/configs/protocol and
all used source data/splits/checkpoints/caches/targets. Input manifest records upstream
backup references; new backup contains code/control evidence plus those references.

V2R-01 can complete after preflight/source guards, freezes and backup; later checkboxes
remain open. Run02/03 only on later instruction. Eligible baseline still does not
open V2-06: operator validation, score/reference/trigger recalibration, availability
and controlled adaptation GT require separate work. If no eligible baseline, finish
reports with negative results or register a distinct follow-up; do not open holdout.
