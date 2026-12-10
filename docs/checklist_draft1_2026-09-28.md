# Checklist nghiên cứu: Adaptive Log Anomaly Detection Under Concept Drift

> Cập nhật: 28/09/2026  
> Phạm vi: từ kiểm tra đề cương, tái lập pipeline, kiểm định RQ1-RQ3 đến hoàn thiện luận văn.  
> Trạng thái: `[x]` đã hoàn tất và có bằng chứng; `[ ]` chưa làm hoặc cần xác minh lại.

## 0. Nguyên tắc sử dụng checklist

- [ ] Đọc `PROJECT_STATUS.md`, `docs/research_decisions.md` và
  `docs/experiment_protocol.md` trước khi thay đổi thí nghiệm.
- [ ] Không sửa cấu hình primary test trong `configs/experiments/frozen_test_v1.yaml`.
- [ ] Nếu cần thay đổi detector, policy, threshold, scenario hoặc metric, tạo một protocol
  và thư mục kết quả mới; không ghi đè kết quả primary.
- [ ] Không xáo trộn dữ liệu BGL; mọi split và evaluation phải giữ thứ tự thời gian.
- [ ] Không cung cấp `drift_label`, `anomaly_label` hoặc valid-adaptation interval cho policy
  trong lúc suy luận.
- [ ] Chỉ dùng validation để chọn threshold/hyperparameter; không điều chỉnh theo test.
- [ ] Luôn lưu seed, checksum, resolved config, phiên bản phần mềm và môi trường trong manifest.
- [ ] Phân biệt rõ ba khái niệm trong toàn bộ luận văn:
  - observable log-distribution drift;
  - anomaly/transient burst;
  - concept drift theo nghĩa thay đổi quan hệ `P(Y|X)`.
- [ ] Không tuyên bố phương pháp là detector mới hoặc SOTA; đóng góp chính là lớp quyết định
  *whether/when to adapt* và protocol đánh giá có negative controls.

## 1. Đối chiếu đề cương và chốt phạm vi nghiên cứu

### 1.1. Thu thập tài liệu chuẩn

- [ ] Đưa `PhamTruongChinh_MSA30DN_DeCuong.pdf` vào thư mục tài liệu hoặc đính kèm cho phiên
  làm việc tiếp theo.
- [ ] Ghi nhận phiên bản/ngày phê duyệt của đề cương.
- [ ] Trích riêng các phần: tên đề tài, mục tiêu, câu hỏi nghiên cứu, giả thuyết, phương pháp,
  dữ liệu, thước đo, kết quả dự kiến và tiến độ.
- [ ] Xác định yêu cầu hình thức của trường: mẫu luận văn, số chương, quy cách trích dẫn,
  giới hạn số trang và ngôn ngữ.

### 1.2. Lập ma trận truy vết đề cương

- [ ] Tạo bảng cho từng RQ gồm: câu hỏi, giả thuyết, biến độc lập, biến phụ thuộc, scenario,
  baseline, metric, artifact bằng chứng và chương luận văn tương ứng.
- [ ] Đối chiếu RQ1 với static detector trên S1-S4 và controls S5-S6.
- [ ] Đối chiếu RQ2 với các tín hiệu JSD, new-template rate, magnitude, persistence và anomaly
  evidence.
- [ ] Đối chiếu RQ3 với static, periodic, naive-triggered và proposed policy.
- [ ] Ghi rõ chỗ kết quả thực tế khác dự kiến trong đề cương và giải thích lý do khoa học.
- [ ] Xin xác nhận của giảng viên hướng dẫn nếu tên đề tài, RQ hoặc phạm vi đóng góp đã thay đổi.

**Tiêu chí hoàn tất:** mỗi mục tiêu/RQ trong đề cương có ít nhất một bằng chứng trong repo và
không có thí nghiệm quan trọng nào nằm ngoài phạm vi mà chưa được giải thích.

## 2. Baseline kỹ thuật và môi trường tái lập

### 2.1. Môi trường

- [x] Repository có `pyproject.toml` và `uv.lock`.
- [x] Python yêu cầu từ 3.10 trở lên.
- [x] Dependency chính được khai báo, gồm Drain3, NumPy, pandas, PyArrow, scikit-learn và
  PyTorch.
