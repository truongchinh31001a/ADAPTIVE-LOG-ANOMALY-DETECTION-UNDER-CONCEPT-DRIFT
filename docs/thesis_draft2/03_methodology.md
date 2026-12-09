# Chương 3 — Phương pháp nghiên cứu

**Bản nháp nội dung ngày 08/12/2026, D2-07.5.** Chương này mô tả implementation và protocol V1 đã thực chạy, có đối chiếu code/config và các audit. Tiếng Việt là ngôn ngữ làm việc; template, citation style và ngôn ngữ nộp chưa chốt theo phản hồi của người nghiên cứu. Chưa phải bản luận văn đã được GVHD nghiệm thu.

Các đường dẫn là nguồn truy vết trong repository, chưa thay thế danh mục trích dẫn học thuật của bản nộp. Metadata công trình gốc được quản lý trong [literature audit](../../literature/metadata_audit_2026-12-08.md). Số liệu kết quả và so sánh các phương pháp được trình bày ở chương kết quả; chương này không dùng kết quả test để thay thiết kế V1.

## 3.1. Bài toán và phạm vi quyết định

Nghiên cứu xem xét luồng log có phân phối template thay đổi theo thời gian. Detector được huấn luyện từ một giai đoạn lịch sử có thể xem các pattern normal mới là bất thường. Cập nhật mô hình có thể giảm lỗi này, nhưng cũng có thể đưa anomaly vào tập pseudo-normal hoặc làm giảm kiến thức đã học. Đối tượng nghiên cứu là quyết định **có cập nhật hay không và cập nhật khi nào**, trên một detector hiện có.

Các cơ chế drift được vận hành hóa là template-frequency change và template emergence. Chúng được đo từ logs/templates quan sát được. Thay đổi `P_t(X)` hoặc histogram template không tự chứng minh thay đổi quan hệ nhãn `P_t(Y|X)`, nguyên nhân vận hành, hoặc rằng dữ liệu mới là benign. Anomaly kéo dài và thay đổi parser cũng có thể tạo tín hiệu tương tự. Vì vậy chương dùng thuật ngữ *observable log-distribution drift* khi nói về các tín hiệu đo được.

Policy tách khỏi detector qua giao diện phần mềm, nhưng evidence chính dựa trên Drain3 và DeepLog-style LSTM. Kiến trúc này không phải chứng minh empirical detector independence. V1 có hai hành động nghiên cứu: `update` và `none`; chưa phải bộ chọn riêng lightweight update so với full retraining. RQ/H1/H2 vẫn giữ nguyên theo [đề cương local](../proposal_review.md).

## 3.2. Dữ liệu, đơn vị thời gian và ký hiệu

Sau bước tách header, mỗi log event có timestamp, host, message, template ID và event UID để truy vết. Nhãn anomaly được giữ cho offline fit và evaluation theo protocol; nhãn không là input của parser hoặc policy. Với BGL, parser chỉ nhận message content, không nhận timestamp/host/severity/label làm token của template. Cấu hình dùng Drain3 0.9.11, similarity threshold 0.40, depth 4, maximum children 100 và numeric parameterization theo [data config](../../configs/data/bgl.yaml).

Parser được chạy theo chronology; cấu hình được pin không đồng nghĩa có thể chứng minh identity từng byte của historical parser state. Audit chưa khôi phục serialized parser state và initial checkpoint gốc của primary runs. Các reconstructed states có provenance riêng và không được gọi là state lịch sử đã khôi phục.

| Ký hiệu | Ý nghĩa | Đơn vị/phạm vi |
|---|---|---|
| `e_i`, `z_i`, `h_i` | Event, template ID, host | Event và categorical IDs |
| `W_t` | Cửa sổ log theo thứ tự event | V1: 10.000 events/cửa sổ đầy đủ |
| `p_t(z)` | Tần suất template trong `W_t` | Tỷ lệ event, không phải tỷ lệ distinct templates |
| `R_t`, `r_t(z)` | Reference counts và phân phối chuẩn hóa | Đóng băng sau warm-up; rebase sau update có dữ liệu |
| `S_(t-1)` | Các template đã quan sát trước `W_t` | Seen set tích lũy của characterizer |
| `V` | Vocabulary của detector | Khác `S`; template đã thấy có thể vẫn OOV với detector |
| `D_t`, `N_t`, `M_t`, `P_t`, `A_t` | Divergence, new-template rate, magnitude, persistence, anomaly evidence | Thống kê cấp cửa sổ |
| `a_t`, `u_t` | Policy request và trạng thái thực thi update | Cần phân biệt request với update thành công |

