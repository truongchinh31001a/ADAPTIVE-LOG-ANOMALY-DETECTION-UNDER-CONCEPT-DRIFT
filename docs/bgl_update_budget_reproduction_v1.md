# BGL update-budget V1: đọc lại và tái lập

Ngày12/12/2026. Protocol: [V1](bgl_equal_update_budget_protocol_v1.md). Accepted session: `artifacts/bgl/update_budget_v1/20261212T172404+0700`. Đây là supplementary/post-primary trên BGL đã quan sát, không independent confirmation. Các lệnh dưới mô tả execution; không chạy lại mặc định để tìm seed/schedule thuận lợi.

## Đọc lại kết quả đã có

Chỉ chạy analysis sau khi `test_gate.json` ghi đủ150 logical test executions:

```powershell
.venv/Scripts/python.exe scripts/build_update_budget_analysis.py --session artifacts/bgl/update_budget_v1/20261212T172404+0700
.venv/Scripts/python.exe scripts/build_update_budget_publication.py
```

Analyzer kiểm106sealed inputs, output hashes, đủ30pairedscenario/seed groups,150uniquecombinations và60Static/Proposed primary-fidelity anchors. Sau đó recount150confusion matrices, request/success/quota, FARdenominators và observed/right-censored/N/A delay. Re-analysis đọc predictions đã lưu, không fit/forward/update mới. Lệnh ghi lại derived report/tables/figures nên chỉ dùng source version đúng `controller_manifest.json`; giữ artifact cũ nếu sửa logic hoặc layout.

Các bảng chính là `reports/tables/update_budget_v1_per_seed.csv`, `_summary.csv`, `_paired_effects.csv`, `_effect_summary.csv`, `_primary_comparison.csv`. Báo cáo: `reports/update_budget_v1.md`. Telemetry chia sẻ vật lý được ghi trong từng scenario ledger và tổng `analysis_audit.json`; số logical arms không phải số training operations vật lý.

## Một execution mới khi có lý do khoa học

1. Dùng environment/lock đã pin; xác minh `data/silver/events/bgl_events.parquet` SHA256 `03c06bbc4b2a50c152bc4c331d361351938168c9256a3d8f10815a424ccdbd9f` và six-checkpoint registry. Raw/source BGL cùng reconstructed state được tham chiếu từ archive chain, không tự dựng checkpoint gốc lịch sử.
2. Chạy các quality gates có ý nghĩa và giữ JUnit/logs. Accepted execution có100tests đạt; scoped Ruff/format, mypy41sourcefiles và51YAMLconfigs đạt. Whole-repository Ruff còn7findings lịch sử trong `reports/advisor_2026-11-26/build_charts.py`; không sửa script lịch sử để làm đẹp trạng thái.
3. `scripts/prepare_update_budget.py` tạo timestamped session mới, manifest/environment/git status và seals. Ghi session mới thay vì ghi đè accepted session. Lưu bản sao sealed source và command/env records trước inference; preflight helper chỉ tạo seal, không tự lưu đầy đủ frozen_sources hoặc quality-gate logs.
4. Đặt `PYTHONHASHSEED=0`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, rồi chạy `scripts/run_update_budget.py --session <new-session> --phase validation --seed 101`. Smoke15runs gồm S1/S3/S6 ×5arms; không tăng n bằng cách cộng các lần smoke lặp.
5. `scripts/launch_update_budget.py --session <new-session>` chỉ release test sau validation fidelity/hash gate, điều phối tối đa2workers cho five test seeds1101/1202/1303/1404/1505. Controller không ghi đè worker log, dừng process tree của chính nó khi failure/timeout7200s. Theo dõi `controller_status.json`/worker logs trong cùng task; không mở rộng dataset/holdout khi đợi.
6. Sau150complete, audit/analysis, kiểm cả figure PNG và report, rồi tạo bản đọc mới của Google Docs trước khi cập nhật. Publication helper hiện pin accepted session; một session mới cần versioned publication helper/record tương ứng, không đổi ngầm path trong record lịch sử.

## Những gì cần bảo toàn khi diễn giải

- Common quota là tối đa1grantedrequest, kể cả empty selection. Underlying policy không được gọi sau khi hết quota; blocked windows không phải raw counterfactual requests.
- Periodic midpoint sau224; periodic-first5 sau194. Cả hai score-before-update và không dùng GT/observed-outcome để chọn lịch.
- Report actual successes, target counts/exposures, Adam steps và selected contamination. Không coi common quota tự động là common compute; không drop no-trigger seeds để tạo vẻ matching.
- Pair theo seed/scenario/M0/stream; n5modelseeds. Bootstrap exact5^5 với95%percentile inverted_cdf là exploratory model-seed uncertainty, không là independent domains hoặc multiplicity-adjusted significance.
- S5/S6 không có valid adaptation episode: request là false theo GT dù có thể giúp detector; AD là N/A. Missed adaptation trong drift scenario là right-censored, không phải observed delay.
- Earlier failed smoke `20261212T171602+0700` phải giữ kèm `attempt_failure.json`, `source_recovery.json`, `prior_attempts.json`; chỉ sửa reference-file I/O lookup S6, không scientific tuning. Accepted fullsmoke được chạy lại;15uniqueacceptedvalidationruns,30logicalvalidationattempts kể cả lượt trước.
- H2 giữ kết luận hỗ trợ một phần; anomaly kéo dài còn failure. Không có historical-original-state recovery, new detector adoption, V2-06 hoặc external holdout access từ experiment này.

Backup incremental E cùng máy sau acceptance; `scripts/backup_update_budget.py` yêu cầu analysis/publication/execution records đủ trước khi copy và SHA256 source/destination readback từng file. E không phải off-machine backup.