- [ ] Ghi lại hệ điều hành, CPU, RAM, GPU (nếu dùng), Python, uv và PyTorch trong phụ lục.
- [ ] Tạo môi trường sạch trên máy thứ hai hoặc thư mục mới để kiểm tra khả năng cài đặt lại.

```powershell
uv sync --extra dev --extra research
uv --version
uv run python --version
uv run python -c "import torch; print(torch.__version__)"
```

### 2.2. Quality gates

- [x] `adaptive-lad validate-configs` đã xác nhận 27 YAML hợp lệ ngày 28/09/2026.
- [x] Test suite đã đạt 29/29 test ngày 28/09/2026.
- [ ] Chạy đầy đủ lint, format check và type check trước mỗi bản release.

```powershell
uv run adaptive-lad validate-configs
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

- [ ] Lưu log quality gates vào phụ lục hoặc release artifact.
- [ ] Xác nhận `git status --short` sạch trước khi gắn tag kết quả cuối.

**Tiêu chí hoàn tất:** tất cả lệnh trả về exit code 0 trong môi trường sạch.

## 3. Phase 1 - Dữ liệu BGL, parser và EDA

### 3.1. Provenance và tính toàn vẹn dữ liệu

- [x] Có BGL raw tại `data/bronze/bgl/BGL.log`.
- [x] Có giấy phép/notice tại `data/bronze/bgl/LOGHUB_LICENSE.txt`.
- [x] Dataset registry lưu metadata và SHA-256.
- [ ] Tự tính lại SHA-256 và đối chiếu với registry trước khi phát hành kết quả.

```powershell
Get-FileHash data/bronze/bgl/BGL.log -Algorithm SHA256
Get-Content data/metadata/dataset_registry/bgl.yaml
```

- [ ] Xác nhận không commit hoặc phân phối lại BGL raw trái điều khoản sử dụng.
- [ ] Trích dẫn đúng BGL/Loghub trong luận văn.

### 3.2. Tiền xử lý và parsing

- [x] Drain3 0.9.11 là parser chính.
- [x] Cấu hình parser đã đóng băng: similarity 0.40, depth 4, max children 100.
- [x] Chỉ message content được đưa vào template mining; header/label không đi vào parser.
- [x] Có `data/silver/events/bgl_events.parquet`.
- [x] Có `dataset_stats.json` và `templates.parquet`.
- [x] Kết quả hiện tại ghi nhận 4.747.963 event, 1.823 template, 4.399.503 normal và
  348.460 anomaly.
- [ ] Chạy lại preprocessing chỉ khi cần audit; ghi ra đường dẫn mới, không ghi đè bản dùng
  cho primary test.

```powershell
uv run adaptive-lad prepare-bgl `
  --input data/bronze/bgl/BGL.log `
  --output data/silver/events/bgl_events_audit.parquet `
  --parser drain3
```

- [ ] So sánh checksum, số dòng, tỷ lệ nhãn và số template giữa bản audit và bản frozen.
- [ ] Kiểm tra thủ công một mẫu template và một số dòng parse lỗi/biên.

### 3.3. EDA và temporal split

- [x] Window chính là 10.000 event.
- [x] Split theo thời gian: train 0-94, validation 95-189, test 190-474.
- [x] Có báo cáo `reports/eda_report.md`.
- [ ] Kiểm tra biểu đồ phân phối template, anomaly rate và new-template rate có nhãn trục,
  đơn vị, caption và nguồn dữ liệu.
- [ ] Nêu rõ count-window có thời lượng thực không đều và hệ quả đối với Adaptation Delay.
- [ ] Phân biệt raw chronology ecological analysis với stationary controlled scenarios.

**Tiêu chí hoàn tất:** dữ liệu có provenance, checksum và split tái lập; không có leakage từ
validation/test vào parser hoặc detector training.

## 4. Phase 2 - Protocol S1-S6 và ground truth

### 4.1. Kiểm tra semantics của scenario

- [x] S1: sudden persistent template-frequency drift.
- [x] S2: gradual persistent template-frequency drift.
- [x] S3: sudden benign template emergence.
- [x] S4: gradual benign template emergence.
- [x] S5: transient anomaly burst, adaptation bị cấm.
- [x] S6: no injected drift, adaptation bị cấm.
- [x] Validation và test dùng hai held-out emergence template pool rời nhau.
- [x] Stationary replay được dùng để tạo negative control có ground truth xác định.
- [ ] Kiểm tra từng YAML test trong `configs/scenarios/bgl_test/` khớp mô tả trong luận văn.
- [ ] Kiểm tra từng YAML validation trong `configs/scenarios/bgl_validation/` không trùng seed
  hoặc held-out template với test.