Clock chính của adaptation là **window index**, không phải phút hoặc giây. Duration của cửa sổ theo wall time phụ thuộc event rate. F1 của detector được tính cấp event trên BGL; việc aggregation HDFS thành block là thiết kế riêng, không trộn với các công thức action metrics của controlled BGL.

## 3.3. Pipeline và ranh giới thông tin

```mermaid
flowchart LR
    L[Log theo chronology] --> P[Header parsing và Drain3]
    P --> W[Cửa sổ hiện tại W_t]
    W --> D[Detector trước update]
    D --> Y[Scores và predictions]
    W --> C[Characterization]
    Y --> C
    C --> Q[Policy và trạng thái]
    W --> B[Buffer bỏ nhãn]
    Y --> B
    Q --> G{Request update?}
    G -->|Có| S[Chọn pseudo-normal từ buffer]
    B --> S
    S --> U[Update detector nếu selection không rỗng]
    U --> R[Rebase reference]
    R --> N[Cửa sổ kế tiếp]
    G -->|Không| N
    Y --> E[Evaluator offline]
    Q --> E
    GT[Nhãn và adaptation GT] --> E
```

**Hình 3.1.** Thứ tự xử lý cấp cửa sổ trong V1. Predictions của `W_t` được lưu trước khi policy yêu cầu và thực thi update; không chấm lại cửa sổ đó bằng model vừa cập nhật. Nhãn/ground truth chỉ phục vụ các vai trò offline được khai báo, không đi vào nhánh quyết định và chọn pseudo-normal. Sơ đồ do tác giả xây dựng từ [runner](../../src/adaptive_lad/experiments/runner.py).

Initial fit được thực hiện trước evaluation. Trong batch validation, warm-up là windows 0–94. Trong **primary batch test**, initial fit/refit dùng normal events của toàn bộ windows **0–189**, gồm cả validation chronology đã qua, rồi evaluate windows 190–259. Vì vậy không mô tả V1 test là chỉ fit trên 0–94, cũng không tuyên bố labels của validation chưa từng được dùng offline. Test windows không vào initial fit. V2 về sau sử dụng normal-train-only và các partition khác; không áp thiết kế V2 hồi tố lên V1.

Khi chạy evaluation, nhãn được tách khỏi adaptation buffer trước selection/update. Ground truth episodes do generator lưu cho evaluator, không dùng để kích hoạt policy. Audit có thể join labels sau chạy để đo contamination; hành động audit này không có nghĩa policy đã biết labels lúc chọn mẫu.

## 3.4. Detector DeepLog-style

Detector dự đoán template tiếp theo từ tối đa `L=10` events trước đó của cùng host. Nếu thiếu history, context được left-pad; nếu không có host thì dùng history global. Context được tạo theo timestamp với stable ordering. Cấu hình primary gồm embedding 32, một LSTM layer với hidden size 64, top-k bằng 9, batch size 512, learning rate 0.001, 5 epochs cho initial fit và 5 epochs cho update. Tối đa 300.000 target sequences được dùng mỗi lần train.

Trong `_sequence_arrays`, history được xây trước rồi mới chọn target positions cách đều bằng `linspace` khi vượt giới hạn. Initial fit xây sequences từ normal-filtered history; đây không đồng nghĩa history có các anomaly trước đó như một causal raw-stream context. Khi V1 chấm một cửa sổ, sequence histories được tạo mới cho input của lời gọi đó. Vì vậy **V1 không duy trì host context xuyên mọi evaluation windows**. Các thử nghiệm V2 continuous-context phải được mô tả như một protocol khác, không dùng để đổi nghĩa baseline V1.

