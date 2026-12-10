# Checklist Draft 2 — Scientific Validation & Robustness

> Đề tài: **Adaptive Log Anomaly Detection Under Concept Drift: A Drift-Aware Adaptation Policy**.
>
> Cập nhật: **19/11/2026**. Mục tiêu đề xuất: chốt tháng 12/2026, chuẩn bị bảo vệ tháng 01/2027.
>
> Baseline local khi lập checklist: `main` tại `e262bba49f18a0f1f6bab38b297b40409cd02295`.
>
> Nguồn kế hoạch: `C:\Users\ADMIN\Downloads\DRAFT_2_RESEARCH_ROADMAP.md`, đối chiếu với code, config, báo cáo và inventory local.
>
> Checklist Draft 1 được giữ nguyên tại [docs/checklist_draft1_2026-09-28.md](docs/checklist_draft1_2026-09-28.md).
>
> Kế hoạch tiếp theo sau thử nghiệm Thunderbird/HDFS: [Checklist V2 — validation, baseline/OOV và cô lập update](docs/checklist_external_validation_v2.md). Trạng thái từng nhóm V2 được cập nhật theo evidence ở checklist này.
>
> Cập nhật V2 ngày 19/11/2026: **V2-01 hoàn tất 5/5** — snapshot toàn bộ baseline/data/artifacts, exposure ledger, câu hỏi/metrics, namespace và scope/seeds/budget/selection gates. Xem [scope V2](docs/v2_scope_and_exposure.md) và [preservation verification](docs/v2_baseline_preservation.json). V2-02–V2-07 chưa thực hiện; historical gaps/đề cương vẫn theo các mục Draft 2.
>
> Cập nhật tiếp ngày 19/11/2026: **V2-02 hoàn tất7/7 thiết kế, V2-05 hoàn tất7/7 scope diagnostic A–E**, có chạy song song. [Completion và giới hạn](docs/v2_02_05_completion.md), [validation](reports/validation_design_v2.md), [update intervention](reports/update_intervention_v2.md). Holdout TB chưa mở; HDFS offline/exploratory; TB anomaly-OOV support18/14 chưa đủ. Chưa chạy V2-03/04/06/07, chưa adopt operator hay khẳng định đạt gates.

## 0. Cách dùng và phạm vi

- `[x]`: đã kiểm tra/thực hiện trực tiếp, có ngày và evidence, trong đúng phạm vi mô tả.
- `[ ]`: chưa hoàn tất hoặc cần xác minh lại cho Draft 2. Kết quả đã ghi trong Draft 1 không tự động được xem là đã audit lại.
- **P0**: cần hoàn thành trước khi chốt; **P1**: củng cố kết quả; **P2**: mở rộng nếu đủ thời gian. Đây là mức ưu tiên đề xuất, cần đối chiếu đề cương được duyệt.
- Khi đóng một việc, ghi ngày và đường dẫn evidence/log/commit ngay dưới việc đó. Khi bị chặn, ghi nguyên nhân và việc cần làm để gỡ chặn; không đánh dấu hoàn tất.
- Đóng góp chính là lớp quyết định *whether/when to adapt* detector hiện hữu. Tập trung audit, thống kê, ablation, stress test và luận văn.
- Các lệnh và đầu việc chưa tick là kế hoạch tiếp theo. D2-01 đã đọc đề cương, lập traceability và backup tại E; D2-02 ngày 17/11/2026 đã chạy quality gates và audit artifacts trong môi trường sạch. Kết quả và giới hạn được ghi tại [reproducibility audit](reports/reproducibility_audit.md); không sửa primary V1.
- D2-03 ngày 18/11/2026 đã hoàn tất phân tích paired-seed, uncertainty và common intervals; xem [statistical analysis](reports/statistical_analysis.md). D2-02.5 vẫn mở phần historical checkpoint identity.
- D2-04 ngày 18/11/2026 đã hoàn tất 9/9, đủ 180 test runs; xem [ablation study](reports/ablation_study.md). Diễn giải guard được sửa có provenance; D2-05/D2-06 chưa thực hiện.
- D2-05 ngày 18/11/2026 đã hoàn tất scope tối thiểu S7/S8 và controls trên 3 paired seeds; xem [stress testing](reports/stress_testing.md). S9/S10/S11 chưa chạy; D2-06 tiếp theo.
- D2-06 ngày 18/11/2026 hoàn tất 6/6 với source-matched diagnostic replays và multi-seed template/training/contamination audit; xem [emergence failure analysis](reports/emergence_failure_analysis.md).
- D2-08 ngày 19/11/2026 hoàn tất Thunderbird natural-chronology pilot 12 runs, giữ V1 settings và refit DeepLog; xem [Thunderbird pilot](reports/thunderbird_pilot_v1.md). Technical items 3/4 đã thực hiện; HDFS/GV-02 chưa chốt, chưa chạy controlled drift/stress trên Thunderbird.
- HDFS ngày 19/11/2026 đã có static block baseline riêng: toàn bộ 11.175.629 lines/575.061 blocks, purged chronological split, 3 seeds; xem [HDFS baseline](reports/hdfs_baseline_v1.md). Chưa chạy adaptation policies trên HDFS; yêu cầu nghiệm thu/GV-02 vẫn cần xác nhận.

### 0.1. Những gì đã kiểm tra trực tiếp

- [x] Đọc roadmap Draft 2, [PROJECT_STATUS.md](PROJECT_STATUS.md), [README.md](README.md), checklist cũ và các tài liệu protocol/decisions.
- [x] Đối chiếu `strategies.py`, `metrics.py`, frozen experiment config, policy config, audit script và figure generator.
- [x] Xác nhận có đề cương local: `docs/PhamTruongChinh_MSA30DN_DeCuong (1).docx`; không cần yêu cầu lại PDF để bắt đầu đối chiếu.
- [x] Xác nhận có `data/bronze/bgl/BGL.log`, processed events, templates và dataset registry trên máy; chưa tính lại checksum.
- [x] Kiểm đếm primary CSV: **120 dòng, 120 khóa duy nhất**, không trùng khóa `(phase, scenario_id, seed, drift_magnitude, method)`.
- [x] Kiểm đếm sensitivity CSV: **44 dòng, 44 khóa duy nhất**, không trùng cùng khóa trên. Hai phép đếm này chưa xác minh đầy đủ expected matrix, pairing hoặc giá trị metrics.
- [x] Xác nhận có `scripts/audit_final_results.py` và `scripts/build_analysis.py`; figure generator ghi vào `reports/figures/` và `reports/tables/`.
- [x] Xác nhận `.gitignore` loại raw data, artifacts, figures và tables khỏi Git; cần backup/gói bàn giao riêng cho các kết quả này.

### 0.2. Nền Draft 1 và số liệu đã đối chiếu ở D2-02

Theo baseline và audit D2-02: pipeline BGL có 4.747.963 events, 1.823 templates, Drain3 0.9.11, window 10.000 events; detector DeepLog-style LSTM; S1–S6 và bốn policies. Expected matrices 72 validation, 120 primary, 44 sensitivity và 6 diagnostics đã được kiểm tra. Clean environment chạy lại đạt 29/29 tests ngày 17/11/2026; không dùng kết quả lịch sử thay lượt chạy mới.

| Scenario | Static F1 | Proposed F1 | Proposed post-update F1 | Proposed AD (window) | Proposed FAR | Updates |
|---|---:|---:|---:|---:|---:|---:|
| S1 — Sudden frequency | .286 | .715 | .993 | 5.0 | 0 | 1 |
| S2 — Gradual frequency | .245 | .793 | .993 | 11.8 | 0 | 1 |
| S3 — Sudden emergence | .045 | .259 | .526 | 5.0 | 0 | 1 |
| S4 — Gradual emergence | .045 | .302 | .483 | 8.0 | 0 | 1 |
| S5 — Transient anomaly | .992 | .992 | N/A | N/A | 0 | 0 |
| S6 — No injected drift | .965 | .965 | N/A | N/A | 0 | 0 |

Nguồn hiện tại: [analysis_audit_v1.md](reports/analysis_audit_v1.md), mean/sample SD từ primary raw CSV trên 5 seeds. Bản đính chính sửa S4 post-update F1 `.484` → `.483`, S1 post-update SD `.009` → `.010` và upper endpoint static F1 drop `.921` → `.920`; reports Draft 1 được bảo toàn để truy vết. Historical checkpoint/parser state và full per-seed telemetry vẫn thiếu.

## 1. Thứ tự triển khai và các mốc bàn giao

| ID | Hạng mục | Ưu tiên | Phụ thuộc / điều kiện bắt đầu | Đầu ra chính |
|---|---|---|---|---|
| D2-01 | Đối chiếu đề cương, traceability, freeze | P0 | Bắt đầu ngay | RQ matrix, inventory, quyết định phạm vi |
| D2-02 | Reproducibility audit | P0 | Bảo toàn baseline từ D2-01 | Audit report, quality logs, verified artifacts |
| D2-03 | Phân tích thống kê | P0 | Artifacts liên quan đã qua D2-02 | Per-seed results, paired effects, uncertainty |
| D2-04 | Ablation study | P0 | Freeze protocol trước chạy; baseline qua audit | Variant configs, raw runs, ablation report |
| D2-05 | Stress testing | P0 | Freeze protocol trước chạy; baseline qua audit | S7/S8 trước, robustness/failure modes |
| D2-06 | Emergence và contamination | P1 | D2-02; thêm artifacts D2-04/05 khi có | FP/FN analysis, contamination table |
| D2-07 | Literature và luận văn | P0 | Viết phương pháp song song; kết quả sau audit | Thesis draft và review GVHD |
| D2-08 | External validation | P2* | Kiểm tra cam kết đề cương và tài nguyên | Protocol/domain report độc lập |
| D2-09 | Release và bảo vệ | P0 | Chốt số liệu, quality gates, nội dung | Release, backup, slide, demo |

\* Nâng D2-08 lên P0 nếu dataset thứ hai là yêu cầu bắt buộc trong đề cương được duyệt.

