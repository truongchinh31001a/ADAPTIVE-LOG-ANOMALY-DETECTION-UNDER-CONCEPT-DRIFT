# Stress testing Draft 2 V1 — minimum scope

Ngày 18/11/2026; session `{session_id}`. [Protocol](../docs/stress_test_protocol.md) và
[config](../configs/experiments/stress_v1.yaml) chốt trước smoke/full runs. Đây là
post-primary exploratory robustness extension trên BGL và previously observed seeds;
không phải independent confirmation, không tune/redesign V1.

## 1. Scope thực chạy và đối chiếu

Đủ **48 test executions**: S7/S8 mandatory, S5/S6 matched controls × 4 policies × 3 seeds
1101/1202/1303; **12 validation smoke runs** S7/S8/S6 seed101. Mỗi method chạy độc lập bằng
nguyên `run_experiment` V1, nhận deep copy cùng reconstructed checkpoint/stream trong
scenario/seed. Checkpoints từ D2-04 được pin hashes, đối chiếu E backup inventory, restore
và tính lại fingerprint. Không coi đó là historical original checkpoint; D2-02.5 còn mở.
Quality gates đạt: 54 tests, Ruff lint/format, mypy trên 28 source files và 39 YAML configs.

24 S5/S6 method/seed control comparisons khớp primary metrics/stream tại rtol=0, atol=1e-12.
All predicted events, features, actions, candidate rows và completion hashes được lưu;
full expected matrix không duplicate/missing. Analysis tái tính V1 metrics từ predictions,
kiểm causal buffer, đối chiếu offline labels và **tái chạy selector V1 trên label-free
candidate telemetry**: {requests_checked} requests, {candidates_checked} candidate exposures.

S9/S10/S11 chưa triển khai/chạy. Protocol có design handoff S11 durations 5/6/10 và objective
no-adaptation đã định trước; đó chưa phải generator hay kết quả S11. Scope minimum hoàn tất
không đồng nghĩa full robustness matrix 5 scenarios × 5 seeds đã hoàn tất.

## 2. Ground truth và cách đọc metrics

S5/S7/S8 có anomaly burst bắt đầu window220, dài 5/10/20 windows, magnitude .25 của normal
positions; background anomaly .005. S6 không burst. Cùng original stationary BGL backbone;
pre-evaluation refit 0–189, test evaluation 190–259, 10.000 events/window. Actual anomaly
fractions được ghi trong phase/window tables, không giả định bằng tổng hai tỷ lệ injection.

Tất cả cases có `requires_adaptation=False`, không valid episode. Đây là task objective
persistent-regime đã chốt, không suy từ policy outcome. **Mọi request là false**, FAR =
false requests/70; AD và missed true adaptations là **N/A**. `first_burst_request_delay`
chỉ là latency của false request trong burst; không phải valid AD. Không có request thì
latency N/A, không ghi recovery/adaptation time bằng 0.

Successful update và skipped-empty requests được báo riêng. Contamination = selected true
anomaly exposures / selected exposures sau selection; no-selection là N/A, không zero.
Exposures có thể lặp log qua actions. Labels không dùng để chọn/update; audit join sau khi
original selector đã trả kết quả và giữ nguyên label-free result cho model.update.

Overall F1 có thể bị prevalence cao trong burst chi phối. Báo riêng pre-event, actual
burst, immediate recovery sau mỗi burst và **common recovery 240–259** cho tất cả cases.
Common recovery nằm trong immediate recovery: đây là hai views, không cộng như phases rời
nhau. S6 chỉ dùng aligned control intervals, không gọi là có burst. Normal FPR và anomaly
recall đi cùng F1; normal FPR thấp không tự chứng minh model còn phát hiện được anomaly.

## 3. Kết quả tổng thể

Mean/sample SD trên 3 paired seeds trong từng case/method, không gộp windows/scenarios
thành independent n lớn. F1/FAR/request semantics V1 giữ nguyên.

{overview}

![Overall and common recovery F1](figures/stress_v1_quality.png)

[Per-run results](tables/stress_v1_raw_results.csv), [summary](tables/stress_v1_summary.csv),
[phase metrics](tables/stress_v1_phase_metrics.csv).

### Findings theo can thiệp duration

{findings}

S7/S8 chỉ thay duration so với S5 trong generator/config đã chốt. Bằng chứng contamination
xác nhận anomaly đã vào training candidates; riêng sự trùng thời gian không chứng minh
mọi lỗi recovery chỉ có một nguyên nhân. Đọc action sequence cùng recall/FPR trajectories;
không gọi proposed an toàn tuyệt đối hay mọi anomaly dài chắc chắn gây false adaptation.

## 4. Proposed per seed và failure modes

{proposed}

