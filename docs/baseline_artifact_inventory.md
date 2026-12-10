# Inventory và backup baseline Draft 2

Capture: **17/11/2026 lúc 17:18:11, Asia/Bangkok**. Baseline commit `e262bba49f18a0f1f6bab38b297b40409cd02295`, branch `codex/draft-2-validation`.

Đã sao lưu và đọc lại **1.381 files, 1.143.017.139 bytes** payload; SHA-256 source/copy khớp cho mọi file. Đây là kiểm tra bảo toàn bytes. Chưa chạy quality gates, audit scientific results, xác minh checksum registry hay xác nhận lịch sử freeze tại D2-01.

## 1. Vị trí và phạm vi

Backup local ngoài repository:

```text
C:\Users\ADMIN\research-backups\adaptive-lad\draft2-baseline-20261117T171811+0700-e262bba
```

Đây là bản nguồn trên cùng máy. Theo chỉ định mới nhất của người nghiên cứu ngày 17/11/2026, đã tạo thêm bản sao tại:

```text
E:\backups\adaptive-lad\draft2-baseline-20261117T171811+0700-e262bba
```

Đã kiểm tra 1.430 files từ snapshot nguồn, tổng 1.145.826.139 bytes (gồm payload baseline, control files và tài liệu phụ). SHA-256 source/đích khớp toàn bộ; 1.381 baseline payload files khớp inventory gốc. ZIP CRC, Git bundle và clone thử từ bundle trên E đều đạt; restored HEAD đúng baseline. Các verification files và tài liệu cập nhật sau lần copy được lưu riêng, không sửa payload baseline.

Storage layout kiểm tra trực tiếp: C/D thuộc disk 0, E thuộc disk 1. **E là đĩa vật lý khác nhưng vẫn cùng máy**, chưa phải backup ngoài máy/cloud. D2-01.3 được hoàn tất theo đích E do người nghiên cứu chỉ định; yêu cầu ngoài máy ban đầu tiếp tục để mở cho release. Chưa sao chép/upload snapshot vào OneDrive. Giữ nguyên bản nguồn C và metadata capture ban đầu để bảo toàn provenance.

| Thành phần trong backup | Nội dung |
|---|---|
| `payload/` | Tất cả Git-tracked working files; toàn bộ `data/`, `artifacts/bgl/`, figures/tables; bản checklist Draft 1 lưu riêng |
| `baseline_head.zip` | Source tree đúng committed HEAD, gồm checklist Draft 1 tại thời điểm commit |
| `baseline_git.bundle` | Commit và lịch sử reachable từ HEAD để khôi phục Git offline |
| `working_tree.patch` và `working_tree_status.txt` | Phân biệt checklist đang chỉnh với committed baseline; untracked checklist archive được bảo toàn trong payload |
| `baseline_inventory.csv` | Từng relative path, role, file size, source SHA-256, backup path, copied SHA-256 và copy verification |
| `baseline_snapshot.json` | Capture metadata, scope, exclusions, known gaps và checksums của control files/archive/bundle |
| `freeze_baseline.py`, `proposal_extracted.txt` | Script capture một lần và text extract dùng đối chiếu đề cương |

Không copy `.venv`, caches, working `.git`, demo artifacts hoặc control outputs Draft 2 vào payload. Git bundle/archive bảo toàn source baseline; môi trường tái lập cần dựng lại từ lockfile ở D2-02. Các tài liệu D2-01 viết sau capture được lưu riêng, không trộn vào payload baseline.

## 2. Inventory máy đọc và integrity evidence

- [baseline_inventory.csv](baseline_inventory.csv): **1.381 rows**, mỗi file một row. Đây là file manifest, không phải bảng kết quả thí nghiệm.
- [baseline_snapshot.json](baseline_snapshot.json): metadata capture; `off_machine_verified` hiện `false`.
- [e_drive_backup_verification.json](e_drive_backup_verification.json): đích E, thời điểm verification, topology đĩa, kiểm tra inventory/ZIP/bundle và thử restore; `off_machine_verified` vẫn `false`.
- [e_drive_backup_manifest.csv](e_drive_backup_manifest.csv): 1.430 file từ snapshot nguồn, size, source SHA-256 và SHA-256 tại E; không bao gồm chính manifest và các tài liệu bổ sung được tạo sau lần copy.
- [d2_01_verification.json](d2_01_verification.json): đã đọc lại 1.381 bản sao lần kiểm tra cuối, clone Git bundle vào thư mục mới và xác nhận HEAD/frozen config; toàn bộ source code/config/data/artifacts/reports giữ nguyên. Chỉ checklist thay đổi tiến độ như dự kiến.
- CSV SHA-256: `f1f1436c984ab68b4d3704dfbbcd6f3db29cfef96eac566e1a3524b8922f4bdb`.
- HEAD ZIP SHA-256: `706d110b512c1fdd79a8e48a1ee621a3387da2b5a35d93b1e5e102d4db7d6ea2`; đã kiểm tra CRC toàn archive.
- Git bundle SHA-256: `169112d89f0a3d419d2d117d97c0f60dd9a406dfc14de0fec8b138b6f71ac82a`; `git bundle verify` đạt, log tại `bundle_verify.txt` trong backup.

Snapshot payload tại lúc bắt đầu D2-01 chứa checklist đã cập nhật ở phiên trước; committed HEAD archive giữ bản gốc. Không khẳng định working tree sạch tại capture: metadata ghi rõ `M checklist.md` và untracked `docs/checklist_draft1_2026-09-28.md`.

