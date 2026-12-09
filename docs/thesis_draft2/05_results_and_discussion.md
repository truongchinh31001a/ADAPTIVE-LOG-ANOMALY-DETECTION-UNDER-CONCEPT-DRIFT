# Chương 5 — Kết quả và thảo luận

Controlled BGL cho thấy proposed cải thiện chất lượng phát hiện so với static khi có frequency drift hoặc benign template emergence, nhưng không luôn đạt F1 cao nhất trong các policies. Persistence tạo trade-off giữa độ trễ và false updates; stress với anomaly kéo dài tạo phản ví dụ trực tiếp cho claim an toàn tổng quát. External validation và các vòng baseline development chưa cung cấp cơ sở để triển khai một policy/operator mới.

Các bảng dưới dùng F1 trên thang 0–1; dấu chấm là dấu thập phân. Mean ± SD là mean và sample standard deviation giữa model seeds trên cùng population, không phải uncertainty giữa các hệ thống độc lập. Kết quả đã thực chạy được tổng hợp đến 05/12/2026; biên soạn ngày 09/12/2026 không mở thêm experiment hoặc holdout.

## 5.1. Phạm vi evidence và cách đọc số liệu

Primary BGL có 120 test runs: sáu scenarios, bốn policies, năm seeds. Ablation có 180 logical test runs; duration stress có 48 test executions với ba seeds/case/method và 12 validation smoke executions ghi riêng. External Thunderbird V1 có 12 runs; HDFS V1 là ba static fits đánh giá theo block. V2/V2R là development trên các splits đã quan sát, không phải independent confirmation.

Overall F1, common post-drift F1, policy-specific post-update F1 và recovery F1 có masks khác nhau. F1 cao sau update không bù lại mọi lỗi trong latency; không xếp hạng methods bằng những khoảng thời gian khác nhau. AD/FAR controlled đo policy requests theo evaluator V1; request và successful model update phải đọc riêng. Native Thunderbird/HDFS không có adaptation GT nên AD/FAR N/A.

Nguồn tổng hợp: [báo cáo chốt](../../reports/final_validation_v2.md); định nghĩa và pairing theo [statistics protocol](../statistical_analysis_protocol_v1.md).

## 5.2. RQ1 — Static detector suy giảm thế nào trước drift?

**Bảng 5.1. Overall event-F1 trên controlled BGL, mean ± sample SD, n=5 model seeds/method/scenario.** Giá trị SD 0.000 là làm tròn ở ba chữ số, không tự chứng minh không có biến thiên.

| Scenario | Static | Periodic | Naive | Proposed |
|---|---:|---:|---:|---:|
| S1 frequency sudden | 0.286 ± 0.023 | 0.893 ± 0.234 | 0.921 ± 0.006 | 0.715 ± 0.017 |
| S2 frequency gradual | 0.245 ± 0.020 | 0.994 ± 0.008 | 0.883 ± 0.022 | 0.793 ± 0.024 |
| S3 emergence sudden | 0.045 ± 0.000 | 0.320 ± 0.005 | 0.177 ± 0.006 | 0.259 ± 0.015 |
| S4 emergence gradual | 0.045 ± 0.000 | 0.512 ± 0.007 | 0.420 ± 0.002 | 0.302 ± 0.002 |
| S5 short anomaly burst | 0.992 ± 0.001 | 0.943 ± 0.000 | 0.653 ± 0.002 | 0.992 ± 0.001 |
| S6 no injected drift | 0.965 ± 0.005 | 0.997 ± 0.000 | 0.965 ± 0.005 | 0.965 ± 0.005 |

Static giảm mạnh từ S6 sang S1–S4. Các seed-aligned differences static-drift minus static-S6 lần lượt là −0.679, −0.720, −0.920 và −0.920 điểm F1. Emergence gây suy giảm lớn nhất trong thiết kế này: template benign chưa biết bị unknown-target rule buộc báo anomaly, nên deterioration không có nghĩa mọi alert mới đều là fault thật.