### 4.2. Kiểm tra freeze và chống leakage

- [x] Primary magnitude là 0.25.
- [x] Sensitivity magnitude là 0.10 và 0.40.
- [x] Validation seeds: 101, 202, 303.
- [x] Test seeds: 1101, 1202, 1303, 1404, 1505.
- [x] Ground truth được tạo trước khi policy chạy.
- [ ] Audit code path để policy chỉ nhận observable signals.
- [ ] Xác nhận buffer update đã xóa `anomaly_label` và `drift_label` trước khi chọn mẫu.
- [ ] Xác nhận action ngoài valid interval được tính vào FAR.
- [ ] Kiểm tra missed adaptation và right-censored AD được ghi riêng.

**Tiêu chí hoàn tất:** cùng seed tạo cùng scenario checksum ở các process độc lập; policy không
thể truy cập ground truth trong inference.

## 5. Phase 3 - Static detector và RQ1

### 5.1. Detector baseline

- [x] Detector chính là DeepLog-style next-template LSTM.
- [x] Template-frequency detector chỉ là engineering sanity baseline.
- [x] Detector fit trên normal sequence thuộc train chronology.
- [ ] Mô tả đầy đủ architecture, sequence construction, top-k, optimizer, epoch, batch size,
  vocabulary và checkpoint selection trong chương phương pháp.
- [ ] Giải thích cách prediction theo sequence được ánh xạ về event-level label.

### 5.2. Phân tích RQ1

- [x] Static đã được chạy trên S1-S6 với năm test seed.
- [x] Static F1 trung bình: S1 .286, S2 .245, S3 .045, S4 .045, S5 .992, S6 .965.
- [x] Kết quả cho thấy emergence gây suy giảm lớn hơn frequency drift trong protocol.
- [ ] Báo cáo mean và sample standard deviation cho mọi scenario.
- [ ] Tính và báo cáo paired per-seed difference giữa static drift scenarios và control phù hợp.
- [ ] Tránh diễn giải S5 như no-anomaly; đây là transient anomaly negative control.
- [ ] Chốt câu trả lời RQ1 bằng một đoạn ngắn, không vượt quá bằng chứng thực nghiệm.

**Tiêu chí hoàn tất:** RQ1 liên kết trực tiếp static detector, S1-S4, controls, F1 và hạn chế
của controlled semi-synthetic protocol.

## 6. Phase 4 - Drift characterization và RQ2

### 6.1. Tín hiệu quan sát

- [x] Có new-template rate.
- [x] Có Jensen-Shannon divergence.
- [x] Có drift magnitude.
- [x] Có persistence.
- [x] Có anomaly evidence từ detector.
- [ ] Viết công thức, miền giá trị và ý nghĩa của từng tín hiệu.
- [ ] Ghi rõ reference window/distribution được tạo và cập nhật như thế nào.
- [ ] Giải thích threshold 0.05, persistence signal threshold 0.03 và minimum persistence 6
  được chọn chỉ từ validation.

### 6.2. Phân biệt drift và transient anomaly

- [x] S1-S4 đạt persistence 6 và trigger action trong diagnostic seed 1101.
- [x] S5 có tín hiệu mạnh nhưng chỉ kéo dài 5 window nên không trigger.
- [x] S6 cho stationary signal floor và persistence 0.
- [ ] Kiểm tra lại `reports/tables/drift_signal_summary.csv` từ raw diagnostics.
- [ ] Đảm bảo figure `drift_signals.png` có đường threshold và chú thích action window.
- [ ] Nêu rõ kết quả là separability trong protocol kiểm soát, không đảm bảo threshold chuyển
  nguyên vẹn sang hệ thống khác.
- [ ] Chốt câu trả lời RQ2: magnitude đơn lẻ không đủ; persistence và transient guard là yếu
  tố quyết định trong protocol hiện tại.

**Tiêu chí hoàn tất:** bảng/figure có thể truy ngược về dữ liệu window-level và không dùng label
để tạo observable signal.

