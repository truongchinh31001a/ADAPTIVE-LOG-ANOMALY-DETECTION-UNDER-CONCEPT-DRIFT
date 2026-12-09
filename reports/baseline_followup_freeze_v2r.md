# V2R-01 — Freeze và kiểm tra đầu vào

Ngày 19/11/2026. **Hoàn tất4/4**, trước chạy variant mới trên dữ liệu nghiên cứu.
[Checklist](../docs/checklist_baseline_followup_v2.md),
[protocol](../docs/baseline_followup_protocol_v2r.md),
[config](../configs/experiments/baseline_followup_v2r.yaml).

## Thiết kế đã khóa

| Nhánh | Control và thay đổi | Fit mới tối đa | Evaluations mới tối đa |
|---|---|---:|---:|
| Thunderbird |6 NLL multipliers ×3 seeds; reuse cached scores |0|18|
| HDFS |2 feature views ×4 train-score quantiles; deterministic PCA |2|8|
| Coverage |2 domain train-only audits; actual saved300k targets |0|0|

Đây là **budget bổ sung**, chưa phải số runs đã chạy. V2/V2R baseline cumulative
cap14 fits/85 evaluations; cộng6 OOV evaluations thành91. Historical15 update arms
(9 SGD interventions) ghi riêng; không cộng các population thành một kết quả thống kê.
Sampler retraining, semantic/LogSD và supervised extensions chưa có allowance.

Raw length là tổng raw counts. Contrast HDFS được cụ thể hóa thành composition
(relative counts) vs composition+explicit size, tránh gọi cột tổng là thông tin độc lập.
Initial18 template columns+OTHER; scaler/PCA/threshold fit normal train only, không
thêm feature columns theo validation. PCA deterministic chỉ một run thực/view,
không nhân ba predictions để tạo seed variance. Không tái hiện đầy đủ LogAnomaly.

TB dùng một multiplier config chung cho ba seeds, ngưỡng số khác nhau chỉ do train-only
parent score_scale; strict NLL>threshold, initial OOV luôn alert. Không tối ưu ngưỡng
riêng cho seed tốt nhất. Cached-score thresholding không cần model forward hoặc fit mới.

## Input verification

- **74 input files** pin SHA-256 với bản upstream E; **45 execution/config/protocol/test
  files** sealed. Input manifest giữ cả source path và upstream backup reference.
- **6 source và6 upstream-backup checkpoint restores** khớp fingerprint, cùng vocab,
  score_scale finite/positive và sampled normal-training target order/schema.
- **6 cached populations** khớp event/block IDs, source memberships, labels/initial-OOV
  groups và chronology; NLL finite/nonnegative. TB2m validation events, HDFS114.932
  blocks/2.413.445 event memberships. Không tạo event truth từ HDFS block labels.
- **5.543 predecessor files** unchanged; chỉ ba progress checklists được cập nhật.
- **88 passed in 14.98s**, Ruff check/format đạt, mypy38 source files,48 YAML configs đạt.
  New engine tests dùng fixture tổng hợp; không phải detector fit trên dataset nghiên cứu.

## Trạng thái thực thi và giới hạn

Scientific new fits=0; new evaluations=0; new model forward passes=0; threshold sweeps=0.
Coverage audit chưa chạy. Đây là kiểm tra cached inputs và restore, không phải kết quả
calibration/PCA/coverage mới. Các nhánh có failure outcome riêng; không hứa đạt gates.

Giữ normal FPR≤1%, recall≥80%, coverage≥99% mỗi seed/run, tie rule trong protocol,
support floors50 anomaly/100 normal-OOV. TB anomaly-OOV18/HDFS normal-OOV3 vẫn không
đủ positive subgroup claims. Detector-validation đã quan sát, mọi kết quả sau vẫn
development exploratory; policy-val/HDFS exploratory-eval chưa score, TB holdout
[01/12,08/12/2005) UTC chưa mở. HDFS vẫn offline retrospective block availability.

Tối đa2 workers,1 Torch/BLAS thread/worker, actual aggregate worker-tree RSS≤22GiB,
Dfree≥15GiB/Efree≥20GiB, thêm workspace≤12GiB, smoke≤10min,run≤30min,stage≤2h.
Runtime slots và resource watchdog đã có trong CLI; refuse-overwrite và kiểm tra
code/input hashes trước/sau chạy. Source hoặc grid đổi cần revision trước outcome mới.

## Evidence và phục hồi

`artifacts/v2r/01/baseline_followup_v2r_r1/`: input_manifest, freeze, predecessor guard,
per-domain input verification, quality logs, environment distributions và completion.
New executable engine: `src/adaptive_lad/experiments/baseline_followup.py`.
Runner: `scripts/run_baseline_followup_v2r.py --stage calibrate|count|coverage`.
Các lệnh này **chưa được dispatch**; bước sau cần yêu cầu riêng theo checklist.

[Backup verification](../docs/v2r_01_backup_verification.json) ghi source/code/control
payload SHA-256 readback và các upstream packages cần để có data/checkpoints/caches.
E là bản sao cùng máy; không sửa backups cũ. Baseline đạt gate vẫn cần operator,
score/reference/trigger và causal-availability validation riêng trước V2-06.