RQ1/H1 được hỗ trợ trong controlled intervention trên BGL và detector đang xét. So S1–S4 với S6 dùng các streams khác nhau do can thiệp; không gọi là same-stream method comparison. S6 là stationary replay không chèn drift, không phải chứng minh raw BGL chronology stationary. Chưa suy toàn bộ lỗi ở external chronology do thay đổi `P(Y|X)` hoặc khái quát effect size này cho mọi hệ thống.

Nguồn: [method summary](../../reports/tables/scenario_method_summary.csv), [static drift effects](../../reports/tables/static_drift_effect_summary.csv), [statistics report](../../reports/statistical_analysis.md).

## 5.3. RQ3 — Lợi ích có điều kiện và trade-off safety–latency

**Bảng 5.2. Proposed minus static về overall F1; paired differences tính từ số chưa làm tròn, n=5/scenario.** Intervals là exploratory paired-seed bootstrap 95%, không phải một phép kiểm chứng independent-domain hoặc p-value.

| Scenario | Mean ΔF1 | Exploratory 95% interval | Seeds có ΔF1 > 0 |
|---|---:|---|---:|
| S1 | +0.429 | [0.423, 0.433] | 5/5 |
| S2 | +0.549 | [0.539, 0.555] | 5/5 |
| S3 | +0.215 | [0.207, 0.228] | 5/5 |
| S4 | +0.257 | [0.255, 0.258] | 5/5 |

Lợi ích so static xuất hiện ở cả năm seed của từng scenario, nhưng không đồng nghĩa proposed thắng các adaptation baselines. Periodic có mean overall F1 cao hơn proposed ở cả S1–S4. Naive cao hơn proposed ở S1/S2/S4, thấp hơn ở S3. S1 periodic có SD 0.234, vì vậy cần giữ biến thiên và paired effects thay vì chỉ nêu thứ hạng của mean. Không tuyên bố significance chỉ từ sign counts 5/5.

**Bảng 5.3. Proposed request timing và chất lượng sau request, n=5/scenario.** AD theo window index; FAR denominator là số windows ngoài valid intervals mỗi run.

| Scenario | Observed AD mean | Valid episodes có request | Requests/run | FAR denominator/run | Post-update F1 |
|---|---:|---:|---:|---:|---:|
| S1 | 5.0 | 5/5 | 1 | 64 | 0.993 |
| S2 | 11.8 | 5/5 | 1 | 44 | 0.993 |
| S3 | 5.0 | 5/5 | 1 | 64 | 0.526 |
| S4 | 8.0 | 5/5 | 1 | 54 | 0.483 |

Proposed có zero observed false requests trong primary S1–S6; S5/S6 không request và AD N/A. Periodic request 14 lần trong 70 evaluation windows, còn proposed chỉ một lần trên mỗi persistent-drift run. Đây là bằng chứng về số request, không phải tự động là tiết kiệm runtime theo cùng tỷ lệ. Post-update S4 đúng là **0.483**, đã đính chính số 0.484 trong báo cáo cũ.

Delay là chi phí thực của persistence. S1 chỉ bắt đầu phục hồi sau request muộn hơn naive; S2 phải tích lũy signal trong transition. Điều này giải thích vì sao post-update F1 gần 0.993 ở S1/S2 vẫn đi cùng overall F1 thấp hơn các policies phản ứng sớm. Không dùng masks sau action khác nhau để tuyên bố aligned causal superiority; common post-drift comparisons theo thiết kế chương 4.

Nguồn: [paired effects](../../reports/tables/paired_effect_summary.csv), [primary summary](../../reports/tables/scenario_method_summary.csv), [audit corrections](../../reports/analysis_audit_v1.md).

## 5.4. RQ2 — Ablation xác định thành phần nào có tác dụng?

A0/A3 tương đương trên 30 scenario/seed pairs và 2.100 windows đã kiểm: cùng decisions, trigger-relevant state và saved predictions/actions. Guard yêu cầu persistence dưới ngưỡng trong khi trigger cần persistence đạt ngưỡng; do đó không có bằng chứng lợi ích độc lập của transient guard V1. Không trình bày nhiều signals trên kiến trúc như bằng chứng mỗi signal đều đóng góp riêng.

