# Khung luận văn và yêu cầu cần chốt — Draft 2

Ngày chuẩn bị: **08/12/2026**. Tác giả theo đề cương local: **Phạm Trường Chinh**. Tên đề tài tham chiếu:

> ADAPTIVE LOG ANOMALY DETECTION UNDER CONCEPT DRIFT: A DRIFT-AWARE ADAPTATION POLICY

Đây là **khung làm việc**, chưa phải mẫu trường hoặc cấu trúc được GVHD xác nhận. Giữ tên/RQ/H1/H2 trong [đối chiếu đề cương](../proposal_review.md) làm nguồn canonical hiện có; bản đề cương đã duyệt chính thức vẫn cần đối chiếu. Người nghiên cứu đã cho phép các vòng bổ sung trước đây, nhưng sự cho phép đó không tự xác nhận mẫu, lịch hoặc mọi quyết định GV-01–GV-08.

## 1. Yêu cầu đã biết và còn thiếu

| Hạng mục | Trạng thái hiện tại | Cách xử lý khi soạn |
|---|---|---|
| Trường/khoa/chương trình, loại luận văn | Chưa có thông tin được xác nhận trong tài liệu đã kiểm tra | Để trống cover/biểu mẫu; không suy từ mã lớp hoặc tên file |
| Mẫu và quy định trình bày chính thức | Chưa có | Chưa ấn định font, margins, số trang, cover, numbering hoặc declaration |
| Cấu trúc chương | Đề xuất 7 chương theo checklist project | Có thể gộp/tách khi nhận mẫu; giữ nguyên liên kết RQ → methods → evidence |
| Ngôn ngữ | Tiếng Việt là **ngôn ngữ làm việc tạm thời** của bản nháp | Giữ thuật ngữ tiếng Anh và nguyên văn RQ; chưa coi là ngôn ngữ nộp |
| Citation style | Chưa chốt | Lưu DOI/phiên bản và nguồn theo metadata audit; chưa đánh số citation theo thứ tự xuất hiện |
| Hạn nộp, phản hồi draft, bảo vệ, thời lượng | Chưa có lịch chính thức | Mốc tháng 12/2026–01/2027 trong roadmap là mục tiêu cũ, không phải deadline trường |
| Scope nghiên cứu/giả thuyết chính thức | Canonical local có RQ1–3, H1/H2; các GV questions vẫn cần phản hồi tương ứng | Không tự sửa hypothesis để khớp kết quả; không coi phê duyệt thử nghiệm là nghiệm thu scope |
| Kết quả và giới hạn phải phản ánh | Có báo cáo chốt V2/V2R và claim audit | Dùng nguồn cập nhật; không sao nguyên abstract hoặc số làm tròn cũ |

Phản hồi của người nghiên cứu trong chat ngày 08/12/2026: **“chưa chốt á”**. Vì vậy các trường hình thức/lịch vẫn mở; chưa coi khung 7 chương hoặc ngôn ngữ nộp là chính thức. Tiếp tục nội dung bằng tiếng Việt như ngôn ngữ làm việc tạm thời. Khi có tên trường/khoa, mẫu hoặc URL quy định, ngôn ngữ nộp và lịch chính thức, ghi nguồn/ngày vào [requirements.json](requirements.json); chỉ kiểm chứng quy định của đúng đơn vị được chỉ định.

## 2. Mục lục nội dung đề nghị

| Phần | Nội dung chính | Nguồn/đầu ra để viết | Liên hệ RQ và trạng thái |
|---|---|---|---|
| Front matter | Cover, declaration, acknowledgements, tóm tắt/abstract, mục lục, danh mục hình/bảng/từ viết tắt nếu mẫu yêu cầu | Metadata học viên/GVHD và mẫu trường chưa có | Chưa dựng biểu mẫu giả định |
| Chương 1 — Introduction | Vấn đề log evolution; phạm vi observable drift; nguyên văn RQ/H1/H2; mục tiêu và đóng góp có giới hạn | [Proposal](../proposal_review.md), [positioning](../../literature/research_gap_draft2_2026-12-08.md), [RQ closure](../rq_traceability_v2_closure.md) | RQ1–3; D2-07.8 còn mở |
| Chương 2 — Background and Related Work | Parser/detector; taxonomy drift; online/incremental LAD; đối chiếu LogOnline/OMLog/IDLLog/DA-MLAD; protocol và supervision khác nhau | [Matrix](../../literature/literature_matrix_draft2_2026-12-08.md), [metadata](../../literature/metadata_audit_2026-12-08.md) | Tránh first/SOTA hoặc absence claim chưa kiểm chứng; D2-07.9 còn mở |
| Chương 3 — Methodology | Event/window semantics; DeepLog-style scoring; signals, state machine, buffer, update/rebase, information boundaries và metrics | [Bản nháp chương 3](03_methodology.md), source/config ledger | RQ2–3; bản nháp nội dung D2-07.5 |
| Chương 4 — Experimental Design | Datasets/provenance; chronology/refit; controlled replay, scenarios/GT; pairing/seeds; primary/ablation/stress/external/development; gates/holdout | [Protocol](../experiment_protocol.md), [freeze](../../configs/experiments/frozen_test_v1.yaml), [V2 design](../validation_protocol_v2.md), các extension protocols | RQ1–3; D2-07.6 còn mở |
| Chương 5 — Results and Discussion | Trả lời từng RQ bằng evidence → finding → limitation; positive/null/negative; delay/safety, contamination, readiness và operator effects | [Báo cáo chốt](../../reports/final_validation_v2.md), [statistics](../../reports/statistical_analysis.md), [ablation](../../reports/ablation_study.md), [stress](../../reports/stress_testing.md), [emergence](../../reports/emergence_failure_analysis.md) | Giữ outcome bất lợi và unit event/block; D2-07.7 còn mở |
| Chương 6 — Threats to Validity | Controlled realism, detector/parser scope, seed vs independent data, duration, support/prevalence, thresholds, retrospective HDFS, historical state gaps, post-primary exploration | [Reproducibility audit](../../reports/reproducibility_audit.md), [claim audit](../thesis_claim_audit_2026-12-08.md), V2 design | Không suy causal/independent confirmation quá scope; D2-07.10 còn mở |
| Chương 7 — Conclusion and Future Work | RQ answers có điều kiện; H1/H2; đóng góp đã làm; việc chưa làm và hướng tiếp theo | [RQ closure](../rq_traceability_v2_closure.md), readiness decisions | Chưa chọn baseline/operator mới; D2-07.11 còn mở |
| References | Chỉ trích phiên bản đã dùng, style theo mẫu trường | Literature metadata + DOI/preprint status; năm issue của Lu review còn exception | D2-07.4 quyết định style; không coi tất cả mục là full-text reviewed |
| Appendices | Environment/reproduction, config/version lineage, per-seed tables, source manifests, terminology, exposure/negative results | Các manifests và báo cáo technical đã lưu | D2-07.12 còn mở; không chép dataset thô vào luận văn |

