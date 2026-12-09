# V2-01 — Phạm vi, exposure và tiêu chí lựa chọn

Chốt ngày **19/11/2026**, trước mọi tuning/intervention V2. Đây là quyết định kỹ
thuật cho scope V2 được người nghiên cứu yêu cầu, không phải xác nhận GVHD hoặc
cam kết F1. Phiên này thực hiện **V2-01**, không thực hiện V2-02/03/04/05/06.

Config máy đọc: [v2_scope_v1.yaml](../configs/experiments/v2_scope_v1.yaml).
Checklist: [checklist_external_validation_v2.md](checklist_external_validation_v2.md).

## 1. Bảo toàn baseline

Snapshot bao gồm code/configs/tests/scripts/docs/reports, data và artifacts hiện có
của **BGL, Thunderbird, HDFS**, kể cả file bị Git ignore. Lưu Git bundle cùng trạng
thái working tree/diff vì nhiều thay đổi nghiên cứu chưa commit; HEAD không đại diện
toàn bộ experiment code hiện tại. Không snapshot environment, caches, secrets hoặc
Git working metadata. `uv.lock`/package manifests được giữ để tái tạo dependencies.

Inventory có SHA-256 từng payload; bản ở E được đọc lại và đối chiếu nguồn. Kiểm tra
restore actual external checkpoints từ code/data của snapshot. Bản sao E cùng máy,
không phải backup ngoài máy. Mọi historical gap của BGL về checkpoint/parser/full
telemetry vẫn mở; checkpoint replay mới không phục hồi identity lịch sử.

Evidence kết quả: `v2_baseline_preservation.json`, inventory/control files dưới
`artifacts/v2_plan/01/` và snapshot tại `E:/backups/adaptive-lad/v2-baseline/`.
Snapshot giữ checklist trước khi đóng mục; bản checklist hoàn tất được lưu thêm
trong completion record, không sửa bản payload ban đầu.

## 2. Exposure ledger và quyền sử dụng dữ liệu

Ledger chi tiết: [v2_exposure_ledger.csv](v2_exposure_ledger.csv), kèm evidence JSON
trong control directory. Ghi trạng thái **fit / tune / labels-EDA / prediction-metrics /
online update**, không coi mọi hoạt động đọc file là model fitting.

| Vùng dữ liệu | Exposure đã biết | Dùng cho V2 |
|---|---|---|
| BGL toàn bộ source và controlled studies V1/Draft 2 | Đã EDA/tune/evaluate; test và các failure đã quan sát | Reference/diagnostic/development; không gọi lại là test độc lập |
| Thunderbird windows 0–39 | Normal train 400k; vocab/context toàn train, SGD target cap 300k | Train/reference đã dùng |
| Thunderbird windows 40–79 | Labels/EDA đã biết; 0 alerts; không fit/tune/score ở pilot | Old-regime normal probe; không đánh giá recall và không là holdout mới |
| Thunderbird windows 80–199 | Đã chấm 4 methods x 3 seeds; selected subsets được update không dùng labels | Diagnostic/development; không confirmatory |
| Thunderbird ngoài physical source lines 1–2.000.000 | Archive đã tải/hash; chưa thấy artifact parse/label-EDA/model-score ngoài prefix trong phạm vi kiểm kê | Chỉ là ứng viên holdout/development, chưa được reserve |
| HDFS retained train | Fit 3.327 normal blocks/64.378 targets; labels các train blocks đã đọc | Train/reference đã dùng |
| HDFS retained validation/test | Đã chấm static trên cả ba seeds, labels/EDA đã xem | Development/diagnostic, không xác nhận độc lập do đổi split/seed |
| HDFS purged blocks | Full raw đã scan/parse, labels/lifetimes/aggregate support đã xem; không fit/score như retained blocks | Development/diagnostic có disclosure; không tự gọi là holdout mới |

Giới hạn của ledger: dựa trên repo/manifests và hoạt động ghi nhận trong phiên; không
chứng nhận chưa ai từng xem dữ liệu qua công cụ khác. Hash/copy archive không giải
mã hoặc đọc thêm labels. Chưa chọn cutoff ngoài prefix, chưa scan nội dung chưa xử
lý để tìm đoạn có kết quả thuận lợi. V2-02 phải reserve holdout và chốt access policy.

**Khác biệt seeds:** historical diagnostic dùng 1101/1202/1303; development dùng
101/202/303; confirmatory dự kiến 2101/2202/2303. Seeds mới không tạo dữ liệu độc lập.
Mỗi seed vẫn chạy trên cùng một temporal population; không gọi windows/probes là n độc lập.

## 3. Ba câu hỏi và metrics

