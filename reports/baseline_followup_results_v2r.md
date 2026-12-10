# V2R-02/03/04 — Baseline follow-up results

Ngày 04/12/2026. Thực hiện sau khi người dùng thông báo đã được thầy cho phép.
Thiết kế r1 ngày19/11 giữ nguyên. **Cả hai domain: no-adoption trong grid đã đăng ký.**
Kết quả vẫn development/exploratory; không dùng làm xác nhận holdout hoặc bằng chứng adaptation.

## Thunderbird: NLL cải thiện chất lượng, chưa vượt gate từng seed

NLL×2: F1 mean **0,947326**, so parent top-k9 continuous **0,844339**.
Mean FPR **0,8960%**, recall **99,4807%** (xem bảng từng seed bên dưới để lấy giá trị chính xác).
Mean dưới1% chưa đủ: seed101 FPR **1,0370%**, seed202 **1,0107%**;
chỉ seed303 (**0,6403%**) đạt FPR gate, nên config×2 không eligible.
Không mở grid nhỏ hơn hoặc chọn seed đẹp sau khi xem outcomes. Ngưỡng×4/8/16 làm mất
phần lớn anomaly recall; OOV vẫn forced alert ở mọi candidate.

| seed | threshold | fp | fn | f1 | normal_fpr | recall |
|---|---|---|---|---|---|---|
| 101 | 7,610864 | 19.119 | 1.636 | 0,937146 | 0,010370 | 0,989537 |
| 202 | 7,680196 | 18.634 | 11 | 0,943730 | 0,010107 | 0,999930 |
| 303 | 7,650674 | 11.804 | 789 | 0,961102 | 0,006403 | 0,994954 |

## HDFS: composition bắt thêm FN nhưng tăng FP

q0,95: cả hai feature views cho F1 **0,611785**, recall **97,8286%**, FPR **2,8001%**;
không đạt FPR≤1%. q0,99 có FPR~0,795–0,797% nhưng recall~47,93–49,24%.
q0,995/0,999 tiếp tục giảm FPR và recall. Thêm log-length không tạo operating point
đạt đồng thời các gate. Tất cả114.932 blocks, kể cả trace ngắn, vẫn được chấm; coverage100%.
Đây là2 actual deterministic PCA fits, không phải3-seed replication.

So L20/k9 F1 mean0,662889, count PCA chưa cho baseline thay thế theo gate. Bảng paired
ghi riêng known FN được bắt thêm và known TP bị mất với từng DeepLog parent seed;
không gộp3 parent comparisons thành3 PCA fits. HDFS tiếp tục là offline complete
recorded-trace classification; không có online block-closure claim.

Ở q0,95, PCA bắt thêm 1.124 known-only anomalies mà mỗi DeepLog seed bỏ sót,
đồng thời mất 0–1 known TP. Tuy nhiên, nó thêm 3.035–3.060 normal FP và bỏ được
101–174 normal FP cũ. Như vậy có tín hiệu bổ sung về detection, nhưng trade-off FP
chưa cho phép chọn PCA làm baseline. Không thử ghép ensemble trong revision này.

## Toàn bộ candidates (FPR/recall dưới dạng tỷ lệ0–1)

| dataset | candidate | runs | mean_f1 | mean_fpr | maximum_fpr | mean_recall | eligible |
|---|---|---|---|---|---|---|---|
| thunderbird | nll_scale_x0.5 | 3 | 0.559025 | 0.135221 | 0.149690 | 1.000000 | False |
| thunderbird | nll_scale_x1 | 3 | 0.716297 | 0.067351 | 0.076059 | 1.000000 | False |
| thunderbird | nll_scale_x2 | 3 | 0.947326 | 0.008960 | 0.010370 | 0.994807 | False |
| thunderbird | nll_scale_x4 | 3 | 0.000226 | 0.001620 | 0.002586 | 0.000115 | False |
| thunderbird | nll_scale_x8 | 3 | 0.000227 | 0.001123 | 0.001123 | 0.000115 | False |
| thunderbird | nll_scale_x16 | 3 | 0.000227 | 0.001123 | 0.001123 | 0.000115 | False |
| hdfs_v1 | relative_count_q0.95 | 1 | 0.611785 | 0.028001 | 0.028001 | 0.978286 | False |
| hdfs_v1 | relative_count_q0.99 | 1 | 0.525064 | 0.007948 | 0.007948 | 0.479256 | False |
| hdfs_v1 | relative_count_q0.995 | 1 | 0.571118 | 0.000472 | 0.000472 | 0.407910 | False |
| hdfs_v1 | relative_count_q0.999 | 1 | 0.571118 | 0.000472 | 0.000472 | 0.407910 | False |
| hdfs_v1 | relative_count_plus_log_length_q0.95 | 1 | 0.611785 | 0.028001 | 0.028001 | 0.978286 | False |
| hdfs_v1 | relative_count_plus_log_length_q0.99 | 1 | 0.535413 | 0.007966 | 0.007966 | 0.492439 | False |
| hdfs_v1 | relative_count_plus_log_length_q0.995 | 1 | 0.575676 | 0.000498 | 0.000498 | 0.412951 | False |
| hdfs_v1 | relative_count_plus_log_length_q0.999 | 1 | 0.575676 | 0.000498 | 0.000498 | 0.412951 | False |

