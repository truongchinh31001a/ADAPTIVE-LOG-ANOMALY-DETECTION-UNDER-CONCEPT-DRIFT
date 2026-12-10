# Tổng hợp Thunderbird và HDFS_v1 — đánh giá external validation V1

Cập nhật 19/11/2026. Tổng hợp từ hai lượt thử đã chốt; không chạy thêm mô hình,
không chỉnh tham số và không sửa kết quả gốc. Các số dưới đây là trung bình ba
model seeds 1101/1202/1303, không phải ba dataset hoặc ba giai đoạn thời gian độc lập.

**Kết luận chính:** chưa có bằng chứng để dùng nguyên cấu hình V1 cho dataset mới.
Thunderbird cho thấy proposed giảm F1 so với static ở cả ba seed. HDFS cho thấy
static DeepLog còn nhiều FP và nhạy với seed trong protocol chia thời gian đã chọn;
chưa có thử nghiệm chính sách thích nghi trên HDFS. Hai lượt thử cung cấp bằng chứng
về giới hạn chuyển giao, chưa xác nhận khả năng khái quát rộng của phương pháp.

## 1. Phạm vi thực sự đã đánh giá

| Nội dung | Thunderbird | HDFS_v1 |
|---|---|---|
| Dữ liệu nguồn đã xử lý | 2.000.000 dòng đầu | Toàn bộ 11.175.629 dòng, 575.061 block |
| Đơn vị nhãn và tính F1 | Dòng log | Block/trace |
| Test | 1.200.000 dòng, 6.590 alerts | 415.034 block, 10.012 anomalous blocks |
| Fit | Normal train; 400.000 dòng, cap 300.000 targets | 3.327 normal train blocks, 64.378 targets |
| Phương pháp | Static, periodic, naive, proposed | Static baseline |
| Thay đổi theo domain | Refit DeepLog; giữ V1 settings | Refit DeepLog; key chuỗi là block ID, quy tắc any-miss theo block |
| Policy transfer đã đo | Có, với detector refit | Chưa |
| AD/FAR | N/A, thiếu adaptation ground truth | N/A, thiếu adaptation ground truth |

Thunderbird dùng chronology tự nhiên; HDFS chỉ giữ block có toàn bộ lifetime nằm
trong một split. Đây không phải hai bản sao của ma trận controlled drift BGL.
F1 theo dòng và F1 theo block không được gộp trung bình hay dùng để xếp hạng dataset.
HDFS là một baseline DeepLog-style với left padding, không phải tái lập nguyên bản
một published HDFS benchmark theo random split/full-context-only.

## 2. Kết quả định lượng

### Thunderbird — test theo dòng

| Phương pháp | Precision | Recall | F1 mean ± sample SD | Cập nhật thành công/seed |
|---|---:|---:|---:|---:|
| Static | 1,2707% | 100% | 0,025096 ± 0,000371 | 0 |
| Periodic | 1,0454% | 26,2215% | 0,020106 ± 0,010403 | 24 |
| Naive | 0,2068% | 8,2903% | 0,004036 ± 0,000009 | 11 |
| Proposed | 0,9421% | 100% | 0,018666 ± 0,000720 | 1 |

- Proposed thấp hơn static ở 3/3 paired seeds. Chênh lệch mean F1 là -0,006430,
  tương đương giảm 25,62% tương đối; đây là mô tả trên pilot, không phải kiểm định
  khái quát trên các môi trường độc lập.
- FP trung bình tăng từ 512.086 lên 693.609 (+35,45%). Một update/seed tiết kiệm
  số lần cập nhật so với periodic/naive, nhưng không mang lại chất lượng phát hiện tốt hơn.
- Periodic/naive giảm FP, đồng thời mất nhiều recall. Update thường xuyên không tự
  đảm bảo cải thiện detector.
