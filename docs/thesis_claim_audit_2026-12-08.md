# Rà soát claims cho luận văn — 08/12/2026

Phạm vi D2-07.3: bản hướng dẫn thay câu khi viết Draft 2, dựa trên [báo cáo chốt](../reports/final_validation_v2.md), [RQ closure](rq_traceability_v2_closure.md) và [literature mới](../literature/literature_matrix_draft2_2026-12-08.md). Giữ nguyên các tài liệu lịch sử và hashes. Các locators dưới đây chỉ phiên bản hiện tại, không phải bản luận văn đã sửa xong.

## 1. Những câu cần thay hoặc giới hạn

| Locator/diễn giải cũ | Đánh giá | Cách dùng trong bản luận văn mới |
|---|---|---|
| `literature/research_gap.md:28`, IDLLog là closest work | Thiếu công trình mới | Đối chiếu cả LogOnline, OMLog, IDLLog và DA-MLAD theo các khía cạnh khác nhau |
| `literature/research_gap.md:45–47`, khái quát online/single-signal rồi nêu detector-agnostic gap | Không đủ để chứng minh novelty; DA-MLAD là đối chiếu trực tiếp | Định vị ở câu hỏi/protocol cụ thể và bằng chứng positive/null/negative; không nhận độc quyền decision layer |
| `reports/final_report.md:14`, “lớp quyết định độc lập detector”; `:51` detector-agnostic | Thiết kế chưa đồng nghĩa bằng chứng tổng quát | Policy tách khỏi detector ở giao diện; kiểm chứng chủ yếu trong một parser/DeepLog-style family |
| `literature/research_gap.md:52`, “can reject transient anomaly bursts” | Phụ thuộc duration | Primary S5 ngắn không trigger; S7/S8 dài tạo false requests ở cả 3 seeds |
| `reports/final_report.md:25–28`, gain .215–.549, post-S4 .484, FAR 0 | Bảng đã audit cần được ưu tiên | Dẫn bảng cuối; post-S4 **.483**. Không tính gain chính xác bằng phép trừ các mean đã làm tròn; FAR 0 chỉ trong primary controls |
| `reports/final_report.md:132–135`, guard | Đã có correction nhưng không nên rút gọn thành “guard cải thiện safety” | A0/A3 tương đương trong protocol đã thử; chưa có bằng chứng lợi ích độc lập của guard |
| Buffer loại anomaly nên update an toàn | Không được hỗ trợ như bảo đảm | Contamination có thể khác theo scenario; clean targets trong một intervention không bảo đảm chất lượng update |
| Native drift alerts = adaptation ground truth | Sai đơn vị khái niệm | Native labels là anomaly labels; AD/FAR N/A nếu không có adaptation GT |
| NLL×2 F1 .947326 chứng minh baseline đã pass | Bỏ qua per-seed gates | Hai seed FPR >1%; chưa đủ ba gate ở mọi seed, chưa chọn candidate |
| OOV/sampling là nguyên nhân duy nhất hoặc đã giải quyết xong | Chẩn đoán không hỗ trợ | Alias không thay đổi predictions; sampler giữ rare classes nhưng kém hơn; không suy nguyên nhân đơn lẻ |
| LSA r3 thất bại nghĩa là semantic/normal-only không khả thi | Quá scope | Prototype lexical/LSA cụ thể thất bại; chưa thử toàn bộ semantic family, không tái lập published semantic detectors |
| Operator E tốt nhất nên adopt | V1 diagnostic không phải selection/adoption | Fixed-time A–E chỉ cô lập các can thiệp đã thử; chưa baseline-ready, không chọn operator |
| External HDFS/Thunderbird xác nhận policy transfer thành công | Trái kết quả/phạm vi | Thunderbird V1 proposed kém static ở 3/3 seeds; HDFS chỉ static baseline, không policy matrix |
| V2 hoàn tất = mọi policy/holdout đã chạy | Sai trạng thái | V2-07 đóng exploratory; 5 mục V2-06 còn chưa chạy, holdout reserved chưa mở |
| “first”, “SOTA”, “never false-adapt”, “chứng minh mọi detector” | Không có cơ sở | Loại khỏi contribution/abstract/conclusion trừ khi có protocol và evidence mới tương ứng |

Locators chính xác cho hai cụm guard/gap có thể kiểm tra bằng [source locator ledger](../artifacts/draft2/07/literature_2026-12-08/claim_locators.json); bảng trên trích theo vùng nội dung để hỗ trợ biên tập. Không tự đổi RQ canonical thành các câu rút gọn trong report lịch sử.

## 2. Tóm tắt đề nghị để đưa vào bản thảo mới

Các detector log có thể suy giảm khi phân phối template thay đổi, trong khi cập nhật mô hình có nguy cơ học nhầm anomaly. Nghiên cứu đánh giá một chính sách quyết định có nên và khi nào cập nhật, kết hợp divergence, template mới, độ bền thay đổi và bằng chứng từ detector. Thực nghiệm controlled BGL dùng Drain3 và DeepLog-style LSTM, so sánh static, periodic, naive-triggered và proposed trên cùng streams và seeds, với event F1, adaptation delay và false adaptation rate theo ground truth đã thiết kế.

Trong primary BGL, proposed cải thiện overall F1 so với static ở bốn kịch bản drift nhưng không luôn đạt F1 cao nhất trong các đối chứng. Persistence đi cùng độ trễ; ablation không chứng minh transient guard có lợi ích độc lập. Stress với anomaly kéo dài tạo false updates và recovery kém, giới hạn kết luận an toàn từ primary controls. Thunderbird V1 không cho thấy policy transfer thành công; HDFS mới có static block baseline. Các vòng V2/V2R chưa tìm được candidate đạt đủ baseline-readiness gates ở mọi seed, nên chưa triển khai policy matrix hoặc mở holdout. Kết quả đóng góp bằng chứng có kiểm soát về lợi ích, trade-off và điều kiện thất bại của adaptation; chưa chứng minh superiority hay tính tổng quát qua detector families.

## 3. Quy tắc thuật ngữ và số liệu khi biên tập

- **Observable log-distribution drift:** thống kê trên logs/templates thay đổi; không tự chứng minh `P(Y|X)`, benignness hoặc causal attribution. Concept drift nói chung không bị thu hẹp thành chỉ conditional drift.
- **AD, FAR, FPR:** tách action delay, false actions và detector false positives; ghi denominator/exposure, units, seeds và trường hợp không xác định. Không đổi drift-detection latency của paper khác thành action AD của project.
- **F1:** ghi overall/post-update, event/block/session và protocol. Dùng bảng audited, tránh tự lấy hiệu số từ mean đã làm tròn. Paper scores không dùng làm benchmark head-to-head.
- **Kết quả:** primary BGL, ablation, stress, external V1, V2/V2R development và fixed-time intervention có mục đích khác nhau. Không gọi tất cả là confirmatory độc lập.
- **Tái lập:** checkpoint tái dựng không khép historical identity gap của primary checkpoint/parser; giữ limitation này trong chương threats/reproduction.

## 4. Những việc còn mở

D2-07.1–07.3 cung cấp đầu vào literature/claims. D2-07.4–07.13 vẫn mở: mẫu trường, style citation, full chapters, appendices, feedback và bản nộp. Các câu đề nghị chưa được tự chèn vào Google Docs hoặc gửi GVHD trong lượt này. Không mở thêm scoring, thay ngưỡng, chọn detector/operator hay tái sử dụng holdout.
