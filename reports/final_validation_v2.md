# Báo cáo chốt validation V2 và các vòng bổ sung V2R

Cập nhật **08/12/2026**. Phạm vi thực nghiệm chốt đến 05/12/2026. Lượt đóng báo cáo
ngày 08/12 chỉ tổng hợp, kiểm tra hashes và lưu trữ; không fit, inference hay mở thêm dữ liệu.

## 1. Kết luận chính

**Chưa có baseline đủ ba gate trên Thunderbird hoặc HDFS_v1 trong các cấu hình đã đăng ký.**
Vì vậy chưa chọn detector/operator mới và chưa chạy ma trận policy V2-06. V2-07 đóng
phạm vi exploratory đã thực hiện, gồm cả các kết quả bất lợi; không phải một confirmatory test.

Thunderbird có hướng chẩn đoán đáng chú ý: NLL×2 từ DeepLog cũ đạt F1 trung bình
0,947326, nhưng hai seeds còn FPR hơi vượt 1%. HDFS thể hiện trade-off khác: DeepLog
có FPR thấp nhưng recall chưa đủ; PCA tăng recall ở ngưỡng rộng bằng cách chấp nhận
nhiều false positive. OOV alias, sampler và prototype LSA chưa giải quyết được các lỗi này.

Đóng góp được hỗ trợ hiện tại là phân tích điều kiện và giới hạn của quyết định thích
nghi. BGL cho thấy lợi ích trong một số kịch bản được kiểm soát, đồng thời stress test
đã tạo phản ví dụ với anomaly kéo dài. Bằng chứng không hỗ trợ claim policy luôn tốt
hơn mọi đối chứng, buffer luôn an toàn, hoặc phương pháp đã tổng quát qua mọi detector.

## 2. BGL: bằng chứng gốc và giới hạn còn giữ nguyên

Primary có 120 runs: 6 scenarios × 4 methods × 5 model seeds. Replay/injections được
kiểm soát; S6 là không chèn drift trên backbone đã thiết kế, không phải chứng minh raw
chronology tự nhiên không có drift. Bảng sau là overall F1, mean giữa 5 seeds.

| Scenario | Static | Periodic | Naive | Proposed |
|---|---:|---:|---:|---:|
| S1: frequency đột ngột | 0,286 | 0,893 | 0,921 | 0,715 |
| S2: frequency từ từ | 0,245 | 0,994 | 0,883 | 0,793 |
| S3: template emergence đột ngột | 0,045 | 0,320 | 0,177 | 0,259 |
| S4: template emergence từ từ | 0,045 | 0,512 | 0,420 | 0,302 |
| S5: anomaly ngắn | 0,992 | 0,943 | 0,653 | 0,992 |
| S6: không chèn drift | 0,965 | 0,997 | 0,965 | 0,965 |

Proposed có lợi so static ở S1–S4, giữ chất lượng trên S5 ngắn, nhưng không luôn có
overall F1 cao nhất. Delay trung bình S1–S4 là 5,0 / 11,8 / 5,0 / 8,0 cửa sổ. F1 sau
update khác overall F1: S1/S2 khoảng 0,993, S3 0,526, S4 **0,483** theo bảng đã audit.

180 ablation runs cho thấy persistence tạo trade-off giữa độ trễ và sự thận trọng.
Bỏ transient guard cho kết quả như policy đầy đủ trong protocol đã thử; không có bằng
chứng độc lập rằng guard đem lại thêm khả năng phân biệt anomaly và benign drift.

Stress có 48 test executions, mỗi case/method dùng 3 seeds; 12 validation smoke runs
ghi riêng. Với burst S7/S8 dài 10/20 cửa sổ, proposed tạo 2 false update requests/seed
ở cả ba seeds; FAR = 2/70 = 2,857%. Recovery F1 khoảng 0,099/0,097, so static khoảng
0,964. FAR bằng 0 trong primary không được mở rộng sang các stress cases này.

![BGL primary và stress](advisor_2026-11-26/fig1_bgl_primary_stress.png)

