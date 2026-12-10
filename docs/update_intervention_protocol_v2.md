# V2-05 — Thunderbird fixed-time update intervention r1

Frozen before any new arm is trained/scored. User authorized V2-05 and V2-02 on
2026-11-19. This is post-V1 diagnosis on already observed data, not a fresh test.
V2-01 scope r1 and its resource limits apply. No V1 source/output is overwritten.

## Anchors and common evaluation

Use actual initial checkpoint per V1 seed 1101/1202/1303. Proposed's first/only
update is after window85; selected counts/UID digests are pinned by V2-01 exposure
evidence. Candidates are fixed before interventions; labels never reach update.
M0 is the initial model/vocabulary/replay because no earlier update occurred.
Selection input is reconstructed by joining frozen selected UIDs to source events,
ordered stably by timestamp. Input hash is fixed in experiment config.

Evaluate future windows86–199 and old normal validation probe40–79. Score each
10k-event window separately, retaining V1 context resets, top-k and score scale.
No reference changes, new triggers, second updates or reselection in the horizon.
Old probe has zero alerts, so recall/F1 there are N/A. Groups use M0 known/OOV
membership throughout; additionally report current OOV and support. Natural AD/FAR N/A.

## Arms and fidelity gate

Run C first in each seed. Call unchanged V1 `update` with frozen selected rows;
require exact final state fingerprint match and exact future predictions/scores
against saved proposed V1 before releasing A/B/D/E. A must match V1 static future
predictions/scores and preserve M0 fingerprint. If fidelity fails, stop that seed.

- A: unchanged M0, zero SGD.
- B: `_ensure_templates` on the same effective incoming tail, zero SGD/replay update.
  V1 metadata already shows vocabulary871 before/after; if no new IDs, B is a
  genuine no-op control and must equal A. No invented expansion is added.
- C: recent old replay20k + incoming selected tail20k, stable time order/dedup,
  unchanged context/sampling/trainer, five epochs.
- D: same initial state, expansion, arrays, optimizer initialization and shuffle
  rule as C; one epoch. Record C's weights after exactly its first epoch and require
  equality to D's final weights. Save actual optimizer steps/target exposures.
- E: replace only old replay with20k samples from offline normal train, all known
  to M0. Fixed template quota floor(20000/vocab), capped at available rows, followed
  by uniform without-replacement fill from the remaining train pool; RNG seed
  =model seed+2105. Stable chronological order afterward. Same incoming, vocab,
  count, context-construction rule and five epochs. Sampling-induced context changes
  are part of this intervention, not proof of a representation-only mechanism.

Capture actual contexts/targets passed to trainer, source UIDs/pools, full selected
vs effective incoming counts, copied weights, expansion state, replay before/after,
SGD steps, per-epoch exposures and runtime. Record every arm checkpoint and restore
it before concluding. No evaluation labels in those trainer arrays or source pools.
Offline labels are joined only for metrics/contamination after selection is frozen.

## Interpretation and scope of completion

Report all15 arms, paired deltas vsA on identical horizons, per-seed/support and
old-probe FPR. No best-arm policy or V2-03/04 tuning is selected on these results.
This cohort cannot establish recall on anomaly-known when support is zero. An
untrained B is diagnostic only, not a deployable fix. A failure is retained.

V2-05.7 permits an additional incoming/context follow-up only if needed. Completion
of this minimum protocol means the optional follow-up is deferred with rationale,
and any operator adoption remains pending new development validation. No claim
that existing V2-01 operating gates are satisfied follows from this diagnostic.