## 7. Phase 5 - Adaptive policy và RQ3

### 7.1. Bảo đảm so sánh công bằng

- [x] Có bốn phương pháp: static, periodic, naive-triggered và proposed.
- [x] Các phương pháp trong cùng seed dùng bản sao của cùng checkpoint và cùng stream.
- [x] Proposed dùng persistence guard, buffer ba window, recurrence và hysteresis/rearm.
- [ ] Mô tả chính xác điều kiện cho `No adaptation`, lightweight/model update nếu các action
  này thực sự được triển khai; không mô tả action không xuất hiện trong code.
- [ ] Ghi chi phí update: số update, lượng dữ liệu buffer, epoch fine-tune và thời gian chạy.
- [ ] Kiểm tra selected/rejected counts và recurrent templates từ action audit.

### 7.2. Kết quả primary

- [x] Có 120 unique held-out test runs: 6 scenario x 4 method x 5 seed.
- [x] Proposed nâng overall F1 so với static trên S1-S4.
- [x] Proposed post-update F1: .993, .993, .526, .484 trên S1-S4.
- [x] Proposed update đúng một lần trên mọi primary S1-S4 run.
- [x] Proposed không update trên S5-S6 và có observed FAR 0.
- [x] Trade-off đã được ghi nhận: proposed chậm hơn naive/periodic và không luôn có overall F1
  cao nhất.
- [ ] Dùng cụm từ “zero observed false adaptations trong protocol” thay vì khẳng định tuyệt đối
  “không bao giờ false-adapt”.
- [ ] Báo cáo AD theo window và thêm quy đổi elapsed time nếu dữ liệu timestamp cho phép.
- [ ] Phân tích vì sao emergence post-update F1 còn thấp hơn frequency drift.

### 7.3. An toàn của adaptation buffer

- [x] Buffer không chứa evaluation labels.
- [x] S1/S2 diagnostic loại toàn bộ 150 background anomalies trong 30.000 event buffer.
- [x] S3/S4 vẫn giữ recurrent benign emerging templates.
- [ ] Kiểm tra contamination rate theo từng scenario/seed, không chỉ seed 1101 nếu tài nguyên cho
  phép.
- [ ] Trình bày recurrence filter như một cơ chế giảm rủi ro, không phải bằng chứng bảo đảm không
  học anomaly trong mọi môi trường.

### 7.4. Sensitivity và failure modes

- [x] Sensitivity đã chạy tại magnitude 0.10 và 0.40 trên seed 1101.
- [x] FAR vẫn bằng 0 trên S5-S6 trong sensitivity.
- [x] Đã công khai failure mode: S2 magnitude 0.40 rearm và update hai lần.
- [ ] Không thay đổi rearm horizon sau khi xem test; nếu nghiên cứu sửa, tạo protocol mới và tune
  trên validation.
- [ ] Đề xuất episode tracking/longer rearm horizon là future work, không trộn vào primary claim.

**Tiêu chí hoàn tất:** RQ3 thể hiện được tam giác đánh đổi giữa detection quality, adaptation
delay và false/unnecessary adaptation cost.

## 8. Kiểm định số liệu và reproducibility audit cuối

- [ ] Chạy lại `scripts/build_analysis.py` từ final artifacts.

```powershell
uv run python scripts/build_analysis.py
```

- [ ] Xác nhận bảng trong `reports/analysis.md` khớp `summary.csv`/raw results.
- [ ] Xác nhận bốn figure được sinh lại không cần sửa thủ công.
- [ ] Kiểm tra mỗi primary combination `(scenario, method, seed)` xuất hiện đúng một lần.
- [ ] Kiểm tra đủ 120 primary runs và không có duplicate/missing run.
- [ ] Kiểm tra đủ 72 validation runs và 44 sensitivity runs như báo cáo.
- [ ] Xác nhận manifest của mỗi run có config snapshot, seed, input checksum, detector/policy
  config và environment.
- [ ] Kiểm tra stream checksum giống nhau giữa các method trong cùng scenario/seed.
- [ ] Kiểm tra lỗi phụ thuộc `PYTHONHASHSEED` đã có regression test và không tái xuất hiện.
- [ ] Chạy một reproduction subset trên process mới với `PYTHONHASHSEED` khác.
- [ ] Lập bảng inventory gồm artifact, đường dẫn, checksum, kích thước và vai trò trong luận văn.
- [ ] Gắn tag Git cho phiên bản kết quả dùng trong luận văn sau khi quality gates đạt.

