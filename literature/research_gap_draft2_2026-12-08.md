# Định vị nghiên cứu sau validation và literature refresh — 08/12/2026

Bản dùng cho Draft 2, thay phần novelty/positioning của [research_gap lịch sử](research_gap.md). Không đổi RQ/H1/H2 canonical trong [truy vết RQ](../docs/rq_traceability_v2_closure.md). Đây là tổng hợp có mục tiêu, không chứng nhận một khoảng trống độc quyền trong toàn bộ literature.

## 1. Những điều đã có trước

Online/incremental LAD không mới: DeepLog đã bàn online update với feedback; LogOnline, OMLog và IDLLog phát triển các cơ chế học/cập nhật khi log thay đổi. Phân loại và điều chỉnh adaptation theo drift cũng không nên tuyên bố mới: DA-MLAD đã dùng các mức biểu diễn drift để điều chỉnh meta-learning. Nguồn và phạm vi kiểm tra của từng nhận định nằm ở [matrix cập nhật](literature_matrix_draft2_2026-12-08.md); không suy thêm cơ chế từ tên paper.

Không gọi IDLLog là công trình gần nhất duy nhất. Cần đối chiếu ít nhất: LogOnline cho online learning; OMLog cho distribution-conditioned inference/update; IDLLog cho incremental operator và retention; DA-MLAD cho drift-characterized adaptation. LogCDM là preprint về multi-signal detector, có labeled fusion, không mặc nhiên là đối chứng normal-only hay chính sách online.

## 2. Câu hỏi thực nghiệm project có thể trả lời

Với parser, detector, streams, exposure và seeds cố định, chính sách kết hợp các tín hiệu drift quan sát được thay đổi **chất lượng phát hiện, thời điểm hành động và false updates** ra sao so với static, periodic và naive-triggered update? Khi anomaly dài hoặc baseline/operator chưa đủ tốt, chính sách thất bại ở đâu?

Trọng tâm này là một bài toán thực nghiệm cụ thể. Không khẳng định chưa paper nào đo negative actions, AD hay FAR: nhiều trường chưa xác minh được toàn văn; các metric cùng tên cũng có thể khác định nghĩa. Không có head-to-head với LogOnline/OMLog/IDLLog/DA-MLAD trong project, do đó không kết luận superiority so với chúng.

## 3. Đóng góp được hỗ trợ

1. Protocol controlled BGL dùng cùng streams/seeds cho bốn policies, adaptation GT và cả no-update controls; liên kết event F1 với action AD/FAR thay vì chỉ tổng hợp detector F1.
2. Bằng chứng về trade-off persistence: lợi ích so static trong S1–S4 đi cùng delay; ablation không chứng minh transient guard có lợi ích độc lập. S7/S8 tạo false requests và recovery kém, giới hạn diễn giải FAR=0 của primary controls.
3. Phân tích external/development cho biết baseline readiness, OOV, sampling và update operator có thể chi phối kết quả. Thunderbird V1 kém static; HDFS mới có static block baseline; V2/V2R chưa có candidate đạt đủ gate ở mọi seed. Vì vậy không tiếp tục policy/holdout test để tạo một kết luận confirmatory không đủ điều kiện.

Nguồn kết quả: [báo cáo chốt](../reports/final_validation_v2.md), [readiness decision](../docs/final_validation_v2_decision.json), [RQ closure](../docs/rq_traceability_v2_closure.md). Kết quả âm là giới hạn của các cấu hình thực chạy; không phủ định mọi semantic/normal-only model. Sampler r2 và LSA r3 không phải tái lập LogSD hay LogRobust/semantic pretrained detectors.

## 4. Câu phát biểu đóng góp đề nghị

> Nghiên cứu đánh giá một chính sách quyết định có nên và khi nào cập nhật detector log, dựa trên các đặc trưng của thay đổi phân phối log quan sát được. Trên controlled BGL, protocol đối chiếu chất lượng phát hiện với độ trễ và false updates, cho thấy lợi ích có điều kiện so với static cùng các thất bại khi anomaly kéo dài. Các thử nghiệm external và chẩn đoán baseline/operator làm rõ giới hạn chuyển giao, thay vì chứng minh một chính sách ưu việt hoặc độc lập với mọi detector.

Bản tiếng Anh:

> This study evaluates whether-and-when adaptation decisions using observable log-distribution characteristics. Controlled BGL experiments relate detection quality to action delay and false updates, showing conditional gains over a static baseline and failures under prolonged anomalies. External and diagnostic studies expose baseline and update-operator limitations; they do not establish detector-independent superiority.

## 5. Phạm vi thuật ngữ và kết luận

Phân biệt `P_t(X)`, `P_t(Y)` và `P_t(Y|X)`. Distribution drift nói chung có thể liên quan joint distribution `P(X,Y)`; không định nghĩa toàn bộ concept drift là chỉ `P(Y|X)`. Trong project, JSD template histogram và new-template rate là thống kê trên log quan sát được; chúng không tự xác định quan hệ nhãn thay đổi, nguyên nhân vận hành hay benignness. OOV, parser changes, workload và anomaly bursts có thể tạo tín hiệu tương tự.

“Detachable policy interface” là mô tả kiến trúc, không thay cho empirical generalization. “FAR=0” luôn kèm scenario, exposure và seeds. Native datasets thiếu adaptation GT phải ghi AD/FAR N/A. Không gộp block-F1 HDFS với event-F1 BGL/Thunderbird hoặc dùng mean gate-pass để bỏ qua seed thất bại.

Việc chốt mẫu trường, chương luận văn, lịch nộp và nghiệm thu scope vẫn thuộc D2-07.4–07.13. Bản này không ghi nhận thêm một phê duyệt của GVHD và không tự mở lại các vòng thử nghiệm đã đóng.
