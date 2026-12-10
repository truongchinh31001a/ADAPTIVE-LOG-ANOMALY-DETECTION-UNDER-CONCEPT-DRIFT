# Reproducibility audit Draft 2

Ngày: 17/11/2026, Asia/Bangkok. Baseline commit `e262bba49f18a0f1f6bab38b297b40409cd02295`, branch `codex/draft-2-validation`. Audit ID **`20261117T185641+0700`**.

**Kết quả: AUDITED WITH LIMITATIONS — đã thực hiện 12/13 đầu việc D2-02.** Quality gates, matrices/lineage, data checks, figure regeneration và 16-run reproduction subset đạt. D2-02.5 còn mở phần độc lập xác minh historical checkpoint; parser state/full primary telemetry cũng còn MISSING. Không tuyên bố toàn bộ science evidence là PASS chỉ từ việc code/tests đạt.

## 1. Phạm vi và môi trường

Tạo environment sạch từ `uv.lock` bằng `uv sync --locked --extra dev --extra research`, chọn cùng Python 3.11.0 với baseline, tại `C:\Users\ADMIN\research-envs\adaptive-lad\d2-02-20261117T185641+0700`. `.venv` cũ được giữ nguyên. Các lệnh sau sync dùng `uv run --no-sync` trỏ vào environment mới để không làm thay đổi môi trường cũ.

Máy audit: Windows 11 Pro build 26300, Intel Core i5-12400F (6 cores/12 logical processors), 34.193.821.696 bytes RAM. GPU được hệ điều hành nhận là RTX 4060; clean PyTorch build báo CUDA unavailable và thí nghiệm giữ `device=cpu`, `torch_num_threads=1` như frozen config. Không suy dung lượng VRAM từ WMI AdapterRAM.

| Package | Version trong clean environment |
|---|---|
| Python | 3.11.0 |
| uv | 0.9.5 |
| PyTorch | 2.14.0 |
| NumPy / pandas | 2.4.6 / 2.3.3 |
| PyArrow / Drain3 | 23.0.1 / 0.9.11 |
| scikit-learn | 1.9.1 |
| pytest / Ruff / mypy | 8.4.2 / 0.16.8 / 1.20.2 |
| Matplotlib | 3.11.2 |

Mọi stdout/stderr, command line, environment path, timestamp và exit code quality gates nằm trong session root `artifacts/bgl/audit_draft2/20261117T185641+0700/`. Metadata: `audit_session.json`, `hardware.json`, `quality_gates.json` và `logs/environment.stdout.log`. Baseline source/config không bị đổi trong quá trình audit; audit helpers chạy ngoài `src/`.

## 2. Quality gates

| Gate | Kết quả | Evidence trong session root |
|---|---|---|
| Clean locked install, dev + research | PASS, exit 0 | `logs/clean_sync.*.log` |
| `adaptive-lad validate-configs` | PASS, 27 configs | `logs/validate_configs.*.log` |
| `pytest` | PASS, **29/29**, 17,71 giây pytest runtime | `logs/pytest.*.log` |
| `ruff check .` | PASS | `logs/ruff_check.*.log` |
| `ruff format --check .` | PASS | `logs/ruff_format.*.log` |
| `mypy src` | PASS | `logs/mypy.*.log` |
| `python scripts/audit_final_results.py` | PASS | `logs/audit_final_results.*.log` |

Không dùng kết quả tests ngày 28/09 để thay cho các lượt chạy trên. Audit script có sẵn pass chỉ xác nhận invariants mà script thực sự kiểm; các kiểm tra bổ sung dưới đây độc lập với kết quả đó.

## 3. Dữ liệu và chronology

| Kiểm tra | Kết quả |
|---|---|
| BGL ZIP, BGL.log, events Parquet, templates Parquet vs registry | **PASS**, cả 4 SHA-256 khớp; hex không phân biệt hoa/thường |
| Dữ liệu hiện tại vs D2-01 inventory | **PASS**, bytes không đổi |
| Raw timestamp order | **PASS**, 4.747.963 lines, 0 adjacent inversion; 0 cross-boundary future exposure trong file-order parser |
| Processed data | **PASS**, 4.747.963 events; 1.823 templates; 4.399.503 normal/348.460 anomaly; unique event IDs |
| Windows và split | **PASS**, 475 windows; 474 full windows × 10.000 events, last window 7.963; timestamp tăng; split khớp 0–94/95–189/190–474 |
| Validation/test emergence pools | **PASS**, disjoint, 10 templates đều normal và chưa xuất hiện trước fit boundary tương ứng |
| Historical parser state identity | **MISSING**, không có serialized Drain state; không đánh dấu state freeze đã kiểm chứng byte-level |