## 3. Coverage và lineage

| Nhóm | Coverage hiện có |
|---|---|
| BGL artifacts | Toàn bộ `artifacts/bgl/`: 1.261 files, 260.784.866 bytes, gồm pilots/tuning history, validation, originals, replacements, final aggregates, sensitivity và diagnostics |
| Configs | 27 YAML files, gồm frozen entrypoint và data/detector/characterization/policy/scenario dependencies |
| Primary final | `test_primary_fixed/`: results CSV/Parquet, summary và merge manifest; **không có run subdirectory trong aggregate này** |
| Primary original lineage | `test_primary/merge_manifest.json` → năm `test_primary_seed*/` source batches |
| Fixed frequency lineage | `test_primary_fixed/merge_manifest.json` → original primary + năm `test_frequency_fixed_seed*/` source batches |
| Validation | `validation_final/` → `validation_final_seed101/` và `validation_seeds_202_303/`; còn giữ các validation pilots |
| Detailed telemetry | Inventory có 29 predictions, 29 drift-feature và 29 adaptation-event files trên tất cả BGL artifacts; số này gồm diagnostics/pilots, **không phải 29 primary runs độc lập đã audit** |
| Data | Toàn bộ bronze/silver/metadata và placeholders; gồm BGL archive/raw, notice, processed events/templates và stats |
| Derived reports | Bốn primary analysis figures, signal table và các report hiện có được capture |

## 4. Các file tham chiếu quan trọng

| File | SHA-256 tại capture |
|---|---|
| `configs/experiments/frozen_test_v1.yaml` | `4dacc68ec3b0a38cfa0743b4f020ff425238475ab7240509f32d369721d757b3` |
| `configs/detector/deep_log.yaml` | `92557d03efb713943ace5d697b7d0925a76e9a7f5f874e477c1807012ac1f1d3` |
| `configs/characterization/default.yaml` | `62cf2b5c38471aabcb034e2cd5e58480106b5244ccb80da3c3f73a6a6f044f40` |
| `configs/policy/default.yaml` | `473dbfbdd4fdc5b19db322aba42bba5994e671b5a6aa06666cfbff6fa4dc2d24` |
| `artifacts/bgl/test_primary_fixed/results_raw.csv` | `9e78bbe5399c8a5543a94d7c2cf71988e0038468a89dff022ae97af707045f72` |
| `artifacts/bgl/test_primary_fixed/merge_manifest.json` | `808e3cfe03c4b2324a9731cd4f1730e049ca3551e1d7a51b6b338aa30f47fa44` |
| `artifacts/bgl/test_sensitivity_fixed_seed1101/results_raw.csv` | `2a6f6fc3983d60dd1b2eba81f752b16a638a2181b1b784840d329e7e61b08224` |

Toàn bộ hashes, kể cả raw dataset và từng referenced YAML, nằm trong CSV; không cần chép lại cả inventory vào báo cáo. Hash tại capture không tự chứng minh khớp checksum provenance đã đăng ký.

## 5. Evidence gaps cần giữ trong audit

1. Không tìm thấy checkpoint/model serialization (`.pt/.pth/.ckpt/.pkl` hoặc tên checkpoint) trong `artifacts/` và `data/`. Batch code fit một detector mỗi seed rồi deepcopy trong memory; chưa có original checkpoint hash độc lập.
2. Không tìm thấy persisted parser state; preprocessing hiện xuất events, stats và templates. Không thể coi templates table là toàn bộ Drain miner state.
3. Các primary source run directories đã kiểm tra chỉ có `metrics.json`, `ground_truth.json`, `scenario_config.json`; `save_details=False` là default trong batch. Không có historical full per-seed predictions/actions để làm mọi diagnostic ngay lập tức.
4. Các diagnostics S1/S2 dùng frequency-fixed version; S3–S6 dùng diagnostic version gốc. Không trộn S1/S2 cũ vào final signal claims.
5. Chưa xác minh đồng nhất stream/checkpoint độc lập, expected validation/sensitivity matrix, leakage hoặc metric edge cases. Đây là D2-02, không được tick dựa trên backup success.

## 6. Khôi phục và kiểm tra an toàn

Khôi phục vào **thư mục mới** ngoài checkout hiện tại. Dùng `baseline_head.zip` nếu cần source tree, hoặc clone từ `baseline_git.bundle` rồi xác nhận HEAD đúng SHA trên. Sau đó copy các relative paths cần thiết từ `payload/`; chỉ áp `working_tree.patch` nếu muốn khôi phục cả thay đổi checklist tại capture.

Trước dùng dữ liệu/artifacts khôi phục, đọc `baseline_inventory.csv`, tính SHA-256 ở đích cho từng file và so với `sha256`; count và tổng bytes phải khớp scope đã chọn. Đọc metadata để phân biệt committed baseline với working snapshot. Không copy `.venv` cũ và không chạy batch vào các đường dẫn primary đang được bảo toàn.

Khi có đích ngoài máy, copy toàn snapshot và control files sang đích đó, xác minh archive/bundle hashes và payload inventory ở đích. Nếu dùng cloud sync, cần bằng chứng cloud-side hoặc restore từ cloud vào vị trí mới; chỉ nhìn file local trong OneDrive không đủ. Ghi thời điểm, đích và verification log mới; không thay đổi inventory baseline gốc.
