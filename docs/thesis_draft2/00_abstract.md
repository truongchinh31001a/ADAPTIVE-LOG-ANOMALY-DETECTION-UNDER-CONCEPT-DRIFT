# Tóm tắt / Abstract

Ghi chú biên tập ngày 09/12/2026: hai bản dưới là working drafts cùng nội dung khoa học; ngôn ngữ nộp, giới hạn độ dài và mẫu chính thức chưa chốt. Số liệu lấy từ [Chương 5](05_results_and_discussion.md), [báo cáo chốt](../../reports/final_validation_v2.md) và [RQ closure](../rq_traceability_v2_closure.md). Không bổ sung thí nghiệm hoặc mở holdout khi viết.

## Tóm tắt — bản nháp tiếng Việt

Log anomaly detectors có thể suy giảm khi template hoặc phân bố tần suất thay đổi, nhưng cập nhật mô hình cũng có nguy cơ học hành vi bất thường. Nghiên cứu này đánh giá quyết định liệu và khi nào nên thích nghi, sử dụng distribution change, new-template rate, persistence và detector evidence trong một drift-aware policy. Drain3 và DeepLog-style LSTM được đánh giá trên controlled BGL với adaptation ground truth tách khỏi policy, kết hợp ablation, duration stress và exploratory external/development studies trên Thunderbird và HDFS_v1.

Primary gồm 120 test runs, sáu scenarios, bốn policies và năm model seeds. Proposed cải thiện mean overall event-F1 so static lần lượt +0.429, +0.549, +0.215 và +0.257 ở bốn frequency/emergence scenarios; mean request delay tương ứng là 5.0, 11.8, 5.0 và 8.0 cửa sổ. Proposed chưa đạt F1 cao nhất trước mọi đối chứng. Primary FAR bằng 0 trong scope đã thử, nhưng anomaly bursts dài 10/20 cửa sổ tạo hai false update requests/seed ở cả ba stress seeds, FAR 2/70 = 2.857%; recovery F1 khoảng 0.099/0.097 so static khoảng 0.964 trên cùng recovery interval.

Thunderbird V1 transfer chưa thành công; HDFS V1 chỉ có static block baseline, chưa có policy matrix. V2/V2R chưa tìm được baseline đủ gates FPR≤1%, recall≥80%, coverage≥99% ở mỗi seed/run, nên chưa chạy V2-06 hoặc chọn operator mới. Native AD/FAR là N/A do thiếu adaptation ground truth; event và block metrics không được gộp. Các kết quả hỗ trợ lợi ích có điều kiện trên controlled BGL, đồng thời cho thấy baseline quality, update operator và validation exposure là điều kiện cần kiểm chứng trước bước thích nghi tiếp theo. Kết luận chưa là independent external confirmation hay bảo đảm safety tổng quát.

**Từ khóa:** log anomaly detection; observable drift; adaptation policy; validation; OOV; update safety.

## Abstract — English working draft

Log anomaly detectors may degrade as templates or their frequency distributions change, while model updates may also absorb anomalous behavior. This study examines whether and when to adapt using distribution change, new-template rate, persistence, and detector evidence in a drift-aware policy. Drain3 and a DeepLog-style LSTM are evaluated on controlled BGL streams with adaptation ground truth defined independently of the policy, supplemented by ablation, anomaly-duration stress tests, and exploratory external and development studies on Thunderbird and HDFS_v1.

The primary study comprises 120 test runs across six scenarios, four policies, and five model seeds. Compared with static detection, the proposed policy improves mean overall event-F1 by 0.429, 0.549, 0.215, and 0.257 in the four frequency/emergence scenarios, with mean request delays of 5.0, 11.8, 5.0, and 8.0 windows. It does not achieve the highest F1 against every comparator. Although primary FAR is zero within the tested scope, bursts lasting 10/20 windows produce two false update requests per seed in all three stress seeds, yielding FAR 2/70 = 2.857%. Recovery F1 is approximately 0.099/0.097, versus approximately 0.964 for static detection over the same recovery interval.

Thunderbird V1 does not confirm successful transfer; HDFS V1 provides only a static block-level baseline, without a policy matrix. No V2/V2R baseline meets FPR≤1%, recall≥80%, and coverage≥99% in every seed/run; consequently, V2-06 remains unrun and no new operator is adopted. Native AD/FAR are N/A without adaptation ground truth, and event and block metrics remain separate. The findings support conditional utility on controlled BGL and identify baseline quality, update operators, and validation exposure as prerequisites for further adaptation studies. They do not establish independent external confirmation or a general safety guarantee.

**Keywords:** log anomaly detection; observable drift; adaptation policy; validation; OOV; update safety.