| Câu hỏi | Primary | Secondary / kiểm tra bắt buộc |
|---|---|---|
| Q-B: detector baseline có phù hợp domain không? | Mean per-seed F1 trên pooled chronological development predictions | Precision, recall, normal FPR, coverage, FP/FN/support, time folds, length/context, runtime |
| Q-O: lỗi novelty/OOV được giảm mà vẫn giữ detection không? | F1 và normal-OOV FPR đối chiếu selected baseline | Recall anomaly-known/OOV, abstention/coverage, initial/current vocab, parser lineage, admission contamination offline |
| Q-U: intervention update làm thay đổi detector ra sao? | Paired ΔF1 so no-update trên cùng post-t horizon | ΔFP/ΔFN/recall, old-regime FPR, group known/OOV, exact targets/exposures, model state, cost |

Thunderbird tính theo event; HDFS theo block. HDFS groups dùng block truth và OOV
presence, không lan block labels xuống event truth. Initial-known/OOV groups được
giữ cố định để tránh đổi denominator khi mở vocabulary; current-known/OOV báo thêm.
Normal FPR là FP/(FP+TN), **khác FAR** của adaptation. Natural AD/FAR/missed adaptation
vẫn N/A; chỉ dùng adaptation GT độc lập trong controlled protocol V2-06.

## 4. Tiêu chí lựa chọn đã chốt trước tuning

Các mức sau là **engineering gates cho vòng V2**, chưa phải kết quả, power analysis
hay chuẩn bắt buộc của đề cương. Nếu không đạt, giữ negative result; không nới gate
sau khi xem test để tuyên bố thành công.

- Baseline eligible: mỗi development seed có normal FPR **≤1%**, anomaly recall
  **≥80%**, coverage **≥99%**. Báo metric trên toàn population và abstention; không
  bỏ unknown/short blocks để làm đẹp chỉ số. Support floors/time folds được chốt
  tại V2-02 trước tuning; nhóm không đủ support không được dùng để xác nhận gate.
- Chọn baseline eligible có mean per-seed F1 cao nhất, tính từ pooled development
  predictions không trùng units. Báo riêng từng time fold và seed, không gộp dataset.
  Nếu F1 cách nhau ≤0,005: ưu tiên normal FPR thấp hơn, rồi inference cost thấp hơn
  trên cùng máy, rồi config ID theo thứ tự chữ. Không chọn best seed.
- OOV variant: phải qua baseline gates; mean normal-OOV FPR thấp hơn baseline, mean
  F1 không thấp hơn, và mỗi seed không giảm anomaly-known/OOV recall quá **2 điểm
  phần trăm** trên nhóm đủ support. Giảm báo động bằng abstention vẫn phải qua coverage
  gate; kết quả group thiếu support là inconclusive, không phải pass.
- Operator dùng ở V2 được chọn trên development validation, không trên diagnostic V1:
  mean future ΔF1 so A phải dương, ít nhất **2/3 seeds** có ΔF1 dương; mỗi seed không
  tăng old-probe normal FPR quá **0,2 điểm phần trăm**, không giảm future anomaly
  subgroup recall quá **2 điểm phần trăm**, giữ các baseline/coverage gates khi áp dụng.
  Old probe Thunderbird hiện có 0 alerts chỉ hỗ trợ kiểm tra FPR, không hỗ trợ recall.
- Không variant nào eligible: báo failure, giữ anchor/no-update và chưa mở policy
  extension. Thay tiêu chí cần revision có lý do trước vòng selection mới; kết quả
  dưới gate cũ vẫn được giữ. Không cần một kết quả dương để hoàn tất nghiên cứu.

## 5. Scope tối thiểu và thứ tự

1. V2-05 diagnostic Thunderbird có thể bắt đầu sau V2-01: ba first/only actions đều
   ở **window 85**, selected counts 29.064/29.089/29.122, source-labeled contamination 0.
   M0 là actual initial checkpoint trước update; phải tái tạo C trước đối chứng mới.
   Common future horizon **86–199**, old normal probe **40–79**. Không chấm gain trên
   chính buffer đã học hoặc gọi probe này là test mới.
2. A no-update; B expand-only; C V1; D C với 1 epoch; E representative replay với budget
   matched. C/D giữ arrays và optimizer/shuffle initialization, B/C/D/E dùng cùng
   expansion IDs/seed. E chỉ lấy offline normal train known-to-M0 trước t. Giữ nguyên
   context construction rule và log resulting contexts. Không retrigger/reselect
   trong horizon. B không phải deployable fix. V2-05 phải freeze chi tiết intervention.
3. Song song làm V2-02: support/chronology/availability, reserve Thunderbird unseen
   candidate trước model scoring, và HDFS split/lifetime audit. HDFS vẫn exploratory
   nếu chưa có holdout độc lập hợp lệ. Không lấy test V1 làm tiêu chí chọn split.
