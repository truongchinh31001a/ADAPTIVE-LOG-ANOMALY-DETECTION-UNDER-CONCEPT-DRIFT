# Quy tắc freeze và phân loại thí nghiệm Draft 2

Cập nhật: 17/11/2026. Baseline commit `e262bba49f18a0f1f6bab38b297b40409cd02295`; branch làm việc `codex/draft-2-validation`.

Primary đã được quan sát trước khi lập kế hoạch Draft 2. Tài liệu này bảo toàn V1 và quy định cách mở extension; không phải preregistration hồi tố hay protocol chi tiết đã chốt cho ablation/stress.

## 1. Baseline được bảo toàn

Nguồn sự thật về bytes là [baseline_inventory.csv](baseline_inventory.csv), với SHA-256 và kích thước từng file. [baseline_snapshot.json](baseline_snapshot.json) ghi thời điểm, commit, working-tree state và backup location. HEAD archive/bundle giữ committed baseline; payload lưu cả checklist đã chỉnh trước D2-01, tách bạch với nội dung HEAD.

| Nhóm | Đường dẫn / nội dung cần giữ |
|---|---|
| Experiment entrypoint | `configs/experiments/frozen_test_v1.yaml` |
| Detector | `configs/detector/deep_log.yaml`; engineering reference `template_frequency.yaml` |
| Characterization và policy | `configs/characterization/default.yaml`, `configs/policy/default.yaml` |
| Data/parser/splits/pools | `configs/data/bgl.yaml`, `bgl_heldout_templates.yaml`, dataset registry và processed events/templates |
| Scenario dependencies | Toàn bộ `configs/scenarios/bgl_validation/`, `configs/scenarios/bgl_test/`; root scenario configs chỉ phục vụ demo/reference |
| Code và environment | `src/`, `scripts/`, `tests/`, `pyproject.toml`, `uv.lock`, baseline Git bundle/archive |
| Primary và lineage | `artifacts/bgl/test_primary_fixed/`, original primary seed batches/merge, năm frequency-fixed batches |
| Validation/sensitivity/diagnostics | Tất cả `artifacts/bgl/` được snapshot để không bỏ mất dependencies hoặc tuning history |
| Báo cáo dẫn xuất | `reports/analysis.md`, `final_report.md`, validation report, figures/tables tại thời điểm snapshot |

SHA-256 entrypoint hiện tại: `4dacc68ec3b0a38cfa0743b4f020ff425238475ab7240509f32d369721d757b3`. Bảo toàn mỗi file referenced config, không chỉ entrypoint YAML.

Frozen values hiện được ghi trong configs: window 10.000 events; train 0–94, validation 95–189, test 190–474; evaluation validation 95–159, test 190–259; validation seeds 101/202/303, test seeds 1101/1202/1303/1404/1505; primary magnitude .25; sensitivity .10/.40 trên seed 1101; persistence 6, adaptation buffer 3, recurrence 3 windows/200 events, rearm 3, cooldown 10. D2-02 cần đối chiếu semantics thực thi, nhất là pre-evaluation fit boundary.

## 2. Quy tắc thay đổi

1. Không ghi đè primary, source reruns, config dependencies hoặc artifacts baseline bằng kết quả chạy mới. Backup cũng giữ nguyên sau capture; tài liệu Draft 2 mới được bổ sung vào khu vực riêng.
2. Phân tích lại existing primary có thể tạo bảng/hình mới ở output riêng, với script version, input hashes và interval/metric rules được công bố. Sửa narrative theo evidence phải ghi ngày/lý do; không làm biến mất narrative cũ trong snapshot.
3. Không thay policy, detector, thresholds, seeds, update operator hoặc metric V1 theo kết quả test. Nếu lỗi cần sửa, giữ V1, mở issue/protocol/results version mới và giải thích ảnh hưởng.
4. Giữ chronology. Policy và selection không nhận labels/valid adaptation intervals; nhãn chỉ dùng offline training theo protocol, generator/evaluator và contamination audit sau selection.
5. Mỗi extension có protocol ghi trước chạy, config riêng, output riêng và manifest chứa code version, resolved config, data/stream hashes, checkpoint provenance, seeds và environment. Không tự suy có checkpoint lịch sử khi chưa tìm được file.
6. Chốt expected run matrix và resource budget trước full runs; chạy smoke ở demo/validation. Không thử nhiều variants trên test rồi chỉ báo variant tốt nhất.

