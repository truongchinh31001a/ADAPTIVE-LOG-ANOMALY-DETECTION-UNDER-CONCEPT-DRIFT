# Chương 7 — Kết luận và hướng phát triển

Luận văn nghiên cứu liệu và khi nào một log anomaly detector nên thích nghi trước template emergence và template-frequency drift quan sát được. Kết quả cho thấy drift-aware policy có ích trong một số controlled scenarios, nhưng hiệu quả phụ thuộc baseline, thời điểm hành động, dữ liệu được nhận và update operator. Anomaly kéo dài tạo phản ví dụ trực tiếp cho safety claim tổng quát; external/development chưa xác nhận một policy/operator mới đủ điều kiện triển khai.

Chương này tổng hợp evidence đã trình bày, không bổ sung thí nghiệm. Số liệu theo [báo cáo chốt](../../reports/final_validation_v2.md) và [Chương 5](05_results_and_discussion.md); phạm vi thực nghiệm đến 05/12/2026, biên soạn ngày 09/12/2026.

## 7.1. Trả lời các câu hỏi nghiên cứu

**RQ1: How do template emergence and template frequency drift affect the performance of static log anomaly detectors?** Controlled BGL cho thấy static DeepLog-style detector suy giảm dưới cả frequency drift và benign template emergence đã thử. Overall event-F1 mean của static là 0.286/0.245 ở S1/S2 và 0.045/0.045 ở S3/S4, so 0.965 ở S6 không chèn drift. Đây là can thiệp trên streams được thiết kế, với năm model seeds/scenario; không suy toàn bộ lỗi native datasets do P(Y|X) drift hoặc effect size này áp dụng cho mọi detector.

**RQ2: How can template emergence and template frequency drift be effectively characterized in evolving log streams?** Distribution divergence, new-template rate, magnitude, persistence và detector evidence tạo mô tả vận hành để hỗ trợ quyết định trong scope hiện tại. Tuy nhiên persistence không đủ xác nhận benignness. Ablation A0/A3 cho cùng decisions/state và predictions trong 30 pairs/2.100 windows, nên transient guard V1 chưa có independent contribution. Stress S7/S8 cho thấy anomaly dài có thể vượt admission; characterization hiện tại chưa phân biệt robust mọi normal change với fault kéo dài.

**RQ3: How can a drift-aware adaptation policy use drift characteristics to determine whether and when an existing log anomaly detector should adapt?** Policy kết hợp evidence, persistence, armed/cooldown state và recurrence-based admission để phát request rồi update detector/reference. Proposed đạt mean overall F1 0.715/0.793/0.259/0.302 trên S1–S4; paired gains so static là +0.429/+0.549/+0.215/+0.257 từ số chưa làm tròn. Mean request delay là 5.0/11.8/5.0/8.0 cửa sổ. Lợi ích này có chi phí chờ; periodic cao F1 hơn proposed ở cả S1–S4. Đổi timing cũng đổi selected data/replay/reference nên chưa là hiệu ứng timing thuần.

Nguồn: [RQ closure](../rq_traceability_v2_closure.md), [statistics](../../reports/statistical_analysis.md), [ablation](../../reports/ablation_study.md), [stress](../../reports/stress_testing.md).

## 7.2. Kết luận đối với H1 và H2

Giữ nguyên hypotheses theo [đề cương canonical local](../proposal_review.md); các điều kiện dưới giới hạn kết luận, không sửa giả thuyết sau khi xem outcomes.

**H1:** Concept drift làm suy giảm hiệu quả của static log anomaly detector, đặc biệt khi xuất hiện template mới hoặc phân phối tần suất template thay đổi đáng kể.

H1 được hỗ trợ trong controlled BGL với observable template-distribution interventions và detector đã thử. Cách vận hành hóa này chưa chứng minh real conditional drift hoặc universal degradation trên mọi hệ thống.

**H2:** Một drift-aware adaptation policy dựa trên drift characteristics có thể duy trì hiệu quả phát hiện anomaly tốt hơn so với static model và các chiến lược cập nhật cố định, đồng thời hạn chế các lần adaptation không cần thiết.

Evidence chỉ hỗ trợ lợi ích có điều kiện so static; chưa xác nhận toàn bộ H2 như một kết luận superiority/safety rộng. Proposed không luôn tốt nhất trước các adaptation baselines. Primary S5/S6 không có requests của proposed và primary FAR bằng 0 trong scope đó, nhưng S7/S8 có hai false update requests/seed ở cả ba seeds, FAR 2/70 = 2.857%. Recovery F1 trong cùng windows 240–259 chỉ khoảng 0.099/0.097, so static khoảng 0.964. Do đó không diễn giải persistence hoặc zero primary FAR như bảo đảm tránh harmful adaptation.