Tắt riêng persistence gate (A1) làm S1 F1 tăng 0.715→0.921 và AD giảm 5→0; S2 F1 tăng 0.793→0.883, AD giảm 11.8→7.8. Nhưng S3 F1 giảm 0.259→0.045 dù request sớm hơn; S5 F1 giảm 0.992→0.653 và tạo một false request/run, FAR=1/70. Trigger time cũng thay đổi dữ liệu sẵn có trong buffer, nên A1 không chỉ thay một con số delay với update inputs giữ cố định.

A2, chỉ bỏ NTR khỏi structural OR, và A4, bỏ armed/rearm nhưng giữ cooldown, có null effects đối với các metrics đã kiểm trong S1–S6. A2 không xóa NTR khỏi toàn bộ characterization; null effect này không chứng minh NTR/hysteresis vô dụng trong mọi stream. Không có factorial A1+A3 trong scope đã chạy.

Bỏ recurrent high-score eligibility (A5) làm overall F1 S3/S4 về khoảng 0.045, gần static. Recurrence vì thế có lợi cho việc tiếp nhận pattern benign mới trong các emergence cases này. Tuy nhiên, đây là một admission rule dựa trên persistence của template, chưa biết thật sự benign; kết quả stress ở mục tiếp theo kiểm trực tiếp giới hạn đó.

RQ2 được trả lời ở mức các đặc trưng hỗ trợ quyết định có điều kiện, đặc biệt persistence và recurrence. Chưa chứng minh một characterization phân biệt robust benign change và anomaly trên mọi duration; guard độc lập không được xác nhận.

Nguồn: [ablation report](../../reports/ablation_study.md), [ablation summary](../../reports/tables/ablation_v1_summary.csv).

## 5.5. Anomaly kéo dài: phản ví dụ với zero-FAR primary

**Bảng 5.4. Duration stress, n=3 seeds/case/method.** Recovery là cùng interval 240–259; requests và FAR là mean/run của proposed trên toàn 70 test windows. Static không request.

| Case | Burst duration | Static recovery F1 ± SD | Proposed recovery F1 ± SD | Proposed false requests/run | Proposed FAR |
|---|---:|---:|---:|---:|---:|
| S5 | 5 windows | 0.964 ± 0.006 | 0.964 ± 0.006 | 0 | 0% |
| S7 | 10 windows | 0.964 ± 0.006 | 0.099 ± 0.005 | 2 | 2.857% |
| S8 | 20 windows | 0.964 ± 0.006 | 0.097 ± 0.005 | 2 | 2.857% |

S7/S8 có hai false requests ở cả ba seeds. Selection có source-labeled anomaly exposures: 21.188/177.857 ở S7 và 21.195/177.864 ở S8, là counts gộp các selections/actions của ba seeds, không phải unique events hay mean per-run contamination. Những lần exposure có thể lặp, không cộng với epoch exposures thành data độc lập.

Overall F1 của proposed S7/S8 lần lượt 0.765/0.543, cao hơn nhiều so với recovery F1 0.099/0.097. Sự khác biệt cho thấy whole-horizon F1 bị anomaly prevalence trong burst chi phối, có thể che hỏng detection ở recovery. Normal FPR thấp sau update cũng chưa đủ: anomaly recall recovery của proposed chỉ khoảng 0.053, trong khi static giữ 1.0 trên cùng interval.

S5 ngắn dừng trước khi vượt persistence gate, còn burst dài có thể trông giống một regime tồn tại đủ lâu để policy mở update. Vì vậy primary FAR=0 là kết quả theo duration/exposure đã thử, không phải bảo đảm “never false-adapt”. Các experiments này không đo mọi burst shape hay mọi domain; S9/S10/S11 chưa chạy.

Nguồn: [stress report](../../reports/stress_testing.md), [stress summary](../../reports/tables/stress_v1_summary.csv), [recovery diagnostics](../../reports/emergence_failure_analysis.md).