| Failure mode cần kiểm | Evidence trực tiếp | Giới hạn diễn giải |
|---|---|---|
| False adaptation khi burst vượt persistence | Request windows trong bảng trên; target no-adapt cố định, FAR/exposure | Không suy rộng tới mọi composition, magnitude/duration hoặc domain |
| Anomaly lọt vào update buffer | Candidate UIDs/selected flags/offline labels, numerator/denominator theo action/run | Candidate exposure không phải unique log count; không dùng labels để lọc lại mẫu |
| Model mất recall hoặc phục hồi kém sau update | Per-window recall/F1/FPR, common recovery paired với static | Tách prevalence shift khỏi event-level counts; cần D2-06 để phân tích template/vocabulary sâu |
| Suy rộng safety từ short control | S5/S6 đối chiếu primary, S7/S8 cùng checkpoint/seed | S5 dài 5 không đủ chứng minh safety ở dài 10/20; guard redundancy theo D2-04 vẫn đúng |

![False requests and contamination](figures/stress_v1_safety.png)

[Action audit](tables/stress_v1_action_audit.csv); mỗi run còn có `candidate_audit.parquet`
trong session, đủ selected/rejected IDs và label-free score/recurrence inputs để tái tính.

## 5. Recovery curves và paired comparisons

![Recovery diagnostics](figures/stress_v1_recovery.png)

Curves là mean của seed-specific metrics từng window, n=3; shading là actual burst, dotted
line bắt đầu common recovery, đỏ là bất kỳ proposed request window nào trên three seeds.
Không coi 70 windows là 70 independent repeats. [Window metrics](tables/stress_v1_window_metrics.csv).
Phase F1 được tính từ pooled confusion counts trong phase của từng seed; average window F1
trên curve không nhất thiết bằng phase F1 vì phép tính F1 không tuyến tính.

Paired differences method minus static, cùng seed/case/checkpoint. 95% percentile intervals
dùng exhaustive paired bootstrap 3^3=27 resamples, inverted CDF, exploratory với n rất nhỏ;
không p-values hoặc chọn best method để thay frozen V1. F1 difference dương có lợi cho
adaptive method; FPR/FAR difference dương là nhiều lỗi hơn.

{paired}

[All paired metrics](tables/stress_v1_paired_effects.csv) còn có common-recovery normal FPR,
FAR và successful updates. Không tạo paired contamination effect so static vì static
không selected samples, denominator/rate N/A.

## 6. Runtime và tài nguyên

{timing}

Tối đa hai seed workers đồng thời, torch CPU một thread. Per-method runtime trong raw và
summary là timer quanh original runner, **gồm per-selection candidate audit và evaluator**;
không gồm detector deepcopy, final action-enrichment/candidate-concat, checkpoint restore,
shared backbone/scenario generation hoặc output I/O. Đây là diễn giải chính xác hơn cụm
“end-to-end method execution including audit” trong protocol; không có thay đổi policy,
model hoặc outcomes. Không gọi số này pure inference benchmark hay full workflow latency.
Generation được ghi riêng mỗi scenario (cột lặp ở bốn method rows, chỉ tính một lần/group).
Worker wall seconds có restore/generation/execution/I/O; hai workers chạy chồng thời gian,
không cộng worker times thành elapsed wall time của toàn workflow.

## 7. RQ, limitations và bàn giao

RQ2: persistence là temporal characteristic, không phải nhãn phân biệt drift/anomaly đủ
trong mọi trường hợp; đọc kết quả S7/S8 để thấy giới hạn của threshold6. Transient guard
không chặn độc lập khi full persistence gate đã đạt (D2-04 A0/A3). RQ3: safety, quality,
latency và chi phí update phải được đánh giá cùng nhau; false updates và contamination
là negative results cần giữ, không có policy V2 được tune từ bảng này.

Một BGL/HPC backbone, một detector family, ba reused seeds, fixed .25 injection và một
kiểu anomaly pool hạn chế external validity. Target no-adapt là objective đã chốt, chưa
phải tối ưu hóa cost theo production. S9/S10 multi-episode/mixed và S11 temporary benign
emergence còn mở; original multi-episode metric caveat chưa được giải quyết bằng scope này.
Historical checkpoint/parser-state/full-primary-telemetry gaps vẫn giữ nguyên. Full thesis
draft chưa có; D2-07 phải tiếp nhận stress findings và các limitations này.

Primary V1, configs/defaults, original runner/generator/metrics và D2-04 sources/results
được bảo toàn. Narrative changes trong analysis/final report có ngày, before/after hashes
và pre-revision copies; không sửa raw primary hoặc chọn policy thắng test để thay V1.

Entry points: `scripts/run_stress.py` (phase/seed/session, optional `--resume` chỉ khi sealed
inputs khớp), `scripts/build_stress_analysis.py`. Dùng frozen environment từ worker manifests,
`PYTHONHASHSEED=0`, validation seed101 trước ba test seeds. Analysis ghi derived report/table/
figure paths hiện hành; chạy trong bản sao repo để giữ nguyên bản bàn giao.

Backup: `E:\backups\adaptive-lad\draft2-stress\{session_id}`;
[SHA-256 verification](../docs/d2_05_backup_verification.json). E cùng máy, không phải cloud
hay off-machine backup. Không đồng nhất minimum-scope completion với full D2-05 completion.