Với target template đã có trong vocabulary, detector tính negative log-likelihood:

```text
s_i = -ln p_theta(z_i | context_i)
prediction_i = 1 nếu target không thuộc top-k logits của model; ngược lại 0
```

Target OOV được gán unknown ID, score bằng `-ln(10^-12)` và prediction anomaly. Vocabulary membership khác với việc target class thực sự xuất hiện trong mẫu train sau subsampling; có entry không bảo đảm model đã học class đó tốt.

Điểm cần phân biệt là `score()` trả NLL, còn **`normalized_score()` của DeepLog V1 trả binary prediction dưới dạng float**. Do đó anomaly evidence đưa vào policy là tỷ lệ event bị gắn cờ, không phải mean NLL/q95. `score_scale` có được tính từ training scores, nhưng không dùng để thay binary anomaly evidence của V1. Các NLL-threshold experiments về sau được báo riêng.

Nguồn: [detector implementation](../../src/adaptive_lad/detectors/deep_log.py) và [frozen detector config](../../configs/detector/deep_log.yaml). “DeepLog-style” chỉ phần implementation dự đoán template của project, không tuyên bố tái lập đầy đủ mọi thành phần/case study của công trình DeepLog gốc.

## 3.5. Đặc trưng thay đổi phân phối

Characterizer có history capacity 5 cửa sổ và yêu cầu tối thiểu 50 reference events. Tuy nhiên, **primary batch truyền riêng một reference window** từ stationary-backbone rule: validation là window 92, test là window 187 theo frozen snapshot. Scenario config đặt `reference_window_count=1`; cửa sổ được chọn phải không có anomaly, có ít nhất 3 templates và ít nhất 2 templates chiếm từ 10% events mỗi template. Vì vậy không mô tả primary reference là trung bình 5 cửa sổ cuối của toàn bộ warm-up. Seen set vẫn được đăng ký từ toàn bộ normal warm-up history. Sau khi reference đóng băng, nó không tự trượt qua các evaluation windows; khi không adaptation, nó giữ chế độ đã chọn.

### 3.5.1. Distribution divergence

Trên hợp support của current và reference templates, implementation tính Jensen–Shannon divergence với logarithm cơ số 2:

```text
m_t = (p_t + r_t) / 2
D_t = 0.5 KL_2(p_t || m_t) + 0.5 KL_2(r_t || m_t)
```

Đây là **divergence**, không lấy căn để biến thành Jensen–Shannon distance. Các hạng có probability bằng 0 đóng góp 0 theo phép tính trong code. Giá trị thuộc [0,1]; không áp threshold của một distance hay logarithm base khác vào V1.

### 3.5.2. New-template rate và magnitude

```text
N_t = sum_{z not in S_(t-1)} count_t(z) / |W_t|
M_t = 0.65 D_t + 0.35 N_t
```

Sau mỗi `update()` của characterizer, các template của cửa sổ được thêm vào seen set, bất kể policy có adaptation hay không. Vì vậy NTR là tỷ lệ **event thuộc template lần đầu được quan sát ở cấp characterizer**, không phải tỷ lệ OOV với detector kéo dài đến lúc model học được template. Hai đại lượng được tách trong diagnostics để tránh gán mọi lỗi emergence cho cùng một cơ chế.

### 3.5.3. Persistence và anomaly evidence

```text
b_t = (M_t >= 0.03) OR (D_t >= 0.05) OR (N_t >= 0.03)
P_t = P_(t-1) + 1 nếu b_t; ngược lại 0
A_t = mean(normalized_score_i), i thuộc W_t
```

`P_t` là số cửa sổ liên tiếp có signal, không phải p-value hoặc xác suất benign drift. Với DeepLog V1, `A_t` là fraction predicted-anomalous. Các tín hiệu này mô tả pattern quan sát được; bản thân chúng không nhận biết chắc chắn benign regime change hay anomaly kéo dài.