## 3. Bản đồ hình/bảng cần chuẩn bị

| ID làm việc | Chương | Hình/bảng và nội dung | Điều kiện để đưa vào bản nộp |
|---|---|---|---|
| M-F1 | 3 | Sơ đồ score → characterize → decide → select → update/rebase; evaluator tách biệt | Dùng sơ đồ trong chương 3; bổ sung caption theo mẫu |
| M-T1 | 3 | Bảng ký hiệu và tham số frozen V1 | Đối chiếu machine-readable configs; không lấy constructor defaults thay config thực chạy |
| E-F1 | 4 | Chronology và information exposure của BGL/V1/V2 | Phân biệt train/refit, detector-validation, policy-validation, unopened holdout |
| E-T1 | 4 | Scenario, GT, duration, required/forbidden adaptation và sample unit | Primary, stress và extension chưa chạy tách rõ |
| R-T1 | 5 | Primary per-scenario/per-seed effects và uncertainty | Dùng audited numbers và statistics protocol; không lấy hiệu từ mean đã làm tròn |
| R-F1 | 5 | F1/delay/false actions; primary đối chiếu stress dài | Caption có scenario, units, n, denominator và nguồn; không biến FAR=0 thành bảo đảm |
| R-T2 | 5 | External/V2 readiness và các candidate không đạt gates | Tách event/block/session; giữ per-seed fail và AD/FAR N/A |
| A-T1 | Phụ lục | Reproduction/manifest/source inventory | Chỉ dẫn artifact có thật; dữ liệu ngoài phạm vi phân phối được để ngoài |

Đây là danh mục biên tập, không tuyên bố các hình mới đã được vẽ hoặc định dạng theo trường. Hai hình trong báo cáo chốt có thể tái sử dụng sau khi kiểm caption, đơn vị và độ đọc ở kích thước trang.

## 4. Trình tự viết và mốc bàn giao

1. Soạn nội dung chương 3 từ implementation và freeze; hoàn tất draft không phụ thuộc mẫu trình bày.
2. Soạn chương 4 trước khi viết phần diễn giải kết quả, để khóa rõ mỗi nhóm experiment thực sự trả lời điều gì.
3. Soạn chương 5 cùng bảng số liệu audited; kiểm chéo RQ/H1/H2 và negative findings.
4. Viết chương 1–2 theo positioning mới; chương 6–7 và abstract dựa trên kết quả đã trình bày.
5. Áp mẫu trường, citation style, hình/bảng/phụ lục; gửi bản để người nghiên cứu rà soát và tự chuyển GVHD nếu chưa có chỉ định gửi.

Chưa gán ngày hoàn tất hoặc thời lượng bảo vệ. Khi có deadline chính thức, phân bổ ngược các mốc nội dung, feedback, formatting và rehearsal; không coi silence là xác nhận. Có thể viết các chương độc lập trong khi các trường hình thức còn mở.

## 5. Trạng thái checklist

**D2-07.4: đã chuẩn bị phương án cụ thể, còn chờ thông tin/xác nhận chính thức.** Không tick hoàn tất chỉ từ bản khung này. D2-07.5 có bản nháp nội dung riêng; các chương khác và việc gửi/feedback chưa hoàn tất.

Bản này không sửa scientific outputs, RQ, gates, thresholds hoặc exposure; không mở policy evaluation/holdout. Các tài liệu nguồn lịch sử được giữ nguyên; thông tin mới được ghi có version và ngày.
