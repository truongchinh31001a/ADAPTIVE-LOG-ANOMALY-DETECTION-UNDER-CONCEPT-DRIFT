# Protocol xử lý audit findings V1

Ngày: 17/11/2026. Phạm vi: sửa provenance/diễn giải bằng bản đính chính có version, bổ sung evidence tái lập và ghi rõ phần không thể xác minh; giữ nguyên primary V1. Đây không phải protocol sửa policy hoặc chạy lại toàn bộ primary.

## 1. Những gì được phép thay đổi

Tạo report đính chính, findings register, reproduction protocol/outputs, audit logs và checklist tiến độ. Không ghi đè `configs/`, `src/`, registry, raw/processed datasets, original results/summary, historical action logs hoặc figures. Cuối audit kiểm lại SHA-256 so với inventory D2-01 và lưu diff code/config.

## 2. AUD-01 và AUD-05 — Đính chính số và phương pháp

Input duy nhất cho bảng đính chính là `artifacts/bgl/test_primary_fixed/results_raw.csv`, được kiểm expected matrix và lineage. Group theo scenario/method, mean và sample SD (`ddof=1`), dùng nearest rounding theo precision được hiển thị. Ghi exact values trong audit evidence, sinh bảng mới tại `reports/analysis_audit_v1.md` và table CSV riêng; không sửa raw metrics để khớp narrative cũ.

S1 post-update SD `.009` → `.010`; S4 post-update mean `.484` → `.483`. Nội dung dùng số cũ trong thesis/abstract phải cập nhật từ bản đính chính khi viết D2-07. Kiểm thêm các hiệu F1 trong prose từ mean chưa làm tròn; không lấy phép trừ giữa số đã làm tròn làm nguồn cuối.

Phương pháp phải nêu validation fit windows 0–94; test initial fit/refit windows 0–189, gồm normal-labelled past validation chronology, sau khi các hyperparameters đã được chốt theo records. Evaluation labels tại test chỉ phục vụ audit/evaluator, không initial fit. Tách rõ yêu cầu này khỏi việc generator dùng held-out future normal templates.

Acceptance: bảng đính chính truy về raw input/hash, thuật toán aggregate/rounding rõ ràng và chênh lệch đã ghi; report cũ được bảo toàn trong snapshot và không còn được coi là nguồn số học cuối cho các cells đã đính chính.

## 3. AUD-02–04 — Evidence lịch sử thiếu

Không tìm được historical checkpoint/parser state hay full per-seed telemetry thì ghi MISSING. Chạy subset đã chốt tại `reproduction_subset_v1.md` để kiểm code hiện tại theo frozen protocol. Save reconstructed initial weights/replay, canonical fingerprints và action sequences; gắn provenance mới, không gán cho thời điểm primary cũ.

Acceptance subset: hai processes, same stream hashes, same initial state fingerprint và action windows; metrics bằng trong tolerance chốt trước. Dù subset pass, historical evidence gaps và phạm vi chưa rerun vẫn công khai; D2-02.5 chưa được tick toàn bộ chỉ dựa vào code deepcopy.

## 4. AUD-06–09 — Hạn chế cần version tương lai

Không thay đổi API label stripping, skipped-update semantics, multi-episode masks hay transient guard trong V1 sau khi đã xem test. Các thay đổi code trong tương lai phải có protocol/config/results version mới và tests phù hợp trước full run. D2-04/D2-05 vẫn cần thực hiện; không dùng audit này thay ablation/stress.

Acceptance audit: mô tả được hành vi thật, probe có evidence, đánh dấu đúng diagnostic scope và không khẳng định mọi case đã an toàn. Sáu diagnostics không có skipped update không chứng minh full primary cũng không có.

## 5. Bàn giao

Lưu toàn session logs, source helpers, environment metadata, hashes, derived comparisons, subset outputs/checkpoints và reports vào thư mục audit mới trên `E:\backups\adaptive-lad\draft2-audits\<audit_id>`. Kiểm SHA-256 ở đích; không sửa snapshot baseline đã có trên E. Môi trường cài mới không copy vào backup; lockfile/executable/package versions và commands đủ để dựng lại môi trường ở lần sau.

Không gọi toàn bộ D2-02 là PASS khi còn MISSING hoặc narrative findings chưa tích hợp vào thesis. Phân biệt “đã thực hiện audit” với “đủ evidence để xác nhận mọi claim”.
