# V2R-05 — Kết quả family LSA causal normal-only

Ngày05/12/2026. Một family mới, protocol r3 khóa trước IDF/SVD/ridge fit. Chỉ dùng
Thunderbird normal train vàdetector-validation đã quan sát; không có holdout xác nhận.

## Kết quả theo gates giữ nguyên

Không shared quantile nào đủ gate trên cả3seeds; **no-adoption**.

| candidate | f1_mean | f1_sd | normal_fpr_mean | recall_mean | maximum_fpr | minimum_recall | coverage | eligible |
|---|---|---|---|---|---|---|---|---|
| lsa_causal_q0.95 | 0.000204 | 0.000003 | 0.011104 | 0.000115 | 0.012736 | 0.000115 | 1 | False |
| lsa_causal_q0.99 | 0.000226 | 0 | 0.001416 | 0.000115 | 0.001437 | 0.000115 | 1 | False |
| lsa_causal_q0.995 | 0.000227 | 0 | 0.001123 | 0.000115 | 0.001123 | 0.000115 | 1 | False |
| lsa_causal_q0.999 | 0.000227 | 0 | 0.001123 | 0.000115 | 0.001123 | 0.000115 | 1 | False |

FPR/recall là tỷ lệ0–1; F1 mean±sampleSD theo3actual randomized-SVD seeds, không phải
3dataset độc lập. Cả4quantiles được giữ, không mở grid sau kết quả. Gates từng seed:
FPR≤1%,recall≥80%,coverage≥99%. Actual populations2m events/156,363anomalies,coverage100%.

![LSA operating points](figures/semantic_lsa_v2r_r3.png)

Các điểm là4quantiles đã chạy; đường nối chỉ giúp đọc grid, không có outcomes cho
thresholds trung gian. Vùng tô nhẹ tương ứngFPR≤1% vàrecall≥80%.

## Phương pháp đã thực hiện

Current raw message→hash word unigram/bigram→normal-train TF-IDF→LSA64. Chỉ mask syntactic
process PID, giữ body error codes,not/no/failed/error; không stopwords. LSA là latent
co-occurrence semantics, không pretrained language model hay bảo đảm hiểu phủ định.
IDF dùng1,993,410normal documents; SVD/ridge dùng đúng300k original linspace parent UIDs.
Unique-text compression giữ multiplicity trong DF vàweighted SVD, không làm cân bằng
class hoặc tái dùng sampler r2. IDF chia sẻ một lần;3SVD+3ridge fits thực theo seeds.

Ridge dự đoán current64-vector từmean20prior same-host vectors. Training normal-filtered
stitching giữ như baseline; inference warm bằng mọi observed train message, labels
stripped. Mean mất thứ tự trong context; đây là một limitation của family này.
Score=max(normalized sequential MSE,normalized lexical reconstruction residual);
scale và4combined-score thresholds chỉ lấy từ normal training targets. InitialOOV
theo979parent vocabulary vẫn luôn alert; không similarity-whitelist,admission hayupdate.

Hashing có thể collision; LSA projection có thể mất thông tin.4regression tests kiểm tra
not/no,errorcode0/1,causal/current/future exclusion,weightedIDF oracle vànumeric restore.
Đó là lexical/code integrity, không khẳng định mọi câu phủ định đều bị báo anomaly.
Normal-only labels chỉ lọc train; validation labels chỉ dùng evaluator. Phần semantic
encoder chưa được pretrained trên corpus khác; không tải trọng số hay đổi dependencies.

## Đối chiếu và giới hạn kết luận

Paired tables so cả12outcomes với cùng-seed DeepLog top-k9 vàr1NLL×2 đã có, theo đúng
UID/truth/initialOOV. Đây là so sánh cảfamily, không cô lập riêng semantic representation
khỏi context aggregation/detector/score/threshold. Không so raw F1 vớiHDFS block metrics.
48initial-known/OOV groups và100k-event time bins lưu đầy đủ; anomaly-OOV18 không đủ
positive subgroup claim. NativeAD/FAR vẫnN/A, không nhầm với detectorFPR.

Allunique current-message cache chỉ tối ưu pure transformation bằng frozen IDF/LSA;
không fit thống kê từ validation hoặc dùng future events tronghost predictor. Corpus
unique IDs/multiplicity không được xem như independent observations.3seeds không
khắc phục detector-validation đã được quan sát nhiều lần. Không claimconfirmatory.

