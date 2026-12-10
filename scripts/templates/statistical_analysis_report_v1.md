# Phân tích thống kê Draft 2

Session: **`{session_id}`**; outputs và provenance manifest tại
`artifacts/bgl/statistics_draft2/{session_id}/`.

Ngày: 18/11/2026. Phân tích bổ sung trên primary V1 đã quan sát; baseline `{git_commit}`.
[Protocol V1](../docs/statistical_analysis_protocol_v1.md) được chốt trước khi tính effects.
Không tune hoặc thay detector/policy/metrics/primary artifacts.

## 1. Kết quả chính và phạm vi

Primary gồm 120 runs, 6 scenarios × 4 methods × 5 seeds. Đơn vị phân tích là paired seed trong
từng scenario, n=5; các scenarios không được gộp thành independent replicates. Bảng dưới dùng
mean/sample SD, N/A giữ nguyên. Raw results tiếp nối các đính chính từ
[D2-02](analysis_audit_v1.md).

{overview_table}

Proposed phục hồi detection quality so với static trên S1-S4 trong protocol này, có zero
observed FAR và ít updates hơn periodic. Overall F1 thường thấp hơn policy phản ứng nhanh hơn;
post-update F1 và overall F1 phản ánh các khoảng thời gian khác nhau. Không coi post-update F1
cao là bằng chứng tự thân rằng policy có overall quality tốt hơn.

## 2. Data integrity, pairing và uncertainty

Input: `artifacts/bgl/test_primary_fixed/results_raw.csv`, SHA-256 `{primary_sha256}`. Script
xác minh đúng 120 unique combinations; từng source metrics/ground truth giữ đúng hash baseline
D2-01 và khớp D2-02 stream evidence. Trong mỗi paired method comparison,
seed/magnitude/scenario và stream hash phải khớp; rows được align theo seed, không theo vị trí.

Summary lưu n/mean/sample SD/min/max theo từng metric; null không thành 0. [Per-seed
results](tables/per_seed_results.csv), [method summary](tables/scenario_method_summary.csv),
[paired effects](tables/paired_effects.csv) và [effect
summary](tables/paired_effect_summary.csv) có đủ eligibility/exclusion reasons, denominators và
source artifact references.

Uncertainty dùng exhaustive paired-seed bootstrap: resample nguyên cặp, tương đương resample
differences; n=5 có 5^5=3.125 ordered samples. Percentile 95% lấy bằng `inverted_cdf`, không
RNG/Monte Carlo seed. Intervals exploratory vì n nhỏ, không bảo đảm population coverage, không
thay external validation. Constant differences có thể cho interval zero-width; điều đó không
chứng minh universal safety/invariance. Không p-values, không pooling events/windows/scenarios
để tăng n giả tạo.

## 3. RQ1 — Ảnh hưởng lên static detector

**Evidence:** paired static drift minus static S6 theo cùng seed, với controlled interventions
khác streams:

{rq1_table}

**Answer:** cả frequency drift và benign template emergence đều làm giảm F1 của static
detector; emergence suy giảm lớn trong thiết kế này. S5 là transient-anomaly control, không
phải no-anomaly stream. **Limitation:** so với S6 là seed-aligned intervention contrast, không
same-stream method contrast; cùng BGL stationary backbone, một detector family và thiếu
original serialized checkpoint identity ở D2-02.

## 4. Paired effects: proposed minus baseline

Positive F1 difference có lợi cho proposed; negative có lợi cho comparator. Sign counts là số
seed positive/negative/zero, không phải p-value. Mỗi row có 5 pairs; interval được tính trong
scenario/comparator tương ứng.

{paired_table}

![Paired overall F1 effects](figures/statistics_paired_f1.png)

Các effects FAR/update/miss/false-action/observed AD nằm trong CSV; n eligible có thể 0. Không
được lấy censored static AD trừ observed proposed AD rồi diễn giải như latency difference.
Update count thấp hơn không tự động tốt nếu detector không phục hồi; đọc đồng thời F1, miss và
FAR.

## 5. AD, missed adaptations và censoring

`adaptation_delay` gốc được giữ ở `ad_v1_stored`. Với missed episode, nó là censor horizon;
`ad_observed` để trống. Static missed 5/5 trên S1-S4 nên không có observed AD và không có
eligible paired AD effect với static. Controls S5/S6 không có drift, AD=N/A; không đặt AD=0.

{delay_table}