Evidence: `dataset_checksums.json`, `dataset_vs_freeze.json`, `chronology.json`, `chronological_splits.csv`, `raw_parser_order.json`, `emergence_pool_audit.csv`.

Registry ghi events checksum có vài ký tự hex viết hoa; normalization cho kết quả bằng nhau, không phải mismatch. Không sửa registry hoặc preprocessing chỉ để chuẩn hóa cách viết này.

Drain chạy online theo thứ tự raw file, chỉ nhận message content; implementation không reapply template state cuối lên lịch sử. Raw order audit không thấy thời gian đảo. Không có persisted state lịch sử nên audit này chưa xác minh state từng byte hay tái parse toàn bộ dataset.

## 4. Experiment matrix, lineage và pairing

| Dataset / evidence | Expected | Quan sát | Kết quả |
|---|---:|---:|---|
| Primary S1–S6 × 4 methods × 5 seeds | 120 | 120 unique combinations | PASS |
| Validation S1–S6 × 4 methods × 3 seeds | 72 | 72 unique combinations | PASS |
| Sensitivity S1–S5 × 2 magnitudes × 4 methods + S6 × 4 | 44 | 44 unique combinations | PASS |
| Final diagnostics | 6 | Fixed S1/S2 + original S3–S6, seed 1101 | PASS |
| Per-run metrics/config/ground truth vs aggregates | 236 | 236 source run records khớp | PASS |
| Paired scenario/seed/magnitude groups | 59 | 4 methods, 1 stream hash và 1 input-frame hash/group | PASS |
| Source CSV hashes của primary-fixed, original-primary, validation-final, sensitivity-fixed merges | Toàn bộ declared sources | Tất cả khớp hash manifest | PASS |
| Historical fitted checkpoint hashes | Cần checkpoint/hash gốc | Không lưu | MISSING |
| Full primary detailed predictions/actions/features | Cần mọi run | Primary source batches không lưu đầy đủ | MISSING |

Expected keys gồm `(phase, scenario_id, seed, drift_magnitude, method)`, không chỉ đếm row. S6 magnitude 0 và chỉ có một control run/method/seed; sensitivity do đó là 44, không phải 48.

Recomputed mean/sample SD từ từng raw CSV khớp stored summaries ở `atol=1e-12`, null bằng null. Sáu diagnostics tái tính đủ F1/phase/post-update/AD/missed/FAR/counts bằng evaluator V1 khớp primary seed 1101; stream hashes cũng khớp. Source replacement lineage sau lỗi `PYTHONHASHSEED` khớp manifests; S1/S2 diagnostics cũ không được trộn vào final evidence.

Evidence: `run_matrices.json`, `merge_lineage.json`, `run_artifact_audit.csv`, `pairing_audit.csv`, `diagnostics_recomputed.json`, `summary_recomputation.json` và recomputed-summary CSVs.

## 5. Ranh giới thông tin và construction

**PASS trong phạm vi đã kiểm tra:** generator không gọi policy; ground truth được tạo trước run và chỉ evaluator dùng valid intervals. Policy nhận `DriftFeatures`, không nhận anomaly/drift labels hoặc ground-truth intervals. Runner drop labels khỏi adaptation buffer; selection trả lại frame không có labels. Flipping evaluation anomaly/drift labels trong paired smoke checks giữ nguyên predictions/scores/actions ở TF và tiny DeepLog, có update để exercise selection. Training labels được giữ cố định trong phép đối chứng này.

Context prefix không đổi khi append future rows, lịch sử tách theo host; code chỉ dùng timestamp/host/template cho context. V1 score theo từng window và dựng lại history của window đó; không dùng tương lai nhưng có context reset ở boundary.