**Tiêu chí hoàn tất:** từ checkout sạch có thể tái tạo bảng/figure cuối và truy vết mỗi con số về
raw result cùng manifest.

## 9. Phân tích thống kê cần bổ sung

- [ ] Xuất kết quả per-seed thay vì chỉ giữ mean +/- SD.
- [ ] Tính paired effect `proposed - static` cho F1 trên S1-S4.
- [ ] Tính paired effect giữa proposed và từng baseline cho F1, AD, FAR và update count.
- [ ] Với chỉ năm test seed, ưu tiên effect size, paired differences và uncertainty interval;
  không dựa chủ yếu vào p-value.
- [ ] Nếu dùng bootstrap confidence interval, bootstrap theo seed/pair và mô tả rõ procedure.
- [ ] Không gộp các scenario có semantics khác nhau thành một mẫu độc lập lớn giả tạo.
- [ ] Báo cáo cả kết quả bất lợi: latency cao, emergence F1 thấp, sensitivity double-update.
- [ ] Phân biệt confirmatory primary analysis với exploratory diagnostics/sensitivity.

**Tiêu chí hoàn tất:** mọi kết luận định lượng có sample size, đơn vị phân tích, trung bình, độ
phân tán/uncertainty và effect direction.

## 10. Literature review và novelty claim

- [x] Có literature matrix gồm 19 nguồn.
- [x] Đã đưa DeepLog, Drain, LogOnline, OMLog, IDLLog và concept-drift survey vào nền tảng.
- [ ] Kiểm tra lại metadata, DOI, năm, venue và trạng thái xuất bản của từng tài liệu.
- [ ] Cập nhật tìm kiếm đến ngày khóa luận chốt để tránh bỏ sót công trình 2025-2026.
- [ ] Nhóm related work theo: parser, offline LAD, online/adaptive LAD, drift detection và safe
  adaptation.
- [ ] Với mỗi phương pháp gần nhất, so sánh detector, drift signal, trigger, update strategy,
  dataset, negative control, AD và FAR.
- [ ] Viết novelty statement hẹp:
  1. characterization đồng thời frequency drift và template emergence;
  2. persistence-aware selective adaptation trước transient/no-drift controls;
  3. protocol tái lập đánh giá F1, AD và FAR.
- [ ] Không dùng “đầu tiên”, “duy nhất” hoặc “SOTA” nếu chưa có systematic evidence hỗ trợ.

## 11. Viết luận văn

### 11.1. Cấu trúc đề xuất

- [ ] Chương 1 - Giới thiệu: bối cảnh, vấn đề, khoảng trống, mục tiêu, RQ, đóng góp và phạm vi.
- [ ] Chương 2 - Cơ sở lý thuyết và nghiên cứu liên quan.
- [ ] Chương 3 - Phương pháp: dữ liệu, parser, detector, characterization, policy và metrics.
- [ ] Chương 4 - Thiết kế thực nghiệm: split, S1-S6, baselines, seeds, freeze và reproducibility.
- [ ] Chương 5 - Kết quả và thảo luận theo RQ1-RQ3.
- [ ] Chương 6 - Threats to validity, hạn chế và hướng phát triển.
- [ ] Chương 7 - Kết luận.
- [ ] Phụ lục - config, environment, hyperparameters, per-seed tables và hướng dẫn tái lập.

### 11.2. Checklist cho từng chương

- [ ] Mỗi chương mở đầu bằng mục tiêu và kết thúc bằng tóm tắt.
- [ ] Mỗi RQ có: motivation -> method -> evidence -> answer -> limitation.
- [ ] Mọi bảng/hình được nhắc trong nội dung trước khi xuất hiện.
- [ ] Caption tự đủ nghĩa, ghi sample size và giải thích error bar.
- [ ] Thuật ngữ, ký hiệu và số thập phân nhất quán.
- [ ] Không đưa đường dẫn máy cá nhân vào bản luận văn.
- [ ] Mọi số liệu trong abstract/kết luận khớp bảng primary cuối.
- [ ] Tài liệu tham khảo theo đúng style của trường và không có citation thiếu metadata.
- [ ] Soát lỗi tiếng Việt, thuật ngữ tiếng Anh và cách viết tên phương pháp.

