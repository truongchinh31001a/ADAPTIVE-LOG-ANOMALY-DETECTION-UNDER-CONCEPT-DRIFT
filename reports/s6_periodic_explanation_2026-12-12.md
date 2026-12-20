# S6: vì sao periodic tăng F1 khi không chèn drift?

Phân tích read-only ngày12/12/2026, dùng saved S6 matched controls của stress session18/11, n=3 seeds. Không gán telemetry này cho toàn bộ5 primary seeds hoặc original checkpoint lịch sử.

| Seed | Method | TP | FP | FN | F1 | Requests / successful |
|---|---|---:|---:|---:|---:|---:|
| 1101 | static | 3500 | 281 | 0 | 0.961406 | 0 / 0 |
| 1101 | periodic | 3500 | 20 | 0 | 0.997151 | 14 / 14 |
| 1202 | static | 3500 | 280 | 0 | 0.961538 | 0 / 0 |
| 1202 | periodic | 3500 | 20 | 0 | 0.997151 | 14 / 14 |
| 1303 | static | 3500 | 211 | 0 | 0.970739 | 0 / 0 |
| 1303 | periodic | 3500 | 15 | 0 | 0.997862 | 14 / 14 |

## Điều đã quan sát

Cùng stream/initial fingerprint và event ordering trong từng seed. Recall đều1/FN0; lợi ích F1 của periodic trong controls này đến từ giảm normal FP, không phải tăng recall. Match với stored overall metrics ở tolerance1e-12.

S6 là no-injected-drift trên stationary replay, không phải detector đã học tối ưu hoặc dữ liệu evaluation giống chính xác empirical train distribution. Detector update tiếp tục SGD trên incoming/replay; vì vậy một update bị GT xem là không cần cho drift vẫn có thể cải thiện detection. Policy rebase còn ảnh hưởng monitoring/admission tương lai. Đây là những cơ chế implementation phù hợp với outcome, chưa được tách causal riêng bởi recount này.

Periodic interval5 tạo14 requests sau windows194,199,…,259. Với score-before-update, chỉ13 actions có future scoring opportunity trước hết horizon; không gán F1 gain cho action cuối259.

## Cách diễn đạt trong luận văn

“Không có injected drift” không đồng nghĩa “mọi model update đều vô ích”. Trên S6, periodic cải thiện F1 bằng giảm false positives trong matched controls đã lưu; đổi lại dùng thêm training/update cost. FAR theo adaptation GT vẫn tính những requests đó là false, cho thấy mục tiêu drift-necessity và detection benefit chưa hoàn toàn đồng nhất. Không dùng riêng count1vs14 hoặc FAR để chứng minh vế safety của H2; equal-budget comparison cần bổ sung.

Muốn chỉ định nguyên nhân là extra SGD/replay/vocabulary/reference cần operator interventions có protocol, không suy từ bảng F1. Chưa có causal intervention mới trong lượt này.

Evidence: [recount JSON](../artifacts/draft2/10/advisor_feedback_2026-12-12/s6_saved_controls_recount.json), [stress source](stress_testing.md), [primary synthesis](final_validation_v2.md).