## 3. Phân loại analyses và extensions

| Hạng mục | Phân loại tại D2-01 | Những gì phải chốt thêm | Output dự kiến |
|---|---|---|---|
| Primary V1 S1–S6 | Existing frozen primary theo records; **chưa audit lại** | Kiểm chứng freeze history/manifests ở D2-02; không đăng ký lại như thí nghiệm chưa xem | Giữ nguyên `artifacts/bgl/test_primary_fixed/` |
| Primary statistical reanalysis | Post-primary supplementary/exploratory analysis; không phải independent replication | Pairing, null/censoring rules, common interval, bootstrap procedure nếu dùng | Tables mới và `reports/statistical_analysis.md` |
| Reproduction subset | Reproducibility check trên protocol đã biết | Subset, process/hash seeds, tolerances, output mới | `artifacts/bgl/reproduction_draft2_v1/` |
| Ablation A0–A5 | Post-primary mechanistic extension; reused seeds không independent confirmatory | `docs/ablation_protocol.md`, variant scope, seed/scenario matrix, A0 reuse criteria | `configs/experiments/ablation_v1.yaml`, `artifacts/bgl/ablation_v1/` |
| Stress S7/S8 rồi S11/S9/S10 | Post-primary robustness extension; scope tối thiểu ít seeds ghi exploratory | `docs/stress_test_protocol.md`, duration/magnitude/composition/intervals/seeds trước chạy | `configs/experiments/stress_v1.yaml`, `artifacts/bgl/stress_v1/` |
| Emergence/contamination audit | Explanatory/offline diagnostic | Template/phase grouping, label use only after selection, denominator | `reports/emergence_failure_analysis.md`, contamination table |
| Policy/operator V2 nếu có | Development sau V1; chưa triển khai | Validation riêng; holdout chưa xem được chốt trước đánh giá, version mới | `*_v2` protocol/config/results riêng |
| External validation nếu có | Chưa chốt; phụ thuộc scope/dataset và có tune hay không | Frozen transfer hay domain-specific validation; data provenance và holdout | Protocol/output domain riêng, chưa tạo tại D2-01 |

Không gắn nhãn confirmatory chỉ vì đã viết protocol trước lần chạy extension. Phải nêu các quyết định nào chịu ảnh hưởng của primary/diagnostics đã xem; nếu muốn independent confirmation thì chốt hypothesis/analysis và holdout chưa quan sát trước chạy, công khai mọi tuning theo domain.

## 4. Trạng thái freeze và hạn chế

- Đã capture bytes, source tree và artifacts hiện có; chưa chạy/tune bất kỳ extension nào ở D2-01.
- Thiếu serialized checkpoint/parser state và một phần detailed historical telemetry là **evidence gaps**, không được khắc phục bằng cách giả định file từng tồn tại.
- Theo đích mới nhất người nghiên cứu chọn, backup tại `E:\backups` đã kiểm tra SHA-256 và thử khôi phục Git, vẫn giữ bản nguồn C. E thuộc đĩa vật lý khác nhưng cùng máy; backup ngoài máy chưa có. Xem `baseline_artifact_inventory.md` và `e_drive_backup_verification.json`; không coi bản E hoặc OneDrive folder local là bản cloud đã restore.
- Literature/traceability/thesis docs có thể cập nhật độc lập. Không coi việc sửa mô tả là quyền sửa primary experiments.

## 5. Trước khi chạy một extension

Điền đủ protocol ID/version/date, hypothesis và việc đã xem dữ liệu nào, expected matrix, fixed configs/checkpoint/data, seeds, ground-truth rules, metric/censoring rules, sample selection, analysis plan, resource cap, output root và reviewer/self-check record. Chỉ sau đó mới smoke/full run. Đây là bước của D2-04/D2-05 hoặc protocol tương ứng; D2-01 chưa đánh dấu các protocol đó hoàn tất.