**WARN AUD-05:** validation initial fit dùng windows 0–94; test initial fit/refit dùng windows 0–189, gồm normal labels của validation chronology trước test. Câu mô tả train-only hoặc validation labels chỉ evaluator trong báo cáo cũ cần đính chính. Chưa thấy test labels đi vào initial fit; việc refit trên past validation không tự chứng minh temporal leakage.

**WARN AUD-06:** full evaluation frame còn label columns khi truyền vào scorer/characterizer. Các implementations hiện tại không đọc chúng và counterfactual test pass, nhưng API chưa physically strip labels ở mọi boundary. Không khái quát sang detector tương lai mà không harden/test lại.

Evidence: `label_isolation.json`, `context_causality.json`, `logs/context_buffer.stdout.log` và source `data/bgl.py`, `detectors/deep_log.py`, `experiments/batch.py`, `experiments/runner.py`, `drift/characterization.py`, `adaptation/selection.py`.

## 6. Metric semantics và buffer diagnostics

Edge probes PASS cho controls AD/post-update N/A, missed adaptation censored, first valid action, FAR false-action count/denominator và empty predictions raises ValueError. FAR denominator là evaluation windows ngoài valid intervals; FAR không đo hết updates thừa trong valid interval. AD khi missed là horizon ghi trong V1, không phải successful observed delay.

**WARN AUD-07:** V1 tính adaptation theo `decision=True`, kể cả `skipped_empty_update`; synthetic edge probe cho AD 0/missed 0/count 1 dù không update model. Sáu diagnostics không có skipped update; thiếu full primary telemetry nên không chứng minh được mọi historical run không có. Giữ semantics primary; metric version tương lai phải ghi rõ request so với successful update.

**WARN AUD-08:** multi-episode phase/post-update masks gộp min/max/OR, không giới hạn mỗi episode. Primary S1–S6 không có multi-episode; S9 cần episode-local diagnostic có version, không dùng mask hiện tại như evidence đầy đủ.

| Diagnostic seed 1101 | Buffer | Selected | Rejected | Selected anomalies (offline) |
|---|---:|---:|---:|---:|
| S1 | 30.000 | 29.850 | 150 | 0 |
| S2 | 30.000 | 29.850 | 150 | 0 |
| S3 | 30.000 | 29.525 | 475 | 0 |
| S4 | 30.000 | 29.607 | 393 | 0 |

Reconstruction chỉ dùng prediction/recurrence để chọn mẫu; labels joined sau selection để audit. Novelty flag không ảnh hưởng eligibility trong implementation V1 nên phép này không kiểm recurrent-novel counts. Selected/rejected counts khớp action audit. Không coi một seed là multi-seed contamination proof hay bằng chứng an toàn với recurrent/long anomalies.

Evidence: `metric_edge_cases.json`, `diagnostics_recomputed.json`, `diagnostic_buffer_reconstruction.csv`, `context_causality.json`.

## 7. Figure/table regeneration và đính chính báo cáo

Đã backup/checksum 4 PNGs và signal table vào `figures_before/`. Import và chạy nguyên `scripts/build_analysis.py`, chỉ redirect `REPORTS/FIGURES/TABLES` tại process audit sang `regenerated/`; không đổi source script hay output gốc. **Cả 4 PNG SHA-256 giống nguyên byte**, signal table numeric comparison đạt. Đã xem contact sheet bốn figures để kiểm tra nội dung/axes/legend; đây là reproduction của figures hiện tại, không redesign chart.

Mean/sample SD raw/summary nhất quán nhưng narrative có sai làm tròn:

| Vị trí | Báo cũ | Exact value | Giá trị đúng ở precision đang dùng |
|---|---:|---:|---:|
| S1 proposed post-update F1 sample SD | .009 | 0.009818005816205429 | **.010** |
| S4 proposed post-update F1 mean | .484 | 0.48346376050804973 | **.483** |
| Upper endpoint static F1 loss vs S6 | .921 | max 0.9204504554546133 | **.920** |

Không đổi raw/summary/figures hay retune V1. Bản đính chính có version: [analysis_audit_v1.md](analysis_audit_v1.md) và [primary_summary_audited_v1.csv](tables/primary_summary_audited_v1.csv). Bản này cũng làm rõ pre-test refit và không gán đóng góp độc lập cho transient guard đang dư thừa về logic. Báo cáo/abstract cũ được giữ để truy vết, cần tích hợp đính chính khi viết D2-07.

