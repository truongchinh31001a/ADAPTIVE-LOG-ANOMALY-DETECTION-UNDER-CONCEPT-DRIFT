# Các phát hiện từ reproducibility audit Draft 2

Ngày: 17/11/2026. Baseline `e262bba49f18a0f1f6bab38b297b40409cd02295`. Evidence session: `artifacts/bgl/audit_draft2/20261117T185641+0700/`. Các findings này được ghi riêng, không sửa ngầm primary/config/metrics V1.

## 1. Kết quả đã xác minh

Clean install từ `uv.lock` thành công trong môi trường riêng; 27 YAML configs hợp lệ, 29 tests đạt, Ruff lint/format và mypy đạt. `scripts/audit_final_results.py` đạt. Bốn dataset/archive checksums khớp registry khi so hex không phân biệt hoa/thường; dữ liệu khớp snapshot D2-01. Raw timestamps không có inversion; processed events/splits/475 windows đúng chronology.

Expected matrix 120 primary + 72 validation + 44 sensitivity khớp đầy đủ, không trùng/thiếu. Source metrics/config/ground truth của 236 runs khớp aggregates; 59 groups có cùng stream/input-frame hash giữa bốn methods. Source CSV hashes của bốn merge manifests khớp. Sáu diagnostic runs có stream và metrics tính lại khớp primary seed 1101. Summary mean/sample SD tính lại khớp stored summaries. Bốn figures sinh lại khớp nguyên byte và signal table khớp; outputs gốc được giữ nguyên.

## 2. Findings và tác động

| ID | Trạng thái | Phát hiện | Tác động / xử lý |
|---|---|---|---|
| AUD-01 | FAIL đối chiếu narrative; có bản đính chính riêng | Bảng `reports/analysis.md`: S1 proposed post-update F1 sample SD là `0.009818005816205429`, phải làm tròn `.010`, không phải `.009`; S4 mean là `0.48346376050804973`, phải `.483`, không phải `.484`. Upper endpoint static F1 loss so S6 là `0.9204504554546133`, phải `.920`, không phải `.921` trong prose | Không đổi raw/summary/F1 ranking hay trade-off; dùng [analysis_audit_v1.md](../reports/analysis_audit_v1.md), cập nhật thesis ở D2-07. S4 `.484` còn lặp ở abstract/bảng/narrative final report |
| AUD-02 | MISSING | Không có serialized historical initial checkpoint hoặc hash weights trong original manifests | Source code deepcopy không thay thế kiểm chứng độc lập lịch sử; checkpoint mới được ghi rõ reconstructed. Không tuyên bố đủ pairing checkpoint cho toàn bộ primary |
| AUD-03 | MISSING | Không có persisted historical Drain state | Raw file order tăng thời gian và implementation online không thấy leakage hồi tố; chưa kiểm tra được byte identity của parser state lịch sử |
| AUD-04 | MISSING | Historical primary source batches không giữ đầy đủ predictions/features/actions; mặc định `save_details=False` | Chỉ sáu diagnostics có telemetry được chọn cho final; subset reproduction mới không phục hồi lịch sử toàn bộ 120 runs |
| AUD-05 | WARN về mô tả phương pháp | Batch validation fit `<95`; batch test fit `<190`, gồm normal labels của validation chronology trước test. Một số câu trong report mô tả train-only hoặc validation labels chỉ đi evaluator | Mô tả chính xác offline pre-test refit trên 0–189; không có test labels trong initial fit. Chưa tự kết luận temporal leakage chỉ do refit trên dữ liệu quá khứ |
| AUD-06 | WARN về API boundary | Runner đưa full evaluation window có label columns vào scorer/characterizer; hai implementations hiện không đọc các labels đó | Counterfactual flip labels giữ nguyên predictions/actions cho cả TF và tiny DeepLog; policy features và selection không nhận labels. Harden API trong version tương lai, không sửa V1 âm thầm |
| AUD-07 | WARN về semantics | Evaluator tính `decision=True` là adaptation, kể cả `action=skipped_empty_update` | Edge probe tái hiện; sáu diagnostics không có skip. Full primary telemetry thiếu nên chưa loại trừ cho mọi run. Metric V2 nếu có phải phân biệt request và successful update |
| AUD-08 | WARN cho extension | Multi-episode phase/post-update masks dùng min/max và OR, có thể gộp stable gaps/episodes | S1–S6 chỉ một episode hoặc control; S9 cần diagnostic episode-local có version trước chạy |
| AUD-09 | Giới hạn claim cơ chế | Trigger V1 yêu cầu persistence đạt ngưỡng; transient guard chỉ đúng dưới ngưỡng, nên không chặn thêm trigger đã đủ điều kiện | Không gán đóng góp độc lập cho guard. D2-04 đã kiểm chứng 18/11/2026: 2.100 windows/30 pairs A0/A3 cùng decisions/state, predictions byte-identical; xem [ablation study](../reports/ablation_study.md); D2-05 minimum ngày 18/11/2026 đã kiểm S7/S8 dài 10/20 windows trên 3 seeds, xem [stress testing](../reports/stress_testing.md); S9/S10/S11 còn mở |