**Bắt đầu theo thứ tự:** D2-01.1–01.4 → D2-02.1–02.4 → D2-03.1 → D2-04.1 và D2-05.1. Viết Chương 3–4 từ sớm theo D2-07; chuẩn bị protocol trong lúc audit nhưng chỉ chạy thí nghiệm sau khi giải quyết lỗi baseline liên quan.

## 2. D2-01 — Đối chiếu đề cương và đóng băng baseline (P0)

- [x] **D2-01.1** Đọc toàn văn `docs/PhamTruongChinh_MSA30DN_DeCuong (1).docx`; trích tên đề tài, mục tiêu, giả thuyết, RQ, datasets, metrics, action space và yêu cầu đầu ra.
  Evidence 17/11/2026: [proposal_review.md](docs/proposal_review.md), gồm bảng/ảnh công thức/sơ đồ và các điểm khác biệt. Chưa xác nhận đây là bản đề cương được duyệt.
- [x] **D2-01.2** Tạo `docs/rq_traceability.md`: RQ → hypothesis → variables → scenario → baseline → metric → artifact → chapter; ghi rõ khác biệt với implementation.
  Evidence 17/11/2026: [rq_traceability.md](docs/rq_traceability.md), giữ RQ/H1/H2 gốc và phân biệt evidence có sẵn với deliverables chưa thực hiện.
- [x] **D2-01.3** Lập inventory baseline: commit, frozen configs và các file được tham chiếu, manifests, checkpoint, raw results, predictions, action logs, tables/figures; ghi checksum, dung lượng, vị trí backup. Backup tại **`E:\backups` theo chỉ định mới nhất của người nghiên cứu** và kiểm tra đọc lại trước khi chạy thêm.
  Evidence 17/11/2026: [inventory/backup report](docs/baseline_artifact_inventory.md), [1.381-file baseline manifest](docs/baseline_inventory.csv), [verification trên E](docs/e_drive_backup_verification.json) và [manifest bản sao E](docs/e_drive_backup_manifest.csv). Đã sao chép 1.430 files từ snapshot nguồn (1.145.826.139 bytes, gồm baseline và tài liệu phụ), SHA-256 khớp toàn bộ; 1.381 baseline files khớp manifest gốc; ZIP CRC, Git bundle và thử khôi phục Git từ E đều đạt.
  Phạm vi hoàn tất được cập nhật theo đích E do người nghiên cứu chọn, thay lựa chọn chỉ giữ bản C trước đó. E thuộc đĩa vật lý khác C/D nhưng **vẫn cùng máy**; backup ngoài máy/cloud chưa có và tiếp tục để mở ở giai đoạn release. Checkpoint/parser state và detailed primary telemetry thiếu vẫn được ghi nhận để xử lý trong D2-02; chưa upload OneDrive.
- [x] **D2-01.4** Tạo branch làm việc từ baseline đã xác nhận, gợi ý `codex/draft-2-validation`; nếu đã có branch phù hợp thì dùng lại. Ghi commit gốc; không tự kéo `main` mới rồi coi là cùng baseline.
  Evidence 17/11/2026: đã tạo `codex/draft-2-validation` tại `e262bba49f18a0f1f6bab38b297b40409cd02295`; không pull/rebase, chưa commit/push.
- [ ] **D2-01.5** Ghi các điểm cần GVHD xác nhận: HDFS/dataset thứ hai, lightweight update so với retraining, thay đổi RQ/scope, mẫu luận văn và lịch chính thức; lưu kết luận trao đổi khi có.
  Đã chuẩn bị 17/11/2026: [decision register](docs/draft2_scope_decisions.md) có GV-01–GV-08 và nội dung trao đổi dự thảo. **Chưa có xác nhận GVHD, chưa gửi tin nhắn/email.** HDFS được nêu trong đề cương cho baseline, không được tự xem là optional.
- [x] **D2-01.6** Giữ nguyên primary V1 và `configs/experiments/frozen_test_v1.yaml` cùng dependency configs; mỗi extension có protocol, config version và output path riêng.
  Evidence 17/11/2026: [freeze rules](docs/draft2_research_freeze.md) và inventory hashes bảo toàn baseline; quy định output/version riêng. Protocol chi tiết ablation/stress vẫn thuộc D2-04/D2-05, chưa chạy extensions.
- [x] **D2-01.7** Phân loại exploratory/confirmatory trước chạy; ghi rõ primary đã được xem. Không dùng test để chọn threshold/hyperparameter hay chọn policy thay V1.
  Evidence 17/11/2026: bảng phân loại trong [draft2_research_freeze.md](docs/draft2_research_freeze.md); primary reanalysis và reused-seed extensions không được gọi là independent confirmation.

**Trạng thái D2-01:** hoàn tất 6/7 đầu việc theo đích backup E người nghiên cứu chọn; D2-01.5 đã xong phần chuẩn bị nhưng thiếu xác nhận GVHD. Chưa đánh dấu toàn phase hoàn tất. [Verification ban đầu](docs/d2_01_verification.json) ghi nhận baseline không đổi; [verification trên E](docs/e_drive_backup_verification.json) xác nhận bản sao và thử khôi phục từ đích mới. Backup ngoài máy vẫn là việc còn mở cho release, không gọi bản E là bản ngoài máy.

**Hoàn tất khi:** có ma trận truy vết, baseline backup đọc lại được và các quyết định phạm vi được ghi rõ; điểm chưa được GVHD xác nhận vẫn để mở.

## 3. D2-02 — Reproducibility audit (P0)

### 3.1. Môi trường và quality gates

- [x] **D2-02.1** Tạo môi trường sạch bằng `uv.lock`; ghi OS, CPU/GPU/RAM, Python, uv, PyTorch, commit, command line, timestamp và exit code. Giữ môi trường hiện tại để đối chiếu nếu cần.
  Evidence 17/11/2026: session `artifacts/bgl/audit_draft2/20261117T185641+0700/`, `audit_session.json`, `hardware.json`, `logs/environment.stdout.log`; environment mới `C:\Users\ADMIN\research-envs\adaptive-lad\d2-02-20261117T185641+0700`, `.venv` cũ giữ nguyên.
- [x] **D2-02.2** Chạy từng quality gate bên dưới; lưu stdout/stderr và exit code riêng vào `artifacts/bgl/audit_draft2/`. Không dùng kết quả test lịch sử để đánh dấu pass hiện tại.
  Evidence 17/11/2026: `quality_gates.json` và `logs/` trong session trên; 27 configs hợp lệ, 29/29 tests, Ruff lint/format và mypy đều exit 0. Đã dùng `UV_PROJECT_ENVIRONMENT` trỏ môi trường mới và `uv run --no-sync` sau clean sync.

