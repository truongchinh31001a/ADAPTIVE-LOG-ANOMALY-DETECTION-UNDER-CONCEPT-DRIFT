# Protocol kiểm tra tái lập subset V1

Chốt trước lần chạy ngày 17/11/2026, trong D2-02. Đây là reproducibility check trên primary đã biết, không phải independent confirmatory experiment và không thay thế full primary reproduction.

## Phạm vi cố định

- Baseline code/config: `e262bba49f18a0f1f6bab38b297b40409cd02295`, frozen entrypoint `configs/experiments/frozen_test_v1.yaml` cùng dependencies hiện có.
- Input nguyên vẹn: `data/silver/events/bgl_events.parquet`; không truncate stream để giữ semantics/hash historical.
- Test seed: **1101**; magnitude **0.25**.
- Scenarios: **S1 sudden frequency** và **S3 sudden benign emergence**, nhằm kiểm tra lỗi hash-seed cũ và đường đi emergence.
- Methods: **static, periodic, naive, proposed**. Mỗi process có **8 runs**; tổng **16 runs**.
- Hai process độc lập, chạy tuần tự với **`PYTHONHASHSEED=0`** và **`PYTHONHASHSEED=1234`**. Cùng clean environment từ `uv.lock`; CPU, một torch thread theo config.
- Warm-up/test evaluation giữ đúng frozen batch: pre-evaluation `<190`, evaluation windows 190–259. Không đổi detector/policy/operator/threshold sau khi xem kết quả.

## Tiêu chí chốt trước chạy

1. Stream SHA-256 phải giống tuyệt đối giữa processes/methods trong cùng scenario; so thêm với final primary source ground truth.
2. Canonical fingerprint của initial model state, vocabulary, score scale và replay phải giống giữa mọi method copy và giữa hai processes. Save reconstructed checkpoint/replay có nhãn provenance mới; không gọi là historical primary checkpoint.
3. Action windows và action outcomes phải giống tuyệt đối giữa hai processes.
4. Numeric metrics: `rtol=0`, `atol=1e-12`; null chỉ bằng null. So process/process và với primary CSV. Mismatch phải được báo, không tăng tolerance hồi tố để đạt.
5. Predictions/labels được lưu chi tiết; có thể kiểm tra event-level outcomes. Metrics khác do execution environment vẫn được ghi như reproduction failure tại tolerance đã chốt, không thay primary.

## Instrumentation và output

Instrumentation chỉ bọc hàm `run_experiment` tại process audit để fingerprint prefitted detector, save newly reconstructed checkpoint và ghi action sequence. Không sửa `src/` hay frozen configs. Gọi batch V1 với `save_details=True` vào thư mục mới `artifacts/bgl/audit_draft2/<audit_id>/reproduction/hashseed_{0,1234}/`.

Manifest mỗi process ghi executable/packages, process hash seed, input file hash, protocol hash, instrumentation hash, code/config hashes và provenance checkpoint. So sánh cuối nằm trong `reproduction_comparison.json` cùng audit session. Giữ cả failures và logs; không ghi đè source primary hoặc diagnostics cũ.

Nếu chạy lỗi, lưu traceback/exit code và phần output đã có; chỉ sửa instrumentation khi xác định là lỗi của audit helper, ghi revision và không sửa V1 để làm kết quả khớp. Các scenarios/seeds ngoài subset và full historical checkpoint identity vẫn là giới hạn phải công khai.
