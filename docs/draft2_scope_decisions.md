# Quyết định phạm vi và các điểm cần xác nhận

Cập nhật: 17/11/2026. Tài liệu này ghi nhận đối chiếu đề cương, implementation và kế hoạch Draft 2. **Chưa có xác nhận mới từ GVHD và chưa gửi nội dung cho GVHD trong phiên làm việc này.** Những phương án dưới đây là đề xuất, không phải thay đổi chính thức đã được duyệt.

Nguồn: [proposal_review.md](proposal_review.md), [rq_traceability.md](rq_traceability.md), `docs/research_decisions.md` và baseline `e262bba49f18a0f1f6bab38b297b40409cd02295`.

## 1. Các quyết định vận hành đã thực hiện trong phạm vi D2-01

| ID | Quyết định / hành động | Bằng chứng | Giới hạn |
|---|---|---|---|
| LOCAL-01 | Dùng baseline local đã xác nhận, không pull/rebase main | HEAD vẫn `e262bba…`; branch `codex/draft-2-validation` | Chưa commit/push thay đổi Draft 2 |
| LOCAL-02 | Giữ canonical RQ và H1/H2 theo đề cương; thêm operational subquestions để nối với reports | `proposal_review.md`, `rq_traceability.md` | Chưa sửa đề cương hay thay hypothesis |
| LOCAL-03 | Bảo toàn primary V1, dependencies và source artifacts | `baseline_inventory.csv`, `baseline_snapshot.json` | Snapshot không đồng nghĩa science audit đã pass |
| LOCAL-04 | D2-03 là phân tích bổ sung trên primary đã quan sát; ablation/stress dự kiến là post-primary extensions | `draft2_research_freeze.md` | Chưa chốt protocol/seeds cho từng extension, chưa chạy |
| LOCAL-05 | Theo chỉ định mới nhất ngày 17/11/2026, backup thêm tại `E:\backups`, giữ bản nguồn C; hoàn tất D2-01.3 theo đích người nghiên cứu chọn | `e_drive_backup_verification.json`, `e_drive_backup_manifest.csv`: 1.430 files copy/đọc lại SHA-256, 1.381 baseline files khớp inventory gốc; thử khôi phục Git từ E đạt | E thuộc đĩa vật lý khác C/D nhưng vẫn cùng máy; chưa upload OneDrive, backup ngoài máy tiếp tục để mở cho release |

## 2. Danh sách cần GVHD xác nhận

| ID | Cần quyết định điều gì | Evidence và phương án đề xuất | Trạng thái / ảnh hưởng |
|---|---|---|---|
| GV-01 | DOCX local có đúng phiên bản đề cương được duyệt không? Tên đề tài và RQ/H1/H2 nào là bản chính thức? | Đối chiếu tên/RQ tại §4–5, SHA-256 trong proposal review; đề xuất giữ nguyên wording gốc | **Chưa xác nhận**; cần phiên bản/ngày duyệt trước chốt DoD |
| GV-02 | HDFS baseline có phải deliverable bắt buộc, hay BGL baseline hiện tại đủ thay thế? | §9 P0088 nêu HDFS để thiết lập baseline/pipeline, không ghi optional; chưa thấy HDFS artifacts/code | **Chưa xác nhận**; nếu bắt buộc, bổ sung kế hoạch P0 thay vì để dataset thứ hai ở P2 |
| GV-03 | Có chấp nhận V1 chỉ chọn update/no update, không chọn tách riêng lightweight/retraining? | §8 P0081–0085 nêu actions dự kiến và cho phép xác định operator sau baseline. V1 cập nhật model + reference cùng một action | **Chưa xác nhận**; đề xuất mô tả đúng scope V1, không triển khai action mới chỉ để khớp tên |
| GV-04 | Cách trình bày H2 khi proposed không thắng periodic về overall F1 trên mọi scenario? | H2 P0066; bảng primary trong `reports/analysis.md` thể hiện latency–safety trade-off | **Chưa xác nhận**; đề xuất báo hỗ trợ một phần, giữ H2 gốc và kết quả bất lợi; không đổi mục tiêu sau test |
| GV-05 | Cách giới hạn thuật ngữ concept drift và diễn đạt RQ2/RQ3 trong luận văn? | Drift generator can thiệp template distribution; RQ gốc rộng hơn working RQ ở reports | **Chưa xác nhận**; đề xuất giữ tên/RQ chính thức, giải thích observable log-distribution drift và operational subquestions |
| GV-06 | Thunderbird có tiếp tục là phần mở rộng tùy tài nguyên? Có yêu cầu detector family thứ hai không? | §9 P0090 và §15 P0187 ghi điều kiện tài nguyên | **Chưa xác nhận**; đề xuất giữ optional sau khi giải quyết HDFS, không claim broad generalization |
| GV-07 | Có chấp nhận scope tối thiểu Draft 2: audit/statistics, persistence/guard ablation và S7/S8? | Roadmap có full/rút gọn scope; chưa benchmark run time | **Chưa xác nhận**; các variants/scenarios chưa chạy phải nêu limitation và không claim đã kiểm chứng |
| GV-08 | Mẫu luận văn, style citation, số chương, ngôn ngữ, hạn nộp và lịch/thời lượng bảo vệ? | DOCX không có các yêu cầu hình thức/lịch chính thức | **Chưa xác nhận**; tháng 12/2026–01/2027 và slide 12–15 phút chỉ là kế hoạch |

