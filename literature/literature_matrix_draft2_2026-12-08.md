# Literature matrix — Draft 2, chốt 08/12/2026

Đây là cập nhật **có mục tiêu**, không phải systematic review hay cam kết tìm đủ mọi công trình. Bản này thay phần định vị của [matrix lịch sử](literature_matrix.csv) khi viết luận văn; giữ nguyên bản lịch sử để truy vết. Metadata của 19 mục cũ và 5 mục bổ sung nằm trong [metadata audit](metadata_audit_2026-12-08.md). Ngày truy cập và phạm vi đọc: [search log](../artifacts/draft2/07/literature_2026-12-08/search_log.json).

M = metadata/DOI đã đối chiếu nguồn gốc; A = đọc abstract hoặc đoạn công khai của publisher; T = kiểm tra các phần phương pháp/evaluation được chỉ rõ, **không đồng nghĩa đã kiểm chứng mọi kết quả hay code**. NR = chưa xác minh trường đó trong tài liệu truy cập được; không có nghĩa paper không làm. Không dùng các F1 khác protocol để xếp hạng với project.

## 1. Detector, signals và cơ chế thích nghi

| Công trình; nguồn đọc | Detector/representation và supervision | Drift signal; trigger | Update strategy | Datasets đã xác minh trong lượt này |
|---|---|---|---|---|
| [DeepLog, CCS 2017](https://www.flux.utah.edu/paper/du-ccs17/); M/T, paper §2.2, §5 | LSTM dự đoán log key từ chuỗi normal; có mô hình parameters riêng | Sai lệch dự đoán; feedback người dùng có thể xác nhận benign change | Đã hỗ trợ incremental online update có feedback. “Static DeepLog” trong project là một cấu hình đối chứng | HDFS, BGL; OpenStack cho parameter/latency examples |
| [LogOnline, ASE 2023](https://doi.org/10.1109/ASE56229.2023.00043); M/A, [trang ASE](https://conf.researchr.org/details/ase-2023/ase-2023-papers/131/LogOnline-A-Semi-supervised-Log-based-Anomaly-Detector-Aided-with-Online-Learning-Me), [author repo](https://github.com/xUhEngwAng/LogOnline) | Semi-supervised sequence detector; ban đầu học normal, cập nhật không cần thêm nhãn theo abstract | Học pattern normal online; điều kiện chọn mẫu và lịch update chính xác: NR | Online learning. Không suy từ abstract rằng cập nhật vô điều kiện mọi event | NR trong lượt đọc này |
| [OMLog, IEEE IoT Journal 2025](https://doi.org/10.1109/JIOT.2025.3569628); M cho journal; T theo [preprint 2024 v1](https://arxiv.org/html/2410.16612v1), §III–IV | Semi-supervised, normal-only initial training; meta-learning | MMD giữa historical/current sequences; distribution gap quyết định online meta-learning hoặc offline inference | Fine-grained online meta-learning và chọn high-confidence normal/near-neighbor samples | HDFS, BGL |
| [IDLLog, IST 2026](https://doi.org/10.1016/j.infsof.2026.108199); M/A, publisher abstract/method summary | Initial ILTrans; label regime đầy đủ: NR | Số template thay đổi vượt tỷ lệ định trước so với lịch sử | Partial fine-tuning; herding replay nếu có historical logs, knowledge distillation nếu không | NR; không nhập lại danh sách chưa kiểm tra từ matrix cũ |
| [DA-MLAD, ICS 2026](https://doi.org/10.1145/3797905.3807873); M/T, publisher sections 3–4 được index | LLM ánh xạ template sang fault concepts; budget 2,5% labeled templates | Template/concept drift; Semantic Drift Ratio và severity quantile | Drift signals điều chỉnh intensity/stability của meta-update; memory/prototypes hỗ trợ giữ kiến thức | BGL, Thunderbird, Spirit |
| [LogCDM, preprint 09/11/2026](https://arxiv.org/html/2611.12775v1); M/T, §3, §5, App. E | Causal Transformer + session graph/GAT + transition statistic; normal-only phase 1, **labeled fusion phase 2** | Structural transition drift score; sigmoid fusion dự đoán anomaly | Fusion là cơ chế scoring; không tự đồng nghĩa online retraining policy; inference dùng reference đã cache | HDFS, BGL, Thunderbird; đơn vị session |
| [LogSD, PACMSE/FSE 2024](https://doi.org/10.1145/3660800); M/A | Self-supervised detector, frequency-based masking, dual network | Không xác minh một policy whether/when online update riêng | Detector/representation training; sampler r2 của project không phải reproduction LogSD | NR trong lượt cập nhật này |
| [EvLog, ISSRE 2023](https://doi.org/10.1109/ISSRE59848.2023.00018); M/A, [author preprint](https://arxiv.org/abs/2306.01509) | Parser-free, multi-level representations và attention discriminator | Robustness qua software evolution | Không nhập nhằng robustness với quyết định cập nhật có adaptation GT; online trigger: NR | NR trong lượt cập nhật này |
| Project, [báo cáo chốt](../reports/final_validation_v2.md) | Drain3 + DeepLog-style LSTM; thêm PCA/sampler/LSA diagnostics; train normal, labels cho validation/evaluation | JSD, new-template rate, magnitude, persistence và anomaly evidence | Policy whether/when; buffer + recurrence; đối chứng static/periodic/naive | Controlled BGL; Thunderbird V1 transfer; HDFS static baseline; V2/V2R development |

Đọc cơ chế OMLog từ preprint 2024 không xác nhận mọi chi tiết giữ nguyên ở journal 2025. Với DA-MLAD, “surface/semantic attribution” là mô hình và diễn giải của tác giả, không phải bằng chứng project đã đo được real conditional drift. Với LogCDM, Appendix E cho biết không re-run baselines; không dùng bảng đó để tuyên bố so sánh ngang protocol với project.

## 2. Negative controls và metrics quyết định

AD ở đây là **Adaptation Delay đến action theo adaptation GT**, FAR là **False Adaptation Rate theo exposure/decision windows**, khác False Positive Rate của detector và khác drift-detection latency. Cần đối chiếu định nghĩa, denominator, đơn vị và censoring trước khi so sánh paper.

| Công trình | Controls/temporal evaluation đã đọc | Metrics đã kiểm tra | AD/FAR tương đương protocol project? |
|---|---|---|---|
| DeepLog | Có online BGL evaluation; matched transient/no-update control: NR | Anomaly detection và online behavior | NR |
| LogOnline | Abstract về online evolving patterns; controls chi tiết: NR | Detection effectiveness theo abstract; definitions chi tiết: NR | NR |
| OMLog preprint v1 | Stable HDFS/evolving BGL, ablations và threshold sensitivity | Precision/recall/F1, efficiency | Không xác minh được matched action-ground-truth AD/FAR trong §IV; không tuyên bố mọi phiên bản đều thiếu |
| IDLLog | Incremental evolving logs; matched benign/anomaly/no-update controls: NR | Effectiveness/efficiency ở public summary | NR |
| DA-MLAD | Continual phases, forgetting và component studies; matched negative-action controls: NR | F1, forgetting, drift-detection latency | Có latency, nhưng không xác nhận tương đương action AD/FAR; NR |
| LogCDM v1 | HDFS random, BGL/Thunderbird chronological; ablation/noise/label-budget studies | Session F1, CPU latency; không đồng nhất với event/block metrics | Chưa xác minh online policy actions/adaptation GT; NR |
| LogSD / EvLog | Representation/robustness studies; chi tiết matched controls: NR | Không audit lại toàn bộ metric definitions lượt này | NR |
| Project | Cùng frozen BGL streams/seeds; S5/S6 negative controls; S7/S8 kéo dài tạo phản ví dụ | Event F1, action AD/FAR trong controlled scope; per-seed failures và update cost | Có trên controlled BGL; **native Thunderbird/HDFS: N/A**, không có adaptation GT |

Không biến NR thành kết luận “chưa ai đánh giá safety”. Muốn so trực tiếp cần đọc full text/supplement các trường còn NR và chạy cùng protocol; lượt này không thực hiện benchmark đó.

## 3. Công trình bổ sung ở phạm vi lân cận

| Công trình | Mức kiểm tra; liên hệ | Giới hạn dùng để lập luận |
|---|---|---|
| [Hybrid ID-semantic approach, IST 2026](https://doi.org/10.1016/j.infsof.2026.108105) | M/A; kết hợp đường ID và semantic, reintegrate benign template drift | Label regime/trigger details/AD-FAR: NR; chưa chạy trong project |
| [KDLog, Egyptian Informatics Journal 2026](https://doi.org/10.1016/j.eij.2025.100879) | M/A; selective knowledge distillation, HDFS/BGL | DOI chứa 2025 nhưng issue tháng 3/2026; chưa xác minh admission guards/AD-FAR |
| [ADAPTS, Knowledge-Based Systems 2026](https://doi.org/10.1016/j.knosys.2026.116530) | M/A; drift-aware retrain/fine-tune/model reuse cho time series | Lân cận ngoài log; không xem là log benchmark hoặc bằng chứng phương pháp chạy được trên dataset này |

19 nguồn nền gồm taxonomy, parser, dataset provenance và detector được audit metadata riêng. Metadata verified không tự nâng thành method/full-text reviewed. Các candidate bị access challenge/không xác minh được được lưu trong search log, không dùng làm căn cứ novelty.

## 4. Hệ quả cho luận văn

Conditional adaptation đã tồn tại; DA-MLAD đặc biệt khiến claim “characterization-conditioned adaptation chưa được nghiên cứu” không còn bảo vệ được. Project có thể đóng góp **bằng chứng có kiểm soát về lợi ích, độ trễ, false updates và giới hạn baseline/operator**, không có kết quả head-to-head với các paper trên. Giao diện tách policy/detector là thiết kế phần mềm; external validation chưa chứng minh detector independence. Dùng [positioning mới](research_gap_draft2_2026-12-08.md) và [claim audit](../docs/thesis_claim_audit_2026-12-08.md) khi viết các chương.