Nguồn: [characterization implementation](../../src/adaptive_lad/drift/characterization.py), [config](../../configs/characterization/default.yaml), [batch runner](../../src/adaptive_lad/experiments/batch.py), [reference selector](../../src/adaptive_lad/drift/generator.py) và [primary scenario config](../../configs/scenarios/bgl_test/s1_sudden_frequency.yaml).

## 3.6. Chính sách whether/when adaptation

V1 so sánh bốn policies trên cùng detector/stream/scoring:

| Policy | Quy tắc request | Trạng thái liên quan |
|---|---|---|
| Static | Không request | Không cập nhật model/reference |
| Periodic | Mỗi 5 evaluation windows, đếm từ evaluation start | Không dùng drift signal để chọn thời điểm |
| Naive | `D_t >= 0.05`, ngoài cooldown | Cooldown chặn nếu `t - last_request <= 10` |
| Proposed | Structural signal, persistence và magnitude đạt ngưỡng; armed, ngoài cooldown và qua guard | Remember recent emergence, stable windows, armed/rearm và last request |

Đối với proposed:

```text
structural_t = (D_t >= 0.05) OR (N_t >= 0.03)
persistent_t = (P_t >= 6)
large_t      = (M_t >= 0.03)
request_t    = structural_t AND persistent_t AND large_t
               AND NOT transient_guard_t AND NOT cooldown_t AND armed_t
```

Recent emergence được nhớ khi NTR vượt ngưỡng và còn trong khoảng cách tối đa 6 windows. Guard được cài như sau:

```text
transient_guard_t = (A_t > 0.10)
                    AND NOT recent_emergence_t
                    AND (P_t < 6)
```

Điều kiện request đã cần `P_t >= 6`; vì vậy guard với `P_t < 6` **không thể chặn thêm một request đã đạt persistence gate**. Chương này trình bày đúng logic V1, không diễn giải anomaly evidence/guard như một đóng góp safety độc lập đã được chứng minh. A0/A3 ablation và stress tests được đối chiếu ở chương kết quả.

Sau request, policy đặt `armed=False` và lưu thời điểm request. Active regime signal là `structural_t AND large_t`; khi nó không còn, stable counter tăng. Ba stable windows liên tiếp rearm policy; active signal làm counter về 0. Cooldown còn chặn cả khi chênh lệch bằng 10, nên cửa sổ đầu tiên ngoài cooldown phải có khoảng cách lớn hơn 10. Policy state được cập nhật khi **request**, không chỉ sau successful detector update.

Nguồn: [policy implementation](../../src/adaptive_lad/policies/strategies.py) và [frozen policy config](../../configs/policy/default.yaml). State machine tạo tính thận trọng nhưng không có bảo đảm mọi persistent signal là benign.

## 3.7. Buffer, chọn pseudo-normal và update operator

Runner giữ tối đa 3 cửa sổ gần nhất, gồm cửa sổ hiện tại đã chấm điểm. Buffer loại `anomaly_label` và `drift_label`, nhưng giữ predictions, normalized scores và cờ novel-to-reference phục vụ selection/audit. Có request mới mở bước chọn mẫu.

Một event được chọn nếu thỏa **một trong hai** nhánh:

1. Predicted normal và normalized score không vượt 0.80.
2. Template xuất hiện trong ít nhất 3 cửa sổ buffer, tổng ít nhất 200 events.

Nhánh recurrence áp dụng cho **mọi template thỏa điều kiện**, không chỉ novel templates, và có thể nhận event score cao. Với binary normalized score của DeepLog V1, nhánh thứ nhất tương ứng predicted-normal; ngưỡng 0.80 không tạo một miền NLL liên tục riêng. Cờ novel-to-reference chủ yếu hỗ trợ thống kê recurrent-novel, không biến recurrence thành bộ lọc chỉ dành cho template mới.

Selection không rỗng được đưa vào `detector.update()`. DeepLog trước hết chỉ lấy tail tối đa **20.000 incoming selected events**, mở rộng vocabulary từ tail đó, kết hợp với replay cũ tối đa **20.000 events**, loại duplicate UID nếu có và tạo training arrays theo chronology. Sau đó train 5 epochs, cập nhật replay về tail 20.000 và vô hiệu inference cache. Khi vocabulary mở rộng, các weights cũ được copy; các hàng mới được khởi tạo theo seed/version. Không có vocabulary shrink trong operator này.