## 5.6. Emergence recovery: đúng thời điểm chưa đủ

Proposed có valid requests trong S3/S4 nhưng post-update F1 mới 0.526/0.483. Diagnostics cho thấy mỗi update thêm trung bình 3.2/3.0 vocabulary entries. Trong common diagnostic interval 206–259, khoảng 99.5%/100% injected-benign FP vẫn là current-OOV theo mean per-seed attribution. Đây là lỗi residual OOV sau update, khác NTR đã giảm khi characterizer từng quan sát template.

Selected buffer khoảng 29.6k events được cắt còn 20k incoming; ghép replay tạo 40k actual training targets trong các updates S3/S4 đã audit, với 0 source-labeled anomaly targets. Vì vậy trường hợp này không được giải thích đơn giản là contamination. Cần tách template chưa xuất hiện trước action, ngoài buffer, không đạt eligibility và bị crop trước khi mở vocabulary. Không gọi template chưa ở trong buffer là selector đã reject.

Các kết quả xác định những failure paths có thể quan sát và stage-specific denominators, chưa cô lập mọi causal effect của cropping/epochs/context. Diagnostic S3 dùng mask 206–259, khác primary common post-drift 201–259; không thay metric cũ bằng mask mới. Reconstructed checkpoints/anchor probes cũng không khôi phục historical primary state còn thiếu.

Nguồn: [emergence analysis](../../reports/emergence_failure_analysis.md); không dùng một tỷ lệ FP-share nếu khác mask hoặc aggregation để thay cho attribution ở đây.

## 5.7. Hai external datasets chưa xác nhận policy transfer thành công

**Bảng 5.5. External V1 test F1, mean ± sample SD, n=3 model seeds.** Event và block là hai sample units khác nhau; bảng không dùng để xếp hạng dataset.

| Dataset / method | Unit | Test F1 | Kết quả thực nghiệm |
|---|---|---:|---|
| Thunderbird static | Event | 0.025096 ± 0.000371 | Anchor refit, V1 settings |
| Thunderbird proposed | Event | 0.018666 ± 0.000720 | Kém static ở 3/3 seeds |
| HDFS_v1 static | Block | 0.402602 ± 0.082652 | Chỉ static baseline, chưa policy matrix |

Thunderbird train/validation prefix không có alerts; 6.590 test alerts đều initial-OOV và bị buộc báo anomaly. Recall 100% trong cohort này không chứng minh phát hiện được known-template anomalies. Proposed tăng false positives so với static, nên bằng chứng không xác nhận transfer thành công chỉ từ việc pipeline chạy đủ matrix.

HDFS V1 purge 151.372 blocks (26.32%) vượt temporal boundaries, chỉ có 3.327 normal training blocks được giữ. Baseline block-level tồn tại nhưng chịu lifetime-selection, prefix/length, prevalence và coverage limitations. Không so trực tiếp F1 của HDFS với BGL/Thunderbird hoặc coi baseline này đã kiểm adaptation trên hệ thống lưu trữ. AD/FAR ở cả hai native datasets N/A.

Nguồn: [external summary](../../reports/external_validation_summary_v1.md), [Thunderbird report](../../reports/thunderbird_pilot_v1.md), [HDFS report](../../reports/hdfs_baseline_v1.md).

## 5.8. Baseline development V2/V2R và kết quả no-adoption

**Bảng 5.6. Các operating points tiêu biểu trên detector-validation, không phải held-out results.** FPR/recall là mean theo seeds trừ PCA deterministic; gates phải đạt ở từng run: FPR≤1%, recall≥80%, coverage≥99%.

