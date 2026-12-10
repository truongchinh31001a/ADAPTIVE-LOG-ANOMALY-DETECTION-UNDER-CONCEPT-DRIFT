# Emergence failure and contamination analysis — D2-06 V1

Ngày 18/11/2026. Session `{session_id}`; [protocol](../docs/emergence_audit_protocol_v1.md),
[config](../configs/experiments/diagnostics_v1.yaml). Explanatory post-primary diagnostic trên
known BGL seeds; không independent confirmation, không tuning hoặc policy/operator V2.

## 1. Scope và verification

**26 new test executions**: S3/S4 × static/proposed × 5 seeds, S7/S8 × proposed × 3 seeds;
4 smoke validation executions S3/S4 seed101. Original frozen V1 code/configs không sửa.
16 proposed replays khớp full saved predictions/features/actions, 10 static replays khớp
primary metrics/stream (full historical static telemetry thiếu ở phần lớn seeds).

Phân tích **47 source runs**: 26 replays mới +10 existing A5 S3/S4 +5 existing A0 S5 +6
existing stress static S7/S8. Source artifacts được giữ nguyên và hash vào input manifest.
Mỗi effect đọc trong cùng scenario/seed; n=5 emergence/short control, n=3 stress, không coi
47 runs, templates, windows hoặc probes là independent sample size chung.

Instrumented **22 actual updates**, lưu weights/replay/vocabulary trước/sau, training arrays
và exact sampled target UIDs. 44 anchor checks khớp online inference: before/update-window,
after/next-window. Snapshot chain nối được từ pinned reconstructed initial checkpoint;
restore fingerprint kiểm trước probe. Đây không khôi phục historical primary checkpoints,
parser state hay full historical telemetry; D2-02.5 vẫn mở.

Quality gates: 61 tests đạt, Ruff lint/format, mypy 29 source files, 40 YAML configs hợp lệ.
Các probes chạy sau khi run khớp reference; future labels/windows không quyết định action,
selection, training hoặc hyperparameters.

## 2. Error attribution theo phase/template

S3/S4 dùng common interval **206–259** cho static/proposed/A5; riêng S5/S7/S8 dùng240–259.
Các phase pre/during/post drift hoặc burst/recovery và masks trước/sau first proposed update
được xuất riêng. Static/A5 dùng proposed split làm analysis mask, không gán action cho static.
Common/actual-update masks có thể overlap, không cộng như disjoint phases.
Audit interval206–259 của S3 khác post-drift201–259 ở D2-03/D2-04; không thay metric V1.
So số liệu giữa reports phải dùng cùng interval, không gọi đây là chỉnh raw primary F1.

Mean/sample SD và finite n theo seed; TP/FP/FN/TN/support, precision/recall và normal FPR
có trong CSV. Với normal-only template, positive-class recall/F1=N/A, dùng FP/FPR để đọc
lỗi; F1=0 trên một template benign-only không phải thước đo utility của template đó.

{overview}

![Benign emergent template FP](figures/diagnostics_v1_emergent_fp.png)

[Phase metrics](tables/diagnostics_v1_phase_metrics.csv),
[template metrics](tables/diagnostics_v1_template_metrics.csv),
[origin metrics](tables/diagnostics_v1_origin_metrics.csv),
[mean/SD/n/min/max](tables/diagnostics_v1_phase_summary.csv),
[run metrics](tables/diagnostics_v1_raw_results.csv).

{findings}

### Tách remaining OOV khỏi known-target errors

{mechanisms}

Initial-known / injected-benign / other initial-OOV là origin groups; current vocabulary
status được dựng theo checkpoint updates, có hiệu lực sau prediction của action window.
Các cột FP trên dùng nhãn normal và actual online predictions, không suy FP chỉ từ vocabulary.
Một template có thể không đủ support trong một window/seed; không thay missing support
bằng FPR=0. Template-level figure chỉ dùng nonempty supports.