- Selected contamination của proposed bằng 0 theo nhãn nguồn. Đây là audit trên
  selected event exposures, không phải phép đo độc lập toàn bộ training/replay mixture.
  Dữ liệu được chọn sạch vẫn chưa đủ bảo đảm update hữu ích. Chưa cô lập tác động
  của tính đại diện của mẫu, replay, epochs, context hoặc operator.
- 19,05% dòng test ban đầu OOV; 222.028 dòng OOV được gán nhãn bình thường. Toàn bộ
  6.590 alerts cũng ban đầu OOV, và detector buộc dự đoán OOV là anomaly. Vì vậy
  recall 100% của static/proposed chưa chứng minh khả năng phát hiện anomaly bằng
  các template đã biết. Train và validation của đoạn này không có alert support.

### HDFS_v1 — static theo block

| Split | Precision | Recall | F1 mean ± sample SD |
|---|---:|---:|---:|
| Validation | 93,2907% | 52,8061% | 0,674311 ± 0,006718 |
| Test | 26,6891% | 84,7982% | 0,402602 ± 0,082652 |

- F1 test dao động 0,307230–0,453380 theo seed; chưa có một baseline ổn định về FP.
- 151.372 block (26,32%) bị loại vì lifetime vượt ranh giới thời gian. Cách này ngăn
  dùng log tương lai của training block, nhưng làm population train thiên về block
  kết thúc sớm. Không được quy toàn bộ chênh lệch val/test cho concept drift.
- Tỷ lệ anomalous blocks giảm từ 14,88% ở validation xuống 2,41% ở test. Precision
  còn phụ thuộc khác biệt prevalence này. Đồng thời tỷ lệ normal blocks bị báo nhầm
  tăng từ trung bình 0,67% lên 6,19%, nên hiện tượng không chỉ do prevalence.
  Đây là detection false-positive rate, khác với false adaptation rate (FAR).
- Có 17.261 normal test blocks chứa OOV và bị báo anomaly ở mọi seed. FP trên các
  block không chứa OOV còn dao động 1.689–19.505. Cả coverage lẫn quyết định trên
  template đã biết đều cần được kiểm tra.
- 207 validation TP/seed đều chứa OOV; 185 validation FN/seed không chứa OOV. Ở
  test có 7.113 TP chứa OOV, 1.377 TP không chứa OOV và 1.522 FN. Do đó không được
  gọi toàn bộ detector là chỉ kiểm tra OOV, cũng chưa chứng minh tốt việc phát hiện
  các loại sequence anomaly dùng template đã biết.

## 3. Kết luận cho project

1. **Khả năng chạy và tái lập đã được mở rộng.** Hai dataset có reader/adapter,
   nguồn/checksums, split và nhãn đúng đơn vị, checkpoint, prediction ledger và
   báo cáo riêng. Metrics đã được kiểm đếm lại. Điều này củng cố chất lượng hạ tầng
   thực nghiệm; không đồng nghĩa chất lượng phát hiện đã đạt.
2. **Chưa chứng minh chuyển giao hiệu quả của V1.** Thunderbird trực tiếp cho bằng
   chứng bất lợi cho proposed về overall F1 khi giữ settings. HDFS mới kiểm tra
   detector, nên không có cơ sở kết luận proposed tốt hay kém trên HDFS.
3. **Template novelty không đủ để phân biệt anomaly với thay đổi bình thường.**
   Cả hai lượt thử đều có normal OOV gây FP. Cần xử lý độ phủ template và ngữ cảnh,
   nhưng các thử nghiệm này chưa xác định được một cơ chế sửa lỗi cụ thể.
4. **Ít update và selected data sạch là những thuộc tính riêng, không thay thế F1.**
   Thunderbird đạt cả hai với proposed nhưng FP vẫn tăng. Phải đánh giá cả thời điểm
   update, mẫu được chọn và thay đổi detector sau update.