**Bảng 7.1. Kết luận cuối và điều kiện kèm theo.**

| Nội dung | Evidence được giữ | Điều kiện/giới hạn |
|---|---|---|
| Static degradation | S1–S4 static suy giảm so S6 | Controlled replay, một main parser/detector family, năm model seeds |
| Conditional adaptation benefit | Proposed hơn static ở S1–S4 | Chưa thắng mọi comparator; latency và post-update masks cần đọc riêng |
| Safety boundary | Primary không false requests; S7/S8 có harmful requests/recovery loss | Zero primary FAR không suy sang anomaly duration khác |
| External transfer | Thunderbird proposed F1 0.018666 thấp hơn static 0.025096 ở 3/3 seeds | Detector refit, prefix cohort, anomalies initial-OOV; native AD/FAR N/A |
| Readiness | Chưa candidate đủ FPR/recall/coverage gates mỗi seed/run | V2/V2R là development, V2-06 chưa chạy; HDFS chưa có policy matrix |

## 7.3. Các đóng góp đã thực hiện

Đóng góp thứ nhất là **protocol và implementation đánh giá quyết định thích nghi**: controlled scenarios có adaptation GT, negative controls và stream/seed pairing; detector quality liên kết với request delay/false requests, cùng selected/update lineage ở các audits có telemetry. Primary BGL có 120 test runs và 72 validation runs riêng. Native anomaly labels được giữ riêng với adaptation GT, event và block metrics không bị gộp.

Đóng góp thứ hai là **bằng chứng về điều kiện hiệu quả và failure**. Primary cho thấy lợi ích so static; 180 ablation logical runs ghi cả component effects lẫn guard null result; 48 stress test executions kiểm anomaly duration và tạo phản ví dụ. Emergence audit tách template occurrence, vocabulary, effective incoming và actual trainer targets để tránh gán toàn bộ OOV errors cho trigger. Các nhóm evidence này có units khác nhau, không cộng thành một tổng mẫu độc lập.

Đóng góp thứ ba là **phân tích baseline/operator như điều kiện tiên quyết**. Thunderbird/HDFS external và V2/V2R chỉ ra coverage, scoring, training targets, representation và task availability có thể chi phối outcomes. A–E cố định timing/M0/selected UIDs trên một cohort lịch sử, giúp tách một phần update effects; clean selected data chưa đủ bảo đảm update có lợi. V2/V2R ghi 20 detector fits và 109 logical evaluations, còn 15 A–E arms được ghi riêng. Chưa có detector/operator mới được adopt.

Đóng góp thứ tư là **truy vết evidence và công khai giới hạn tái lập**: source/config/result manifests, metric recount, scope/exposure ledger và fingerprints khi có. Original primary checkpoint/parser/full telemetry gaps vẫn được giữ rõ; reconstructed state chưa khôi phục historical identity. Đây là protocol và empirical evidence có giới hạn, chưa phải claim phương pháp đầu tiên hay SOTA trước các công trình liên quan.

Nguồn: [final synthesis](../../reports/final_validation_v2.md), [emergence audit](../../reports/emergence_failure_analysis.md), [A–E](../../reports/update_intervention_v2.md), [reproducibility audit](../../reports/reproducibility_audit.md).

## 7.4. Hàm ý từ baseline/OOV và update diagnostics

Các diagnostics cho thấy cần tách ba câu hỏi: detector có phân biệt đủ tốt không; operator có cập nhật mà giữ chất lượng không; policy có chọn đúng lúc không. Một vocabulary entry có mặt không chứng minh target đã được học, và zero anomaly targets không chứng minh update an toàn. Recurrence chỉ là tiêu chí admission, chưa là normality oracle.

V2 gates giữ FPR ≤1%, recall ≥80%, coverage ≥99% ở từng seed/run. TB NLL×2 có mean F1 0.947326 nhưng hai seed FPR 1.0370%/1.0107% vượt gate; mean FPR 0.8960% không đủ eligibility. HDFS DeepLog recall 54.2588%, còn PCA q0.95 FPR 2.8001%, thể hiện trade-off tại operating points đã thử. Không chọn best seed hay một threshold chưa chạy để làm kết quả xác nhận.