Vì vậy cần tách **observed buffer**, **selected events**, **effective incoming tail**, **training targets sau sampling** và **replay sau update**. Không lấy selected_count làm số target thực sự được train, cũng không suy tất cả selected novel templates đều đã vào vocabulary.

Khi selection không rỗng, characterizer rebase từ **toàn bộ selection**, cập nhật seen templates và đặt persistence về 0; reference bookkeeping của runner mở rộng tập template đã biết. Reference này có thể khác tập effective incoming tail mà detector thật sự học. Đó là một lý do phải audit cả model update và reference update, thay vì gộp chúng thành một hiệu ứng không thể phân biệt.

Nếu selection rỗng, action được ghi `skipped_empty_update`: không gọi detector update và không rebase, nhưng `decision=True` của request vẫn còn. Đây là outcome thực thi, không phải action nghiên cứu thứ ba. Buffer/recurrence là cơ chế pseudo-labeling, **không bảo đảm contamination bằng 0** hay chất lượng update tăng.

Nguồn: [selection](../../src/adaptive_lad/adaptation/selection.py), [runner](../../src/adaptive_lad/experiments/runner.py), [DeepLog update](../../src/adaptive_lad/detectors/deep_log.py), [emergence audit](../../reports/emergence_failure_analysis.md).

## 3.8. Metrics phát hiện và quyết định

### 3.8.1. F1 và prediction timing