Trigger timely không tự bảo đảm recovery: S3/S4 có actual valid actions theo evaluator V1,
nhưng residual FP vẫn có thể do selected data/vocabulary/top-k learning. Bảng trên tách
vocabulary gaps khỏi known-but-missed targets, không gán toàn bộ lỗi cho delay hay epochs.
[Template lineage](tables/diagnostics_v1_template_lineage.csv) theo từng seed/template còn
tách not-seen-before-update, outside-action-buffer, failed-selection-eligibility và cropped
before-vocabulary. Không gọi một template chưa xuất hiện trong buffer là “đã bị selector
reject”. 50 template/seed trajectories là nested diagnostics, không phải n=50 độc lập.

## 3. Selection và actual training lineage

[Required contamination audit](tables/contamination_audit.csv) ghi rõ stage denominator,
unique counts, anomaly exposures và N/A cho no-update controls. Labels chỉ join separate
audit copies sau original selector; selection result/model inputs/arrays không có labels.
Flip-label regression giữ nguyên update weights. Exposures qua stages/actions/epochs có
thể trùng events, không cộng thành unique data hoặc independent observations.

{lineage}

V1 `_replay_frame` giữ last20000 events sau timestamp stable sort: selected buffer không
đồng nghĩa effective incoming. Original update ghép incoming tail với old replay, dedupe
UIDs, dựng context trên full pool rồi mới sample nếu vượt cap300000. Bảng ghi số targets
thực trả cho trainer, không suy từ config cap. Epoch exposures = actual targets ×5 epochs,
khác số selected/effective/unique events. Không đổi crop, sampling, replay hoặc epochs.

{contamination}

![Contamination across actual stages](figures/diagnostics_v1_training_lineage.png)

[Per-update audit](tables/diagnostics_v1_update_audit.csv),
[per-template training targets](tables/diagnostics_v1_training_template_targets.csv),
[selection routes](tables/diagnostics_v1_selection_routes.csv).
Event-level candidate/selected/effective/pool/target/replay Parquets và training arrays NPZ
được giữ trong từng update folder, cùng fingerprints và before/after weights.

V1 selects low-risk OR recurrent: score gate là predicted-normal AND normalized score<=.8;
recurrence là >=3 windows và >=200 events. DeepLog normalized score là binary top-k miss,
không phải NLL/score_scale; hai low-risk checks không cung cấp hai bằng chứng độc lập ở
detector này. Recurrence có thể admit high-score known/new templates; novelty là diagnostic,
không phải điều kiện bắt buộc của recurrence OR. CSV ghi low-risk-only/recurrence-only/both/
rejected, selected/rejected anomalies, novelty và model-known status cho mỗi template.

First-action A5 selection được tái dựng trên cùng pre-update buffer và khớp count của
existing D2-04 A5. Đây là reconstruction của ablation đã chốt, không một policy trial mới.
Không có A5 post-update weights trong source: A5 không thêm OOV targets là **code implication**
(OOV forced prediction1 không qua low-risk-only gate), không gọi là checkpoint measurement.
Không xuất fake A5 training-stage rows khi chưa trace actual operator của A5.

## 4. Vocabulary, checkpoints, top-k và context

{inherited}/22 observed update calls giữ nguyên inherited parameter slices và old vocabulary
IDs trước training; new rows thay đổi sau training ở {changed_new} update calls. Những calls
không thêm vocabulary entries không có new-row delta. Đây loại trừ việc vô tình randomize
toàn bộ old model trong expansion được quan sát; không chứng minh mọi phần learning tối ưu.
Existing-label templates có thể có FP vì target chưa vào top-k, dù vocabulary entry có rồi.

Original top-k9 loại PAD0/UNKNOWN1; effective k=min(9, known vocabulary count). OOV target
được forced anomaly, rank=N/A. Probes quan sát logits của original inference, kiểm membership
khớp prediction; rank/ties chỉ diagnostics, không thay top-k rule khi có ties. Score scale
giữ nguyên trong update và không biến NLL thành confidence gate ở binary-normalized DeepLog.

[Checkpoint probe metrics](tables/diagnostics_v1_probe_metrics.csv) có per-template/class
OOV count, prediction rate, rank mean/median, padding/unknown contexts trên cùng fixed input
trước/sau actual update. Ba probe windows: action, next, late250. Late input của snapshot
trước một update về sau là frozen-model diagnostic, không actual online trajectory.

![Checkpoint update effects on anomaly recall](figures/diagnostics_v1_checkpoint_recall.png)

