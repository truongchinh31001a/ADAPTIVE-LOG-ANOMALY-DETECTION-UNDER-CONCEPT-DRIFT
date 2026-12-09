# V2R-04.3/04.4 — Kết quả một sampling contrast trên Thunderbird

Ngày05/12/2026. Protocol/config r2 khóa trước scientific fits. Đây là vòng development
trên split đã quan sát; không có holdout mới, không có HDFS/model family thử thêm.

## Kết luận theo gate đã đăng ký

Không rule nào đạt đồng thời gate ở cả3seeds; **no-adoption**.

Primary top-k9: F1 trung bình giảm **0,844339 → 0,728498**, FPR tăng
**3,1733% → 4,4447%**, recall giảm **100% → 87,5444%**. F1 giảm ở cả ba paired seeds.
NLL giữ ngưỡng cũ: F1 **0,947326 → 0,228868**, recall **99,4807% → 17,8992%**.
Kết quả bác bỏ sampler cụ thể này làm phương án cải thiện baseline trong scope r2;
không bác bỏ mọi sampler hay mọi operating point NLL chưa được đánh giá.

| candidate | parent_f1 | new_f1 | new_f1_sd | parent_fpr | new_fpr | parent_recall | new_recall | maximum_new_fpr | minimum_new_recall | eligible |
|---|---|---|---|---|---|---|---|---|---|---|
| top_k9 | 0.844339 | 0.728498 | 0.098794 | 0.031733 | 0.044447 | 1 | 0.875444 | 0.051427 | 0.730454 | False |
| nll_fixed_parent_x2 | 0.947326 | 0.228868 | 0.314878 | 0.00896 | 0.010142 | 0.994807 | 0.178992 | 0.012768 | 0.000787 | False |

Các cột FPR/recall dùng tỷ lệ0–1; F1 mean±sampleSD giữa3model seeds trên cùng population,
không phải3environments độc lập. Primary top-k9 so cùng parent rule để đo sampler;
secondary NLL giữ nguyên2×numeric parent score_scale từng seed, không fit lại threshold.
Own training score_scale mới được lưu trong checkpoint nhưng không dùng chọn ngưỡng.

## Toàn bộ seeds, kể cả kết quả bất lợi

| candidate | seed | fp | fn | precision | recall | f1 | normal_fpr | coverage |
|---|---|---|---|---|---|---|---|---|
| top_k9 | 101 | 84796 | 15248 | 0.624649 | 0.902483 | 0.738292 | 0.045994 | 1 |
| nll_fixed_parent_x2 | 101 | 17960 | 147486 | 0.330775 | 0.056772 | 0.09691 | 0.009742 | 1 |
| top_k9 | 202 | 66225 | 1033 | 0.70109 | 0.993394 | 0.82203 | 0.035921 | 1 |
| nll_fixed_parent_x2 | 202 | 23540 | 81400 | 0.761023 | 0.479416 | 0.588254 | 0.012768 | 1 |
| top_k9 | 303 | 94812 | 42147 | 0.546415 | 0.730454 | 0.625171 | 0.051427 | 1 |
| nll_fixed_parent_x2 | 303 | 14596 | 156240 | 0.008357 | 0.000787 | 0.001438 | 0.007917 | 1 |

![Paired controls and sampler](figures/coverage_sampling_v2r_r2.png)

Mỗi cột là một model seed thực. Đường đứt đánh dấu gateFPR1%/recall80%.
Hai rule dùng chung một lượt forward/seed; không tính thành6model fits.

## Coverage và kiểm soát can thiệp

| unique_targets | templates | rare_candidate_targets | rare_sampled_targets | original_missed_templates | new_missed_templates | old_sampled_context_hashes | new_sampled_context_hashes | candidate_context_hashes | new_sampled_hosts | candidate_hosts | duplicate_target_exposures | per_seed_epoch_target_exposures | hash_not_collision_free_proof |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 300000 | 979 | 7701 | 7701 | 170 | 0 | 142319 | 142971 | 763620 | 4531 | 4533 | 0 | 1500000 | True |

Sampler giữ mọi normal target thuộc template≤100occurrences, một middle occurrence
mỗi nonrare template, rồi linspace trên phần còn lại; chronological order và contexts
được dựng trước khi chọn target. Không lặp target. Unique context+target dùng hash64,
không chứng minh không collision.300k targets lặp5epochs tạo1,5m target exposures/seed,
không phải dữ liệu mới. Training vocabulary, model initialization, causal contexts,
architecture/optimizer, learning rate và2930steps giữ như đối chứng.

Coverage tốt hơn về template không tự bảo đảm FP/FN tốt hơn. Đây là tác động của cả
sampling rule, gồm identities, tần suất tiếp xúc và induced minibatches; chưa cô lập
riêng rare-template admission. Không tái hiện đầy đủ LogSD hay chứng minh mọi dạng
frequency bias đã được giải quyết. Sampler không dùng validation labels hay counts.