Sau outcomes thấp, audit hậu nghiệm dựng trực tiếp64known-anomaly events/seed từcurrent
raw message và20prior rows cùng host (192events tổng), không dùng context cache của
runner. Numeric scores khớp trong tolerance1e-5. Đây là kiểm tra bounded lineage,
không fit/threshold candidate mới. Score range/median theo4groups lưu để giải thích
failure; không mở thêm threshold sau kết quả.

## Accounting và readiness

Thêm3composite detector fits/12evaluations/3validation population score passes. Fitted
components ghi riêng:IDF1,SVD3,ridge3. Cumulative baseline20fits/103evals; gồm6OOVcũ109;
15historical update arms riêng. Checkpoint numeric restore khớp trên1024training contexts
và16text transformations. Saved-prediction/threshold recount không tạo candidate mới.

V2R-05.1/05.2 hoàn tất bằng protocol vàkết quảfamily này. V2R-05.3 deferred/N/A:
không mở supervisedRF/LogRobust vì scope normal-only, không cóbudget/protocol dùng
training anomaly labels. Không đồng nghĩa đã chạy hoặc bác bỏ các mô hình supervised.
Operator/reference/trigger chưa validate chofamily mới; policy-validation/HDFS exploratory/
TBholdout chưa mở. Dù detector có eligible, không tự mở V2-06 hoặc online deployment.

Nguồn phương pháp: [LSA](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html),
[TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfTransformer.html),
[hashing limitations](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html),
[ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html).
Pipeline kết hợp do project đề xuất; không phải LogSD/LogRobust reproduction vàkhông
suy F1 kỳ vọng từpaper. Evidence:`artifacts/v2r/05/semantic_lsa_v2r_r3/analysis/`;
decision:`docs/semantic_lsa_decision_v2r_r3.json`;exposure revision riêng không đổi r1/r2.
BackupE cùng máy được xác minh ở`docs/semantic_lsa_backup_v2r_r3.json` khi đóng.


## Diễn giải kết quả và điểm yếu của thiết kế r3

Cả12outcomes đều có **TP18/FN156.345**: chỉ18initial-OOV anomalies bị forced alert;
**known-template anomaly recall bằng0%**. F1 lớn nhất chỉ0,000227. Điều này loại
baseline r3 khỏi lựa chọn theo gate, không bác bỏ mọi semantic model.

Ví dụ seed101: known-anomaly scores0,935402–0,961315, thấp hơn ngưỡng thấp nhất
đã đăng ký1,016217.48group recounts và192raw causal traces khớp, nên kết quả này
không được sửa bằng đổi nhãn hoặc âm thầm chỉnh threshold.

Audit score hậu nghiệm chỉ ra một hạn chế: lexical residual trên TF-IDF L2 có
cận trên1. Sau chia train95scale≈0,98, lexical channel có cận≈1,02. Tạiq0,99 trở
lên, cả3seeds có threshold cao hơn cận này, nên lexical channel không thể tự kích
hoạt. Causal mean cũng mất thứ tự trong20events. Đây là các hạn chế cụ thể của
r3; không chứng minh semantic representation hay normal-only detection nói chung
không có ích. Không thử sửa score/embedding/grid trong revision này.

## Chốt toàn bộ vòng V2R hiện tại

- Thunderbird: điểm chẩn đoán tốt nhất trước đây vẫn là DeepLog cachedNLL×2,
  F1mean0,947326,meanFPR0,8960%,recall99,4807%. Tuy nhiên seeds101/202 cóFPR
  1,0370%/1,0107%, nên chưa đạt gate từngseed. R3 không thay hoặc xóa kết quả đó.
- HDFS: L20/k9F1mean0,662889,FPR0,2172%,recall54,2588%; countPCAq0,95 tăngrecall
  lên97,8286% nhưngFPR2,8001%. Chưa có baseline eligible, HDFS vẫnoffline.
- Sampler r2 đã tăngtemplate coverage nhưng giảm chất lượng; LSA r3 cũng không
  đủ gate. Không biến kết quả âm này thành bằng chứng policy thích nghi hoạt động
  tốt/xấu trênHDFS, nơi policy chưa được đánh giá.
- Khôngadopt detector/operator mới, không mởpolicy hayholdout để tìm kết quả đẹp.
  Bằng chứng hiện có hỗ trợ báo cáo giới hạn củabaseline vàđiều kiện cần trước
  adaptation. Một vòng cải tiến tiếp phải làprotocol/ngân sách mới, không kéo dài
  grid đã khóa hoặc đổi mục tiêu để tự cho qua.