Không cần đợi các quyết định trên để bảo toàn baseline, lập traceability hay chuẩn bị audit. Không dùng việc chưa có xác nhận để tự suy rằng HDFS đã được bỏ hoặc action space đã được duyệt.

## 3. Các vấn đề kỹ thuật cần xác minh

| ID | Quan sát từ code/artifacts | Việc tiếp theo | Không được suy diễn |
|---|---|---|---|
| TECH-01 | Không thấy serialized checkpoint/parser state; batch fit và deepcopy detector trong bộ nhớ | D2-02 tìm backup, kiểm tra deterministic reproduction và lưu checkpoint mới với provenance riêng nếu cần | Không gọi checkpoint mới là checkpoint primary lịch sử |
| TECH-02 | Primary source runs đã kiểm tra chỉ lưu metrics/ground truth/config; telemetry chi tiết có ở diagnostics | D2-02 lập coverage matrix, restore nếu có; reproduction subset ở output mới | Không coi six diagnostics là đủ per-seed primary action evidence |
| TECH-03 | Test batch fit trên `window_id < 190`, gồm train+validation chronology; narrative có chỗ nói train-only | D2-02 xác minh và công khai refit/warm-up boundary, label availability và provenance | Chưa kết luận leakage hay thay training boundary của primary |
| TECH-04 | `transient_guard` không thể chặn trigger đã đạt persistence gate | D2-04 A0/A3 regression, sửa diễn giải có version | Chưa khẳng định một guard khác sẽ tốt hơn hoặc đã có kết quả ablation |
| TECH-05 | `skipped_empty_update` vẫn có `decision=True`; evaluator lấy action windows theo decision | D2-02 kiểm tra semantics request/update thành công, edge cases và các runs bị ảnh hưởng nếu có | Không âm thầm thay metric primary rồi so như cùng định nghĩa |
| TECH-06 | S5 dài 5 windows, persistence gate 6 | D2-05 S7/S8 trước, rồi S11/S9/S10 nếu đủ tài nguyên | Chưa chứng minh an toàn với anomaly dài; cũng chưa chắc false-adapt |

## 4. Nội dung chuẩn bị để trao đổi với GVHD

Đây là bản nội dung để người nghiên cứu rà soát và sử dụng; chưa được gửi tự động.

> Em đã đối chiếu đề cương với baseline BGL hiện tại. Hướng đóng góp vẫn là characterization và whether/when adaptation, dùng S1–S6 với F1/AD/FAR. Em đề xuất giữ nguyên RQ/H1/H2 của đề cương, trình bày kết quả H2 theo safety–latency trade-off, và bổ sung audit, ablation persistence/guard cùng kiểm thử anomaly kéo dài.
>
> Nhờ thầy/cô xác nhận giúp: (1) HDFS baseline còn bắt buộc hay BGL đủ thay thế; (2) scope V1 chỉ update/no update có phù hợp với action space dự kiến; (3) bản đề cương/RQ chính thức và cách giới hạn terminology; (4) scope Draft 2 tối thiểu, mẫu luận văn và lịch nộp/bảo vệ. Thunderbird và detector family thứ hai đề xuất giữ tùy tài nguyên, sau khi chốt HDFS.

## 5. Cách ghi quyết định khi nhận phản hồi

Mỗi quyết định cần có: ID, ngày, người xác nhận, nguồn phản hồi/meeting note được phép lưu, nội dung chấp thuận hoặc yêu cầu sửa, tác động đến RQ/config/protocol/chapters và việc tiếp theo. Nếu phản hồi thay đổi primary protocol, mở version riêng; giữ nguyên V1 và giải thích lineage.

Hiện các GV-01–GV-08 đều chưa có phản hồi. D2-01.5 chỉ hoàn tất phần **chuẩn bị danh sách**; chưa hoàn tất phần xác nhận phạm vi.

## 6. Bổ sung thực nghiệm HDFS ngày 19/11/2026

Theo chỉ định của người nghiên cứu, HDFS_v1 đã có static block baseline riêng tại
`reports/hdfs_baseline_v1.md`, protocol/config/source registry và checkpoint mới.
Các mô tả “chưa có HDFS artifacts” ở phần đối chiếu ngày 17/11 là trạng thái lịch sử.
Baseline mới dùng toàn bộ source, purged chronological split, 3 seed, nhãn/F1 theo
block; chưa triển khai chính sách thích nghi trên HDFS. Kết quả và lifetime-selection
limitation được công khai; chưa tune theo test. Đây là thực nghiệm được người nghiên
cứu yêu cầu, không phải phản hồi GVHD hay xác nhận nghiệm thu GV-02/GV-06. Các mục
xác nhận phạm vi vẫn mở; không suy rằng baseline này tự động đáp ứng toàn bộ yêu
cầu HDFS trong đề cương.