F1 event-level được tính từ TP, FP, FN trên các evaluation events:

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
F1        = 2 TP / (2 TP + FP + FN)
```

Implementation dùng `zero_division=0` cho F1. Báo cáo phải ghi overall hay phase/post-update F1 và số event hỗ trợ. V1 post-adaptation F1 chỉ dùng windows **sau** first valid request, không bao gồm request window đã được chấm bằng model cũ. Primary có một adaptation episode mỗi scenario cần adaptation; công thức masks trong evaluator không được diễn giải như một thiết kế nhiều episode độc lập đã được kiểm chứng.

### 3.8.2. Adaptation Delay và misses

Với episode `j`, generator ghi drift start `s_j`, drift end `d_j` và valid adaptation interval:

```text
I_j = [s_j, d_j + tolerance_horizon], tolerance_horizon = 5 windows
AD_j = first_request_in(I_j) - s_j, nếu có valid request
```

Với gradual drift, start là đầu transition; valid interval kéo đến cuối transition cộng tolerance, không chỉ start cộng 5. Nếu không có request hợp lệ, evaluator tăng `missed_adaptations` và đưa giá trị `end(I_j)-s_j` vào delay aggregation như một capped/censored proxy. Vì vậy mean AD không phải mean chỉ trên các thành công; phải báo misses/censoring kèm theo và không đọc proxy như thời gian thành công thật.

### 3.8.3. False Adaptation Rate và request semantics

Gọi `E` là tập evaluation windows, `I` là hợp valid intervals. Evaluator V1 lấy các windows có `decision=True` làm request windows:

```text
FalseRequests = số request thuộc E \ I
FAR = FalseRequests / |E \ I|
```

Denominator là số decision windows ngoài valid intervals, không phải số anomaly events và không chỉ là số no-drift scenarios. Request muộn ngoài valid interval cũng có thể tính false. `adaptation_count`, FAR và post-adaptation masks dựa trên requests; một `skipped_empty_update` vẫn có thể được tính dù model không thay đổi. Vì vậy các bảng action trace phải tách request count và successful update count.

Khi không có episode yêu cầu adaptation, AD là `None`/N/A. Khi denominator rỗng code trả FAR=0 theo convention, không phải bằng chứng safety không có exposure; cần ghi trường hợp đó nếu xuất hiện. Trên native Thunderbird/HDFS không có adaptation GT độc lập nên **AD/FAR N/A**; không dùng anomaly labels để tự tạo “correct update” labels. FAR không đồng nghĩa detector FPR và AD không đồng nghĩa drift-detection latency hay runtime.

Nguồn: [evaluator](../../src/adaptive_lad/evaluation/metrics.py), [generator GT](../../src/adaptive_lad/drift/generator.py), [metric audit](../../reports/reproducibility_audit.md).

### 3.8.4. Chi phí và diagnostics

Update requests/successes, selected/rejected counts, recurrent-template counts, actual training targets, vocabulary changes, contamination và recovery quality là các diagnostics bổ sung. Runtime phụ thuộc môi trường và scope đo; không biến count requests thành thời gian xử lý. Labels chỉ join offline để audit contamination. Các diagnostics không thay metric chính F1/AD/FAR hoặc được xem như independent sample size mới.

## 3.9. Tham số và phạm vi version

| Nhóm | Giá trị thực dùng primary V1 | Nguồn machine-readable |
|---|---|---|
| Event window / initial fit / evaluation | 10.000; batch-test fit 0–189; evaluate 190–259 | [Freeze](../../configs/experiments/frozen_test_v1.yaml), [audit correction](../../reports/analysis_audit_v1.md) |
| Reference | Characterizer capacity=5, ít nhất 50 events; primary truyền 1 window (validation 92/test 187); frozen rồi rebase khi có selection | [Characterization](../../configs/characterization/default.yaml), [freeze](../../configs/experiments/frozen_test_v1.yaml), [scenario](../../configs/scenarios/bgl_test/s1_sudden_frequency.yaml) |
| Divergence / NTR / magnitude | 0.05 / 0.03 / 0.03; magnitude weights 0.65/0.35 | [Characterization](../../configs/characterization/default.yaml), [policy](../../configs/policy/default.yaml) |
| Persistence / stable rearm / cooldown | 6 / 3 / 10 windows với cooldown check `<=` | [Policy](../../configs/policy/default.yaml) |
| Buffer / recurrence / score ceiling | 3 windows / 3 windows + 200 events / 0.80 | [Policy](../../configs/policy/default.yaml) |
| Detector | L=10, embedding=32, hidden=64, layers=1, k=9, epochs=5/5 | [DeepLog](../../configs/detector/deep_log.yaml) |
| Training budget / replay | 300.000 sequences; 20.000 events replay và incoming tail limit | [DeepLog](../../configs/detector/deep_log.yaml) |
| CPU execution | `device=cpu`, `torch_num_threads=1` | [DeepLog](../../configs/detector/deep_log.yaml) |

Không lấy defaults trong constructor thay cho resolved configs ở bảng trên. Các tham số primary đã đóng băng; chương này không đề xuất retune dựa trên test. Chi tiết lựa chọn validation, seeds/pairing, controlled stationary replay và S1–S8 thuộc chương thiết kế thực nghiệm.

V2/V2R về sau thay protocol development, baseline/scoring và một số representations; chúng phải có phần methods/design bổ sung theo version. Không gọi LSA r3 hay sampler r2 là reproduction của LogRobust/LogSD; không gọi update-intervention A–E là policy trial. Khi chưa có eligible baseline/operator, chưa có policy matrix V2 hoặc holdout results để bổ sung vào pipeline như thành tựu đã chạy.

## 3.10. Khả năng truy vết và giới hạn của bản nháp

Mỗi source/config được dùng khi biên soạn được ghi SHA-256 trong input manifest của lượt viết; các nguồn là source hiện có, kết hợp frozen configs và historical audits, không chỉ dựa trên HEAD commit. Các artifacts reconstructed/diagnostic vẫn giữ provenance khác với primary state thiếu. Bản nháp được kiểm tra cấu trúc, local links, các tham số và logic request/update; không fit hoặc inference thêm để viết chương.

Để đưa vào bản nộp còn cần áp template/citation chính thức, đối chiếu với chương 4–7 và feedback. D2-07.5 hoàn tất ở mức **bản nháp nội dung Methodology**, không thay cho D2-07.4 về yêu cầu hình thức hoặc D2-07.13 về gửi và duyệt full draft. Claim boundaries tiếp tục theo [claim audit](../thesis_claim_audit_2026-12-08.md).
