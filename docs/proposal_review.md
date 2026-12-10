# Đối chiếu đề cương cho Draft 2

Ngày đọc: 17/11/2026. Baseline: `e262bba49f18a0f1f6bab38b297b40409cd02295`.

Đề cương phù hợp với hướng nghiên cứu decision layer và S1–S6 hiện có. Những điểm cần giải quyết trước khi chốt luận văn là phạm vi HDFS, cách diễn đạt RQ2/RQ3, action space và mức hỗ trợ của kết quả đối với H2. Chưa có bằng chứng trong tài liệu local rằng đây là phiên bản đã được trường/GVHD phê duyệt; ngày đọc không phải ngày phê duyệt.

## 1. Nguồn và cách đọc

- Nguồn: [PhamTruongChinh_MSA30DN_DeCuong (1).docx](<PhamTruongChinh_MSA30DN_DeCuong (1).docx>), 114.158 bytes.
- SHA-256: `27747927661e0eec8ea58cb857d97ced643c6f15df5eb59c3b71a224f7f32d49`.
- Đã đọc toàn bộ nội dung, các bảng S1–S6/metrics/risks, 7 mục tham khảo và xem sơ đồ cùng các ảnh công thức nhúng. Không chỉnh sửa DOCX.
- Bản trích có đánh số paragraph nằm tại `artifacts/draft2/phase0/proposal_extracted.txt`. `Pxxxx` là thứ tự phần tử `w:p` trong `word/document.xml`, gồm cả paragraph trong bảng; không phải số trang Word.
- Sơ đồ và công thức nằm trong `word/media/`, đã kiểm tra trực quan từ các ảnh nhúng. Bản trích text đơn thuần không chứa đủ các công thức ảnh; công thức được chép lại ở mục 4 dưới đây.
- Đây là phân tích nội dung đề cương và implementation local. Chưa xác minh metadata tài liệu tham khảo, chưa audit kết quả khoa học và chưa xác nhận mẫu/lịch của trường.

## 2. Nội dung đề cương

| Hạng mục | Nội dung trong đề cương | Nguồn |
|---|---|---|
| Tên đề tài | ADAPTIVE LOG ANOMALY DETECTION UNDER CONCEPT DRIFT: A DRIFT-AWARE ADAPTATION POLICY | P0001 |
| Tác giả | Phạm Trường Chinh | P0002 |
| Vấn đề | Log distribution thay đổi khiến static detector nhận nhầm normal mới thành anomaly; cần quyết định whether/when to adapt | §1, P0042–0047 |
| Phạm vi drift | Template emergence, template-frequency drift; sudden và gradual | §2, P0049–0052 |
| Ngoài phạm vi | Semantic drift, detector mới, continual learning phức tạp, LLM detection; Data Lake chỉ hỗ trợ hạ tầng | §2, P0053 |
| Mục tiêu 1 | Đánh giá ảnh hưởng hai drift types lên static detector | §3, P0056 |
| Mục tiêu 2 | Đặc trưng hóa distribution change, new-template rate, magnitude và persistence | §3, P0057 |
| Mục tiêu 3 | Policy quyết định liệu và khi nào detector thích nghi | §3, P0058 |
| Mục tiêu 4 | Protocol semi-synthetic minh bạch, tái lập và độc lập proposed method | §3, P0059 |
| Kiến trúc | Log → parsing/representation → existing detector → monitoring → characterization → policy → adapt/no adapt → detector | §6, P0068–0070 và ảnh sơ đồ |
| Tín hiệu | New-template rate, frequency distribution, divergence, magnitude, persistence; anomaly evidence dự kiến là input policy | §7–8, P0072–0080 |
| Actions dự kiến | No adaptation; lightweight update; model update/retraining. Chi tiết cập nhật được xác định sau literature/baseline | §8, P0081–0085 |
| Dữ liệu | HDFS để thiết lập baseline/kiểm chứng pipeline; BGL là dataset chính; Thunderbird chỉ external validation nếu đủ thời gian/tài nguyên | §9, P0087–0090 |
| Thời gian | Giữ chronology, không random shuffle train/test cho adaptive evaluation | §9, P0091; §13, P0173 |
| Ground truth | Generator độc lập policy; configs/seeds lưu trước; labels tạo trước chạy; tune chỉ validation; multi-seed | §10, P0093–0101 |
| Kịch bản | S1/S2 frequency sudden/gradual; S3/S4 benign emergence sudden/gradual; S5 anomaly burst, S6 no injected drift | §10.1, P0102–0130 |
| Valid adaptation | Interval/tolerance horizon chốt trước; ground truth chỉ dành evaluator | §11, P0132–0135 |
| Metrics chính | F1-score, Adaptation Delay và False Adaptation Rate; thống kê khác chỉ bổ trợ giải thích | §12–13, P0137–0174 |
| So sánh | Static, periodic, naive-triggered, proposed | §13, P0168–0172 |
| Đóng góp kỳ vọng | Drift characterization; adaptation decision policy; reproducible controlled evaluation | §14, P0175–0178 |
| Rủi ro | Bias ground truth, semi-synthetic realism, detector-specific policy và scope creep | §15, P0179–0189 |
| Kế hoạch gần | Literature → EDA BGL → static baseline → generator → characterization → policy evaluation | §16, P0190–0196 |
| Kết luận định hướng | Thích nghi khi normal regime thay đổi; hạn chế adaptation trước anomaly tạm thời/no drift | §17, P0197–0198 |
| Tham khảo | 7 nguồn được liệt kê; việc kiểm tra DOI/venue và cập nhật literature thuộc D2-07 | §18, P0199–0206 |