## Phân tích bổ sung sau khi thấy seed101

Phân nhóm theo template đã có/không có target trong parent sample được bổ sung sau
khi thấy seed101, nên đây là post-hoc descriptive analysis. Quy tắc nhóm chỉ dùng
normal-train ledger; labels detector-validation chỉ vào metrics. Phân tích không dùng
để chọn sampler, threshold hoặc đổi gate; không có predictions mới.

| candidate | group | units | anomalies | parent_recall | sampler_recall | parent_fpr | sampler_fpr |
|---|---|---|---|---|---|---|---|
| top_k9 | known_unsampled_in_parent | 3055 | 0 | N/A | N/A | 1 | 0.986143 |
| top_k9 | known_sampled_in_parent | 1994857 | 156345 | 1 | 0.875429 | 0.029034 | 0.041806 |
| top_k9 | initial_oov | 2088 | 18 | 1 | 1 | 1 | 1 |
| nll_fixed_parent_x2 | known_unsampled_in_parent | 3055 | 0 | N/A | N/A | 0.994544 | 0.958756 |
| nll_fixed_parent_x2 | known_sampled_in_parent | 1994857 | 156345 | 0.994806 | 0.178897 | 0.006206 | 0.007451 |
| nll_fixed_parent_x2 | initial_oov | 2088 | 18 | 1 | 1 | 1 | 1 |

Các supports là cùng population ở3seeds; không nhân sốevents thành3datasets độc lập.
Nhóm initial-OOV có18anomalies, không đủ positive subgroup claim. Phân nhóm theo target
template chưa tách được tác động context, frequency hay dataset labelling semantics.

Điểm rút ra: nhóm template có normal-train candidates nhưng không có target ở parent
sample chỉ đóng góp **3.055 normal validation events và 0 anomaly**. Toàn bộ
156.345 known-template validation anomalies thuộc template đã có target ở parent sample.
Vì thế, mất recall mới nằm trong nhóm known-sampled, không phải nhóm170template thiếu target.
Nếu chỉ sửa hoàn hảo 3.055 false positives của nhóm thiếu target và giữ các quyết định
khác như parent top-k9, mean FPR vẫn **3,0076%**, cao hơn gate1%. Đây là bound hậu nghiệm
trên đúng population này; không chứng minh thiếu coverage không ảnh hưởng ở nơi khác.

Độ phủ context-hash tăng nhẹ **142.319 → 142.971** (18,64% → 18,72% số candidate hashes),
còn hosts có sampled target giảm **4.532 → 4.531** trên tổng4.533hosts. Coverage theo
template, context và host là các khái niệm khác nhau; không đồng nhất với inference coverage100%.

## Độ tin cậy và giới hạn

Initial-known/OOV, UIDs và nhãn từng event khớp parent; warmup gồm mọi observed train
message nhưng fit chỉ normal train. Toàn bộ inference contexts hash và1099saved
context samples khớp parent; không có reset-window/context thay đổi ngoài sampler.
PCA/HDFS và kết quả r1 giữ nguyên.24group audits và100k-event time bins là mô tả;
TB anomaly-OOV n18 không đủ positive subgroup claim. AD/FAR native vẫnN/A.
Checkpoints restore khớp fingerprint và predictions/NLL trên1024normal-train contexts.
Không chấm thêm population khi recount saved predictions; không chọn best seed.

## Accounting, bảo toàn và bước còn mở

Thêm3actual fits,6logicalevaluations,3full validation population forwards;6bounded
restore-sample forwards ghi riêng. Tổng baseline17fits/91evals; gồm6OOVcũ thành97evals;
15historical update arms ghi riêng. Smoke là seed101 thực, không có fit thử bị giấu.
9tests đạt, Ruff/format vàmypy module mới đạt; mọi guard nguồn/inputs giữ nguyên.

V2R-04.3/04.4 đã thực hiện; V2R-05 family mới chưa mở. Baseline được chọn nếu có vẫn
cần operator/reference/trigger validation trước policy. Nếu không eligible, giữ nguyên
failure; không sửa sampler/grid/gates sau outcomes. HDFS vẫnoffline, chưa có operator
vàonline closure protocol. Policy-validation/exploratory-eval/TB holdout chưa mở.

Evidence: `artifacts/v2r/04/coverage_sampling_v2r_r2/analysis/` gồm paired FP/FN,
24groups,timebins,coverage vàdecision. Source/UIDs/arrays/checkpoints nằm ở control
vàper-seed artifacts mới. Exposure mới:`docs/coverage_sampling_exposure_v2r_r2.csv`.
Backup cùng máy E được xác minh ở `docs/coverage_sampling_backup_v2r_r2.json` khi đóng;
giữ nguyên payload backups cũ và các báo cáo phản ví dụ/no-op r1.