### 11.3. Nội dung bắt buộc trong phần hạn chế

- [ ] Chỉ một dataset thuộc miền HPC.
- [ ] Chỉ một parser chính và một detector family.
- [ ] Controlled stationary replay giảm ecological realism.
- [ ] Năm test seed chưa đủ cho khẳng định thống kê mạnh.
- [ ] Emergence post-update F1 còn hạn chế.
- [ ] Count-window khiến AD theo thời gian thực không đều.
- [ ] Threshold chưa được chứng minh chuyển giao sang domain khác.

## 12. Chuẩn bị bảo vệ và bàn giao

- [ ] Tạo slide 12-15 phút: vấn đề, gap, method, protocol, ba kết quả chính, limitation và kết
  luận.
- [ ] Chuẩn bị một sơ đồ pipeline từ raw log đến adaptation/evaluation.
- [ ] Chuẩn bị một slide riêng cho safety-latency trade-off.
- [ ] Chuẩn bị câu trả lời cho các phản biện dự kiến:
  - Vì sao gọi là drift nhưng không khẳng định `P(Y|X)` thay đổi?
  - Vì sao dùng stationary replay thay cho raw chronology?
  - FAR 0 có tổng quát không?
  - Vì sao proposed F1 không luôn cao nhất?
  - Vì sao chỉ dùng BGL/DeepLog?
  - Adaptation có nguy cơ học anomaly thành normal không?
- [ ] Chạy demo/reproduction subset đủ ngắn cho buổi bảo vệ.
- [ ] Đóng gói README, frozen config, code, test, final artifacts và hướng dẫn chạy.
- [ ] Kiểm tra quyền phân phối dataset; không đưa BGL raw vào gói công khai nếu không được phép.
- [ ] Tạo archive/release checksum và lưu một bản ngoài máy phát triển.

## 13. Thứ tự thực hiện từ trạng thái hiện tại

### Ưu tiên 1 - Bắt buộc trước khi viết sâu

- [ ] Nhận và đọc PDF đề cương.
- [ ] Lập ma trận truy vết RQ/giả thuyết/phương pháp/bằng chứng.
- [ ] Chạy reproducibility audit và xác minh toàn bộ con số primary.
- [ ] Hoàn thiện paired effect/uncertainty analysis.

### Ưu tiên 2 - Hoàn thiện luận văn

- [ ] Chốt outline theo mẫu của trường.
- [ ] Viết Chương 3 và Chương 4 trước vì phương pháp/protocol đã đóng băng.
- [ ] Viết Chương 5 trực tiếp từ `reports/analysis.md` sau khi audit số liệu.
- [ ] Viết Chương 1, Chương 2, abstract và kết luận sau khi phần kết quả ổn định.

### Ưu tiên 3 - Nâng độ tin cậy nếu còn thời gian

- [ ] Bổ sung parser hoặc detector family khác như robustness study riêng.
- [ ] Bổ sung dataset/domain thứ hai để tăng external validity.
- [ ] Mở rộng contamination audit sang nhiều seed.
- [ ] Ánh xạ AD từ window sang elapsed time.

> Các mục Ưu tiên 3 là mở rộng. Không để chúng làm trì hoãn việc audit, viết và bảo vệ kết quả
> primary đã hoàn tất.

## 14. Điều kiện tuyên bố nghiên cứu hoàn thành

- [ ] Đề cương và luận văn khớp nhau hoặc mọi thay đổi đã được giải trình/phê duyệt.
- [ ] Tất cả RQ có câu trả lời dựa trên artifact kiểm chứng được.
- [ ] Primary protocol không bị sửa sau khi xem test.
- [ ] Code qua config validation, tests, lint, format và type check.
- [ ] Bảng/hình được tái tạo tự động từ final artifacts.
- [ ] Mọi claim nêu rõ phạm vi và không vượt quá bằng chứng.
- [ ] Threats to validity và failure modes được trình bày trung thực.
- [ ] Luận văn, slide, phụ lục và gói tái lập đã được soát lần cuối.
- [ ] Có bản sao lưu và Git tag/release tương ứng với bản nộp.
