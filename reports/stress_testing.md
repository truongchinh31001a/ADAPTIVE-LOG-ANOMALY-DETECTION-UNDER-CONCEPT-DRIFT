# Stress testing Draft 2 V1 — minimum scope

Ngày 18/11/2026; session `20261118T131854+0700`. [Protocol](../docs/stress_test_protocol.md) và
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
candidate telemetry**: 195 requests, 5850000 candidate exposures.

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

| Case | Method | F1 mean +/- SD | Common recovery F1 | Recovery FPR | Requests | Successful | FAR | Selected anomalies/exposures | Contam mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S5 | naive | 0.652 +/- 0.002 | 0.101 | 0.000000 | 1.0 | 1.0 | 0.014286 | 5072/87155 | 0.058195 |
| S5 | periodic | 0.944 +/- 0.000 | 0.100 | 0.000082 | 14.0 | 14.0 | 0.200000 | 23786/1255035 | 0.018952 |
| S5 | proposed | 0.992 +/- 0.001 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |
| S5 | static | 0.992 +/- 0.001 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |
| S6 | naive | 0.965 +/- 0.005 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |
| S6 | periodic | 0.997 +/- 0.000 | 1.000 | 0.000000 | 14.0 | 14.0 | 0.200000 | 0/1253697 | 0.000000 |
| S6 | proposed | 0.965 +/- 0.005 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |
| S6 | static | 0.965 +/- 0.005 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |
| S7 | naive | 0.605 +/- 0.002 | 0.101 | 0.000000 | 1.0 | 1.0 | 0.014286 | 5072/87155 | 0.058195 |
| S7 | periodic | 0.703 +/- 0.001 | 0.099 | 0.000099 | 14.0 | 14.0 | 0.200000 | 44170/1253020 | 0.035251 |
| S7 | proposed | 0.765 +/- 0.000 | 0.099 | 0.000132 | 2.0 | 2.0 | 0.028571 | 21188/177857 | 0.119129 |
| S7 | static | 0.995 +/- 0.001 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |
| S8 | naive | 0.460 +/- 0.002 | 0.098 | 0.000199 | 3.0 | 3.0 | 0.042857 | 26321/265102 | 0.099286 |
| S8 | periodic | 0.498 +/- 0.001 | 0.099 | 0.000099 | 14.0 | 14.0 | 0.200000 | 84941/1249008 | 0.068007 |
| S8 | proposed | 0.543 +/- 0.000 | 0.097 | 0.000223 | 2.0 | 2.0 | 0.028571 | 21195/177864 | 0.119164 |
| S8 | static | 0.997 +/- 0.000 | 0.964 | 0.000370 | 0.0 | 0.0 | 0.000000 | 0/0 | N/A |

![Overall and common recovery F1](figures/stress_v1_quality.png)

[Per-run results](tables/stress_v1_raw_results.csv), [summary](tables/stress_v1_summary.csv),
[phase metrics](tables/stress_v1_phase_metrics.csv).

### Findings theo can thiệp duration

- **S7:** proposed có false requests ở 3/3 seeds; mean requests 2.0, FAR 0.028571. Selected anomalies 21188/177857 exposures; mean contamination 0.119129. Burst recall static 1.000 → proposed 0.635; Common recovery F1 static 0.964 → proposed 0.099.
- **S8:** proposed có false requests ở 3/3 seeds; mean requests 2.0, FAR 0.028571. Selected anomalies 21195/177864 exposures; mean contamination 0.119164. Burst recall static 1.000 → proposed 0.362; Common recovery F1 static 0.964 → proposed 0.097.

S7/S8 chỉ thay duration so với S5 trong generator/config đã chốt. Bằng chứng contamination
xác nhận anomaly đã vào training candidates; riêng sự trùng thời gian không chứng minh
mọi lỗi recovery chỉ có một nguyên nhân. Đọc action sequence cùng recall/FPR trajectories;
không gọi proposed an toàn tuyệt đối hay mọi anomaly dài chắc chắn gây false adaptation.

## 4. Proposed per seed và failure modes