| Dataset / candidate | F1 mean | Mean FPR | Mean recall | Gate status |
|---|---:|---:|---:|---|
| TB DeepLog L20/k9 continuous | 0.844339 | 3.1733% | 100% | FPR fail |
| TB cached NLL×2 | 0.947326 | 0.8960% | 99.4807% | Hai seeds FPR fail |
| TB sampler r2 top-k9 | 0.728498 | 4.4447% | 87.5444% | FPR fail; một seed recall fail |
| TB sampler r2 NLL threshold giữ cũ | 0.228868 | 1.0142% | 17.8992% | Fail |
| TB LSA r3 q0.995/q0.999 | 0.000227 | 0.1123% | 0.0115% | Recall fail |
| HDFS DeepLog L20/k9 | 0.662889 | 0.2172% | 54.2588% | Recall fail |
| HDFS composition PCA q0.95 | 0.611785 | 2.8001% | 97.8286% | FPR fail; một deterministic fit |

NLL×2 cho thấy quyết định scoring có ảnh hưởng lớn, nhưng FPR từng seed là **1.0370% / 1.0107% / 0.6403%**. Mean dưới 1% không làm hai seeds đầu đạt gate. Không chọn seed303 làm đại diện hoặc nới gate sau kết quả. Grid hữu hạn không cho phép kết luận không tồn tại bất kỳ threshold khả thi nào ngoài các candidates đã thử.

HDFS thể hiện trade-off khác: DeepLog có FPR thấp nhưng recall chưa đủ; PCA ở q0.95 tăng recall bằng cách nhận thêm FP. So V1 test với V2 validation không phải chứng minh held-out improvement vì populations, availability design và exposure khác. V2 HDFS là offline complete recorded-trace classification, không online block closure; chưa có independent holdout mới.

Nguồn: [baseline report](../../reports/baseline_validation_v2.md), [V2R r1](../../reports/baseline_followup_results_v2r.md), [final decision](../final_validation_v2_decision.json).

## 5.9. OOV, sampling và representation: kết quả âm giúp loại hướng nào?

OOV alias nhận 0/2.088 Thunderbird OOV events và 0/953 HDFS OOV event-memberships; predictions không đổi trong sáu paired evaluations. HDFS metrics vẫn theo block. Admission rule hiện tại chưa sửa lỗi OOV, nhưng không suy mọi alias/semantic approach đều thất bại.

Coverage audit thấy 170/979 normal-train template classes không có trong mẫu linspace cũ. Sampler r2 giữ đủ 979 classes và toàn bộ 7.701 rare targets trong 300k unique targets, cùng 2.930 optimizer steps/seed. Tuy nhiên top-k F1 giảm ở 3/3 seeds, và fixed-parent NLL threshold cũng giảm recall mạnh. Thiếu target coverage không phải lời giải duy nhất: các missing classes chỉ đóng góp 3.055 normal detector-validation events, 0 anomalies; giả định sửa hoàn hảo riêng FP nhóm này vẫn để mean FPR khoảng 3.0076%.

LSA r3 trong cả 12 outcomes chỉ bắt 18 forced-OOV anomalies, bỏ sót 156.345 known-template anomalies. Các causal score checks xác nhận prototype có lexical-channel saturation và mean context làm mất thông tin thứ tự. Đây là thất bại của hashed-TFIDF/LSA/Ridge prototype cụ thể, không phải bác bỏ pretrained semantic models hoặc mọi normal-only family. Sampler r2 không tái lập LogSD; LSA r3 không tái lập LogRobust.

TB anomaly-OOV n=18 và HDFS normal-OOV n=3 không đạt subgroup support floors; không dùng chúng làm positive robustness claims. Thêm model seeds không làm tăng số anomaly examples độc lập.

Nguồn: [OOV report](../../reports/oov_study_v2.md), [sampler results](../../reports/coverage_sampling_results_v2r_r2.md), [LSA results](../../reports/semantic_lsa_results_v2r_r3.md).

## 5.10. Cô lập update operator A–E

**Bảng 5.7. Fixed-time Thunderbird V1 intervention, n=3 historical seeds/arm.** Cùng M0, selected UIDs và future windows 86–199; đây không phải policy trial trên validation mới.

| Arm | Operator | Future F1 mean | Mean normal FPR |
|---|---|---:|---:|
| A | Không update | 0.025697 | 44.10% |
| B | Chỉ vocabulary | 0.025697 | 44.10% |
| C | V1 SGD 5 epochs | 0.018997 | 60.11% |
| D | SGD 1 epoch | 0.021393 | 53.84% |
| E | Representative normal replay, 5 epochs | 0.027556 | 41.06% |