Alias không đổi predictions trong sáu paired evaluations; sampler đủ class coverage vẫn kém hơn ở cả ba seeds; LSA causal prototype bỏ sót 156.345 known-template anomalies. Những kết quả âm giới hạn từng implementation/population, chưa bác bỏ mọi semantic/normal-only family. A–E arm E không được chọn để triển khai từ diagnostic đã xem outcomes. Baseline chưa đủ gates là lý do giữ V2-06 chưa chạy, không phải bằng chứng mọi policy mới đều thất bại.

Nguồn: [readiness decision](../final_validation_v2_decision.json), [V2 synthesis](../../reports/final_validation_v2.md), [Chương 6](06_threats_to_validity.md).

## 7.5. Hướng phát triển theo thứ tự phụ thuộc

Các hướng dưới là thiết kế đề xuất, chưa được thực nghiệm xác nhận và chưa được tính vào đóng góp đã hoàn tất. Ưu tiên readiness trước independent policy evaluation; không mở holdout chỉ để tiếp tục tìm một cấu hình có lợi.

**Bảng 7.2. Future work, điều kiện bắt đầu và evidence cần có.**

| Ưu tiên | Công việc đề xuất | Điều kiện/evidence trước khi kết luận |
|---|---|---|
| 1 — Baseline | Phân tích known-template FN/FP, context/order, calibration và representation trên development | Freeze finite candidates; giữ gates mỗi seed/run, confusions/support/OOV denominators; không tune bằng holdout |
| 2 — Operator | Cô lập admission, incoming/replay/context, SGD và reference rebase bằng fixed-time paired interventions | Cùng M0 và evaluation population; lưu actual targets/steps/states; đo future quality lẫn old-knowledge retention với đủ anomaly support |
| 3 — Policy confirmation | Chỉ mở policy matrix khi baseline/operator eligible | Freeze detector/threshold/policy/metrics/exposure trước chạy; common intervals, requests và successful updates riêng; giữ failure/stop rules |
| 4 — Safety/generalization | S9 multi-episode, S10 mixed, S11 temporary benign và thêm periods/families | Episode-local evaluator trước S9; không gán kết quả chưa chạy; report duration/prevalence/support và operational annotation riêng |
| 5 — Online/reproducibility | HDFS availability/closure protocol, resource/scalability và state capture | Chưa coi last-observed time là online closure; lưu parser/checkpoints/reference/replay/UIDs trước–sau; release/restore verification có provenance |

Reserved Thunderbird UTC [2005-12-01, 2005-12-08) vẫn chưa mở; support chưa biết. Trước eventual access cần frozen test manifest và access record theo [V2 design](../validation_protocol_v2.md), không thay reservation sau khi xem outcome. HDFS hiện không có fresh independent holdout; thêm seed trên cùng traces không tạo independence. Một vòng independent evaluation phải phân biệt data/domain/time-period variation với model-seed variation.

## 7.6. Giới hạn kết luận và trạng thái bàn giao

Kết luận hiện tại dựa vào controlled BGL với một main Drain3/DeepLog-style family, số model seeds nhỏ và các extension exploratory. BGL/Thunderbird cùng bối cảnh HPC; HDFS đổi unit sang complete recorded traces offline. Native AD/FAR thiếu GT, development reused, subgroup support thiếu và historical state gaps vẫn giữ tác động như [Chương 6](06_threats_to_validity.md). Không có independent external confirmation cho policy/operator mới và không có universal safety guarantee.

Bảy chương và tóm tắt/abstract đã có bản nháp nội dung. Bản này chưa phải thesis release được GVHD nghiệm thu: mẫu trường/ngôn ngữ nộp/style/lịch chưa chốt; bibliography, phụ lục, hình/bảng và full-draft consistency/feedback còn các bước riêng. D2-02.5, S9–S11, V2-06 và off-machine backup chưa được đóng bởi việc hoàn thiện văn bản. Backup E là cùng máy, không là off-machine archive.

Kết luận nghiên cứu là drift-aware timing có conditional utility, nhưng một quyết định thích nghi đáng tin cậy cần đồng thời detector đủ phân biệt, operator có kiểm chứng và validation phù hợp với dữ liệu được phép quan sát. Bằng chứng positive, null và negative cùng xác định ranh giới đó. D2-07.11 hoàn tất ở mức bản nháp nội dung Chương 7 và abstract; không có model fit/evaluation hoặc holdout access mới trong lượt biên soạn.