AD differences giữa proposed và periodic/naive chỉ tính trên pairs cả hai có observed
adaptation; đây là conditional-on-success comparison và phải đọc cùng miss counts. V1 đếm
adaptation requests qua `decision=True`, kể cả skipped-empty-update nếu xảy ra; historical full
primary telemetry chưa đủ để loại trừ mọi case. Không đổi semantics V1 trong statistics.

## 6. Overall, common fixed interval và post-update F1

Common interval được chốt từ config/ground truth: sau `drift_end` đến window 259, giống nhau
giữa methods/seeds của từng scenario. Đây chính là `f1_post_drift` đã có ở raw results, bao gồm
latency và recovery. Post-update F1 V1 bắt đầu sau action riêng từng policy nên không dùng như
aligned paired effect. Static không có post-update F1.

{common_table}

![F1 over different intervals](figures/statistics_common_interval.png)

Đã kiểm mask/horizon và giá trị source metric cho mọi primary row; tính lại từ detailed
predictions cho **{n_recomputed}/80 drift runs**, dùng historical diagnostics hoặc D2-02
verified reproduction, có cột provenance riêng. Các drift runs còn lại dùng stored raw metric
với code/ground-truth definition đã audit, không giả vờ có historical predictions. Controls
không có ground-truth drift episode nên common interval N/A. [Coverage
table](tables/common_interval_validation.csv) ghi rõ từng row.

## 7. FAR denominator và chi phí updates

FAR = false-action count / evaluation windows ngoài union valid adaptation intervals (intersect
evaluation horizon). Denominator được kiểm cho từng run; không phải số actions hoặc toàn bộ
windows khi có valid interval. Bảng trình bày mean counts/rates theo 5 seeds, không diễn giải
pooled windows như independent samples.

{far_table}

![F1, AD and FAR trade-off](figures/statistics_tradeoff.png)

![Update counts](figures/statistics_update_counts.png)

Trong trade-off plot, static triangle là censor horizon, không phải successful observed AD.
Controls không được vẽ tại AD=0. SD error bars mô tả seed variation, không phải confidence
intervals; bootstrap intervals chỉ ở paired-effect figure/table.

## 8. RQ2 và RQ3 — Answer cùng giới hạn

**RQ2 evidence:** D2-02 kiểm observable features, policy inputs và label-free selection;
diagnostics về persistence/separability chỉ có seed 1101. **Answer:** representation cung cấp
tín hiệu để policy vận hành trong S1-S6. **Limitation:** outcome statistics này không xác định
đóng góp độc lập của từng signal/guard. Logic transient guard V1 dư thừa khi persistence gate
đã đạt; ablation D2-04 và long-anomaly stress D2-05 vẫn cần, chưa thực hiện ở D2-03.

**RQ3 evidence:** xem paired effects, AD/misses, common intervals, FAR exposure và update
counts. **Answer:** proposed thể hiện safety-latency-update-cost trade-off; hỗ trợ H2 ở so sánh
với static trên drift scenarios và giảm false/unnecessary requests so periodic trong protocol.
**Limitation:** không hỗ trợ broad claim thắng periodic về overall F1 ở mọi scenario; n=5, một
domain/detector, fixed durations và thiếu full historical telemetry. Zero observed FAR chỉ là
kết quả đã quan sát.

Sensitivity diagnostic đã biết: S2 magnitude .40, seed 1101 có `{sensitivity_updates}`
requests, AD `{sensitivity_ad}` windows, FAR `{sensitivity_far}`. Hai requests có thể cùng
valid interval nên FAR=0 không có nghĩa chỉ một update. Đây là n=1 diagnostic, không gộp với
primary n=5 và không dùng để retune rearm sau test.

## 9. Reproduction và bàn giao

Script: `scripts/build_statistical_analysis.py`; exact command, hashes
input/output/script/protocol, software versions và timestamps nằm trong statistical session
manifest. Xuất tất cả tables + PNG/PDF, giữ nguyên raw primary và figures cũ. Tests kiểm seed
alignment, mismatched streams, censored/control AD, denominator intersection và exact
bootstrap.

Backup session và deliverables tại `E:\backups\adaptive-lad\draft2-statistics\{session_id}`;
[verification record](../docs/d2_03_backup_verification.json) ghi kết quả đối chiếu SHA-256.
E là đĩa vật lý khác nhưng cùng máy, không coi là backup ngoài máy. D2-02.5 vẫn còn mở, không tự tick từ việc statistics đã
hoàn tất.
