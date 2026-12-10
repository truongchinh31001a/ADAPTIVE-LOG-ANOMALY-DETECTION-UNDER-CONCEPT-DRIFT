# Stress protocol D2-05 V1 — long anomaly bursts

Chốt ngày 18/11/2026 trước smoke/full stress runs. Post-primary exploratory robustness
extension: đã xem primary, D2-02/03 và ablation D2-04, gồm A1 false updates ở S5. Không phải
independent confirmatory holdout, không tune V1 hoặc chọn lại seeds sau khi xem stress.

## 1. Câu hỏi, scope và resource budget

Kiểm tra full proposed V1 khi anomaly burst dài hơn minimum persistence 6. Hypothesis cần
kiểm, không coi là kết luận: S7/S8 có thể gây false adaptation và học anomaly thành normal;
guard không thêm blocking khi persistence đã đạt ngưỡng theo logic/D2-04 A0/A3. Báo cả
trường hợp không false-adapt hoặc không suy giảm chất lượng.

Scope tối thiểu cố định: S7/S8 × static/periodic/naive/proposed × seeds 1101/1202/1303 = 24
runs, thêm matched S5/S6 controls cùng policies/seeds = **48 independent method executions**.
Smoke validation seed101: S7/S8/S6 × 4 methods = 12 runs. Tối đa 2 seed workers, torch CPU
one thread mỗi worker; không đổi epochs, model hoặc sample cap. Dự trù toàn workflow dưới
90 phút, artifacts dưới 3 GB; khi lỗi giữ partial outputs, chỉ resume với sealed inputs
khớp. Không cắt matrix theo outcome, không chọn model thắng để thay primary.

S9/S10 multi-episode/mixed mechanisms và S11 temporary benign emergence **không chạy trong
scope này**. Hoàn tất minimum không đồng nghĩa hoàn tất full robustness extension.

## 2. Intervention và ground truth chốt trước chạy

| Case | Burst windows, inclusive | Duration | Required adaptation | Role |
|---|---|---:|---|---|
| S7 | 220–229 | 10 | None | Mandatory stress |
| S8 | 220–239 | 20 | None | Mandatory stress |
| S5 | 220–224 | 5 | None | Matched short-burst control |
| S6 | None | 0 | None | Matched stationary control |

Validation shift: S7 120–129, S8 120–139, S6 none; evaluation 95–159. Test evaluation
190–259, warm-up/initial fit boundary 190. Test has 30 pre-burst windows, at least 20
post-burst windows. Validation has 25 pre-event and at least 20 post-event windows.
Each window has 10,000 events; magnitude .25 for S5/S7/S8, .0 for S6; background anomaly
rate .005. Original `transient_anomaly` generator replaces .25 of remaining normal
positions using its anomaly pool. Actual anomaly fraction is not exactly .255 and will
be measured. Only duration changes from matched S5, with identical RNG seed/backbone.

All four cases are **negative adaptation targets**: `requires_adaptation=False`, empty
episodes/valid intervals regardless of realized detector outputs, anomaly labels or
whether model recovery would benefit from an update. FAR denominator is all 70 test
windows. Every decision request is false under this target, including periodic pre-burst
requests and skipped-empty updates. Separate successful updates, skipped requests,
in-burst/recovery false requests and first in-burst false-request delay.

Policy, thresholds, detector, characterization, generator, reference/rebase and update
operator are unchanged frozen V1. Three-window adaptation buffer; recurrence 3 windows /
200 events, cooldown 10, persistence 6, rearm 3. No new event generator is needed for S7/S8.

## 3. Inputs, checkpoints and pairing

Use `configs/experiments/stress_v1.yaml`, isolated case configs in
`configs/scenarios/bgl_stress_v1/`. Processed BGL SHA-256:
`03c06bbc4b2a50c152bc4c331d361351938168c9256a3d8f10815a424ccdbd9f`.
Chronology/full phase backbone, held-out pool exclusion, stationary replay and reference
selection follow the frozen batch/D2-04 construction exactly. S5/S6 source controls retain
their original scenario IDs and must match final primary stream hashes and all 4 methods'
metrics at rtol=0, atol=1e-12; a mismatch blocks acceptance, not a reason for retuning.