Các finding số học và mô tả không được dùng làm lý do tune lại V1 trên test. RQ/H1/H2 giữ nguyên theo đề cương; kết quả bất lợi/trade-off vẫn được báo.

## 3. Giới hạn của kiểm tra leakage và buffer

Emergence pools validation/test rời nhau, chỉ gồm normal templates, không có template tương ứng trước boundary fit từng phase. Các pools dùng future examples cho semi-synthetic generator theo protocol; không được coi đây là production access to future data hoặc bằng chứng zero-shot transfer.

Prefix context không đổi khi append future rows; history tách theo host và dùng zero padding. V1 dựng lại context theo frame mỗi lần score, runner truyền từng window; boundary-context reset là đặc điểm detector cần mô tả, không phải policy nhìn được tương lai.

Counterfactual checks thay evaluation labels và drift labels nhưng giữ training labels cố định: predictions, scores và decisions không đổi ở TF/tiny DeepLog; có adaptation requests để thực sự exercise selection. Đây là diagnostics với config smoke, không dùng để tune/test lại V1.

Buffer reconstruction offline trên S1–S4 seed 1101 khớp selected/rejected counts; joined labels chỉ sau selection cho thấy 0 selected anomalies. Chưa audit mọi seed, chưa chứng minh recurrence filter an toàn với anomaly dài/recurrent anomalies; phần đó vẫn thuộc D2-05/D2-06.

## 4. Provenance của công cụ audit

Initial report-number probe đếm nhầm whitespace trong số chữ số thập phân, tạo false positives. Helper đã được sửa để strip tokens; giữ `report_table_comparison.json` ban đầu làm log, dùng **`report_number_audit_v2.json`** làm kết quả đối chiếu có hiệu lực. `audit_tool_revisions.json` ghi revision; không thay đổi V1 code/config/data. Giá trị checksum hex hoa/thường được chuẩn hóa khi so sánh, không sửa registry.

Protocol xử lý có version: [audit_remediation_v1.md](audit_remediation_v1.md). Kết quả tái lập subset và mức hoàn tất cuối xem [reproducibility_audit.md](../reports/reproducibility_audit.md).

Cập nhật D2-05 minimum ngày 18/11/2026: 48 test executions trên 3 paired seeds; candidate eligibility và label joins được tính lại từ saved telemetry. Đây là reconstructed V1 extension, không khôi phục full historical primary telemetry. S9/S10/S11 vẫn còn mở; D2-06 đã có template/vocabulary diagnostic audit; xem [stress testing](../reports/stress_testing.md).

Cập nhật D2-06 ngày 18/11/2026: actual selected/incoming/training/replay lineage và before/after checkpoint probes được ghi riêng trong [emergence failure analysis](../reports/emergence_failure_analysis.md). Phân biệt residual OOV, known top-k misses và anomaly exposure; không suy một nguyên nhân duy nhất hay phục hồi historical primary state.