Probe before/after trên cùng input cho thấy effect của **toàn actual update operation**
(vocabulary + training + replay inputs), không tách riêng data quality, epochs, optimizer
hoặc context thành causal effects. Không oracle timing, không thay operator để tối ưu test.

Context tracing đối chiếu actual arrays với timestamp stable ordering, per-host histories,
left padding, UNKNOWN codes, sampled target positions và cross-window/gap lineage. Training
pool histories được dựng trước subsampling; inference history reset theo từng window call.
Fraction of cross-window / older-than-previous-window contexts và padding có trong update/
probe CSV. Khác biệt cấu trúc này là observed/code-supported diagnostic; chưa chạy context
ablation nên không gọi nó là nguyên nhân duy nhất của emergence errors.

## 5. Supported findings và phần chưa được định danh

| Finding / question | Evidence có thể kết luận | Giới hạn |
|---|---|---|
| Trigger delay hay residual learning? | Source-matched actual actions và post/common FP/FN | Valid action không bảo đảm từng benign template đã được selected/learned |
| Missing vocabulary hay top-k? | Actual before/after mappings + current-OOV FP split + fixed-input logits | Missing/rare support và known-target ranking là hai vấn đề khác nhau, có thể cùng tồn tại |
| Selected có thực sự vào training? | Effective tail, deduped pool, exact target UIDs/context arrays/epochs | Selected exposure không phải actual target hoặc unique gradient data |
| Long anomaly có vào learning? | Offline labels trên actual incoming/training/replay stages, checkpoint recall effect | Toàn update gây effect trên probe; chưa isolate subcomponent hoặc chứng minh remedy |
| Low FPR có nghĩa recovery tốt? | True-anomaly recall/FN cùng FPR và common F1 | Detector có thể giảm FPR bằng cách bỏ sót anomaly; không gọi đó là safety recovery |
| A5 vì sao không phục hồi emergence? | Existing paired predictions + reconstructed first selection + OOV rule | Không có post-A5 weight snapshots, không gọi mọi khác biệt learning là đã được đo |

S7/S8 contamination là direct exposure evidence, gồm old replay tái dùng ở recovery update.
Retained replay sạch hơn sau một update không xóa việc pool vừa train có anomaly hoặc xóa
những weights đã học. Xem stage denominators và checkpoint probes trước khi kết luận model
đã “quên” anomaly. Các hypotheses về số epochs, context construction, relative weighting và
khả năng chuyển sang dataset khác vẫn chưa isolate; thử mới cần protocol/validation/holdout
mới, không tune trên các known test seeds trong audit này.

## 6. Provenance, runtime và handoff

Source inputs: D2-04 session `20261118T112556+0700`, D2-05 `20261118T131854+0700`; outputs cũ,
original V1 sources/defaults/primary được bảo toàn. Current diagnostics có resolved configs,
sealed hashes, source references, checkpoints, audits, acceptance logs và analysis input hashes.
Historical checkpoint identity/parser-state/full-primary-telemetry gaps không được gọi là đã
đóng bởi reconstructed replays. Chỉ snapshot hiện tại mới được trace/restore trong scope này.

Runtime trong replay raw CSV gồm instrumentation/checkpoint/audit overhead, không là pure
inference benchmark hoặc trực tiếp so với runtime không instrumentation. Generation tách
riêng và shared giữa static/proposed trong case/seed; không cộng cột lặp hai lần. Tối đa hai
seed workers, CPU một torch thread. Không có chi phí initial retraining mới vì reuse pinned
reconstructed checkpoints. Full thesis D2-07 phải đưa findings/limitations vào Results và
Threats to Validity; repo chưa có một full thesis draft đã hoàn thiện.

Entry points `scripts/run_diagnostics.py` và `scripts/build_diagnostic_analysis.py`; dùng
frozen environment theo manifests, `PYTHONHASHSEED=0`. Derived report/table/figure paths
hiện hành được ghi bởi analysis; chạy trong bản sao repo để giữ nguyên bản bàn giao.
Backup `E:\backups\adaptive-lad\draft2-diagnostics\{session_id}`;
[SHA-256 verification](../docs/d2_06_backup_verification.json). E vẫn cùng máy, không cloud/
off-machine. Narrative revisions giữ pre-revision copies và before/after hashes riêng.