## Coverage train-only

Thunderbird: mẫu 300.000 targets bỏ sót 170/979 template classes của normal train;
cả 170 đều thuộc nhóm hiếm theo rule đã khóa (≤100 training events). Sample giữ
142.319/763.620 context+target hashes (18,64%), bỏ sót 1/4.533 hosts. HDFS giữ đủ
18 template classes nhưng chỉ giữ 21.975/70.784 context hashes (31,05%) và không
lấy target ở 849/108.683 training blocks. Các tỷ lệ này đo sampling coverage,
không phải tỷ lệ event được detector chấm hay anomaly recall.

| dataset | candidate_targets | sampled_targets | candidate_context_hashes | sampled_context_hashes | total_templates | missed_templates | rare_templates | rare_templates_missed | total_sequences | missed_sequences |
|---|---|---|---|---|---|---|---|---|---|---|
| thunderbird | 1993410 | 300000 | 763620 | 142319 | 979 | 170 | 547 | 170 | 4533 | 1 |
| hdfs_v1 | 2589194 | 300000 | 70784 | 21975 | 18 | 0 | 6 | 0 | 108683 | 849 |

Audit tái dựng normal-filtered causal contexts L20 theo cách nối cũ, xác minh UIDs
của300k sampled targets cùng thứ tự ở3 seeds và đúng linspace sampling. Hash64 là
chỉ báo coverage, không chứng minh uniqueness không collision.5 epochs là lặp tiếp xúc,
không phải1,5 triệu targets độc lập. Thiếu coverage chưa xác lập nguyên nhân gây FP/FN.
Không tự mở sampler retraining: revision này không có ngân sách cho nhánh đó; phải
đăng ký riêng rule lấy mẫu, giữ steps/epochs/control và tích lũy budget trước outcomes.

## Điều kiện tiếp tục và phạm vi chưa chạy

- V2R-02/03 hoàn tất. V2R-04.1 audit hoàn tất;04.2 quyết định chưa mở retraining r1.
-04.3/04.4 sampler experiment và05 family mới deferred; chưa có predictions/fits cho chúng.
- Không chọn baseline mới; gates mỗi run vẫn FPR≤1%, recall≥80%, coverage≥99%.
- Chưa chọn operator, chưa hiệu chỉnh policy/reference/trigger cho score mới.
- Policy-validation, HDFS exploratory-evaluation và TB holdout chưa score/mở.
- TB anomaly-OOV n18/HDFS normal-OOV n3 vẫn không đủ positive subgroup claims.
- AD/FAR native vẫn N/A; FPR phát hiện khác FAR quyết định thích nghi.

## Accounting và bằng chứng

Actual thêm2 detector fits +26 logical evaluations (18TB,8HDFS),0TB new model forwards,
2training-only coverage jobs. Cumulative baseline14fits/85evals; gồm6OOV cũ thành91evals.
15historical update arms ghi riêng. Recount từ saved predictions không tạo thí nghiệm mới.
PCA restore equivalence đã được runner kiểm tra. Postprocess độc lập kiểm đếm26 metrics,
104subgroups,42paired populations; time/length bins chỉ mô tả, không là independent n.
Nguồn hash trước/sau runner giữ nguyên; preservation/backup được ghi riêng sau khi đóng.

Tables: `reports/tables/baseline_followup_v2r_summary.csv`, `baseline_followup_v2r_coverage.csv`.
Audit: `artifacts/v2r/analysis_2026-12-04_r1/` (recount, groups, paired, hdfs_known_fn, bins).
Exposure revision mới: `docs/baseline_followup_exposure_v2r.csv`; giữ r4 upstream nguyên trạng.

![FPR–recall frontier, fixed grid](figures/baseline_followup_v2r_frontier.png)

Hình: các cấu hình thực chạy trên cùng detector-validation. Vùng tô nhẹ là FPR≤1% và
recall≥80%. Đường nối chỉ để đọc các điểm grid, không hàm ý đã đánh giá ngưỡng trung gian.
PCA nối các train quantiles; TB nối six multipliers riêng từng model seed.