Hình 1. Mean ± sample SD: primary n=5; stress recovery n=3, cùng vùng recovery 240–259.
Không dùng recovery F1 thay overall F1. Nguồn: [primary audit](analysis_audit_v1.md),
[ablation](ablation_study.md), [stress](stress_testing.md).

Initial BGL refit dùng normal labels offline ở windows 0–189 trước test 190–259.
Danh tính checkpoint/parser state primary lịch sử vẫn còn khoảng trống; hashes khớp
và checkpoint tái dựng không khôi phục được bằng chứng lịch sử chưa lưu.

## 3. External V1: chuyển giao chưa được xác nhận

| Dataset và phương pháp | Đơn vị | Test F1 mean ± sample SD | Phạm vi diễn giải |
|---|---|---:|---|
| Thunderbird static | Event | 0,025096 ± 0,000371 | Refit detector, giữ V1 settings |
| Thunderbird proposed | Event | 0,018666 ± 0,000720 | Thấp hơn static ở 3/3 seeds |
| HDFS_v1 static | Block | 0,402602 ± 0,082652 | Chưa chạy adaptation policies |

Thunderbird V1 dùng 2 triệu dòng đầu: train/validation không có alerts, còn 6.590 alerts
test đều initial-OOV và bị buộc báo anomaly. Recall 100% chưa chứng minh khả năng phát
hiện anomaly dùng template đã biết. HDFS V1 purge 151.372 blocks vượt ranh giới thời gian
(26,32%), chỉ còn 3.327 normal training blocks; đây là một nguồn selection bias cần giữ rõ.

Hai domain khác đơn vị và population; không gộp event-F1 với block-F1 để xếp hạng.
Natural anomaly labels không phải adaptation ground truth, nên AD/FAR native là N/A.
Nguồn: [tổng hợp external V1](external_validation_summary_v1.md).

## 4. Validation V2: baseline và các nhánh bổ sung

V2 tái sử dụng một phần dữ liệu đã quan sát ở V1. Detector-validation tiếp tục được
dùng cho development qua nhiều vòng; thêm seed không tạo holdout độc lập. Không dùng
chênh lệch V1 test và V2 validation để tuyên bố cải thiện held-out.

| Population | Thunderbird | HDFS_v1 |
|---|---:|---:|
| Đơn vị | Event | Block/recorded trace |
| Normal train | 1.993.410 events | 108.683 blocks |
| Detector-validation | 2.000.000 events | 114.932 blocks |
| Normal / anomaly ở detector-validation | 1.843.637 / 156.363 | 112.353 / 2.579 |
| Policy-validation, chưa score | 1.720.000 events | 115.096 blocks |

HDFS khôi phục toàn bộ 575.061 blocks, gán split bằng thời điểm cuối được ghi nhận.
Đây là offline recorded-trace classification; last-observed timestamp không xác nhận
online block closure. 230.111 exploratory-evaluation blocks vẫn chưa score. HDFS chưa
có holdout độc lập trong phạm vi này. Thunderbird giữ [01/12, 08/12/2005) UTC chưa mở;
support của reservation chưa được xác nhận, không được hứa trước một test đủ support.

Gate của project được giữ nguyên qua các vòng: **normal FPR ≤1%, anomaly recall ≥80%,
coverage ≥99% ở từng seed/run**. Mean đạt không đủ nếu một seed trượt. Bảng dưới là
các điểm chẩn đoán tiêu biểu; không phải danh sách baseline đã được adopt.

| Dataset / cấu hình | Runs | F1 mean | Mean FPR | Mean recall | Gate |
|---|---:|---:|---:|---:|---|
| TB: DeepLog L20/k9 continuous | 3 | 0,844339 | 3,1733% | 100% | Trượt FPR |
| TB: cached NLL×2 | 3 | 0,947326 | 0,8960% | 99,4807% | Hai seeds trượt FPR |
| TB: sampler r2, top-k9 | 3 | 0,728498 | 4,4447% | 87,5444% | Trượt FPR; một seed trượt recall |
| TB: sampler r2, NLL giữ ngưỡng cũ | 3 | 0,228868 | 1,0142% | 17,8992% | Trượt |
| TB: LSA r3 q0,995 hoặc q0,999 | 3 mỗi q | 0,000227 | 0,1123% | 0,0115% | Trượt recall |
| HDFS: DeepLog L20/k9 | 3 | 0,662889 | 0,2172% | 54,2588% | Trượt recall |
| HDFS: composition PCA q0,95 | 1 deterministic | 0,611785 | 2,8001% | 97,8286% | Trượt FPR |