Initial report-number helper đếm nhầm trailing whitespace trong decimal precision; false positives của probe đầu được giữ như log. Kết quả có hiệu lực là `report_number_audit_v2.json`; revision ghi tại `audit_tool_revisions.json`. Không gọi khác biệt hoa/thường hex là data-integrity failure.

## 8. Reproduction subset

Protocol chốt trước chạy: [reproduction_subset_v1.md](../docs/reproduction_subset_v1.md). Seed 1101, magnitude .25, full stream, S1/S3 × 4 policies × 2 processes (`PYTHONHASHSEED=0,1234`), tổng 16 runs; `rtol=0`, `atol=1e-12`, stream/checkpoint/action identity exact. Không tune sau kết quả.

**PASS, 16/16 runs.** Cả hai processes hoàn tất exit 0; mọi metrics khớp primary tại `atol=1e-12`, `rtol=0` và stream hashes giống historical sources. Tám paired scenario/method comparisons giữa processes có cùng stream hash, initial state fingerprint, action windows/outcomes, event order, predictions và anomaly scores trong tolerance. Mọi method copy/process dùng một initial fingerprint `cf2e57e868181630c3bfba0c733caa34bbfbc8533bd9846942b9c8ad6b67adf3`.

Evidence: `reproduction_execution.json`, `reproduction_comparison.json`, `reproduction/hashseed_0/`, `reproduction/hashseed_1234/` và process stdout/stderr logs. Lượt 0 chạy từ 18:59:34 đến 19:11:13 (Asia/Bangkok); thời điểm và command của lượt 1234 nằm trong execution manifest. Kết quả chỉ chứng minh tái lập subset trên environment/máy đã mô tả, không phải portability mọi hardware/GPU.

Reconstructed checkpoint/replay có provenance mới và được lưu tại mỗi process output. Dù subset pass, không biến thành full 120-run reproduction, không chứng minh original checkpoint pairing hay chronology của freeze record tuyệt đối, và không phải independent confirmation trên holdout mới.

## 9. Kết luận và việc còn mở

Chất lượng code/config, các artifact matrices, merge lineage, recomputed metrics/summaries, data chronology và figure reproduction có evidence đạt. Historical narrative có lỗi làm tròn/mô tả được xử lý bằng addendum; source data/results không thay đổi.

Các MISSING chưa được lấp bằng suy đoán: original checkpoint, parser state và full historical telemetry. Warnings API/metric/multi-episode/guard được công khai và chuyển sang version/protocol tương ứng. D2-02.5 giữ mở phần independently verifying historical checkpoint; không đánh dấu toàn phase hoàn tất chỉ vì quality gates pass.

Protocol xử lý: [audit_remediation_v1.md](../docs/audit_remediation_v1.md). Findings: [audit_findings.md](../docs/audit_findings.md). Các bước D2-03/04/05 tiếp theo phải dùng audited numbers và tôn trọng giới hạn evidence trên.

## 10. Bảo toàn và backup

Audit session cùng reports/helpers/manifests được sao lưu và kiểm SHA-256 tại `E:\backups\adaptive-lad\draft2-audits\20261117T185641+0700`. Số files/bytes, checksum manifest và thời điểm xác minh nằm trong [backup verification](../docs/d2_02_backup_verification.json); inventory chi tiết tại `audit_backup_inventory.csv` trong cả session và đích E. Không sửa snapshot baseline `draft2-baseline-20261117T171811+0700-e262bba` đã backup trước đó.

`baseline_preservation.json` và `baseline_preservation_files.csv` đối chiếu 1.381 files từ D2-01: 1.380 không đổi; chỉ checklist tiến độ khác như dự kiến. Git diff xác nhận source/config/scripts/tests/lockfile/registry/reports gốc giữ nguyên; outputs và docs audit mới được thêm riêng.

Các đường dẫn artifacts/tables/figures bị Git ignore; backup tại E là phần bàn giao bắt buộc của lần audit. E là đĩa vật lý khác với C/D nhưng cùng máy; không coi là backup ngoài máy/cloud. Metadata environment và lockfile được lưu, không copy `.venv`/clean environment hàng GB vào gói evidence.
