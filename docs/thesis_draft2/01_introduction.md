# Chương 1 — Giới thiệu

Phát hiện bất thường từ log cần duy trì chất lượng khi hệ thống thay đổi, nhưng cập nhật mô hình cũng có thể làm giảm khả năng phát hiện. Luận văn nghiên cứu quyết định **có nên thích nghi và thích nghi khi nào**, sử dụng các đặc trưng của thay đổi phân phối log quan sát được. Trọng tâm thực nghiệm là mối quan hệ giữa chất lượng phát hiện, độ trễ hành động và những lần cập nhật không phù hợp.

## 1.1. Bối cảnh và động lực

Log ghi lại các sự kiện trong quá trình vận hành phần mềm và hạ tầng, cung cấp dữ liệu để theo dõi trạng thái và điều tra bất thường. Một hướng phát hiện là học các mẫu xuất hiện trong giai đoạn normal rồi phát cảnh báo khi chuỗi sự kiện lệch khỏi mẫu đã học. DeepLog là ví dụ sử dụng LSTM cho mục đích này và đã xem xét cập nhật mô hình online khi xuất hiện pattern mới. [DeepLog, CCS 2017](https://www.flux.utah.edu/paper/du-ccs17/).

Trong hệ thống vận hành lâu dài, tập template và tần suất xuất hiện của chúng có thể khác giai đoạn huấn luyện. Một template chưa biết có thể biểu diễn hành vi normal mới; ngược lại, một mẫu lặp lại đủ lâu vẫn có thể là anomaly kéo dài. Do đó sự thay đổi trong log và nhu cầu cập nhật detector là hai vấn đề liên quan nhưng không đồng nhất.

Giữ nguyên mô hình có thể làm tăng false positives trước normal patterns mới. Cập nhật định kỳ hoặc theo mỗi cảnh báo distribution shift có thể phản ứng sớm, nhưng cũng có nguy cơ học anomaly vào mô hình normal, hoặc thay đổi kiến thức cũ không cần thiết. Đánh giá adaptation vì vậy cần xem đồng thời quyết định hành động và chất lượng detector sau hành động.

## 1.2. Vấn đề nghiên cứu

Luận văn đặt ra bài toán quyết định ở cấp cửa sổ: từ lịch sử và dữ liệu hiện tại được phép quan sát, policy xác định có yêu cầu cập nhật hay không. Quyết định không được sử dụng future events, nhãn đánh giá hoặc ground truth của drift tại thời điểm chạy. Sau quyết định, một operator cụ thể lựa chọn dữ liệu và cập nhật detector/reference.

Ba thành phần cần được phân biệt là **baseline detector**, **thời điểm policy yêu cầu cập nhật** và **tác dụng của update operator**. Detector thiếu khả năng phân biệt có thể tạo signal bất thường ngay cả khi không có drift cần học. Một policy phát hiện đúng thời điểm thay đổi vẫn có thể cập nhật không hiệu quả nếu dữ liệu chọn, vocabulary, replay hoặc training procedure chưa phù hợp. Ngược lại, chất lượng sau update không cho biết riêng timing rule có tốt hay không nếu inputs và thời điểm cùng thay đổi.

Hai cơ chế quan sát được được tập trung nghiên cứu là **template emergence** và **template-frequency drift**, ở dạng sudden và gradual. Các tín hiệu này mô tả thay đổi trên log/templates; chúng không tự xác nhận thay đổi trong quan hệ nhãn `P_t(Y|X)` hay nguyên nhân vận hành. Để có thể đánh giá whether/when adaptation một cách rõ ràng, luận văn sử dụng controlled scenarios có adaptation ground truth tách khỏi policy, kết hợp negative controls không nên cập nhật.

## 1.3. Công trình liên quan và định vị nghiên cứu

Các nghiên cứu trước đã triển khai online hoặc incremental log anomaly detection. LogOnline sử dụng online learning; OMLog sử dụng distribution gap để điều kiện hóa online meta-learning và inference. [LogOnline, ASE 2023](https://conf.researchr.org/details/ase-2023/ase-2023-papers/131/LogOnline-A-Semi-supervised-Log-based-Anomaly-Detector-Aided-with-Online-Learning-Me), [OMLog, preprint v1](https://arxiv.org/abs/2410.16612v1). Metadata journal OMLog 2025 được ghi riêng trong [literature audit](../../literature/metadata_audit_2026-12-08.md); phần mô tả cơ chế ở đây dựa trên bản preprint đã đọc.

DA-MLAD cũng đề xuất phân rã drift ở các mức template/concept để điều chỉnh adaptation. Điều này cho thấy characterization-conditioned adaptation đã có công trình liên quan trực tiếp. [DA-MLAD, ICS 2026](https://doi.org/10.1145/3797905.3807873).

Nghiên cứu này tập trung vào một câu hỏi thực nghiệm cụ thể: khi detector, streams và exposure được giữ theo protocol, policy dựa trên drift characteristics thay đổi chất lượng phát hiện, thời điểm request và false updates như thế nào so với static, periodic và naive-triggered policies? Các negative controls, duration stress và operator diagnostics giúp kiểm tra điều kiện mà adaptation có ích hoặc gây hại.

Đóng góp được định vị ở protocol và bằng chứng thực nghiệm có giới hạn. Luận văn chưa chạy đối chiếu cùng protocol với các phương pháp công bố nêu trên, nên không suy ưu thế hiệu năng trước chúng hoặc khẳng định các nghiên cứu khác đều thiếu negative controls/AD/FAR. So sánh literature chi tiết thuộc Chương 2.

## 1.4. Mục tiêu nghiên cứu

Mục tiêu tổng quát là đánh giá khả năng sử dụng các đặc trưng drift quan sát được để hỗ trợ quyết định whether/when adaptation trên một detector log hiện có. Bốn mục tiêu cụ thể theo định hướng đề cương là:

1. Đánh giá ảnh hưởng của template emergence và template-frequency drift lên static log anomaly detector.
2. Đặc trưng hóa thay đổi bằng distribution change, new-template rate, magnitude và persistence, có xem xét bằng chứng từ detector.
3. Xây dựng và đánh giá policy quyết định liệu và khi nào cần adaptation.
4. Thiết lập controlled semi-synthetic evaluation với ground truth tạo độc lập policy, configs/seeds có truy vết và các đối chứng dùng cùng stream.

Các mục tiêu bao gồm việc ghi nhận trường hợp không hiệu quả. Policy được đánh giá bằng F1 cùng Adaptation Delay và False Adaptation Rate trên controlled tasks; update counts, contamination, coverage và recovery là evidence bổ sung để giải thích outcomes.

## 1.5. Câu hỏi nghiên cứu và giả thuyết

Các câu dưới giữ nguyên wording từ đề cương local đã được đối chiếu trong [proposal review](../proposal_review.md). Các định nghĩa vận hành ở những chương sau làm rõ cách kiểm tra trong phạm vi implementation, không thay thế câu hỏi hoặc sửa giả thuyết sau khi xem kết quả.

**RQ1:** How do template emergence and template frequency drift affect the performance of static log anomaly detectors?

**RQ2:** How can template emergence and template frequency drift be effectively characterized in evolving log streams?

**RQ3:** How can a drift-aware adaptation policy use drift characteristics to determine whether and when an existing log anomaly detector should adapt?

**H1:** Concept drift làm suy giảm hiệu quả của static log anomaly detector, đặc biệt khi xuất hiện template mới hoặc phân phối tần suất template thay đổi đáng kể.

**H2:** Một drift-aware adaptation policy dựa trên drift characteristics có thể duy trì hiệu quả phát hiện anomaly tốt hơn so với static model và các chiến lược cập nhật cố định, đồng thời hạn chế các lần adaptation không cần thiết.

H1/H2 là các giả thuyết được kiểm tra, không phải kết quả mặc định phải đạt. Thuật ngữ concept drift trong giả thuyết được vận hành hóa bằng observable template-distribution changes trong thực nghiệm; không coi mọi thay đổi histogram là bằng chứng `P(Y|X)` thay đổi. Kết luận đối với H2 cần phản ánh cả lợi ích có điều kiện và các phản ví dụ, giữ nguyên phát biểu giả thuyết gốc.

## 1.6. Phạm vi và cách tiếp cận

BGL là dataset chính, sử dụng Drain3 và DeepLog-style next-template LSTM. Controlled scenarios bao gồm sudden/gradual frequency drift, sudden/gradual benign emergence, short anomaly burst và no-injected-drift control. Bốn policies static, periodic, naive và proposed dùng cùng streams/seeds; ablation và duration stress bổ sung việc kiểm tra cơ chế/giới hạn.

Thunderbird được dùng cho exploratory policy transfer với detector refit. HDFS_v1 cung cấp static baseline cấp block và các nghiên cứu baseline development; chưa có ma trận adaptation policies trên HDFS. Event-level và block-level F1 được giữ riêng. Nhãn anomaly native không xác định lúc nào cần cập nhật, nên AD/FAR native được ghi N/A.

Các vòng V2/V2R xem xét baseline readiness, OOV admission, scoring, target sampling và một prototype representation khác trên development data đã quan sát. Chúng không tạo independent holdout bằng cách đổi tên split hoặc thêm seed. Các dữ liệu policy-validation/exploratory chưa score và reserved Thunderbird holdout vẫn giữ trạng thái chưa mở theo exposure protocol.

Phạm vi chính không thiết kế detector mới, không đo mọi dạng semantic drift và không xây dựng một continual-learning/LLM detector tổng quát. Prototype LSA r3 chỉ là chẩn đoán bổ sung cụ thể. V1 có action update/no update với operator đã định nghĩa; chưa kiểm bộ chọn riêng lightweight versus full retraining. Giao diện policy tách khỏi detector là đặc tính kiến trúc, trong khi độ rộng kết luận thực nghiệm vẫn phụ thuộc parser/detector families và populations đã thử.

## 1.7. Đóng góp và kết quả khái quát

Luận văn cung cấp ba nhóm đóng góp thực nghiệm:

1. **Protocol đánh giá quyết định thích nghi:** controlled BGL có adaptation ground truth và no-update controls, liên kết event F1 với request AD/FAR, cùng stream/seed comparisons và provenance của các giai đoạn.
2. **Bằng chứng về trade-off và failure conditions:** primary cho thấy lợi ích so static trên S1–S4 đi cùng delay; ablation xác định cả tác động có lợi và null effects; anomaly dài tạo false updates/recovery degradation. Kết quả không hỗ trợ một lợi ích safety độc lập của guard V1.
3. **Chẩn đoán điều kiện tiên quyết:** external/development và fixed-time interventions tách các vấn đề baseline/OOV/operator khỏi việc chỉ thay timing rule. Thunderbird transfer chưa thành công, HDFS chưa có policy matrix, các cấu hình baseline V2/V2R chưa đủ gates ở mọi seed; vì vậy chưa triển khai policy V2 hoặc mở holdout.

Giá trị của các kết quả âm là xác định giới hạn của các cấu hình đã thực chạy và điều kiện cần xem xét trước bước tiếp theo. Chúng không bác bỏ mọi sampler, semantic model hoặc normal-only detector. Tính tái lập dựa trên các source/config/result manifests và saved states hiện có, đồng thời công khai khoảng trống historical primary checkpoint/parser/full telemetry; reconstructed states không thay thế bằng chứng lịch sử chưa lưu.

Các kết luận chi tiết và uncertainty nằm ở [Chương 5](05_results_and_discussion.md) và [RQ closure](../rq_traceability_v2_closure.md). Các phân tích bổ sung sau primary được phân loại exploratory, không gọi là xác nhận độc lập chỉ vì có protocol trước từng extension.

## 1.8. Cấu trúc luận văn

Cấu trúc làm việc gồm bảy chương; phần hình thức được điều chỉnh khi có quy định chính thức của đơn vị đào tạo.

| Chương | Nội dung |
|---|---|
| 1 — Giới thiệu | Bối cảnh, vấn đề, mục tiêu, RQ/H1/H2, phạm vi và đóng góp |
| 2 — Cơ sở lý thuyết và nghiên cứu liên quan | Log parsing/detection, drift, online/incremental adaptation và đối chiếu các công trình gần |
| 3 — Phương pháp nghiên cứu | Detector, signals, state machine, selection/update/rebase và metrics |
| 4 — Thiết kế thực nghiệm | Chronology, controlled scenarios/GT, pairing/seeds, ablation/stress, external và development exposure |
| 5 — Kết quả và thảo luận | Evidence cho từng RQ, uncertainty, positive/null/negative outcomes và kết luận có điều kiện |
| 6 — Các đe dọa tính hợp lệ | Realism, generalization, support/unit, causal attribution, exposure và reproducibility gaps |
| 7 — Kết luận và hướng phát triển | Trả lời RQ, giới hạn đóng góp và điều kiện mở nghiên cứu tiếp |

Tài liệu tham khảo và phụ lục lưu chi tiết môi trường, configs, per-seed results, manifests và hướng dẫn tái lập theo phạm vi được phép phân phối.