TB NLL×2 có FPR từng seed 1,0370% / 1,0107% / 0,6403%. Không chọn seed303 làm kết
quả đại diện để cho candidate qua gate. Đây là grid hữu hạn đã đăng ký; chưa đánh giá
mọi threshold có thể có. HDFS PCA không được nhân cùng predictions thành ba seed runs.

![Operating points V2R r1](figures/baseline_followup_v2r_frontier.png)

Hình 2. Các operating points thực chạy từ grid r1. Đường nối không phải outcomes của
threshold trung gian. Xem [V2 baseline](baseline_validation_v2.md) và [V2R r1](baseline_followup_results_v2r.md)
để đọc đầy đủ candidates, SD, FP/FN và subgroup support.

Các kết quả âm cần giữ nguyên:

- **OOV alias:** 0/2.088 TB OOV events và 0/953 HDFS OOV event-memberships được nhận;
  predictions không đổi trong sáu paired evaluations. HDFS metrics vẫn theo block.
- **Coverage/sampler:** mẫu cũ bỏ sót 170/979 normal-train template classes của TB.
  Sampler r2 giữ đủ 979 classes và 7.701 rare targets trong 300k unique targets, nhưng
  F1 giảm ở cả ba seeds. Nhóm thiếu target chỉ có 3.055 normal validation events và
  không có anomaly. Sửa hoàn hảo FP riêng nhóm này, giữ các quyết định khác như cũ,
  vẫn để mean FPR khoảng 3,0076%. Coverage thiếu không giải thích toàn bộ lỗi baseline.
- **LSA causal r3:** cả 12 outcomes chỉ bắt 18 forced-OOV anomalies, bỏ sót 156.345
  known-template anomalies. 192 raw causal traces đã xác minh score. Prototype có
  lexical-channel saturation và mean context mất thứ tự; không suy rằng mọi semantic
  detector hoặc mọi normal-only method đều không hiệu quả.
- **Support:** TB anomaly-OOV n=18 và HDFS normal-OOV n=3 không đủ positive subgroup
  claims theo floors đã khóa. Thêm seed không tăng số anomaly examples độc lập.

Nguồn: [OOV study](oov_study_v2.md), [sampler r2](coverage_sampling_results_v2r_r2.md),
[LSA r3 và diagnostic score](semantic_lsa_results_v2r_r3.md).

## 5. Update operator: dữ liệu được chọn sạch vẫn chưa đủ

Diagnostic A–E dùng cùng checkpoint M0, thời điểm sau window85 và selected input UIDs
trên Thunderbird V1; 5 arms × 3 historical seeds, chấm cùng future86–199. Đây không
phải policy tự quyết định update trên validation mới.

| Arm | Can thiệp | Future F1 mean | Mean FPR |
|---|---|---:|---:|
| A | Không update | 0,025697 | 44,10% |
| B | Chỉ vocabulary | 0,025697 | 44,10% |
| C | SGD V1, 5 epochs | 0,018997 | 60,11% |
| D | SGD V1, 1 epoch | 0,021393 | 53,84% |
| E | Representative normal replay, 5 epochs | 0,027556 | 41,06% |

Vocabulary không mở rộng thực tế nên B=A. C/E cùng 40k targets và 395 optimizer steps;
D có 79 steps. E tốt hơn A về F1 ở 3/3 seeds nhưng vẫn FPR rất cao; không adopt operator.
Source-labeled contamination bằng 0 không bảo đảm update có ích. Future anomaly-known
support bằng 0 nên recall100% bị chi phối bởi forced OOV; replay thay cả sample identities
và contexts, chưa tách riêng cơ chế coverage. Nguồn: [update intervention](update_intervention_v2.md).