Không tìm thấy lịch nộp/bảo vệ chính thức, quy cách luận văn hay xác nhận phê duyệt trong nội dung DOCX đã đọc. Mốc tháng 12/2026–01/2027 hiện là kế hoạch project.

## 3. RQ và giả thuyết gốc

Giữ nguyên các câu hỏi này làm canonical proposal RQ; các câu hỏi vận hành trong báo cáo là cách triển khai để trả lời, không tự động thay thế câu hỏi gốc.

| ID | Nguyên văn | Nguồn |
|---|---|---|
| RQ1 | How do template emergence and template frequency drift affect the performance of static log anomaly detectors? | P0061 |
| RQ2 | How can template emergence and template frequency drift be effectively characterized in evolving log streams? | P0062 |
| RQ3 | How can a drift-aware adaptation policy use drift characteristics to determine whether and when an existing log anomaly detector should adapt? | P0063 |
| H1 | Concept drift làm suy giảm hiệu quả của static log anomaly detector, đặc biệt khi xuất hiện template mới hoặc phân phối tần suất template thay đổi đáng kể. | P0065 |
| H2 | Một drift-aware adaptation policy dựa trên drift characteristics có thể duy trì hiệu quả phát hiện anomaly tốt hơn so với static model và các chiến lược cập nhật cố định, đồng thời hạn chế các lần adaptation không cần thiết. | P0066 |

Đề cương có **hai** giả thuyết H1/H2, không có H3. Không tạo thêm một giả thuyết rồi trình bày như nguyên văn đề cương. H2 là giả thuyết cần kiểm tra, không phải kết luận phải đạt bằng mọi giá.

## 4. Metrics và ground-truth semantics

Các công thức dưới đây được đối chiếu trực quan với ảnh nhúng trong DOCX:

```text
F1 = 2 × Precision × Recall / (Precision + Recall)
AD = t_adapt - t_drift_start
FAR = N_false_adaptation / N_non_drift_decision_windows
```

Sudden drift có `drift_start = drift_end = t_d`; gradual drift có start/end là khoảng chuyển tiếp cấu hình trước. AD dùng temporal windows và valid adaptation đầu tiên; missed adaptation được xử lý censored theo protocol. FAR denominator trong phần giải thích là số evaluation windows ngoài các vùng adaptation hợp lệ, không phải mọi window hay tổng số actions.

Implementation tại `src/adaptive_lad/evaluation/metrics.py` có cùng hướng định nghĩa. D2-02 vẫn phải audit valid interval, null/empty cases, censored horizon và event `skipped_empty_update`; việc đọc công thức chưa chứng minh mọi edge case đúng.

## 5. Khác biệt và cách xử lý

| ID | Đề cương và hiện trạng khác nhau ở đâu | Xử lý trong Draft 2 |
|---|---|---|
| GAP-01 | HDFS được nêu cho baseline/pipeline, chưa thấy implementation/config/data HDFS trong checkout | Cần GVHD xác nhận BGL-only baseline có được chấp nhận hay bổ sung HDFS; chưa gọi HDFS là optional |
| GAP-02 | RQ2 gốc hỏi cách characterize hai drift types; báo cáo nhấn vào phân biệt persistent drift/anomaly burst | Giữ RQ2 gốc; trình bày vector/tín hiệu/reference trước, separability là câu hỏi vận hành và cần ablation/stress |
| GAP-03 | RQ3 gốc hỏi cách dùng characteristics quyết định whether/when; báo cáo thiên về quality/safety | Bổ sung decision logic/state/update operator và giải thích trade-off, không chỉ bảng F1 |
| GAP-04 | Actions dự kiến có lightweight và model update; policy V1 chọn `none/update`, rebase đi cùng detector update | Mô tả đúng V1, xin xác nhận scope; `skipped_empty_update` là outcome thực thi, không phải action nghiên cứu thứ ba |
| GAP-05 | H2 kỳ vọng tốt hơn static/fixed update; bảng primary cho thấy proposed không thắng periodic trên mọi scenario | Báo kết quả hỗ trợ một phần/trade-off sau audit; không sửa H2 hồi tố hoặc giấu kết quả bất lợi |
| GAP-06 | Thuật ngữ concept drift rộng trong đề cương; generator can thiệp observable template distribution | Giữ tên đề tài, giải thích operational definition; không suy ra mọi thay đổi là thay đổi `P(Y|X)` |
| GAP-07 | Reports nói fit trên train chronology; batch test dùng toàn bộ pre-evaluation windows `<190`, có cả validation chronology | D2-02 xác minh training boundary và khai báo refit/warm-up chính xác; không kết luận leakage chỉ từ việc dùng dữ liệu quá khứ |
| GAP-08 | Claim persistence + transient guard cùng quyết định trigger, nhưng guard dư thừa khi persistence gate đạt | Đã xử lý tại D2-04 ngày 18/11/2026: kiểm A0/A3 đủ 30 pairs/2.100 windows; sửa analysis/final report có provenance; giữ artifacts/logic V1, xem [ablation study](../reports/ablation_study.md) |
| GAP-09 | Muốn tái lập/pairing nhưng không thấy serialized initial checkpoint, parser state; primary thiếu phần lớn detailed telemetry | Bảo toàn evidence có sẵn, ghi thiếu; D2-02 quyết định khôi phục hay reproduction riêng, không tạo checkpoint mới rồi coi là checkpoint lịch sử |

Các quyết định cần GVHD và trạng thái xử lý được quản lý tại [draft2_scope_decisions.md](draft2_scope_decisions.md). Ma trận RQ chi tiết nằm tại [rq_traceability.md](rq_traceability.md).
