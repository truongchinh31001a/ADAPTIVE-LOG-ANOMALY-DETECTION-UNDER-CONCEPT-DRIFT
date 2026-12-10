# Protocol ablation V1 cho Draft 2

Chốt ngày 18/11/2026 trước smoke/full execution. Baseline code/config `e262bba49f18a0f1f6bab38b297b40409cd02295`; source primary và thresholds giữ nguyên. Đây là post-primary mechanistic/exploratory extension trên seeds đã quan sát, không independent confirmation hay tuning policy V2.

## 1. Hypotheses và scope

| Variant | Thay đổi duy nhất | Câu hỏi / expectation trước chạy |
|---|---|---|
| A0 | Full proposed V1, dùng nguyên class gốc | Reference tái dựng, đối chiếu primary nhưng không gọi là historical checkpoint |
| A1 | Tắt riêng persistence gate trong trigger | Đo giảm delay và false updates; transient guard/recent-emergence vẫn dùng minimum persistence 6 |
| A2 | Bỏ riêng nhánh OR new-template-rate khỏi structural signal của policy | Policy-level ablation; không bỏ NTR khỏi magnitude, persistence hay recent-emergence bookkeeping |
| A3 | Tắt transient guard trong trigger | Dự đoán action sequence và state ảnh hưởng trigger giống A0 theo logic, cần kiểm chứng |
| A4 | Tắt armed/hysteresis/rearm gate, luôn armed; giữ cooldown | Đo repeated updates, không thay reference rebase hay selection |
| A5 | Selection chỉ predicted-normal AND score <= .80; không cộng recurrent high-score events | Đo recurrence eligibility, quality/contamination; các recurrence counts vẫn là diagnostics quan sát |

Không chạy A1+A3 factorial ở protocol này. A1 không được triển khai bằng cách hạ minimum persistence vì sẽ đổi cả guard/recent-emergence. A2 không được gọi là loại toàn bộ new-template signal. A4 giữ nguyên cooldown 10 và điều kiện `window-last_adaptation <= 10`. A5 không thay buffer, thresholds, labels hay update epochs.

## 2. Frozen matrix, streams và checkpoints

- Full: A0–A5 × BGL_TEST_S1–S6 × seeds 1101/1202/1303/1404/1505 = **180 logical runs**; magnitude .25, S6 .0.
- Cùng processed BGL input SHA-256 `03c06bbc4b2a50c152bc4c331d361351938168c9256a3d8f10815a424ccdbd9f`; giữ full phase stream để match historical stream hashes.
- Warm-up/test initial fit windows 0–189, evaluation 190–259; cùng original DeepLog/characterization/policy base configs và update operator, CPU một torch thread, `PYTHONHASHSEED=0`.
- Fit một initial detector mới mỗi seed, lưu weights/replay/state và canonical fingerprint; mọi variant/scenario của seed nhận cùng trạng thái đầu. Không tái sử dụng 30 A0 historical runs vì không có original persisted checkpoints.
- Ground truth và stream được tạo bằng original generator trước policy, cùng backbone/held-out pools như batch V1. Đối chiếu stream hashes và A0 metrics với source primary ở `rtol=0`, `atol=1e-12`; mismatch không được chữa bằng retuning.
- Smoke trên demo và real validation seed 101, S1/S3/S5, cùng six variants; smoke không dùng test để chọn hyperparameters. Unit tests so new runner A0 với original runner và mọi variant với sequential reference.

## 3. Execution sharing và tính tương đương

New extension runner giữ nguyên observable feature/selection/update/evaluator V1. Mỗi variant có policy state riêng và được gọi ở mọi evaluation window. Detector/characterizer/buffer chỉ dùng chung giữa variants có cùng lịch sử model/reference updates. Khi decision hoặc selected data khác, clone state trước khi update để tạo nhánh độc lập; không gộp lại các nhánh đã tách.

Không suy metrics của A3 chỉ từ chứng minh Boolean. A3 vẫn chạy decision logic trên mọi window; kiểm quyết định và `last_adaptation/last_emergence_signal/stable_windows/armed` với A0. Sharing chỉ tránh tính lặp cùng detector trajectory, không tạo thêm independent samples. Chỉ được dùng execution sharing sau tests tiny DeepLog/TF cho kết quả giống sequential original runner; nếu test fail thì sửa extension runner trước full run, không đổi V1.

Runtime ledger ghi actual scenario/seed wall time, fit time, shared model-window evaluations, logical policy evaluations và branch updates. Không báo shared compute như runtime độc lập của từng variant. Mọi logical run giữ metrics, predictions, features, decisions/action audit, config snapshot và manifests.

## 4. Metrics và contamination audit

Chính: event-level F1, observed/censored AD và FAR theo evaluator V1. Diagnostics: update requests/success/skipped counts, missed adaptations, false-action count, common fixed post-drift F1, selected/rejected events, selected true anomalies và runtime ledger.

Selection chỉ nhận label-free buffer, không nhận valid intervals; model.update không nhận labels. Labels chỉ được join vào selected event IDs sau selection cho offline contamination audit. Lưu contamination numerator/denominator ở từng action; selected rỗng thì contamination rate N/A. Không dùng offline label audit để đổi sample selection.

FAR denominator là evaluation windows ngoài valid intervals. AD controls N/A, missed AD giữ censor horizon và không dùng làm observed paired delay. `decision=True` vẫn được evaluator V1 tính là request kể cả skipped-empty-update; báo rõ successful updates riêng. Không đổi metric semantics V1 sau khi biết outcomes.

## 5. Comparisons và acceptance

Mỗi variant so A0 theo cùng scenario/seed/stream/initial fingerprint. Báo per-seed, mean/sample SD, n/min/max và paired changes; nếu có bootstrap dùng exhaustive paired-seed procedure từ D2-03, n=5, exploratory. Không gộp 30 scenarios/seeds thành independent n lớn; không chọn variant thắng test để thay V1.

Acceptance: config flags chỉ khác đúng một component, full expected matrix 180 không duplicate/missing, A0/reference/stream pairing được kiểm, A0/A3 equivalence kiểm mỗi window, contamination audit label-free selection boundary, quality gates đạt, raw artifacts/reports/backup E có hashes. Kết quả không khác nhau cũng phải báo; không coi null effect trong S1–S6 là proof component vô dụng trên stress/new domains.

## 6. Output và tài nguyên

Config entrypoint `configs/experiments/ablation_v1.yaml`; six variants tại `configs/policy/ablation_v1/`; outputs `artifacts/bgl/ablation_v1/<session_id>/`; report `reports/ablation_study.md`, tables/figures prefix `ablation_v1_`. Giữ riêng smoke/validation/test outputs.

Tối đa hai seed processes đồng thời trên máy 32 GB RAM; mỗi process CPU một torch thread, không đổi CPU/GPU setting hay epochs để giảm thời gian sau khi thấy kết quả. Full scope cố định năm seeds, không tự cắt xuống một seed hoặc bỏ variant vì kết quả bất lợi. Lưu progress/partial outputs khi lỗi; resume chỉ từ checkpoints/manifests có hashes và cùng code/config/protocol, không ghi đè run đã xong.

Backup session/code/tests/config/protocol/report/tables/figures sang `E:\backups\adaptive-lad\draft2-ablation\<session_id>`, verify SHA-256. Không sửa baseline snapshots, primary results hoặc default frozen configs. Diễn giải đã sai về transient guard được đính chính có provenance, giữ bản cũ trong baseline backup.
