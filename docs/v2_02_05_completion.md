# V2-02 và V2-05 — Hoàn tất phạm vi hiện tại

Ngày 19/11/2026. Thực hiện theo yêu cầu chạy song song; overlap/runtime evidence tại
`artifacts/v2_plan/02_05_completion/parallel_execution.json`. Tối đa hai workers đã
dispatch; RSS samples được lưu, không coi samples là phép đo peak liên tục.

## V2-02: thiết kế sẵn sàng cho baseline, có giới hạn subgroup

- Thunderbird đã đọc 5.727.981 dòng trước cutoff UTC 20/11/2005; giữ 5.720.000 dòng
  thuộc cửa sổ hoàn chỉnh, loại 7.981 dòng partial khỏi model inputs và ghi exposure.
- Train: 2 triệu dòng, sau này chỉ fit normal. Detector-validation: 2 triệu dòng,
  156.363 alerts/63 giờ positive. Policy-validation: 1,72 triệu dòng,
  115.922 alerts/84 giờ positive. Cutoff 4 triệu là ứng viên support-eligible đầu
  tiên của rule đã freeze, không dựa model scores. Không cân bằng lại prevalence.
- Anomaly-OOV dưới new normal-train vocabulary chỉ 18/14 mẫu, dưới floor 50.
  **Support tổng đủ, nhưng chưa đủ xác nhận OOV admission safety/subgroup recall.**
- Holdout [01/12/2005,08/12/2005) UTC đã reserve trước đọc development mới;
  chưa mở labels/scores/support. Tồn tại/quy mô/support của holdout chưa được chứng
  nhận bằng việc reserve. Test protocol/access phải freeze riêng trước đánh giá cuối.
- HDFS có assignment cho đủ 575.061 recorded traces: train/detector-validation/
  policy-validation/exploratory-evaluation =114.922/114.932/115.096/230.111 blocks.
  Normal train 108.683 blocks; chưa fit model V2. Dùng last-observed time chỉ làm
  retrospective ordering proxy cho **offline classification**, không online closure.
- Audit đọc lại 11.175.629 HDFS lines, zero multi-block source lines. Marker candidates
  có ở 466.649 blocks và thường đứng trước log về sau (465.485 blocks). Không xác
  nhận được closure đơn giản; 71 source-edge blocks được ghi riêng, không chọn lọc bỏ.
- HDFS không có independent holdout. Raw sequence materialization cho assignment
  mới và kiểm tra context thực tế thuộc V2-03; chưa có HDFS adaptation/online results.
- Final metadata được đồng bộ sau role assignment: `dataset_stats.json` có checksum
  event file cuối và split names V2. Helper metadata trung gian được giữ riêng,
  không phải metadata đang dùng. Xem `metadata_finalization.json` trong design artifacts.

Protocol/config freeze, source membership/checksums, support tables và exposure r2
đã có. Readiness là data-support readiness, chưa phải model đạt gates V2-01.

## V2-05: đã cô lập fixed-time operator trên V1 Thunderbird

Đủ 15 logical arms, seeds1101/1202/1303; M0/candidates/time85 cố định. C khớp actual
V1 state/predictions chính xác trước mở counterfactuals; D khớp trọng số epoch1 của C.
Đánh giá cùng future86–199 và old normal probe40–79; không retrigger/reselect.

| Arm | Diễn giải | Future mean F1 | Normal FPR |
|---|---|---:|---:|
| A | Không update | 0,025697 | 44,10% |
| B | Chỉ ensure vocabulary | 0,025697 | 44,10% |
| C | V1 5 epochs, recent replay | 0,018997 | 60,11% |
| D | C nhưng 1 epoch | 0,021393 | 53,84% |
| E | 5 epochs, representative replay | 0,027556 | 41,06% |

Vocab vẫn 871, không có expansion: B là no-op đúng nghĩa. C/D/E cùng incoming20k +
old replay20k, 40k actual targets; C/E 395 steps, D 79. Toàn bộ actual pools không
có source-labeled anomalies; labels chỉ join offline. E tăng old-replay template
coverage233→871 với cùng budget; thay đổi sampling cũng thay resulting contexts,
nên chưa cô lập riêng cơ chế coverage/frequency/context mediation.

E cải thiện so A ở 3/3 seeds trong diagnostic này, nhưng mọi arm còn xa FPR≤1%.
Future anomaly-known support bằng0; recall100% là do OOV rule. Old probe không có
alerts nên chỉ đánh giá FPR. **Không chọn/adopt operator trên diagnostic test cũ.**

V2-05.7 được đóng theo quyết định scope: chưa mở thêm crop/context intervention vì
matrix tối thiểu đã trả lời controls hiện tại, và cần phát triển baseline/validation
trước mở rộng. Nếu thử tiếp phải có protocol riêng. Việc xác nhận operator trên
development vẫn là điều kiện trước adoption, không được xem đã thực hiện ở đây.

## Evidence, quality và bước kế

- [Validation report](../reports/validation_design_v2.md),
  [update report](../reports/update_intervention_v2.md).
- `artifacts/v2_plan/02/validation_design_v2_r1/verification.json` và
  `artifacts/thunderbird/v2/update_intervention/diagnostic/verification.json`.
- Exposure r2: [validation_exposure_v2.csv](validation_exposure_v2.csv); r1 giữ nguyên.
- Independent recount/15 checkpoint restores đạt; C/A source fidelity, C/D arrays
  và first-epoch equality đạt. **75 tests**, Ruff check/format, mypy35 source files,
  45 YAML configs đạt; logs/quality summary ở completion artifacts.
- Backup incremental với source/data/artifacts mới tại E và V2-01 baseline reference;
  nguồn V1 được kiểm tra lại SHA-256. Evidence: `v2_02_05_backup_verification.json`.
  E cùng máy; không gọi là backup ngoài máy.

Tiếp theo là V2-03 baseline/calibration trên development, theo gates đã chốt.
V2-04/06 chưa chạy, holdout chưa được đánh giá; diagnostic gain không phải bằng
chứng confirmatory hoặc chứng minh chính sách thích nghi tổng quát tốt.
