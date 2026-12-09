# Chương 2 — Cơ sở lý thuyết và nghiên cứu liên quan

Đánh giá thích nghi trong phát hiện bất thường log cần phân biệt ba tầng: detector biểu diễn và chấm điểm log, bộ giám sát đo thay đổi, và policy quyết định hành động. Một detector có representation tốt hơn hoặc một drift alarm chính xác hơn chưa tự xác định dữ liệu nào nên được học và lúc nào việc cập nhật đem lại lợi ích.

## 2.1. Log, template và đơn vị phân tích

Một log record thường gồm header và message. Header cung cấp thông tin như timestamp, host hoặc mức độ thông báo; message chứa mô tả sự kiện cùng các tham số biến đổi. Log parsing gom các messages có cấu trúc tương tự thành template, tách phần hằng khỏi phần tham số để tạo chuỗi event IDs. Drain sử dụng cây có độ sâu cố định cho online log parsing. [Drain, ICWS 2017](https://doi.org/10.1109/ICWS.2017.13), [author paper](https://jiemingzhu.github.io/pub/pjhe_icws2017.pdf).

Parser là một phần của pipeline đo lường. Template ID mới có thể liên quan đến thay đổi logging statement, dữ liệu tham số hoặc cách parser phân cụm; vì vậy thay đổi ID không tự xác nhận thay đổi hành vi hệ thống. Với causal parsing, kết quả của một event phải phản ánh state có tại thời điểm xử lý event đó, không được viết lại bằng state học từ tương lai.

Đơn vị đánh giá cần được định nghĩa riêng: event, count/time window và session/block. Một window có thể chứa nhiều hosts; một block trace có thể kéo dài qua nhiều thời điểm. Nhãn anomaly của block không đồng nghĩa mọi message trong block đều là anomaly. Quy tắc any-target-miss cũng khác event-level prediction, nên F1 cấp event và cấp block không được dùng thay thế lẫn nhau.

## 2.2. Representation, detector và supervision

DeepLog học chuỗi normal bằng LSTM và đã xem xét incremental online update. LogAnomaly kết hợp thông tin tuần tự và định lượng với template semantics; LogBERT học normal sequences bằng self-supervised objectives. [DeepLog](https://www.flux.utah.edu/paper/du-ccs17/), [LogAnomaly, IJCAI 2019](https://ijcai.org/proceedings/2019/658), [LogBERT, IJCNN 2021](https://doi.org/10.1109/IJCNN52387.2021.9534113), [LogBERT preprint](https://arxiv.org/abs/2103.04475).

Các hướng xử lý log instability chú ý đến representation: LogRobust dùng semantic vectors và attention-based BiLSTM; EvLog dùng parser-free multi-level representations; LogSD dùng dual-network self-supervision với frequency-based masking. [LogRobust, FSE 2019](https://doi.org/10.1145/3338906.3338931), [EvLog, ISSRE 2023](https://doi.org/10.1109/ISSRE59848.2023.00018), [EvLog preprint](https://arxiv.org/abs/2306.01509v2), [LogSD, 2024](https://doi.org/10.1145/3660800).

Những hướng này liên quan đến chất lượng baseline nhưng không nên được gộp thành cùng một điều kiện huấn luyện. Normal-only fit vẫn có thể cần labels offline để chọn normal data; self-supervised objective không có nghĩa toàn bộ pipeline chưa sử dụng nhãn, pretrained knowledge hoặc labeled calibration. Khi so sánh cần ghi riêng dữ liệu fit, dữ liệu chọn threshold, supervision lúc update và dữ liệu đánh giá.

Ba mức coverage cũng khác nhau: template từng được characterizer quan sát, template có trong detector vocabulary và template thực sự có target trong mẫu SGD. Một ID có trong vocabulary nhưng không được học đủ có thể vẫn bị miss; một ID từng được quan sát vẫn có thể OOV đối với detector. Đây là cơ sở để tách NTR, vocabulary coverage và training-target coverage trong diagnostics.

## 2.3. Concept drift và thay đổi phân phối log quan sát được

Với đặc trưng `X` và nhãn `Y`, có thể viết `P_t(X,Y) = P_t(Y|X) P_t(X)`. Sự thay đổi joint distribution có thể liên quan marginal, conditional hoặc class prior. Taxonomy drift giúp phân biệt các trường hợp này thay vì gọi mọi thay đổi histogram là cùng một cơ chế. [Gama et al., 2014](https://doi.org/10.1145/2523813), [author manuscript](https://www.liaad.up.pt/area/jgama/reviewCD_methods.pdf).

**Bảng 2.1. Các khái niệm cần tách khi vận hành hóa drift.** Các hàng có thể đồng thời xảy ra; chúng không phải những nguyên nhân được xác định duy nhất từ một signal.

| Khái niệm | Điều được quan sát/giả định | Điều chưa được suy ra |
|---|---|---|
| Marginal shift `P_t(X)` | Phân phối đặc trưng hoặc tần suất template thay đổi | Conditional label relationship hoặc benignness |
| Conditional change `P_t(Y|X)` | Quan hệ đặc trưng–nhãn thay đổi | Không xác định chỉ bằng histogram không nhãn |
| Prior change `P_t(Y)` | Tỷ lệ normal/anomaly thay đổi | Một policy update là cần thiết |
| Template emergence | Template chưa thuộc seen set được quan sát | Template đó normal hoặc đã vào detector vocabulary |
| Anomaly burst | Bất thường tập trung trong một khoảng | Persistence đủ dài đồng nghĩa normal regime mới |

Sudden và gradual mô tả hình thức chuyển tiếp theo thời gian; recurring mô tả việc một regime xuất hiện lại. Duration/persistence của tín hiệu là đặc trưng thời gian, không phải chứng nhận benignness. Khi chỉ có logs/templates và không có nhãn/ground truth về quan hệ nhãn thay đổi, luận văn dùng thuật ngữ **observable log-distribution drift** cho những gì thực sự đo được.

## 2.4. Phát hiện thay đổi, characterization và quyết định thích nghi

Distribution divergence, new-template rate và detector anomaly evidence là các loại signal khác nhau. Divergence đo khoảng cách giữa current và reference distributions; novelty phụ thuộc tập template được xem là đã biết; anomaly evidence phụ thuộc model, threshold và coverage. Gộp chúng thành feature vector không bảo đảm tự nhận biết được nguyên nhân thay đổi.

ADWIN là ví dụ phương pháp stream dùng cửa sổ có kích thước điều chỉnh theo thay đổi quan sát được. [Bifet và Gavaldà, SDM 2007](https://epubs.siam.org/doi/abs/10.1137/1.9781611972771.42). Nhu cầu nhãn phụ thuộc đại lượng được giám sát: error stream cần feedback nhãn tương ứng, còn một input statistic có thể tính không nhãn. Luận văn chưa chạy ADWIN như một đối chứng thực nghiệm.

Một alarm có thể dẫn đến nhiều lựa chọn: tiếp tục giám sát, đợi evidence bền hơn, thay reference, chọn dữ liệu, fine-tune hoặc tái huấn luyện. Trigger, admission rule, replay và update intensity tạo những can thiệp khác nhau. Vì vậy cần đánh giá riêng thời điểm request và tác dụng model/reference update, thay vì xem mỗi alarm là một yêu cầu retraining đã đúng.

## 2.5. Các công trình online và incremental LAD gần nhất

LogOnline đề xuất semi-supervised LAD với cơ chế học normal patterns online. Abstract công bố không cần thêm nhãn hoặc human feedback cho online learning; lịch update và chi tiết admission vẫn cần phân biệt với policy V1 của project. [LogOnline, ASE 2023](https://conf.researchr.org/details/ase-2023/ase-2023-papers/131/LogOnline-A-Semi-supervised-Log-based-Anomaly-Detector-Aided-with-Online-Learning-Me).

OMLog dùng MMD distribution gap để điều kiện hóa online meta-learning hoặc offline inference, với initial training trên normal sequences. Mô tả này dựa trên [preprint v1 năm 2024](https://arxiv.org/html/2410.16612v1); [journal năm 2025](https://doi.org/10.1109/JIOT.2025.3569628) là một publication record riêng, không mặc định mọi chi tiết hai phiên bản giống nhau.

IDLLog kích hoạt partial fine-tuning khi số template thay đổi vượt tỷ lệ định trước; dùng herding replay nếu còn historical logs, hoặc knowledge distillation khi không còn. Chi tiết toàn bộ label regime chưa được xác minh từ public summary đã đọc. [IDLLog, Information and Software Technology 2026](https://doi.org/10.1016/j.infsof.2026.108199).

DA-MLAD đề xuất template/concept drift decomposition và SDR để điều chỉnh adaptation, với budget 2.5% labeled templates trên BGL, Thunderbird và Spirit. Đây là characterization-conditioned adaptation có liên quan trực tiếp, nhưng khác supervision và operator của project. Diễn giải semantic attribution là mô hình/giả định của tác giả. [DA-MLAD, ICS 2026](https://doi.org/10.1145/3797905.3807873).

Các công trình này cho thấy adaptation có điều kiện đã được nghiên cứu. Câu hỏi còn cần trả lời cho project là policy và operator cụ thể có tác dụng gì dưới cùng controlled exposure và negative targets, không phải xác lập một quyền ưu tiên rộng cho mọi drift-aware decision layer.

## 2.6. Đối chiếu cơ chế và ranh giới bằng chứng

**Bảng 2.2. Đối chiếu các hướng gần với bài toán quyết định thích nghi.** NR nghĩa là trường chưa được xác minh trong phạm vi tài liệu đọc, không phải paper không có thành phần đó.

| Công trình | Trọng tâm cơ chế | Điều cần giữ khi đối chiếu |
|---|---|---|
| LogOnline | Online normal-pattern learning | Không suy lịch update vô điều kiện từ abstract; action GT/AD-FAR tương đương: NR |
| OMLog | Distribution-conditioned inference/meta-learning | Mechanism từ preprint; sample grouping và definitions khác project; matched action AD/FAR: NR |
| IDLLog | Incremental update và retention | Full supervision/negative-action protocol: NR; operator khác V1 |
| DA-MLAD | Drift decomposition điều chỉnh adaptation | Có labeling budget; latency phát hiện không tự tương đương request AD/FAR |
| Project | Whether/when requests, buffer/update/rebase | Controlled BGL có adaptation GT; empirical breadth chủ yếu một detector family |

Không có head-to-head cùng protocol với bốn công trình trên trong thực nghiệm luận văn. Khác biệt về labels, training exposure, grouping và availability không được bỏ qua để đặt F1 của chúng cạnh F1 của project như một bảng xếp hạng.

Một hướng gần khác là [LogCDM, preprint 09/11/2026](https://arxiv.org/html/2611.12775v1), kết hợp sequence/graph/transition signals để chấm session. Phase 1 normal-only nhưng phase 2 có labeled fusion, default fusion set 15% training data. Adaptive fusion không tự là online retraining policy; preprint này không được trình bày như peer-reviewed normal-only baseline đã chạy trong luận văn.

Tương tự, sampler r2 và LSA r3 của project là interventions/prototypes riêng. Sampler giữ rare targets không tái lập dual-network/masking của LogSD; LSA không tái lập semantic architectures của LogRobust/EvLog. Một prototype thất bại không bác bỏ cả họ phương pháp được nêu trong literature.

## 2.7. Đánh giá dưới evolution và khác biệt protocol

Le và Zhang phân tích ảnh hưởng của training selection, data grouping, class distribution, noise và early detection lên LAD evaluation. Kết quả nghiên cứu này nhấn mạnh tính phụ thuộc protocol của benchmark conclusions. [How Far Are We?, ICSE 2022](https://doi.org/10.1145/3510003.3510155), [author preprint v2](https://arxiv.org/abs/2202.04301v2).

**Bảng 2.3. Các trục cần kiểm tra trước khi so sánh kết quả.** Đây là tiêu chí đối chiếu, không phải tuyên bố tất cả prior work đều vi phạm.

| Trục | Câu hỏi cần trả lời | Áp dụng cho luận văn |
|---|---|---|
| Unit/grouping | Event, window hay complete session? | Event-F1 BGL/TB tách block-F1 HDFS |
| Supervision/exposure | Nhãn và dữ liệu nào dùng cho fit, calibration, update? | Offline normal fit tách runtime label-free decisions |
| Chronology/availability | Current/future inputs và session closure được biết khi nào? | V1 refit khác V2 train-only; HDFS V2 retrospective offline task |
| Adaptation GT/controls | Khi nào update đúng, sai hoặc không nên xảy ra? | Controlled S1–S6 và duration stress; native AD/FAR N/A |
| Metrics | Detector FPR, false drift alarms hay false update requests? | F1 cùng request AD/FAR, denominator và misses |
| Replication | Seeds, time periods và domains là những biến thiên nào? | Không coi events/windows/replicas deterministic là independent n |

Detection latency đo phản ứng của drift monitor; Adaptation Delay trong project đo valid request theo episode GT; runtime đo chi phí tính toán. False positive của detector, false alarm của monitor và false adaptation của policy có denominators khác. Chúng không được thay tên để so sánh thuận tiện.

Negative controls có vai trò xác định điều kiện không nên học, còn stress kéo dài kiểm tra khả năng giới hạn một nguyên tắc persistence. Các controls chỉ hỗ trợ phạm vi duration/mechanism đã thử; zero observed false actions không tạo một guarantee cho mọi stream. Mean ± SD giữa model seeds không thay uncertainty giữa nhiều environments hoặc một untouched holdout.

## 2.8. Khoảng trống thực nghiệm và định vị luận văn

Từ các hướng representation, monitoring và continual/online learning, luận văn lựa chọn một phạm vi thực nghiệm cụ thể: đánh giá việc dùng observable drift characteristics để quyết định whether/when update dưới parser/detector/streams/GT được xác định. Chất lượng phát hiện được xem cùng delay, false requests và các thay đổi do admission/operator.

Protocol controlled giúp kiểm tra lợi ích trên persistent benign changes đồng thời tìm phản ví dụ với anomaly/no-drift targets. Ablation hỗ trợ tách thành phần có tác dụng và null effects; fixed-time interventions kiểm operator khi thời điểm/selected inputs được cố định. External/development giúp đánh giá baseline readiness và giới hạn chuyển giao, không tự thành independent confirmation.

Định vị này không phụ thuộc vào nhận định chưa ai dùng multiple signals, chưa ai quyết định adaptation theo drift, hoặc mọi paper khác đều thiếu safety evaluation. Phạm vi novelty là evidence và các phân tích của hệ thống/protocol đã thực hiện. Giao diện tách detector/policy không thay thế empirical generalization qua detector families.

## 2.9. Hệ quả đối với thiết kế nghiên cứu

Các nguyên tắc rút ra cho Chương 3–5 gồm:

1. Tách parser/representation, detector, monitor, policy và operator để xác định layer nào thay đổi trong mỗi contrast.
2. Tạo adaptation GT độc lập policy trong controlled tasks; nhãn anomaly native không tự quyết định update necessity.
3. Khai báo information boundary, chronology, normal-only fit, label availability và exposure theo từng version.
4. Báo F1 cùng request AD/FAR, successful/skipped outcomes, misses, support và costs phù hợp; không gộp units hoặc censored delay thành successful latency.
5. Giữ positive, null và negative outcomes; gate thất bại và no-adoption là kết quả phải báo, không dùng holdout để tìm một phương án có lợi hơn sau khi đã xem test.

## 2.10. Tiểu kết

Literature cung cấp các cơ chế phát hiện/biểu diễn log, drift monitoring và online/incremental adaptation đa dạng. Sự phù hợp của một hướng phụ thuộc supervision, sample unit, availability và update operator bên cạnh detector score. Do đó việc đối chiếu tập trung vào điều kiện vận hành và logic đánh giá thay vì gom các benchmark scores khác protocol.

Chương 3 cụ thể hóa pipeline V1, Chương 4 định nghĩa controlled/external/development designs và Chương 5 trình bày các kết quả đã kiểm chứng. Nguồn metadata và mức độ kiểm tra được truy vết trong [literature matrix](../../literature/literature_matrix_draft2_2026-12-08.md), [metadata audit](../../literature/metadata_audit_2026-12-08.md) và [positioning](../../literature/research_gap_draft2_2026-12-08.md). Đối chiếu này có mục tiêu theo bài toán luận văn, không được xem là systematic review bao phủ mọi công trình.
