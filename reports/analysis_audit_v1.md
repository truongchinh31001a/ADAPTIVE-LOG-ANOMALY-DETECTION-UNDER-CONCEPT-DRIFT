# Đính chính và số liệu primary đã audit V1

Ngày: 17/11/2026. Bản bổ sung có version cho `reports/analysis.md` và `reports/final_report.md`; giữ nguyên reports cũ trong baseline. Không đổi raw results, configs, detector, policy, metric definitions hoặc figures.

## Nguồn và cách tính

Input: `artifacts/bgl/test_primary_fixed/results_raw.csv`, 120 combinations (6 scenarios × 4 methods × 5 seeds). SHA-256: `9e78bbe5399c8a5543a94d7c2cf71988e0038468a89dff022ae97af707045f72`.

Mean và sample SD (`ddof=1`) tính trực tiếp từ raw rows từng scenario/method. Bảng dưới dùng nearest rounding, F1/FAR ba chữ số thập phân, AD/update count một chữ số; N/A được giữ nguyên. Dùng bảng này thay các cells narrative đã ghi sai. Machine-readable output: [primary_summary_audited_v1.csv](tables/primary_summary_audited_v1.csv).

| Scenario | Static F1 | Periodic F1 | Naive F1 | Proposed F1 | Proposed post-update F1 | Proposed AD (windows) | Proposed FAR | Proposed updates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S1 | 0.286 +/- 0.023 | 0.893 +/- 0.234 | 0.921 +/- 0.006 | 0.715 +/- 0.017 | 0.993 +/- 0.010 | 5.0 +/- 0.0 | 0.000 +/- 0.000 | 1.0 +/- 0.0 |
| S2 | 0.245 +/- 0.020 | 0.994 +/- 0.008 | 0.883 +/- 0.022 | 0.793 +/- 0.024 | 0.993 +/- 0.009 | 11.8 +/- 0.4 | 0.000 +/- 0.000 | 1.0 +/- 0.0 |
| S3 | 0.045 +/- 0.000 | 0.320 +/- 0.005 | 0.177 +/- 0.006 | 0.259 +/- 0.015 | 0.526 +/- 0.092 | 5.0 +/- 0.0 | 0.000 +/- 0.000 | 1.0 +/- 0.0 |
| S4 | 0.045 +/- 0.000 | 0.512 +/- 0.007 | 0.420 +/- 0.002 | 0.302 +/- 0.002 | 0.483 +/- 0.006 | 8.0 +/- 0.0 | 0.000 +/- 0.000 | 1.0 +/- 0.0 |
| S5 | 0.992 +/- 0.001 | 0.943 +/- 0.000 | 0.653 +/- 0.002 | 0.992 +/- 0.001 | N/A | N/A | 0.000 +/- 0.000 | 0.0 +/- 0.0 |
| S6 | 0.965 +/- 0.005 | 0.997 +/- 0.000 | 0.965 +/- 0.005 | 0.965 +/- 0.005 | N/A | N/A | 0.000 +/- 0.000 | 0.0 +/- 0.0 |

## Những điểm đính chính

- S1 proposed post-update F1 sample SD chính xác `0.009818005816205429`: làm tròn **0.010**, thay **0.009** trong bảng cũ.
- S4 proposed post-update F1 mean chính xác `0.48346376050804973`: làm tròn **0.483**, thay **0.484**. Số cũ xuất hiện cả trong analysis, abstract và bảng/narrative final report.
- Static F1 loss so S6 trên S1–S4 từ mean chưa làm tròn là **0.679–0.920** khi báo ba chữ số. Cụm `.679–.921` trong analysis cũ cần đổi thành **0.679–0.920**; exact values nằm trong `audited_primary_numbers.json` của audit session.

Những chênh lệch làm tròn này không đổi raw metrics, thứ hạng hay safety–latency trade-off. Proposed không luôn có overall F1 cao nhất; zero observed FAR chỉ trong protocol hiện có.

## Làm rõ phương pháp và claim

Batch validation initial fit dùng windows 0–94; batch test initial fit/refit dùng windows 0–189, tức toàn bộ pre-test chronology, với normal labels offline. Do đó mô tả “chỉ fit trên train 0–94” hoặc “validation labels chỉ dùng evaluator” không đúng cho batch test hiện tại. Test evaluation windows 190–259 được xử lý theo thứ tự; không có test labels trong initial fit. Hyperparameters vẫn phải có evidence đã freeze trước test theo validation records, được audit riêng.

Transient guard V1 không thể chặn thêm trigger đã thỏa persistence gate vì guard yêu cầu persistence dưới cùng ngưỡng. Evidence hiện có hỗ trợ kết quả của toàn policy/persistence trên S5 ngắn, không hỗ trợ claim độc lập rằng guard tạo thêm khả năng phân biệt. D2-04 A0/A3 và stress anomaly dài ở D2-05 vẫn chưa được thực hiện bởi bản đính chính này.

Historical checkpoint/parser state và full primary action telemetry còn thiếu. Mô hình được tái dựng trong audit có provenance mới, không được gọi là checkpoint primary gốc. Xem [audit findings](../docs/audit_findings.md), [protocol xử lý](../docs/audit_remediation_v1.md) và [audit report](reproducibility_audit.md).