Vocabulary giữ 871 ở mọi arm, nên B=A là genuine no-op. Expanded random rows không giải thích được degradation của C trong case này. C/D có cùng training arrays và D weights bằng C sau epoch đầu: giảm intensity bớt hại nhưng vẫn chưa hơn A. E có F1 hơn A ở 3/3 seeds song FPR vẫn rất cao, không đạt readiness để adopt.

Các actual pools có zero source-labeled anomaly targets; clean training targets chưa đủ bảo đảm update có ích. E đồng thời đổi replay identities và contexts tạo từ chúng; chưa cô lập riêng coverage/frequency/context mediation. All future anomalies initial-OOV nên recall100% vẫn forced; anomaly-known support bằng 0. Không chọn “best arm” trên cohort đã biết để gọi là operator được xác nhận.

Nguồn: [intervention report](../../reports/update_intervention_v2.md), [arm summary](../../reports/tables/update_intervention_v2_summary.csv).

## 5.11. Kết luận theo RQ và H1/H2

| Câu hỏi/giả thuyết | Kết luận được hỗ trợ | Điều kiện giới hạn |
|---|---|---|
| RQ1 / H1 | Hai drift mechanisms làm static DeepLog suy giảm trong controlled BGL | Một parser/detector chính, replay/injection khác untreated chronology |
| RQ2 | Persistence/recurrence hữu ích trong một số cases; ablation xác định cả positive và null effects | Chưa robust với anomaly dài; guard độc lập không được chứng minh |
| RQ3 / H2 | Có conditional gains so static và trade-off delay–false updates | Không luôn thắng fixed/naive updates; stress có phản ví dụ; external/V2 chưa xác nhận chuyển giao |

H2 chỉ được hỗ trợ có điều kiện, không được chuyển thành kết luận superiority hoặc safety trên mọi scenario/duration. Ba tầng cần tách là chất lượng baseline, quyết định thời điểm và tác dụng operator: policy timing tốt không cứu được detector thiếu khả năng phân biệt, và clean selection không bảo đảm update tốt. Đây là đóng góp thực nghiệm về điều kiện và giới hạn của adaptation decision, chưa là một detector mới hoặc kết quả SOTA.

Nguồn: [RQ closure](../rq_traceability_v2_closure.md), [claim audit](../thesis_claim_audit_2026-12-08.md).

## 5.12. Điều kiện chuyển bước

V2/V2R có 20 detector fits và 109 logical evaluations, trong đó 103 baseline evaluations + 6 OOV; 15 historical update arms ghi riêng. Không cộng các đơn vị này thành independent n chung. Detector-validation đã được xem qua nhiều vòng; n=3/5 là model-seed variation, không phải nhiều temporal cohorts độc lập.

**V2-06 policy matrix giữ chưa chạy.** Policy-validation và HDFS exploratory evaluation chưa score; reserved Thunderbird UTC [2005-12-01, 2005-12-08) chưa mở, support chưa biết. Muốn mở tiếp cần baseline/operator đủ điều kiện, protocol/reference/trigger calibration, availability phù hợp và controlled adaptation GT. Không dùng holdout để chọn hướng development mới.

Historical original checkpoint/parser/full primary telemetry gaps vẫn còn. Hash verification và restored reconstructed models không thay thế evidence lịch sử chưa lưu. Chương threats sẽ phân tích các giới hạn về realism, exposure, seed/domain uncertainty, sample unit và causal attribution; chúng không làm mất giá trị của các phản ví dụ đã quan sát nhưng giới hạn độ rộng kết luận.

Nguồn: [final report](../../reports/final_validation_v2.md), [readiness decision](../final_validation_v2_decision.json). Nội dung tiếp theo của bản luận văn là các chương mở đầu/related work, threats và conclusion; hình thức, lịch chính thức và full-draft feedback còn chờ chốt.