Reuse persisted **new reconstructed D2-04** initial weights/replay/state for seed101
validation and the three test seeds from session `20261118T112556+0700`. Before reuse,
verify bytes against the SHA-256 inventory already read back from E, then freeze local
checkpoint paths/file hashes/fingerprints in `configs/experiments/stress_checkpoints_v1.json`.
Restore and recompute canonical fingerprint; copy source checkpoint files into the new
stress worker folder. Each method receives a deep copy of the same restored detector;
each scenario receives the same initial state for its seed. This does not close D2-02.5
historical checkpoint identity or parser-state gaps.

## 4. Execution and offline audit boundary

Execute the **unchanged original `run_experiment`**, independently per method. An audit
wrapper temporarily intercepts only its candidate-selector call, invokes the original
selector on label-free data, and returns the exact original result. Only AFTER selection,
join labels by event UID for audit. Never add labels to selected events passed to update.
Restore the original selector in `finally`; workers are separate processes, no threads.

Save all observed candidate rows per request: event UID, source window/template,
normalized score/prediction, novelty, selected flag and offline label; save final
predictions/features/actions, selected/rejected/true-anomaly exposure counts, checkpoints,
resolved configs, source/stream/code/protocol hashes, timings and completion hashes.
Repeated exposure across actions is not unique event count. Selected-empty rates are
N/A, not zero. Label-flip and original-runner equivalence tests must pass on TF/tiny
DeepLog before smoke; test determinism, duration, prefix causality and post-burst return.

## 5. Metrics and planned analysis

Keep V1 F1/FAR/request-count evaluator semantics. AD and missed-target metrics are N/A
because no true adaptation target exists; a false-update latency is a separately named
diagnostic, never valid AD. Overall F1 can hide recovery failures because burst prevalence
is high. Report confusion counts, precision/recall/F1 and normal FPR per window and phase:
pre-burst; during the actual burst; immediate recovery; **common recovery 240–259** for all
test cases (validation 140–159). S6 uses aligned control intervals, not an invented burst.
Also report requests before/during/after burst and selected contamination per action/run.

Recovery trajectories are window-level F1/recall/FPR curves with event boundaries and
actual proposed update windows. Do not convert a no-update run into observed recovery
time or call low normal FPR proof that anomalies were learned safely.

Report per seed and scenario/method mean/sample SD/n/min/max. Pair methods against static
within scenario/seed; n=3, exhaustive paired bootstrap 3^3=27 resamples with inverted-CDF
percentiles if used, exploratory. Do not pool scenarios/windows as independent n. Keep
negative and null effects, no p-values or new best-policy selection. Runtime is isolated
end-to-end method execution **including audit**, excluding shared checkpoint restore,
generation and output I/O; report those separately. Not a pure inference benchmark.

## 6. S11 design handoff and excluded extensions

Before any future S11 run: fixed temporary benign-emergence durations 5/6/10, same .25
composition and normal held-out-template pool, return exactly to matched stationary
backbone after event. Target no adaptation follows the task's persistent-regime objective,
not an observed action; an update has positive training/I/O cost even if it briefly
improves F1. This is an objective assumption, not a measured optimal cost function.
Requires a separately versioned reversible generator, new frozen matrix and smoke; none
is implemented or executed here. S9/S10 additionally require episode-local diagnostics
before execution because original phase masks can merge episodes/stable gaps. No V2
redesign in D2-05 minimum; any redesign needs validation and an unseen holdout.

## 7. Acceptance and output

Acceptance: all tests/lint/format/mypy/config validation pass; 12 smoke + 48 test runs
complete without duplicates/missing keys; input/checkpoint/stream pairing verified; 24
S5/S6 method control comparisons match primary; every metric/candidate audit aggregate
recomputes from saved artifacts; full V1 and D2-04 source/results unchanged. Record all
failure modes in `reports/stress_testing.md`, not only successful recovery.

Output `artifacts/bgl/stress_v1/<session>/`, tables/PNG/PDF prefix `stress_v1_`; provenance
and raw artifacts backed up under `E:\backups\adaptive-lad\draft2-stress\<session>` with
per-file SHA-256 readback. E is a separate disk on the same machine, not off-machine/cloud.