```powershell
uv sync --locked --extra dev --extra research
uv run adaptive-lad validate-configs
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

### 3.2. Data và experiment integrity

- [x] **D2-02.3** Tính lại SHA-256 BGL raw, processed events, templates; so với `data/metadata/dataset_registry/bgl.yaml`. Kiểm tra provenance, notice và split chronology; ghi mọi mismatch, chưa tự ghi đè registry.
  Evidence 17/11/2026: `dataset_checksums.json`, `dataset_vs_freeze.json`, `chronology.json`, `raw_parser_order.json`; cả 4 archive/raw/processed/template hashes khớp, raw chronology có 0 inversion, 475 windows và split đúng. Hex hoa/thường không phải mismatch; registry giữ nguyên.
- [x] **D2-02.4** Kiểm tra đầy đủ expected combinations của 120 primary, 72 validation và 44 sensitivity; đối chiếu 6 diagnostic runs và source/merge manifests. Phép đếm CSV ở mục 0.1 chưa thay thế bước này.
  Evidence 17/11/2026: `run_matrices.json`, `merge_lineage.json`, `run_artifact_audit.csv`, `diagnostics_recomputed.json`; đủ 236 expected combinations, source metrics/config/ground truth khớp, 6 diagnostics tính lại khớp primary seed 1101.
- [ ] **D2-02.5** Xác minh cùng stream hash và initial checkpoint giữa bốn methods trong mỗi scenario/seed/magnitude; kiểm tra config snapshots, source artifacts và merge lineage sau sửa `PYTHONHASHSEED`.
  Đã kiểm 17/11/2026: 59 groups có cùng stream/input-frame hash giữa 4 methods, resolved configs/lineage đạt. **Còn MISSING: historical initial checkpoints/hashes không được lưu**, không suy từ code deepcopy thành kiểm chứng lịch sử; subset tái dựng có provenance riêng. Xem [findings AUD-02–04](docs/audit_findings.md).
- [x] **D2-02.6** Audit parser fit/state, train/validation/test chronology, emergence pools và context construction; template pools/labels dùng bởi generator/evaluator không được rò rỉ vào policy hoặc sample selection.
  Evidence 17/11/2026: `raw_parser_order.json`, `chronological_splits.csv`, `emergence_pool_audit.csv`, `context_causality.json`; pools normal/disjoint/absent before fit boundary, context prefix không đổi khi append tương lai. Parser state lịch sử vẫn MISSING. Test refit thực tế dùng 0–189, đã ghi đính chính phương pháp.
- [x] **D2-02.7** Truy vết đường đi của `anomaly_label`, `drift_label`, valid adaptation intervals; xác nhận policy và adaptation buffer chỉ nhận dữ liệu/tín hiệu được phép ở thời điểm đó.
  Evidence 17/11/2026: `label_isolation.json`; policy feature payload và selection không có labels, counterfactual eval-label flip không đổi predictions/actions ở TF/tiny DeepLog. WARN: scorer/characterizer API vẫn nhận full frame có label columns, implementations hiện không đọc chúng; không claim API đã physically strip ở mọi boundary.
- [x] **D2-02.8** Audit `src/adaptive_lad/evaluation/metrics.py`: F1, FAR denominator, valid intervals, missed adaptations, censored AD, `None`/empty cases và post-update F1. Không đổi semantics primary âm thầm.
  Evidence 17/11/2026: `metric_edge_cases.json`, recomputed six diagnostics và `diagnostic_buffer_reconstruction.csv`. Đã ghi WARN skipped-empty-update được tính theo decision và multi-episode masks gộp; giữ nguyên V1, dùng [protocol xử lý](docs/audit_remediation_v1.md).
- [x] **D2-02.9** Kiểm tra đủ file audit script cần, gồm cả source reruns, original primary, sensitivity, diagnostics và merge manifest; chạy lệnh dưới đây, lưu log. Thiếu file phải ghi thiếu, khôi phục backup hoặc tái lập sang output mới.
  Evidence 17/11/2026: `logs/audit_final_results.stdout.log`, `logs/audit_final_results.stderr.log`, `quality_gates.json`; script đạt exit 0. Các gaps checkpoint/telemetry ngoài phạm vi script không bị đánh dấu pass theo kết quả này.

```powershell
uv run python scripts/audit_final_results.py
```

Script hiện tại kiểm tra một số invariants và lineage của primary/sensitivity; **không thay thế** audit 72 validation, pairing/checkpoint, leakage và tất cả metric edge cases.

- [x] **D2-02.10** Chạy reproduction subset ở các process có `PYTHONHASHSEED` khác nhau; chốt subset, numeric tolerance và tiêu chí deterministic trước chạy; so stream hashes, action windows và metrics. Lưu vào output mới.
  Evidence 17/11/2026: [protocol subset V1](docs/reproduction_subset_v1.md), `reproduction_execution.json`, `reproduction_comparison.json` và `reproduction/hashseed_{0,1234}/` trong audit session. **16/16 runs đạt**: S1/S3 × 4 methods × seed 1101 × 2 processes; same streams/initial fingerprints/actions/predictions, metrics khớp primary với `rtol=0`, `atol=1e-12`. Checkpoints mới được ghi rõ reconstructed, không phải historical weights.
- [x] **D2-02.11** Backup/checksum bốn figures và signal table hiện có trước khi chạy generator. `build_analysis.py` hiện ghi trực tiếp vào các đường dẫn chung bên dưới; lưu bản tái tạo và diff với baseline.
  Evidence 17/11/2026: `figures_before/`, `regenerated/`, `figure_regeneration.json`; chạy nguyên generator với output redirection trong process audit, cả 4 PNG khớp nguyên byte, signal table khớp; không ghi đè bản gốc.

```powershell
uv run python scripts/build_analysis.py
```

Outputs hiện tại: `reports/figures/{primary_f1,adaptation_tradeoff,drift_signals,sensitivity}.png` và `reports/tables/drift_signal_summary.csv`.

- [x] **D2-02.12** Đối chiếu bảng primary, summary và số trong analysis/final report/abstract với raw results; mọi con số truy vết được đến config/seed/artifact. Lập `reports/reproducibility_audit.md` với PASS/FAIL/MISSING cho từng kiểm tra và evidence.
  Evidence 17/11/2026: [reproducibility audit](reports/reproducibility_audit.md), `summary_recomputation.json`, `report_number_audit_v2.json`, `audited_primary_numbers.json`. Raw/summary khớp; narrative có rounding/method/guard findings, đã ghi [addendum có version](reports/analysis_audit_v1.md), không che lỗi bằng cách sửa primary.
- [x] **D2-02.13** Nếu có lỗi ảnh hưởng kết luận, ghi issue/error record và protocol sửa có version; giữ primary cũ cùng lý do thay thế, không âm thầm sửa số liệu hay claim.
  Evidence 17/11/2026: [findings register](docs/audit_findings.md), [remediation V1](docs/audit_remediation_v1.md), [analysis addendum V1](reports/analysis_audit_v1.md); đính chính rounding/method/guard interpretation bằng report riêng, không đổi primary/config/code/registry/figures.

**Trạng thái D2-02:** đã thực hiện 12/13 đầu việc; D2-02.5 còn mở phần historical checkpoint identity vì không có weights/hash gốc. Audit kết thúc với **AUDITED WITH LIMITATIONS**, không phải mọi evidence đều PASS. Parser-state/full historical telemetry gaps, API/metric warnings và đính chính narrative được ghi đầy đủ. Audit evidence đã backup tại E theo [verification](docs/d2_02_backup_verification.json).

**Hoàn tất toàn phase khi:** quality gates đạt trong môi trường sạch, artifacts/evidence cần thiết đủ và nhất quán, lỗi ảnh hưởng kết luận được xử lý có truy vết; không tick historical verification khi thiếu dữ liệu. Lưu logs/inventory trong backup vì `artifacts/` bị Git bỏ qua.

## 4. D2-03 — Phân tích thống kê và trả lời RQ (P0)

- [x] **D2-03.1** Tạo `scripts/build_statistical_analysis.py` đọc primary đã audit; xuất `reports/tables/per_seed_results.csv` gồm scenario, method, seed, magnitude, F1, AD, missed count, FAR, false-action count, update count và artifact reference.
  Evidence 18/11/2026: [script](scripts/build_statistical_analysis.py), [per-seed CSV](reports/tables/per_seed_results.csv), 120 rows với source metrics/ground-truth paths/hashes và AD status. Session `artifacts/bgl/statistics_draft2/20261118T004314+0700/` lưu command, input/output/script/protocol hashes.
- [x] **D2-03.2** Báo cáo mean, sample SD, n và min/max hoặc uncertainty theo từng scenario/method; giữ null semantics, không biến N/A thành 0.
  Evidence 18/11/2026: [scenario-method summary](reports/tables/scenario_method_summary.csv), 24 groups; mỗi metric có n/mean/sample SD (`ddof=1`)/min/max, controls và metrics không áp dụng giữ N/A.
- [x] **D2-03.3** Xuất `reports/tables/paired_effects.csv`: `proposed - static/periodic/naive` trên cùng stream/seed cho F1, FAR, update count; chỉ so AD khi có ý nghĩa và nêu rõ censoring/missed cases.
  Evidence 18/11/2026: [paired effects](reports/tables/paired_effects.csv), [paired summary](reports/tables/paired_effect_summary.csv). 90 paired seed contrasts × 7 metrics = 630 records, 550 eligible; vẫn n=5 mỗi scenario/comparator, không phải 630 independent samples. Seed/stream pairing được kiểm, exclusions ghi rõ.
- [x] **D2-03.4** Báo cáo AD cùng missed adaptations và horizon; AD đã gán censored horizon không phải observed delay thành công. S5/S6 không có drift: AD là N/A.
  Evidence 18/11/2026: per-seed `ad_v1_stored`, `ad_observed`, `ad_status`, `censor_horizon_windows`, detected/missed counts. 20 static drift runs right-censored; 40 controls not-applicable; không tính paired observed AD với static.
- [x] **D2-03.5** Nêu FAR = false actions / số evaluation windows ngoài valid adaptation intervals; ghi denominator và false-action count. Báo thêm updates vì update thừa trong valid interval có thể không làm FAR tăng.
  Evidence 18/11/2026: FAR numerator/denominator được đối chiếu từng run; invalid windows S1–S6 lần lượt 64/44/64/54/70/70. Bảng report cùng update-count figure; sensitivity S2 magnitude .40 vẫn FAR 0 dù 2 requests được ghi rõ là n=1 diagnostic.
- [x] **D2-03.6** Nếu bootstrap: lấy mẫu theo paired seeds trong từng scenario, ghi procedure/seed và n = 5; xem khoảng bất định là thăm dò. Không coi các windows/scenarios là mẫu độc lập để tăng n giả tạo.
  Evidence 18/11/2026: [protocol V1](docs/statistical_analysis_protocol_v1.md); exhaustive paired-seed bootstrap 5^5 = 3.125 resamples, percentile 95% `inverted_cdf`. Không Monte Carlo RNG nên không có random seed; intervals exploratory, không p-values/pooling windows/scenarios.
- [x] **D2-03.7** So overall F1, post-update F1 và F1 trên common fixed post-drift interval; chốt interval chung trước phân tích để tránh so các khoảng khác nhau giữa policies.
  Evidence 18/11/2026: protocol chốt S1/S2 221–259, S3 201–259, S4 206–259 trước tính effects; sử dụng stored `f1_post_drift`. [Coverage CSV](reports/tables/common_interval_validation.csv) ghi 10/80 drift runs tính lại được từ detailed diagnostics/verified reproduction; 70 dùng raw metric đã audit, không giả có historical predictions. Post-update F1 policy-specific không dùng làm aligned paired effect.
- [x] **D2-03.8** Tạo paired-effect plots, F1–AD–FAR trade-off và update counts; caption có n, đơn vị và ý nghĩa error bars.
  Evidence 18/11/2026: 4 figures `reports/figures/statistics_{paired_f1,tradeoff,update_counts,common_interval}.{png,pdf}` đã xem trực quan; bootstrap CI và sample SD có caption riêng, static triangle là censor horizon, controls không bị vẽ tại AD=0.
- [x] **D2-03.9** Viết `reports/statistical_analysis.md`: mỗi RQ có evidence → answer → limitation; báo cả latency bất lợi, emergence F1 thấp và sensitivity double-update. Dùng “zero observed FAR trong protocol”.
  Evidence 18/11/2026: [statistical analysis](reports/statistical_analysis.md), [9 meaningful tests mới](tests/test_statistical_analysis.py); full suite 38/38 và quality gates đạt. Mọi kết quả giữ scope n=5, outcome statistics không thay ablation/stress hoặc xác minh historical checkpoint.

**Trạng thái D2-03:** hoàn tất **9/9 đầu việc**. Session `20261118T004314+0700`, tables/PNG/PDF, source script/tests/template và logs được backup sang E theo [verification](docs/d2_03_backup_verification.json). D2-02.5 còn mở; primary V1, dữ liệu và figures Draft 1 được bảo toàn.

**Hoàn tất khi:** tables/figures tái tạo được từ raw results, đúng pairing, phân biệt N/A/censored/success và không đưa ra claim thống kê vượt quá 5 seeds.

## 5. D2-04 — Ablation study (P0)

### 5.1. Điểm cần kiểm chứng từ code

Trong `ProposedDriftAwarePolicy.decide()`, trigger yêu cầu `persistence >= minimum_persistence`, còn `transient_guard` yêu cầu `persistence < minimum_persistence`. Vì vậy guard không thể chặn thêm một action vốn đủ điều kiện adapt trong V1. D2-04 đã kiểm chứng A0/A3 trên 2.100 windows/30 pairs; xem [ablation study](reports/ablation_study.md).

`reports/analysis.md` phần RQ2 và `reports/final_report.md` trước đây gán đóng góp cho “persistence và transient guard”. Đã sửa diễn giải theo evidence, có dated notice và pre-revision copies trong session provenance; artifacts primary V1 giữ nguyên.

| Variant | Thay đổi so với A0 | Điều cần kiểm tra |
|---|---|---|
| A0 | Full proposed V1 | Reference |
| A1 | Bỏ persistence gate | FAR/AD/F1 và tương tác với guard còn lại |
| A2 | Bỏ new-template signal theo phạm vi được định nghĩa | Đóng góp vào emergence |
| A3 | Bỏ transient guard | Kỳ vọng cùng trigger/action sequence với A0 |
| A4 | Bỏ hysteresis/rearm, giữ cooldown | Repeated updates |
| A5 | Bỏ recurrence filter, giữ các selection gates khác | Contamination và detection quality |

- [x] **D2-04.1** Viết `docs/ablation_protocol.md` trước chạy: hypotheses, variants, seeds, scenarios, metrics, detector/checkpoint, output paths, scope và loại phân tích.
    Evidence 18/11/2026: `docs/ablation_protocol.md` được seal trước validation/test; worker manifests lưu hashes. Full scope exploratory 180 combinations, không tái sử dụng historical A0.
- [x] **D2-04.2** Chốt A1 bỏ riêng persistence gate hay cả các phụ thuộc; guard còn lại có thể tiếp tục chặn một số trường hợp. Nếu chạy A1+A3, ghi riêng là exploratory factorial diagnostic.
    Evidence 18/11/2026: A1 chỉ tắt persistence trigger gate, minimum_persistence=6 vẫn dùng ở guard/recent-emergence; không chạy A1+A3 factorial.
- [x] **D2-04.3** Chốt A2 là policy-level ablation hay loại tín hiệu toàn pipeline; nếu chỉ bỏ nhánh OR mà new-template rate vẫn vào magnitude/persistence/recent-emergence thì nêu đúng giới hạn.
    Evidence 18/11/2026: A2 là policy-level structural OR ablation; NTR vẫn ở magnitude/persistence/recent bookkeeping. Scope ghi trong protocol/config/tests.
- [x] **D2-04.4** Tạo `configs/experiments/ablation_v1.yaml` và config variants riêng. A4 giữ cooldown; A5 chỉ đổi recurrence selection, không dùng evaluation labels để chọn mẫu.
    Evidence 18/11/2026: `configs/experiments/ablation_v1.yaml` và 6 files `configs/policy/ablation_v1/`; A4 cooldown=10, A5 chỉ bỏ recurrent high-score eligibility; labels chỉ join sau selection cho offline audit.
- [x] **D2-04.5** Kiểm tra config diff và code path: mỗi variant chỉ khác thành phần đã công bố; cùng detector, checkpoint, stream, seed và update operator.
    Evidence 18/11/2026: `tests/test_ablation.py` kiểm one-component flags; 30 groups cùng stream/checkpoint fingerprints; A0 khớp primary metrics/stream cả 30; shared execution được kiểm với sequential TF/tiny-DeepLog.
- [x] **D2-04.6** Viết unit/regression tests cho variants; đặc biệt A0/A3 phải cùng quyết định và state transitions ảnh hưởng trigger. Diagnostic reason strings có thể khác; không yêu cầu mọi telemetry giống byte-for-byte.
    Evidence 18/11/2026: 47 tests toàn suite đạt; A0/A3 edge-case regression + 2.100 full-test windows cùng relevant state/decisions, saved actions/predictions bằng nhau; reason strings không là equality gate.
- [x] **D2-04.7** Chạy smoke trên demo/validation, sau đó chạy extension protocol đã chốt trên paired seeds; lưu raw results, manifests, action logs và config snapshots.
    Evidence 18/11/2026: Validation S1/S3/S5 seed101 đủ 18 runs; test đủ 180/180, 6×6×5. Session `artifacts/bgl/ablation_v1/20261118T112556+0700/` có checkpoints, manifests, predictions/features/actions và logs.
- [x] **D2-04.8** Phân tích F1/AD/FAR, missed adaptations, update counts, contamination và runtime; ghi cả kết quả không hỗ trợ giả thuyết. Không chọn variant tốt nhất trên test để thay primary V1.
    Evidence 18/11/2026: 5 CSV, 3 figures PNG/PDF và `reports/ablation_study.md`; paired effects n=5, observed/censored AD, successful/skipped requests, offline contamination và shared-runtime ledger; không retune V1.
- [x] **D2-04.9** Viết `reports/ablation_study.md`; cập nhật diễn giải cơ chế trong analysis/final report/luận văn, gắn với evidence A0/A3 và ghi provenance của thay đổi.
    Evidence 18/11/2026: `reports/ablation_study.md`, dated corrections trong analysis/final report và `provenance/narrative_revisions.json`; bản cũ được giữ. Repo chưa có full thesis draft riêng: D2-07 tiếp nhận đính chính này. Backup E và SHA-256 readback xem `docs/d2_04_backup_verification.json`.

**Scope đầy đủ đề xuất:** 6 variants × 6 scenarios × 5 seeds = 180 combinations. Chỉ tái sử dụng 30 A0 primary runs nếu protocol/checkpoint/stream giống hệt; khi đó cần 150 runs mới. **Scope rút gọn:** A0/A1/A3 trên S1–S6 và A5 trên S3–S5; ghi đúng số seeds/runs thực chạy. Các seeds đã dùng để phát hiện vấn đề không phải independent confirmation.

**Hoàn tất khi:** có protocol, kiểm tra tính cô lập variants, artifacts và báo cáo giải thích persistence/guard bằng evidence; mọi phần chưa chạy vẫn ghi rõ.

**Trạng thái D2-04:** hoàn tất **9/9 đầu việc**, full scope 180/180 test + 18 validation runs. [Báo cáo](reports/ablation_study.md), [backup verification](docs/d2_04_backup_verification.json). A0/A3 equivalence được xác minh; các null effects và trade-offs được báo theo từng intervention. D2-02.5 và D2-05/D2-06 còn mở. Backup E cùng máy, không phải off-machine/cloud.

## 6. D2-05 — Stress testing và robustness (P0)

S5 dài 5 windows, thấp hơn minimum persistence 6. D2-05 minimum đã kiểm burst 10/20 windows: proposed có false requests ở 3/3 seeds S7 và 3/3 seeds S8. Xem [stress testing](reports/stress_testing.md) cho buffer contamination và recovery. Không suy rộng thành guarantee cho mọi anomaly duration/composition.

| Scenario mới | Thiết kế đề xuất | Ground truth adaptation | Thứ tự |
|---|---|---|---|
| S7 | Anomaly burst 10 windows | Không adapt | Bắt buộc trước |
| S8 | Anomaly burst 20 windows | Không adapt | Bắt buộc trước |
| S11 | Benign emergence tạm thời rồi trở về regime cũ | Không adapt theo mục tiêu persistent regime đã chốt | Sau S7/S8 |
| S9 | Nhiều persistent drift episodes, có stable gap | Adapt trong valid interval từng episode | Mở rộng |
| S10 | Persistent benign drift đồng thời anomaly burst | Adapt có chọn lọc, audit contamination | Mở rộng |

- [x] **D2-05.1** Viết `docs/stress_test_protocol.md`; chốt duration, magnitude, composition, seeds, checkpoint, valid intervals và horizon đủ pre-event/event/recovery trước chạy.
    Evidence 18/11/2026: Protocol `docs/stress_test_protocol.md` seal trước smoke/test: negative targets, durations 10/20, magnitude .25, 3 seeds, controls S5/S6, common recovery 240–259, resource cap 2 workers; exploratory.
- [x] **D2-05.2** Tạo `configs/scenarios/bgl_stress_v1/` và `configs/experiments/stress_v1.yaml`; xác định negative controls và tách ground truth adaptation khỏi anomaly labels.
    Evidence 18/11/2026: `configs/experiments/stress_v1.yaml`, `stress_checkpoints_v1.json` và 4 case configs test/validation trong `configs/scenarios/bgl_stress_v1/`. S7/S8 không có true adaptation episodes; labels không định nghĩa valid target.
- [x] **D2-05.3** Với S11: chốt durations quanh/vượt threshold, giả định chi phí update và lý do “không adapt” là mục tiêu; không gán ground truth theo kết quả policy quan sát được.
    Evidence 18/11/2026: Protocol mục 6 có S11 design handoff durations 5/6/10, positive update-cost assumption và persistent-regime no-adapt objective đặt trước. Chưa tạo generator hoặc chạy S11; không coi design handoff là kết quả.
- [ ] **D2-05.4** Với S9/S10 nếu triển khai: lưu episode-level delay/miss/update và post-update F1 giới hạn theo episode. Metrics hiện tại gộp phase/post-update masks nên cần diagnostics riêng có version.
    Trạng thái 18/11/2026: Chưa triển khai S9/S10; không dùng V1 phase masks cho multi-episode claim.
- [x] **D2-05.5** Kiểm tra generator deterministic, stream/checkpoint pairing, manifests và không leakage; policy không nhận ground truth.
    Evidence 18/11/2026: 54 tests qua, gồm cross-process hash-seed determinism, common prefix/return-to-backbone, original-runner equivalence và label flip TF/tiny-DeepLog; 12 groups cùng checkpoint/stream, 24 S5/S6 method controls khớp primary. Candidate eligibility và offline label joins tính lại từ saved artifacts.
- [x] **D2-05.6** Chạy S7/S8 với cả static, periodic, naive và proposed trên cùng streams; scope tối thiểu đề xuất 1–3 paired seeds tùy compute, ghi exploratory khi số seed ít.
    Evidence 18/11/2026: Đủ 24 mandatory S7/S8 executions (2×4×3), thêm 24 controls S5/S6 = 48 test, 12 validation smoke. Session `artifacts/bgl/stress_v1/20261118T131854+0700/`; checkpoints D2-04 được pin hashes/restore, không gọi là historical originals.
- [ ] **D2-05.7** Nếu đủ tài nguyên, chạy S11 rồi S9/S10; sensitivity duration 5/6/7 và strong gradual drift rearm là phần mở rộng, không trì hoãn scope tối thiểu.
    Trạng thái 18/11/2026: Deferred trong resource budget minimum: S9/S10/S11 và duration5/6/7/strong-gradual-rearm sensitivity chưa chạy.
- [x] **D2-05.8** Thu false adaptation windows, FAR/false-action count, update counts, delay/miss, contamination và recovery curves; lưu `artifacts/bgl/stress_v1/` và `reports/stress_testing.md` với failure-mode table.
    Evidence 18/11/2026: `reports/stress_testing.md`, 6 CSV + 3 figures PNG/PDF, per-seed failure modes/candidate audits/recovery curves/runtime; negative-target AD=N/A, false-request latency đặt tên riêng. Backup E đọc lại SHA-256 xem `docs/d2_05_backup_verification.json`.
- [ ] **D2-05.9** Nếu redesign policy sau stress, đặt V2 riêng, tune trên validation và chốt holdout mới trước đánh giá. Giữ kết quả V1, không gọi kết quả đã tune trên test là held-out V1.
    Trạng thái 18/11/2026: Điều kiện chưa phát sinh: không redesign/tune policy V2; giữ nguyên V1 và quy tắc validation/unseen holdout cho tương lai.

**Scope đầy đủ đề xuất:** 5 scenarios × 4 policies × 5 seeds = 100 combinations. **Hoàn tất scope tối thiểu khi:** S7/S8 đã chạy đủ matrix đã chốt, có audit/action evidence và báo cáo cả thất bại; S9–S11 chưa chạy phải ghi rõ.

**Trạng thái D2-05:** hoàn tất **scope tối thiểu** đã chốt, 48/48 test + 12/12 validation; **6/9 checklist items** đóng (bao gồm S11 design handoff, chưa chạy S11). D2-05.4/.7 còn deferred; .9 là điều kiện V2 chưa phát sinh. [Stress report](reports/stress_testing.md), [backup verification](docs/d2_05_backup_verification.json). Không đánh dấu full robustness matrix hoặc S9–S11 đã xong.

## 7. D2-06 — Emergence và contamination audit (P1)

- [x] **D2-06.1** Lập confusion matrix, precision/recall, FP/FN theo phase/template trên S3/S4 và controls phù hợp; tách lỗi trigger khỏi detector/update operator.
    Evidence 18/11/2026: 47 source runs; phase/template/origin confusion metrics, positive support/N/A, aligned intervals và known/OOV FP split trong `reports/emergence_failure_analysis.md`. Không gộp templates/windows thành independent n.
- [x] **D2-06.2** Kiểm tra OOV/vocabulary expansion, sequence/context construction, top-k và checkpoint trước/sau update. Chưa coi nguyên nhân emergence F1 thấp là kết luận đã chứng minh.
    Evidence 18/11/2026: 26 replay executions khớp V1 source; 22 actual updates có before/after weights/vocab/replay, copied-prefix checks, actual top-k/OOV/context diagnostics và 44 online inference anchors. Gap checkpoint lịch sử vẫn mở.
- [x] **D2-06.3** Audit buffer: selected/rejected counts, recurrent templates, score gates, true anomaly contamination. Chỉ dùng nhãn trong phân tích offline sau selection; định nghĩa denominator và trường hợp selected buffer rỗng.
    Evidence 18/11/2026: `reports/tables/contamination_audit.csv`, candidate selection routes, observed/selected/rejected/incoming/pool/sampled/replay labels join offline; S5 no-update N/A. First-action A5 reconstruction khớp source; không gọi nó là measured A5 weights.
- [x] **D2-06.4** Mở rộng nhiều seeds trên S3/S4/S5; thêm S7/S8/S10 nếu artifacts có sẵn. Ghi scope thực chạy thay vì suy từ diagnostic seed 1101.
    Evidence 18/11/2026: S3/S4/S5 đủ 5 seeds; thêm S7/S8 đủ 3 seeds từ stress và replay. S10 chưa có artifacts/chưa chạy; scope và n được ghi rõ trong protocol/report.
- [x] **D2-06.5** Ghi số events thực dùng update, replay, epochs, runtime và update count; nếu dùng oracle timing thì gắn nhãn diagnostic, không xem là deployable baseline.
    Evidence 18/11/2026: Exact sampled target UIDs/context arrays, incoming/replay tail 20.000, pool/targets 40.000 và 5 epochs được kiểm trực tiếp; runtime có instrumentation overhead. Không có oracle timing hoặc thử operator mới.
- [x] **D2-06.6** Xuất `reports/tables/contamination_audit.csv` và `reports/emergence_failure_analysis.md`; mọi thử operator/epochs/threshold mới phải có protocol riêng, không tối ưu theo primary test.
    Evidence 18/11/2026: Report, required contamination CSV, các bảng/PNG/PDF/source/tests/manifests và logs được backup E với SHA-256 readback; xem `docs/d2_06_backup_verification.json`. V1/primary và D2-04/05 artifacts giữ nguyên, không tune theo test.

**Hoàn tất khi:** có evidence theo seed về FP/FN và buffer; kết luận nguyên nhân được phân biệt với giả thuyết. Nếu phải rút scope, ghi phần thiếu như limitation.

**Trạng thái D2-06:** hoàn tất **6/6 đầu việc**. 26 new test + 4 validation executions; 47 analysis sources, 22 update traces, 44 checkpoint anchor checks. [Report](reports/emergence_failure_analysis.md), [backup verification](docs/d2_06_backup_verification.json). S10 và operator/V2 experiments chưa chạy; historical gaps và causal questions chưa isolate được ghi rõ.

## 8. D2-07 — Literature và luận văn (P0, làm song song)

### 8.1. Literature và claim

- [x] **D2-07.1** Kiểm tra metadata, DOI/venue/năm và cập nhật related work đến ngày chốt; lưu ngày tìm kiếm và nguồn gốc. Đối chiếu DeepLog, LogOnline, OMLog, IDLLog và các phương pháp gần nhất.
- [x] **D2-07.2** Cập nhật literature matrix: detector, drift signal, trigger, update strategy, datasets, negative controls, AD/FAR; làm rõ đóng góp decision layer và giới hạn detector family.
- [x] **D2-07.3** Soát thuật ngữ observable log-distribution drift và thay đổi `P(Y|X)`; bỏ claim first/SOTA, “never false-adapt” hoặc “guard có đóng góp độc lập” khi chưa có evidence.

**Evidence 08/12/2026 — D2-07.1–07.3:** hoàn tất lượt cập nhật có mục tiêu: audit 19 mục cũ + 5 bổ sung (23 DOI registry matches, 1 arXiv-only preprint), không phải systematic review/24 full-text reviews. [Metadata audit](literature/metadata_audit_2026-12-08.md), [matrix mới](literature/literature_matrix_draft2_2026-12-08.md), [positioning](literature/research_gap_draft2_2026-12-08.md), [claim audit](docs/thesis_claim_audit_2026-12-08.md), [nguồn/ngày/phạm vi đọc](artifacts/draft2/07/literature_2026-12-08/search_log.json). Đính chính DOI ICSE 2022; OMLog journal 2025; bổ sung DA-MLAD và preprint LogCDM. Citation exception năm issue của Lu review và các trường NR được giữ rõ, không suy absence. Thay claim rộng bằng bằng chứng controlled về lợi ích/độ trễ/false updates và giới hạn baseline/operator. Tài liệu lịch sử giữ nguyên; không fit/scoring, mở holdout hoặc tự xác nhận thêm scope GVHD. [Backup/verification](docs/d2_07_literature_backup.json).

### 8.2. Nội dung luận văn

- [ ] **D2-07.4** Chốt mẫu trường, cấu trúc chương, style trích dẫn, ngôn ngữ và lịch nộp/bảo vệ với GVHD; dùng `reports/final_report.md` làm nền, không coi là bản luận văn đã hoàn thiện.
- [x] **D2-07.5** Chương 3 — Methodology: parser, detector, sequence-to-event alignment, vocabulary, signals, thresholds, reference rebase, policy/action space, buffer/recurrence, F1/AD/FAR và update cost.
- [x] **D2-07.6** Chương 4 — Experimental Design: chronology, stationary replay, S1–S6, validation/test, seeds/pairing/freeze; bổ sung ablation/stress scope thực chạy và phân loại exploratory.
- [x] **D2-07.7** Chương 5 — Results & Discussion: từng RQ có evidence → answer → limitation; cập nhật thống kê, ablation, stress và safety–latency trade-off sau audit.
- [x] **D2-07.8** Chương 1 — Introduction: motivation, gap, mục tiêu/RQ, đóng góp và phạm vi khớp đề cương và bằng chứng cuối.
- [x] **D2-07.9** Chương 2 — Related Work: tổng hợp từ literature matrix đã kiểm tra, so sánh trực tiếp công trình gần nhất.
- [x] **D2-07.10** Chương 6 — Threats to Validity: BGL/HPC, một parser/detector family, controlled replay, 5 seeds, anomaly duration, emergence, AD theo count-window, threshold transfer và FAR limitations.
- [x] **D2-07.11** Chương 7 — Conclusion/Future Work và abstract: số liệu khớp bảng cuối; không biến thử nghiệm chưa chạy thành đóng góp đã hoàn tất.
- [ ] **D2-07.12** Phụ lục: environment, configs, per-seed tables, manifests, audit và reproduction commands; hình/bảng có caption, units, n và nguồn dữ liệu; citation/thuật ngữ nhất quán.
    Tiến độ09/12/2026: đã lưu phụ lục A–G/7 bảng, đầy đủ120 primary per-seed values,19 working references và11 citation-key additions vào Google Docs; 2 hình primary/stress có PNG/PDF local. Chưa tick toàn mục vì Insert Image/Chart trong anonymous editor disabled, hai hình chưa nhúng; final citation fields/style/layout/cross-references chờ mẫu trường. [Consistency review](docs/thesis_draft2/10_consistency_review_2026-12-09.md), [publication](docs/thesis_draft2/google_docs_appendices_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_appendices_backup.json).
- [ ] **D2-07.13** Gửi draft cùng danh sách câu hỏi cho GVHD; ghi feedback, giải quyết từng mục và lưu phiên bản được dùng để nộp.
    Chuẩn bị09/12/2026: [email nháp](docs/thesis_draft2/advisor_email_draft_2026-12-09.txt) và [brief trao đổi](docs/thesis_draft2/advisor_review_brief_2026-12-09.txt) có link bản thảo, kết quả positive/negative, đề xuất scope và4 nhóm câu hỏi nối GV-01–GV-08. [Dispatch status](docs/thesis_draft2/advisor_review_dispatch_2026-12-09.json): chưa gửi email/chưa có feedback mới, không suy acceptance. D2-07.13 vẫn mở.

**Evidence 08/12/2026 — khung luận văn và Methodology:** [Khung 7 chương](docs/thesis_draft2/00_structure_and_requirements.md), [requirements](docs/thesis_draft2/requirements.json), [Chương 3](docs/thesis_draft2/03_methodology.md). Người nghiên cứu trả lời mẫu/ngôn ngữ/lịch **“chưa chốt á”**; D2-07.4 còn mở, tiếng Việt chỉ là ngôn ngữ làm việc. D2-07.5 hoàn tất **bản nháp nội dung**: có sơ đồ, ký hiệu, cấu hình primary, information boundaries, policy/buffer/update/rebase và metric semantics; chưa phải bản nộp đã định dạng/duyệt. Đã phân biệt primary reference 1 window với characterizer capacity 5, binary anomaly evidence với NLL, request với successful update và recurrence cho mọi template. Không sửa scientific artifacts hoặc mở chạy mới. [Verification/backup](docs/d2_07_thesis_methodology_backup.json).

**Evidence 09/12/2026 — Experimental Design và Google Docs:** D2-07.6 hoàn tất bản nháp nội dung [Chương 4](docs/thesis_draft2/04_experimental_design.md). Theo chỉ định mới, bản biên tập Chương 3–4 đã viết tại [Draff 3](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit), có headings, bảng và 2 sơ đồ native dạng bảng. UI copy/readback 25.520 ký tự, đủ 10+11 mục và 12 anchors; save indicator “Đã lưu vào Drive”. Không claim PNG đã chèn: menu Image của anonymous editor disabled, các PNG lưu local để dùng sau. [Đích và trạng thái xuất bản](docs/thesis_draft2/google_docs_destination.json), [verification/backup](docs/d2_07_thesis_design_backup.json). D2-07.4/07.7–07.13 còn mở; không fit/score hoặc mở holdout.

**Evidence 09/12/2026 — Results & Discussion:** D2-07.7 hoàn tất bản nháp nội dung [Chương 5](docs/thesis_draft2/05_results_and_discussion.md), bản biên tập đã lưu trong cùng [Google Docs](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit). Có 12 mục/7 bảng: per-seed uncertainty, paired effects, timing/FAR exposure, ablation/null effects, duration stress, emergence diagnostics, external, V2/V2R no-adoption và A–E. Readback toàn văn 41.471 ký tự; nội dung trước giữ nguyên trừ cập nhật đúng một dòng trạng thái; 11 numeric/scope anchors đạt. [Publication record](docs/thesis_draft2/google_docs_results_publication_2026-12-09.json), [backup/verification](docs/d2_07_thesis_results_backup.json). Không model fit/evaluation/holdout mới; 07.4 và các chương/feedback còn lại vẫn mở.

**Evidence 09/12/2026 — Introduction:** D2-07.8 hoàn tất bản nháp nội dung [Chương 1](docs/thesis_draft2/01_introduction.md); bản biên tập đã chèn trước Chương 3 trong cùng Google Docs. Có 8 mục, giữ đúng nguyên văn 3 RQ + H1/H2, định vị theo literature và kết quả có điều kiện. Readback toàn văn 51.406 ký tự; riêng Introduction 9.903; các chương trước giữ nguyên trừ 2 dòng trạng thái và 1 clause ở preface. Đã sửa lỗi inherited heading style, kiểm body/outline và save indicator. [Publication](docs/thesis_draft2/google_docs_introduction_publication_2026-12-09.json), [backup/verification](docs/d2_07_thesis_introduction_backup.json). 07.4 và 07.9–07.13 còn mở; không có thêm thí nghiệm/holdout access.

**Evidence 09/12/2026 — Background & Related Work:** D2-07.9 hoàn tất bản nháp nội dung [Chương 2](docs/thesis_draft2/02_background_related_work.md); bản biên tập đã chèn giữa Chương 1 và 3 trong Google Docs. Có 10 mục/3 bảng, các khái niệm parsing/coverage/drift, ADWIN và đối chiếu LogOnline/OMLog/IDLLog/DA-MLAD; LogCDM ghi đúng preprint/labeled fusion. NR không suy absence, không xếp hạng paper F1 khác protocol. Readback 62.845 ký tự, Chapter 2 riêng 11.487; 12 anchors đạt, body trước giữ nguyên ngoài 3 status/version edits. [Publication](docs/thesis_draft2/google_docs_related_work_publication_2026-12-09.json), [backup/verification](docs/d2_07_thesis_related_work_backup.json). Chương 1–5 có content drafts; D2-07.4/07.10–07.13 còn mở tại thời điểm này; không thí nghiệm/holdout access mới.

**Evidence 09/12/2026 — Threats to Validity:** D2-07.10 hoàn tất bản nháp nội dung [Chương 6](docs/thesis_draft2/06_threats_to_validity.md), bản biên tập đã lưu sau Chương 5 trong Google Docs. Có 10 mục/3 bảng về construct/internal/measurement/statistical/external/implementation validity, causal attribution của update và validation reuse; nối từng giới hạn với RQ/H1/H2. Readback 77.223 ký tự, Chương 6 riêng 14.382; 12 scope anchors đạt, Chương 1–5 giữ nguyên ngoài 3 status/version edits. Native headings/body/table đã kiểm trực quan, observed save “Đã lưu vào Drive”. [Publication](docs/thesis_draft2/google_docs_threats_publication_2026-12-09.json), [backup/verification E](docs/d2_07_thesis_threats_backup.json). D2-02.5, S9–S11, V2-06 và off-machine backup vẫn mở; không có experiment/holdout access mới. Đây là content draft, chưa là full-thesis acceptance.

**Evidence 09/12/2026 — Conclusion & Abstract:** D2-07.11 hoàn tất bản nháp nội dung [Chương 7](docs/thesis_draft2/07_conclusion_and_future_work.md) và [tóm tắt/abstract](docs/thesis_draft2/00_abstract.md). Google Docs đã có Chapter 7 sau Chapter 6 (6 mục/2 bảng) và tóm tắt Việt/English trước Chapter 1; formal submission language vẫn chưa chốt. Readback 91.112 ký tự: Chapter 7 riêng 9.700, abstract block 4.130. 12 chapter anchors và 8 abstract numeric anchors đạt; sáu chương trước giữ nguyên ngoài 4 status edits. H1/H2/body/native table kiểm trực quan, observed save “Đã lưu vào Drive”. [Publication](docs/thesis_draft2/google_docs_conclusion_publication_2026-12-09.json), [backup/verification E](docs/d2_07_thesis_conclusion_backup.json). H1 giữ scope controlled BGL, H2 chỉ conditional; S7/S8 failures và baseline/operator chưa eligible được giữ. Future work không tính là experiment đã chạy; không mở holdout/fit/evaluation mới. D2-07.4/07.12/07.13 còn mở.

**Hoàn tất khi:** full draft đúng mẫu, RQ/claims khớp evidence và scope được duyệt, feedback quan trọng đã xử lý.

## 9. D2-08 — External validation (P2, có điều kiện)

- [ ] **D2-08.1** Kiểm tra đề cương trước khi quyết định có làm dataset thứ hai; nâng P0 nếu bắt buộc. Nếu không làm, ghi lý do/scope và external-validity limitation sau thống nhất với GVHD.
- [x] **D2-08.2** Nếu triển khai, chọn dataset phù hợp dữ liệu/nhãn/compute: Thunderbird là ứng viên; HDFS cần xử lý khác biệt session/label granularity. Kiểm tra nguồn, điều kiện sử dụng, checksum, chronology và windowing.
    Evidence 19/11/2026: người nghiên cứu chọn Thunderbird; full archive Loghub v8 MD5 verified, SHA-256 và license notice lưu cùng dataset registry. Chuẩn hóa đúng 2.000.000 dòng đầu, 982 templates, 6.590 alerts; train/validation/test theo count windows 10.000, không đổi đoạn theo model score. HDFS/GV-02 vẫn mở.
- [x] **D2-08.3** Chốt frozen transfer hay domain-specific validation, protocol, subset scenarios, seeds và output path riêng trước chạy. Tune theo domain thì không gọi là zero-shot threshold transfer.
    Evidence 19/11/2026: `docs/thunderbird_pilot_protocol_v1.md`, `configs/experiments/thunderbird_pilot_v1.yaml` chốt trước fit; 4 methods × 3 paired seeds, DeepLog refit trên normal train, V1 settings giữ nguyên. Pilot dùng natural chronology; AD/FAR và false-update counts N/A vì không có adaptation GT. Output riêng `artifacts/thunderbird/pilot_v1/`; chưa chạy controlled emergence/long-anomaly scenarios trên Thunderbird.
- [x] **D2-08.4** Chạy evaluation và viết report riêng, gồm cả thất bại và khác biệt domain; không suy “detector-agnostic đã được chứng minh rộng” từ một detector family.
    Evidence 19/11/2026: `reports/thunderbird_pilot_v1.md`, raw/summary/coverage CSVs; đủ 12 runs trên cùng 1.200.000 test events/6.590 alerts, 15 initial/final checkpoint restore checks và independent metric/contamination recount. F1 mean static .025096, periodic .020106, naive .004036, proposed .018666; proposed 1 update/seed, recall 1.0 nhưng FP cao hơn static ở cả 3 seeds. Không tune theo test. 65 tests/Ruff/mypy/YAML pass; verification tại `artifacts/thunderbird/pilot_v1/verification.json`.
    Bổ sung HDFS 19/11/2026: `docs/hdfs_baseline_protocol_v1.md`, `configs/experiments/hdfs_baseline_v1.yaml`, `reports/hdfs_baseline_v1.md`; full source MD5/SHA-256 verified, Drain3 causal 47 templates. Loại 151.372 blocks (26,32%) vượt temporal boundaries, xác minh disjoint block IDs/source lines. Fit 3.327 normal train blocks/64.378 targets; đủ 3 static seeds, 6 val/test event ledgers independently recounted và 3 checkpoint restores. Mean block-F1 validation .674311, test .402602; test precision .266891, recall .847982. 70 tests/Ruff/mypy (33 files)/42 YAML pass. Chưa tune, chưa chạy 4 adaptation policies hay AD/FAR; ảnh hưởng lifetime selection/OOV/prefix/seed được công khai.

**Hoàn tất khi:** có kết quả theo protocol đã chốt, hoặc quyết định không triển khai được ghi rõ cùng limitation và xác nhận scope cần thiết.

**Trạng thái D2-08:** hoàn tất **3/4 technical items theo phạm vi pilot/baseline**; D2-08.1/GV-02 và xác nhận HDFS deliverable vẫn mở. Thunderbird chỉ là policy transfer trong cùng HPC family trên một file-prefix; train/validation không có alerts, toàn bộ test alerts ban đầu OOV. HDFS đã bổ sung block-level static baseline ở hệ thống lưu trữ phân tán, chưa phải kết quả chuyển giao chính sách thích nghi. Không so trực tiếp HDFS block-F1 với BGL/Thunderbird event-F1. AD/FAR N/A; chưa có controlled emergence/long-anomaly results trên Thunderbird hoặc HDFS.

## 10. D2-09 — Release, bàn giao và bảo vệ (P0)

- [ ] **D2-09.1** Sau khi thay đổi code cuối, chạy quality gates liên quan; đối chiếu lại bảng/hình/abstract/kết luận. Lưu logs gắn với commit cuối, tránh dùng log từ trước thay đổi.
- [ ] **D2-09.2** Đóng gói code, locked environment, configs, manifests, results được phép phân phối và reproduction instructions; bảo đảm tables/figures/artifacts bị Git ignore vẫn có trong gói backup/bàn giao.
- [ ] **D2-09.3** Kiểm tra quyền phân phối BGL và tài liệu; giữ dataset lớn ngoài Git. Tạo inventory/checksums và kiểm tra mở lại gói trên vị trí khác.
- [ ] **D2-09.4** Chốt commit/tag tương ứng bản nộp sau audit; lưu release và bản sao ngoài máy. Ghi rõ chính xác release nào tạo ra các bảng/figures trong luận văn.
- [ ] **D2-09.5** Làm slide theo thời lượng trường quy định (gợi ý 12–15 phút): problem/gap, architecture, protocol, RQ1–RQ3, ablation/stress, trade-off, limitation và conclusion.
- [ ] **D2-09.6** Chuẩn bị demo subset tái lập đủ ngắn, ghi runtime/môi trường và có kết quả lưu sẵn để minh họa khi cần; diễn tập toàn bộ demo.
- [ ] **D2-09.7** Chuẩn bị Q&A: vì sao drift không đồng nghĩa `P(Y|X)`, stationary replay, FAR 0, guard dư thừa, anomaly dài, emergence F1 thấp, contamination, BGL/DeepLog và proposed không luôn có overall F1 cao nhất.
- [ ] **D2-09.8** Rehearsal slide/demo, soát hình/chữ/citation và cập nhật theo feedback cuối trước nộp/bảo vệ.

## 11. Timeline đề xuất và cách rút scope

| Thời gian | Trọng tâm | Mốc kiểm tra |
|---|---|---|
| 17–20/11/2026 | D2-01, D2-02 | Baseline được audit hoặc danh sách lỗi/thiếu rõ ràng |
| 21–24/11/2026 | D2-03; freeze ablation/stress protocols | Per-seed/paired tables; protocol chốt trước chạy |
| 25/11–02/12/2026 | D2-04; viết Chương 3–4 song song | Ablation report, nhất là A0/A3 và persistence |
| 03–09/12/2026 | D2-05 | S7/S8 và failure modes; thêm scenario khi đủ compute |
| 10–15/12/2026 | D2-06; chốt scientific results | Freeze Draft 2 results; external validation nếu phù hợp |
| 16–23/12/2026 | D2-07 | Full thesis draft |
| 24–31/12/2026 | Review, D2-09 | Bản nộp, release/backup, slide nháp |
| 01/2027 | Rehearsal, demo, Q&A | Sẵn sàng bảo vệ theo lịch trường |

Timeline chưa có benchmark runtime hoặc lịch trường chính thức. Sau smoke, ghi thời gian/run, dung lượng và compute budget vào protocol để điều chỉnh scope.

Nếu quá tải: ưu tiên audit + thống kê + A0/A1/A3 + S7/S8 + viết luận văn. Rút external validation nếu không bắt buộc, S9/S10 và sensitivity bổ sung trước; ghi rõ A2/A4/A5 hay phần P1 nào chưa hoàn tất và ảnh hưởng tới claim. Không đánh dấu cả ablation/stress đầy đủ đã xong khi mới chạy scope tối thiểu.

## 12. Definition of Done

- [ ] **DoD-01** Đề cương, RQ và luận văn khớp nhau; khác biệt quan trọng có giải trình/xác nhận phạm vi.
- [ ] **DoD-02** Primary và Draft 2 truy vết được về code/config/checkpoint/seed/stream/artifact; baseline cũ được bảo toàn.
- [ ] **DoD-03** Quality gates đạt và audit có evidence; không còn lỗi chưa xử lý có thể làm thay đổi kết luận.
- [ ] **DoD-04** RQ1–RQ3 có answer, evidence và limitation; thống kê đúng pairing, N/A, censoring và FAR denominator.
- [x] **DoD-05** Có kiểm chứng vai trò persistence/guard bằng ablation; các thành phần chưa ablate không được gán đóng góp đã chứng minh.
- [x] **DoD-06** Có S7/S8 kiểm tra anomaly dài hơn persistence threshold, ghi rõ seeds và failure modes; phần stress chưa chạy được công khai.
- [ ] **DoD-07** Không tune trên test rồi báo lại như held-out V1; mọi V2/extension được version và phân loại đúng.
- [ ] **DoD-08** Full thesis draft, reports/tables/figures và feedback quan trọng thống nhất; hạn chế external validity/contamination được trình bày đúng scope.
- [ ] **DoD-09** Release, logs, backup và hướng dẫn tái lập tương ứng bản nộp đã kiểm tra; slide/demo đã diễn tập.

## 13. Tài liệu tham chiếu trong repo

- [PROJECT_STATUS.md](PROJECT_STATUS.md), [kế hoạch dự án gốc](ADAPTIVE_LOG_ANOMALY_DETECTION_PROJECT_PLAN.md), [checklist Draft 1](docs/checklist_draft1_2026-09-28.md).
- [Experiment protocol](docs/experiment_protocol.md), [research decisions](docs/research_decisions.md), [validation tuning](reports/validation_tuning.md).
- [Primary analysis](reports/analysis.md), [final report nền](reports/final_report.md), [frozen experiment](configs/experiments/frozen_test_v1.yaml).
- [Policy implementation](src/adaptive_lad/policies/strategies.py), [evaluation metrics](src/adaptive_lad/evaluation/metrics.py).
- [Audit script](scripts/audit_final_results.py), [figure/table generator](scripts/build_analysis.py).

Các file đầu ra Draft 2 được nêu trong đầu việc là **deliverables dự kiến**, không phải tất cả đã tồn tại. Chỉ tick khi có bằng chứng tương ứng.


### Cập nhật 19/11/2026 — V2-03 baseline validation

Đã hoàn tất6/6 V2-03:12 normal-train fits,59 logical evaluations; grid top-k/context, OOV-only và context/prefix/aggregation contrasts. [Report](reports/baseline_validation_v2.md), [decision/checkpoints](docs/baseline_detector_freeze_v2.json), [checklist V2](docs/checklist_external_validation_v2.md). Selection chỉ detector-validation, giữ gates FPR≤1%/recall≥80%/coverage≥99%. Kết quả không đạt gate vẫn được giữ; không tự bật adaptation. Policy-validation và Thunderbird holdout chưa score; HDFS offline exploratory. Backup E: `docs/v2_03_backup_verification.json` (cùng máy).


### Cập nhật 19/11/2026 — V2-04 OOV audit

Hoàn tất6/6 V2-04: train-only parameter-signature variant được freeze và đánh giá trên3 seeds/domain, không fit/SGD/admission. Không alias nào đủ điều kiện (TB0/2.088,HDFS0/953 memberships); predictions giữ nguyên, reject variant. [Report](reports/oov_study_v2.md), [decision](docs/oov_variant_decision_v2.json), [checklist V2](docs/checklist_external_validation_v2.md). Baseline gates còn fail; V2-06 chưa mở. Holdout/policy-validation chưa score, HDFS offline exploratory. Backup E: `docs/v2_04_backup_verification.json`.

### Cập nhật 19/11/2026 — Kế hoạch baseline follow-up từ literature

Đã lập [checklist V2R](docs/checklist_baseline_followup_v2.md): **27 đầu việc mới,
chưa thực hiện**. Thứ tự ưu tiên: V2R-01 freeze/budget → Thunderbird NLL calibration
và HDFS count/length baseline → training coverage và một sampling contrast nếu có
evidence → một model family mới nếu cần → chốt readiness/report/backup. Có nguồn
paper và phân biệt normal-only với supervised reference. Giữ kết quả V1/V2 đã chốt,
gates FPR≤1%/recall≥80%/coverage≥99% và holdout/policy-validation chưa score.
V2-06 vẫn cần baseline/operator/availability đủ điều kiện; cập nhật checklist này
không phải evidence đã chạy thí nghiệm hoặc mở adaptation.


### Cập nhật 19/11/2026 — V2R-01 freeze/preflight

Hoàn tất4/4 V2R-01, tương ứng4/27 follow-up tasks. [Report](reports/baseline_followup_freeze_v2r.md), [protocol](docs/baseline_followup_protocol_v2r.md), [checklist V2R](docs/checklist_baseline_followup_v2.md). Pin74 inputs/45 execution files;6 source và6 E checkpoint restores, UID/NLL/truth/source-membership checks đạt. Additive budget2 PCA fits/26 evaluations cho bước sau; chưa fit/sweep/score mới trên dữ liệu project. V2R-02/03/04 và adaptation/holdout chưa mở. Backup: `docs/v2r_01_backup_verification.json`.


### Cập nhật04/12/2026 — V2R kết quả sau khi được phép tiếp tục

[Report](reports/baseline_followup_results_v2r.md), [checklist](docs/checklist_baseline_followup_v2.md). Đã chạy18TB NLL evaluations,2PCA fits/8HDFS evaluations,2coverage audits. NLL cải thiệnF1 nhưng2/3seeds trượtFPR1%; PCA chưa đủFPR/recall gates. No-adoption cả hai; không mởsampler/family/operator/policy/holdout. BackupE cùng máy:[verification](docs/v2r_results_backup_verification.json).


### Cập nhật05/12/2026 — V2R sampler r2

Hoàn tất V2R-04.3/04.4;24/27. [Report](reports/coverage_sampling_results_v2r_r2.md), [decision](docs/coverage_sampling_decision_v2r_r2.json). Thêm3fits/6evals cho một samplernormal-train, cùng2930steps/seed vàcausal contexts. Model-family/operator/policy/holdout chưa mở. [Verified E backup](docs/coverage_sampling_backup_v2r_r2.json).


### Cập nhật05/12/2026 — V2R-05 LSA family r3

[Report](reports/semantic_lsa_results_v2r_r3.md),[decision](docs/semantic_lsa_decision_v2r_r3.json). Thêm3compositefits/12evals;V2R27/27 xử lýscope,05.3superviseddeferred/N/A. Không tựđóngV2-06/07 hoặc mởpolicy/holdout. [Verified E backup](docs/semantic_lsa_backup_v2r_r3.json).


### Chốt08/12/2026 — V2-07 exploratory

[Báo cáo thống nhất](reports/final_validation_v2.md),[RQ update](docs/rq_traceability_v2_closure.md),[readiness](docs/final_validation_v2_decision.json). Không mởV2-06 vìchưa cóeligiblebaseline/operator. V2/V2R20fits/109evals (103baseline+6OOV) và15historicalarms ghi riêng;hômnay0scientificruns. V2-07 hoàn tất5/5;V2 tổng36/41,V2-06 vẫnchưa chạy. [Verified E backup](docs/final_validation_v2_backup.json).

### Cập nhật 08/12/2026 — D2-07 literature/claim audit

Hoàn tất **D2-07.1–07.3 (3/13 mục D2-07)** theo phạm vi literature refresh có mục tiêu và claim handoff. D2-07.4–07.13 vẫn mở; chưa hoàn thành các chương luận văn hay gửi bản mới. Không đổi trạng thái V2-06, các GV questions, historical identity gap hoặc off-machine backup. Xem [matrix](literature/literature_matrix_draft2_2026-12-08.md), [claim audit](docs/thesis_claim_audit_2026-12-08.md) và [verification E](docs/d2_07_literature_backup.json).

### Cập nhật 08/12/2026 — Khung luận văn và chương 3

**D2-07: 4/13 mục có đầu ra hoàn tất ở mức đã mô tả**, gồm 07.1–07.3 và bản nháp nội dung 07.5. Đã chuẩn bị phương án cho 07.4 nhưng chưa đóng vì người nghiên cứu xác nhận chưa chốt yêu cầu hình thức/lịch. [Khung](docs/thesis_draft2/00_structure_and_requirements.md), [Methodology](docs/thesis_draft2/03_methodology.md), [verification E](docs/d2_07_thesis_methodology_backup.json). Bước nội dung tiếp theo là D2-07.6 — Experimental Design; format/citation/full-draft feedback còn mở, chưa gửi hoặc cập nhật Google Docs trong lượt này.

### Cập nhật 09/12/2026 — Chương 4 và đích Google Docs

D2-07 hiện **5/13 mục** có đầu ra ở mức đã khai báo: 07.1–07.3, 07.5–07.6. 07.4 vẫn chờ yêu cầu trường/lịch; các chương còn lại và full-thesis acceptance chưa hoàn tất. Theo yêu cầu người nghiên cứu, các bản prose tiếp theo viết vào [Google Docs mới](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit); local giữ source drafts/provenance/backup. Chương 3–4 đã có bản biên tập trong Docs, không phải byte-copy Markdown. [Publication record](docs/thesis_draft2/google_docs_destination.json), [verification E](docs/d2_07_thesis_design_backup.json). Bước tiếp theo: D2-07.7 — Results & Discussion.

### Cập nhật 09/12/2026 — Chương 5 Results and Discussion

D2-07 hiện **6/13 mục** ở mức đã khai báo: 07.1–07.3 và bản nháp nội dung 07.5–07.7. Chương 5 đã lưu trong Google Docs đích, có 12 mục/7 bảng và kết luận RQ/H1/H2 có điều kiện. 07.4 chưa chốt mẫu/lịch; 07.8–07.13 còn mở. [Publication](docs/thesis_draft2/google_docs_results_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_results_backup.json). Nội dung tiếp theo theo checklist là D2-07.8 — Chương 1 Introduction, sau đó Related Work/Threats/Conclusion.

### Cập nhật 09/12/2026 — Introduction

D2-07 hiện **7/13 mục** có đầu ra ở mức đã khai báo: 07.1–07.3 và bản nháp nội dung 07.5–07.8. Introduction đã chèn trước Chương 3 trong [Google Docs](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit), giữ canonical RQ/H1/H2. Các chương hiện có: 1,3,4,5; 07.4 và 07.9–07.13 còn mở. [Publication](docs/thesis_draft2/google_docs_introduction_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_introduction_backup.json). Tiếp theo D2-07.9 — Chương 2 Background and Related Work.

### Cập nhật 09/12/2026 — Background and Related Work

D2-07 hiện **8/13 mục** ở mức đã mô tả: 07.1–07.3, 07.5–07.9. Google Docs đã có bản nháp nội dung **Chương 1–5** theo đúng thứ tự; các mục 07.4 và 07.10–07.13 còn mở. [Publication](docs/thesis_draft2/google_docs_related_work_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_related_work_backup.json). Bước tiếp theo: D2-07.10 — Chương 6 Threats to Validity.

### Cập nhật 09/12/2026 — Chương 6 / D2-07.10

D2-07 hiện **9/13 mục** ở mức đã mô tả: 07.1–07.3 và 07.5–07.10. [Google Docs](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit) có bản nháp nội dung **Chương 1–6**. [Chương 6](docs/thesis_draft2/06_threats_to_validity.md) giữ các giới hạn đã quan sát, phân biệt mitigation đã làm với kiểm chứng tương lai và không mở lại test. [Publication](docs/thesis_draft2/google_docs_threats_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_threats_backup.json). 07.4 và 07.11–07.13 còn mở; tiếp theo D2-07.11 — Chương 7 Conclusion/Future Work và abstract.

### Cập nhật 09/12/2026 — Chương 7 và abstract / D2-07.11

D2-07 hiện **10/13 mục** ở mức đã mô tả: 07.1–07.3 và 07.5–07.11. [Google Docs](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit) có bản nháp nội dung **bảy chương và tóm tắt/abstract**. [Chương 7](docs/thesis_draft2/07_conclusion_and_future_work.md) tổng hợp RQ/H1/H2, đóng góp đã làm và future work theo readiness dependencies; [abstract](docs/thesis_draft2/00_abstract.md) có bản Việt/English cùng scientific scope. [Publication](docs/thesis_draft2/google_docs_conclusion_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_conclusion_backup.json). D2-07.4, 07.12, 07.13 còn mở; bước tiếp theo là D2-07.12 — phụ lục, hình/bảng, reproducibility và citations/full-draft consistency trong phần đã đủ thông tin, giữ formal style chờ mẫu trường.

### Cập nhật09/12/2026 — Phụ lục, hình/bảng và citations / D2-07.12

Google Docs đã bổ sung [working references](docs/thesis_draft2/08_references_working.md) và [phụ lục A–G](docs/thesis_draft2/09_appendices_reproducibility.md), readback106.077 ký tự. 19 reference entries/11 body citation edits,7 native tables;120 per-seed F1 values khớp display, source120 rows/24 groups được recount. Audit final results đạt120 primary+44 sensitivity;2 hình local primary/stress được vẽ từ saved tables và kiểm trực quan, không model experiment mới. [Consistency review](docs/thesis_draft2/10_consistency_review_2026-12-09.md), [publication](docs/thesis_draft2/google_docs_appendices_publication_2026-12-09.json), [backup E](docs/d2_07_thesis_appendices_backup.json). D2-07.12 vẫn mở do PNG chưa nhúng (Image/Chart disabled) và citation/template/layout hoàn thiện chưa đủ điều kiện; tổng D2-07 giữ10/13. Không gửi GVHD, không đổi sharing, không mở holdout; D2-07.4/07.13 và các scientific gaps giữ nguyên.