5. **Chưa thể kết luận về AD/FAR, update necessity hoặc update safety ngoài BGL.**
   Native anomaly labels không chỉ ra thời điểm phải thích nghi. Update counts không
   phải false-update counts. Hiện chỉ có một detector family và ba seeds trên các
   tập cố định; không suy rộng thành detector-agnostic/domain-general effectiveness.

Hai lượt thử không phủ định mọi phương pháp drift-aware adaptation, và chưa cô lập
thất bại thuộc detector, tín hiệu/trigger, selection hay operator. Các kết quả BGL
vẫn có giá trị trong protocol/phạm vi đã đo, nhưng không được suy rộng sang domain
mới nếu thiếu evidence tương ứng. HDFS baseline mới cũng chưa thay thế việc xác
nhận phạm vi đề cương/GVHD.

## 4. Ưu tiên tiếp theo

1. Giữ nguyên toàn bộ V1; không đổi threshold/top-k rồi báo lại cùng test như kết quả
   held-out chưa từng quan sát. Mọi V2 cần ghi rõ là post-baseline/exploratory và cần
   dữ liệu độc lập chưa đánh giá nếu muốn xác nhận cải thiện.
2. Thiết kế validation có positive support và population phù hợp; với HDFS phải
   phân tích lifetime/purge và thời điểm block hoàn tất trước khi chọn split mới.
3. Audit detector trên validation: known/OOV, block length, prefix/context, top-k và
   calibration. Tách vấn đề detector khỏi quyết định thích nghi; chưa tối ưu chỉ số
   bằng cách chọn lại một đoạn test thuận lợi.
4. Với Thunderbird, cô lập tác động của update trên cùng stream/checkpoint, đo FP/FN
   trước/sau và training/replay composition. Với HDFS, chỉ thêm policies sau khi có
   baseline phù hợp và protocol cho block availability, windows, selection/replay.
5. Sau đó mới dùng controlled drift với ground truth độc lập để so sánh F1, AD/FAR
   và chi phí update trên từng dataset. Phân biệt kết quả này với natural chronology.

**Cách kết luận có thể dùng trong luận văn:** “Các đánh giá ngoài BGL cho thấy cấu
hình V1 chưa chuyển giao hiệu quả một cách nhất quán. Trên Thunderbird, proposed
giảm số lần cập nhật nhưng có F1 thấp hơn static ở cả ba seed. Trên HDFS_v1,
baseline theo block còn chịu ảnh hưởng của coverage, seed và thiết kế chia thời gian;
chính sách thích nghi chưa được đánh giá. Vì vậy, hiệu quả hiện được giới hạn trong
phạm vi thực nghiệm đã xác nhận, và cần thêm validation theo domain cùng controlled
drift để đánh giá khả năng khái quát.”

## 5. Nguồn bằng chứng

- [Thunderbird report](thunderbird_pilot_v1.md), [HDFS report](hdfs_baseline_v1.md).
- `reports/tables/thunderbird_pilot_v1_raw_results.csv` và `thunderbird_pilot_v1_summary.csv`.
- `reports/tables/hdfs_baseline_v1_raw_results.csv`, `hdfs_baseline_v1_summary.csv`,
  `hdfs_baseline_v1_oov_diagnostics.csv`.
- `artifacts/thunderbird/pilot_v1/verification.json`: 12 executions, 15 checkpoint checks.
- `artifacts/hdfs_v1/baseline_v1/verification.json`: 3 static fits, 6 val/test ledgers,
  3 checkpoint restores và disjoint block IDs/source lines.
- Lượt quality gần nhất: 70 tests, Ruff, mypy 33 source files, 42 YAML configs đạt.
- Bản nguồn/kết quả đã backup tại E theo `docs/thunderbird_backup_verification.json`
  và `docs/hdfs_backup_verification.json`; E vẫn cùng máy.
- Hash nguồn đầu vào và các phép tính bổ sung: `external_validation_summary_v1_evidence.json`.