4. V2-03 tối thiểu: fixed-V1 DeepLog + OOV-only. Grid đầu top-k **[1,3,5,9]**, context
   **[10,20]**, không full factorial với mọi thay đổi khác. Sau grid, tối đa hai isolated
   context/prefix/aggregation contrasts/domain trên config chọn bằng validation.
5. V2-04 tối đa một OOV variant/domain trong vòng đầu. V2-06 chỉ sau baseline/operator
   gate và protocol availability/window/GT. Không mở detector family mới hoặc chạy
   full Thunderbird trong scope tối thiểu. Tần suất-template là extension có budget riêng.

Việc đặt scope/grid không tạo experiment result hoặc cho phép bỏ các bước freeze ở
V2-02/03/04/05. Sau diagnostic chỉ có thể nêu intervention effects trong horizon
đó; muốn kết luận cải thiện cần development và holdout đúng loại.

## 6. Ngân sách và stop rules

| Khoản | Trần vòng đầu |
|---|---|
| CPU | 1 Torch thread/worker, tối đa 2 workers |
| RAM | Tổng worker RSS ≤22 GiB |
| Dung lượng an toàn | D còn ≥15 GiB; E còn ≥20 GiB |
| Smoke | ≤10 phút; kiểm tra 1 seed/case và lineage trước chạy batch |
| Một logical run / stage batch | ≤30 phút / ≤2 giờ wall time mỗi stage batch |
| Baseline | ≤18 full fits; ≤60 development evaluations cho hai domains |
| OOV | ≤6 additional fits và ≤6 development evaluations |
| Update | ≤15 historical arm-runs + ≤15 development arm-runs, trọng tâm Thunderbird |
| New Thunderbird development | Trần ban đầu 5 triệu additional source lines, không đọc vào holdout |
| Additional workspace | 12 GiB ban đầu, ngoài snapshot E hiện có |
| Confirmatory / four-policy matrix | Chưa dispatch; freeze protocol/budget riêng trước test access |

Deterministic OOV-only không cần fit lại theo seed; reuse cùng predictions phải được
ghi rõ, không tăng n. Ngân sách baseline đủ grid 8 settings x 3 seeds x 2 domains
(48 evals), cộng tối đa 2 isolated contrasts/domain x3 seeds (12 evals). Khác context
cần fit lại; khác top-k có thể dùng cùng weights. Đếm actual fits/SGD calls/inference,
không chỉ số dòng table. Một logical intervention arm không phải một full detector fit.

Dừng nhóm bị ảnh hưởng nếu checksum/label leakage/candidate pairing/context invariants
không đạt; lưu evidence và sửa trước khi tiếp tục. Hết support: không tune recall
bằng test. Chạm resource/time budget: không dispatch thêm, lưu jobs đã hoàn tất và
checkpoint active job khi có hỗ trợ; không âm thầm tăng budget hoặc xóa failure.
Revisions phải có nguyên nhân, scope/budget mới và lịch sử kết quả cũ.

## 7. Namespace và bảo vệ V1

- Runs: `artifacts/{dataset}/v2/{experiment_id}/{phase}/seed{seed}/{variant}`.
- Data mới: `data/silver/{dataset}/v2/{data_revision}/`; giữ raw source immutable.
- Configs: `configs/experiments/{dataset}_{study}_v2.yaml`,
  `configs/detector/v2/`, `configs/policy/v2/`; protocols `docs/*_protocol_v2.md`.
- Report/table prefix: `reports/{dataset}_{study}_v2.md`,
  `reports/tables/{dataset}_{study}_v2_`.
- Refuse overwriting an existing experiment directory. Mỗi run snapshot resolved
  config, source/data/checkpoint hashes, seeds, exposures, runtime và status.
- V2-01 controls riêng: `artifacts/v2_plan/01/{capture_id}/`.
- Bảo vệ các roots V1 `artifacts/bgl/`, `artifacts/thunderbird/pilot_v1/`,
  `artifacts/hdfs_v1/baseline_v1/` và raw/silver inputs tương ứng. Model code V2 nếu
  cần đổi phải version và giữ runnable source của V1 trong snapshot.
- Code/config hiện tại chưa bị sửa để cải thiện model trong V2-01. Hai checklist được
  cập nhật trạng thái sau verification, là thay đổi tài liệu được ghi trong completion record.

Các lịch thực nghiệm chi tiết, minimum support, HDFS closure definition và ngày/cutoff
holdout là công việc V2-02 trở đi, chưa bị đánh dấu hoàn tất bởi tài liệu scope này.