| Case | Seed | False request windows | First in-burst delay | Selected anomalies/exposures | Burst recall | Common recovery F1 | Recovery FPR |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S5 | 1101 | none | N/A | 0/0 | 1.000 | 0.961 | 0.000407 |
| S5 | 1202 | none | N/A | 0/0 | 1.000 | 0.962 | 0.000402 |
| S5 | 1303 | none | N/A | 0/0 | 0.999 | 0.971 | 0.000302 |
| S6 | 1101 | none | N/A | 0/0 | N/A | 0.961 | 0.000407 |
| S6 | 1202 | none | N/A | 0/0 | N/A | 0.962 | 0.000402 |
| S6 | 1303 | none | N/A | 0/0 | N/A | 0.971 | 0.000302 |
| S7 | 1101 | 225, 236 | 5 | 7086/59307 | 0.635 | 0.104 | 0.000196 |
| S7 | 1202 | 225, 236 | 5 | 7068/59291 | 0.636 | 0.097 | 0.000101 |
| S7 | 1303 | 225, 236 | 5 | 7034/59259 | 0.635 | 0.095 | 0.000101 |
| S8 | 1101 | 225, 245 | 5 | 7089/59310 | 0.362 | 0.102 | 0.000286 |
| S8 | 1202 | 225, 245 | 5 | 7070/59293 | 0.362 | 0.095 | 0.000191 |
| S8 | 1303 | 225, 245 | 5 | 7036/59261 | 0.363 | 0.094 | 0.000191 |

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

| Case | Method minus static | Metric | Mean difference | Exploratory 95% interval | Pairs |
| --- | --- | --- | --- | --- | --- |
| S5 | periodic | f1 | -0.048 | [-0.049, -0.048] | 3 |
| S5 | periodic | common_recovery_f1 | -0.865 | [-0.875, -0.855] | 3 |
| S5 | naive | f1 | -0.340 | [-0.341, -0.337] | 3 |
| S5 | naive | common_recovery_f1 | -0.863 | [-0.874, -0.853] | 3 |
| S5 | proposed | f1 | 0.000 | [0.000, 0.000] | 3 |
| S5 | proposed | common_recovery_f1 | 0.000 | [0.000, 0.000] | 3 |
| S6 | periodic | f1 | 0.033 | [0.027, 0.036] | 3 |
| S6 | periodic | common_recovery_f1 | 0.036 | [0.029, 0.039] | 3 |
| S6 | naive | f1 | 0.000 | [0.000, 0.000] | 3 |
| S6 | naive | common_recovery_f1 | 0.000 | [0.000, 0.000] | 3 |
| S6 | proposed | f1 | 0.000 | [0.000, 0.000] | 3 |
| S6 | proposed | common_recovery_f1 | 0.000 | [0.000, 0.000] | 3 |
| S7 | periodic | f1 | -0.292 | [-0.293, -0.291] | 3 |
| S7 | periodic | common_recovery_f1 | -0.865 | [-0.876, -0.855] | 3 |
| S7 | naive | f1 | -0.391 | [-0.393, -0.389] | 3 |
| S7 | naive | common_recovery_f1 | -0.863 | [-0.874, -0.853] | 3 |
| S7 | proposed | f1 | -0.231 | [-0.231, -0.230] | 3 |
| S7 | proposed | common_recovery_f1 | -0.866 | [-0.876, -0.857] | 3 |
| S8 | periodic | f1 | -0.500 | [-0.501, -0.499] | 3 |
| S8 | periodic | common_recovery_f1 | -0.865 | [-0.876, -0.855] | 3 |
| S8 | naive | f1 | -0.537 | [-0.539, -0.536] | 3 |
| S8 | naive | common_recovery_f1 | -0.867 | [-0.881, -0.855] | 3 |
| S8 | proposed | f1 | -0.454 | [-0.455, -0.454] | 3 |
| S8 | proposed | common_recovery_f1 | -0.867 | [-0.877, -0.859] | 3 |

[All paired metrics](tables/stress_v1_paired_effects.csv) còn có common-recovery normal FPR,
FAR và successful updates. Không tạo paired contamination effect so static vì static
không selected samples, denominator/rate N/A.

## 6. Runtime và tài nguyên

| Seed | Worker seconds | Restore seconds | Backbone seconds |
| --- | --- | --- | --- |
| 1101 | 1176.8 | 0.2 | 83.0 |
| 1202 | 1179.0 | 0.2 | 83.1 |
| 1303 | 1034.6 | 0.2 | 76.3 |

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

Backup: `E:\backups\adaptive-lad\draft2-stress\20261118T131854+0700`;
[SHA-256 verification](../docs/d2_05_backup_verification.json). E cùng máy, không phải cloud
hay off-machine backup. Không đồng nhất minimum-scope completion với full D2-05 completion.