## 6. Trả lời RQ và giới hạn claim

Giữ nguyên RQ/H1/H2 canonical từ đề cương. [Ma trận cập nhật cho V2](../docs/rq_traceability_v2_closure.md)
bổ sung bằng chứng, không thay hoặc ghi đè ma trận lịch sử.

- **RQ1/H1:** controlled BGL hỗ trợ nhận định hai dạng drift làm suy giảm static
  DeepLog trong protocol đã thử. External chronology còn nhiều confounds; không quy
  toàn bộ lỗi sang concept drift khi chưa có ground truth thích nghi.
- **RQ2:** drift/template/distribution evidence và persistence có ích trong một số
  controls, nhưng chưa phân biệt vững anomaly kéo dài với drift cần học. Guard độc
  lập chưa được chứng minh; semantic prototype mới không giải quyết được giới hạn này.
- **RQ3/H2:** có bằng chứng lợi ích có điều kiện và trade-off safety–latency; có phản
  ví dụ trực tiếp với burst dài. Không hỗ trợ phát biểu policy luôn thắng fixed updates
  hoặc an toàn trên mọi duration. V2 chưa có policy matrix hợp lệ để mở rộng claim.

Mean±SD là biến thiên model seeds trên cùng population, không phải uncertainty qua
các môi trường độc lập. Giữ event/block denominators, prevalence, short-block coverage,
retrospective HDFS availability và mọi negative/no-op outcomes. Hash verification và
restore của các models đã lưu không thay thế historical checkpoint identity còn thiếu.

## 7. Accounting, lưu trữ và điều kiện chuyển bước

| Nhóm V2/V2R | Detector fits | Logical evaluations | Ghi chú |
|---|---:|---:|---|
| V2 baseline grid/contrasts/OOV-only anchors | 12 | 59 | 48 grid +9 contrasts +2 deterministic anchors |
| V2-04 OOV alias | 0 | 6 | Predictions không đổi |
| V2R r1 NLL + PCA | 2 | 26 | 18 cached NLL +8 PCA evaluations |
| V2R r2 sampler | 3 | 6 | 3 validation population forwards |
| V2R r3 LSA family | 3 | 12 | IDF1/SVD3/ridge3 fitted components trong3 composite fits |
| Tổng V2/V2R | **20** | **109** | Baseline evaluations103 +OOV study6 |

15 historical update arms và các BGL/V1 experiments ghi riêng, không cộng populations
thành một thống kê chung. Ngày đóng 08/12 không tạo thêm fit, model forward hay logical
evaluation; chỉ đối chiếu các artifacts/summary đã lưu.

Source/config/data/checkpoint/prediction hashes và thứ tự các gói E được ghi ở
`artifacts/v2_plan/07/final_validation_v2_r1/`. Gói baseline đầu dùng thư mục `payload/`,
các incremental packages dùng relative paths từ package root; restore index phải dùng
đúng layout. Gói đóng cuối chứa source/control/reports mới và index tới các payload cũ
đã kiểm tra, không phải một file backup độc lập chứa lại mọi dataset.

Xem [quyết định chốt scope](../docs/final_validation_v2_decision.json),
[hướng dẫn khôi phục](../docs/final_validation_v2_reproduction.md),
[backup verification](../docs/final_validation_v2_backup.json).
E là bản sao cùng máy. Source workspace còn thay đổi chưa commit; freeze dùng bytes/
SHA-256 và git-state capture, không gọi HEAD là một release commit chứa mọi thay đổi.

**V2-06 giữ chưa chạy.** Muốn mở tiếp cần protocol/ngân sách mới, baseline được chấp
nhận trên development, operator phù hợp, reference/trigger calibration, causal availability
và controlled adaptation GT. Holdout chỉ dành cho xác nhận sau khi lựa chọn đã khóa,
không dùng để chọn hướng mới. Nếu thay đổi mục tiêu nghiệm thu/gates hoặc phạm vi
luận văn, cần quyết định rõ với GVHD; báo cáo này không tự thay yêu cầu của đề tài.
