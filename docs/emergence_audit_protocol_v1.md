# D2-06 V1 — emergence, update lineage and contamination audit

Chốt 18/11/2026 trước instrumentation smoke/test. Explanatory post-primary diagnostic;
đã xem D2-04/D2-05, không independent confirmation hoặc policy/operator tuning.

## 1. Questions and fixed matrix

Kiểm tra: (a) benign-emergent templates có chi phối FP sau update không; (b) vocabulary
expansion có hoàn tất nhưng target vẫn ngoài top-k không; (c) selected samples khác actual
update/training/replay exposures thế nào; (d) anomaly trong recurrent selection/replay có
đi cùng recall collapse ở S7/S8 không. Phân biệt observation, code implication, fixed-input
checkpoint before/after effect và nguyên nhân chưa được định danh. Không thử optimizer,
epochs, thresholds, oracle action timing hoặc policy V2.

New test replays: S3/S4 × 5 seeds 1101/1202/1303/1404/1505 × static/proposed =20,
S7/S8 × seeds1101/1202/1303 × proposed =6; **26 executions**. Smoke validation S3/S4
seed101 × static/proposed =4. Tối đa2 seed workers, torch CPU1 thread, dự trù90 phút,
storage dưới3 GB. No outcome-based matrix reduction. Resume chỉ khi sealed inputs khớp.

Existing reanalysis: A0/A5 S3/S4 trên5 seeds, A0 S5 trên5 seeds từ D2-04; S7/S8 static /
proposed trên3 seeds từ D2-05. Các sources giữ nguyên, không xem reconstructed telemetry
là historical primary telemetry. S10 chưa có artifacts, không bổ sung scenario mới ở đây.

## 2. Frozen inputs and acceptance

Original V1 runner/generator/detector/policy/selector/configs/uv.lock không sửa. BGL processed
SHA `03c06bbc4b2a50c152bc4c331d361351938168c9256a3d8f10815a424ccdbd9f`.
Reuse persisted reconstructed D2-04 checkpoints, pin file hashes against verified E inventory
cho validation101 và5 test seeds. Cùng full phase backbone / held-out pools / reference
rules như D2-04/05; test warm-up0–189, evaluation190–259. Same stream/initial fingerprint
for compared methods. Every new test run must match existing reference metrics/stream at
rtol0, atol1e-12; proposed16 runs additionally match saved predictions/features/actions
(excluding variant metadata); static10 match primary metrics because full historical static
telemetry is unavailable for most seeds. Validation S3 proposed also matches D2-04 smoke.

Must pass unit tests instrumentation passthrough / restoration / context lineage / top-k
and OOV semantics before smoke; all pytest/Ruff/mypy/config checks before test. Preserve
old source/results bytes and document all narrative changes with before/after provenance.

## 3. Instrumentation without changing learning

New observer wraps the restored detector's `update`, `_replay_frame`, `_ensure_templates`,
`_sequence_arrays`, `_train_arrays` inside original runner; call original bound methods
with unchanged arguments/results. Existing D2-05 selector audit returns original selection
unchanged. Patch restoration in finally; processes only, no threaded patching.

For each actual update save before/after weights/vocabulary/calibration/replay fingerprint,
selected model-input UIDs, effective incoming tail, deduplicated training pool, exact
sampled training target UIDs and context arrays, final retained replay; epochs, loss,
runtime, counts/unique counts and anomaly fractions for each stage. Labels are joined
only to separate audit copies after selection; never passed to selection/update/arrays.
An exposure across stages/actions/epochs is not a distinct log event. Empty denominators
are N/A. Trace exact timestamp stable ordering, host histories, padding/OOV and cross-window
/ older-than-previous-window contexts. Compare reconstructed context codes to original
returned arrays, never replace arrays used in training.

Record old vocabulary IDs preserved, newly added IDs, unchanged inherited weights BEFORE
training when vocabulary expands, shared/new-row weight deltas AFTER training, score-scale
and model-version/cache invalidation. Actual V1 constants: sequence10, top-k9, update epochs5,
max training sequences300000, replay tail20000. Verify rather than infer selected=trained:
`_replay_frame` may crop incoming rows before training, and replay-after differs from the
pool that just trained. No new clipping/sampling policy is introduced.

## 4. Checkpoint probes (post-hoc only)

AFTER complete run passes source equivalence, restore each before/after snapshot and score
the same three fixed windows: actual update window, next window, window250 (validation150).
Use the original `_sequence_arrays` and `_infer_arrays`; a forward hook observes logits
without modifying them. Save per-event OOV target, unknown/padded contexts, true-target
rank/ties among eligible classes, actual top-k membership, original score/prediction and
offline label. Exclude PAD/UNKNOWN from candidates as V1 does; unknown targets are forced
anomalies, rank=N/A. Effective k=min(9, known vocabulary size); ties are not converted into
a fake rank-based prediction rule.

Before-snapshot/update-window predictions must match online predictions before update;
after-snapshot/next-window must match online next-window predictions. These are44 test
anchor checks for22 actual proposed updates if source action counts remain as recorded
(10 emergence +12 stress updates); derive actual counts from references, fail on mismatch.
Late-window probes of an earlier snapshot are fixed-model diagnostics, not the actual
online trajectory if another update occurred later. Future windows/labels never determine
policy, selection or learning. No oracle timing experiment.

## 5. Planned analyses

Confusion TP/FP/FN/TN, precision/recall/F1 with support and normal FPR by phase/template/
initial-known versus injected-benign versus other initial-OOV. Normal-only template recall
and positive-class F1 are N/A; use FP/FPR, never interpret benign-only F1=0 as zero utility.
S3/S4 phases: pre drift, drift interval, post drift; common recovery206–259 for aligned
static/proposed/A5 comparisons, plus proposed actual pre/post-update split. Static/A5 share
the proposed split as an analysis mask, not an invented static adaptation.

For S5 use pre190–219 / burst220–224 / recovery225–259. S7/S8 actual burst/recovery as D2-05,
common recovery240–259. Existing predictions remain experimental units per paired seed,
not windows/templates/probes. Report per seed, mean/sample SD/n/min/max. No new significance
claim or pooled scenario sample size. AD controls N/A; trigger delay on S3/S4 remains V1.

At first common S3/S4 action, offline apply existing A5 eligibility to the identical
pre-update buffer and compare counts against D2-04 A5 actions. This reconstructs an
already defined ablation's first selection, not a new policy trial. A5 later vocabulary
status is a code-derived implication if not checkpoint-measured; label it accordingly.

Checkpoint probes isolate the complete actual update's effect on fixed inputs, not which
subcomponent (data/replay/epochs/optimizer/context) caused it. Selection/replay contamination
is direct exposure evidence; association alone is not proof of a unique cause. Stress
controls can have lower FPR while recall collapses; show both. No tuning from this audit.

## 6. Outputs and handoff

`configs/experiments/diagnostics_v1.yaml`, pinned checkpoint registry, new observer/runner;
session `artifacts/bgl/diagnostics_v1/<session>/`; `reports/emergence_failure_analysis.md`,
required `reports/tables/contamination_audit.csv`, other tables/PNG/PDF prefix `diagnostics_v1_`.
Report actual sampled targets × epochs separately from selected/effective/replay counts;
timings include instrumentation/checkpoint I/O, not a clean inference benchmark.

Backup session/source/tests/configs/protocol/reports to
`E:\backups\adaptive-lad\draft2-diagnostics\<session>` with SHA-256 readback. E stays same
machine. Historical checkpoint/parser-state/full-primary-telemetry gaps remain open.
Full thesis D2-07 must incorporate supported findings and unresolved causal hypotheses.
