# Checklist V2 — Validation, baseline/OOV và tác động của update

Ngày lập: **19/11/2026**; cập nhật **08/12/2026**. Phạm vi: Thunderbird và HDFS_v1, tiếp nối các lượt thử V1.
**V2-01 hoàn tất 5/5, V2-02 hoàn tất 7/7 thiết kế, V2-03 hoàn tất 6/6, V2-04 hoàn tất 6/6, V2-05 hoàn tất 7/7 scope diagnostic**;
V2-06 giữ chưa chạy (5mục);V2-07 hoàn tất5/5 đóng exploratory;V2 tổng36/41,5mụcV2-06 chưa chạy. `[x]` có evidence tương ứng;
`[ ]` là việc dự kiến, không phải kết quả. Checklist không thay thế protocol/config
được freeze trước mỗi nhóm thí nghiệm.

**Kết quả vòng bổ sung:** [checklist V2R — baseline follow-up](checklist_baseline_followup_v2.md),
V2R27/27 đã xử lýscope:LSA family r3 cókết quả; supervised05.3 deferred/N/A,không chạy.
Kết quả r1/r2 giữ nguyên;r3 có decision riêng. V2-06/operator/policy/holdout vẫn chưa mở. Các mục V2 đã hoàn tất giữ nguyên; V2-06 chưa đủ prerequisites.

Mục tiêu: xác định detector có baseline phù hợp trên domain mới, xử lý lỗi known/OOV,
đo riêng tác động của operator, rồi mới đánh giá quyết định thích nghi. Không đặt mục
tiêu buộc V2 phải thắng V1; kết quả bất lợi vẫn phải được lưu và báo cáo.

## Nền đã có và các giới hạn cần giữ rõ

- [Tổng hợp V1](../reports/external_validation_summary_v1.md),
  [Thunderbird](../reports/thunderbird_pilot_v1.md), [HDFS](../reports/hdfs_baseline_v1.md).
- Thunderbird: 12 runs/3 seeds, đủ bốn methods; proposed thấp hơn static ở cả ba seed.
  Validation hiện có 400.000 dòng nhưng không có alert, chỉ phủ khoảng 8 phút.
- HDFS: 3 static fits; 6 val/test evaluations. Purge 26,32% blocks; fit 3.327 normal
  train blocks. Chưa chạy adaptation policies trên HDFS.
- Test V1 đã được quan sát. Thêm seed hoặc đổi tên thư mục không làm nó thành test
  độc lập mới. Phân biệt **diagnostic**, **development/validation**, **confirmatory test**.
- Thunderbird đánh giá theo dòng; HDFS theo block. Không gán block truth cho mọi dòng,
  không gộp/xếp hạng F1 của hai đơn vị như cùng một metric population.
- Native anomaly labels không phải adaptation ground truth; natural AD/FAR là N/A.
- Xác nhận phạm vi đề cương/GVHD và các historical gaps vẫn theo checklist Draft 2.

## Thứ tự và mức ưu tiên

| Mục | Công việc | Ưu tiên | Phụ thuộc / điều kiện chuyển bước |
|---|---|---|---|
| V2-01 | Bảo toàn và chốt phạm vi | P0 | Bắt đầu trước mọi thay đổi thực nghiệm |
| V2-02 | Thiết kế validation/holdout | P0 | Sau V2-01; nguồn dữ liệu đủ support, chronology rõ |
| V2-03 | Baseline detector | P0 | Sau V2-02; đánh giá/tuning chỉ trên development |
| V2-04 | OOV và novelty | P0 | Audit dùng kết quả V2-03; freeze từng variant |
| V2-05 | Cô lập update | P0 | Diagnostic V1 có thể bắt đầu ngay sau V2-01, song song V2-02 |
| V2R-01…07 | [Baseline follow-up sau V2-03/04](checklist_baseline_followup_v2.md) | P0 cho freeze/calibration/count/audit; model mới có điều kiện | V2R27/27scope; LSA family hoàn tất; supervised05.3 deferred/N/A |
| V2-06 | Đánh giá chính sách thích nghi | P1 | Baseline/operator đã được chọn trên validation; protocol phù hợp đơn vị |
| V2-07 | Chốt đánh giá, report, backup | P0 | Sau các nhóm thực chạy; công khai phần chưa chạy |

Luồng V2 ban đầu: **01 → 02 → 03 → 04 → 06 → 07**.
Luồng diagnostic: **01 → 05 → xác nhận lựa chọn trên validation → 06**.
Không dùng variant thắng trên diagnostic test V1 làm kết luận confirmatory.

**Cập nhật luồng thực tế 19/11:** 01/02/03/04/05 đã đóng theo phạm vi, nhưng baseline
và OOV variant chưa qua gates. Tiếp theo **V2R-01 → (02,03) → 04 → 05 nếu cần → 06 → 07**;
IDs trong luồng này thuộc checklist V2R. Chỉ quay lại V2-06 khi baseline/operator và
availability đủ điều kiện; có thể chốt V2-07 với kết quả âm nếu không mở được policy.

Mỗi mục khi đóng cần ghi **ngày, evidence path, config/code hash, seed và giới hạn**.
**P0** là cần cho scope V2 này; không tự thay mức ưu tiên nghiệm thu của toàn luận văn.

## V2-01 — Bảo toàn V1 và chốt câu hỏi

- [x] **V2-01.1** Snapshot code/configs/protocols, nguồn dữ liệu, metrics, candidate IDs,
  checkpoints và manifests liên quan trước chỉnh sửa; inventory/checksums và backup E.
  Evidence 19/11: snapshot `20261119T105829+0700`, 4.929 payload files (~7,08 GB), Git bundle và working-tree capture; SHA-256 nguồn/bản sao khớp, 18 actual external checkpoints restore từ E bằng snapshot code. Xem [preservation](v2_baseline_preservation.json). Historical BGL gaps vẫn mở.
- [x] **V2-01.2** Lập exposure ledger: dữ liệu nào đã fit, đã tune, đã xem nhãn/EDA,
  đã xem prediction/metrics; phân biệt model seeds với thời kỳ dữ liệu độc lập.
  Evidence 19/11: [ledger 9 cohorts](v2_exposure_ledger.csv), scope §2 và `exposure_evidence.json` trong control directory. Test V1 đã quan sát; Thunderbird remainder chỉ là candidate, chưa reserve holdout. Proposed V1 anchors đều window85; selected UIDs/counts và fingerprints đã pin.
- [x] **V2-01.3** Chốt ba câu hỏi riêng: baseline phát hiện thế nào; OOV gây lỗi gì;
  update làm thay đổi dự đoán thế nào. Chọn primary/secondary metrics đúng đơn vị.
  Evidence 19/11: [scope §3–4](v2_scope_and_exposure.md): Q-B/Q-O/Q-U, event/block units, initial/current vocab groups, paired Δmetrics; normal FPR khác adaptation FAR. Natural AD/FAR N/A.
- [x] **V2-01.4** Chốt namespace/output mới; dự kiến `configs/experiments/*_v2.yaml`,
  `artifacts/<dataset>/v2/`, `reports/*_v2.md`. Không ghi đè input/output V1.
  Evidence 19/11: scope §7 và `configs/experiments/v2_scope_v1.yaml` chốt run/data/config/protocol/report namespaces, refuse-overwrite và V1 protected roots. V2-01 chỉ tạo planning/preservation artifacts.
- [x] **V2-01.5** Chốt phạm vi tối thiểu, seeds, ngân sách chạy và tiêu chí dừng sau
  smoke. Tiêu chí chọn variant/FP budget/recall target phải đặt trước khi chọn kết quả.
  Evidence 19/11: scope §4–6/config r1: diagnostic/development/confirmatory seeds tách rõ; grid nhỏ, A–E matrix, max2 CPU workers và budgets/stop rules. Baseline gates FPR≤1%, recall≥80%, coverage≥99%; operator/OOV constraints được chốt trước tuning V2. Nếu không đạt, ghi failure, không nới gate sau test.

**Hoàn tất khi:** có inventory, exposure ledger, câu hỏi/metrics và phạm vi V2 có thể
kiểm tra; mọi kết quả cũ tiếp tục truy vết được.

Đầu ra dự kiến: `docs/v2_scope_and_exposure.md`,
`docs/v2_baseline_preservation.json` và snapshot/backup manifest.

**Trạng thái:** hoàn tất 5/5. [Scope/exposure](v2_scope_and_exposure.md),
[preservation evidence](v2_baseline_preservation.json). Bản checklist trước khi tick
được giữ trong snapshot payload; bản hoàn tất ở completion record. E cùng máy.

## V2-02 — Validation có support và chronology phù hợp

- [x] **V2-02.1** Chốt sơ đồ **train → detector validation → policy validation → test**;
  có thể dùng nhiều chronological development folds nếu ít dữ liệu. Chốt thời điểm
  model/parser/reference được fit/refit và nhãn nào được phép có ở từng thời điểm.
- [x] **V2-02.2** Thunderbird: chọn development period rộng hơn, có normal/anomaly
  và nhiều khoảng thời gian; đặt trước minimum support/coverage và quy tắc mở rộng.
  Báo prevalence thực; không cân bằng 50/50 tùy tiện hoặc chọn đoạn theo F1.
- [x] **V2-02.3** Chốt Thunderbird holdout ở phần chưa đánh giá ngoài pilot, với cutoff
  và access policy trước khi xem model scores. Không quét label/prediction của test
  để chọn đoạn thuận lợi. Nếu cần EDA labels để chọn support, giới hạn trong development.
- [x] **V2-02.4** HDFS: phân tích lifetime, completion rate, purge, block length và
  class prevalence theo thời gian. So sánh mục tiêu phân loại block hoàn tất với
  mục tiêu phát hiện online; ghi rõ mục tiêu nào protocol mới thực sự đánh giá.
- [x] **V2-02.5** Nếu thử split theo block completion, định nghĩa closure/timeout và
  censoring trước; không coi last timestamp biết từ toàn file là tín hiệu online sẵn
  có. Mỗi lần fit chỉ dùng block/data thực sự khả dụng trước thời điểm đó. Nếu thiếu
  closure đáng tin cậy, giữ phạm vi offline và công khai giả định.
- [x] **V2-02.6** Kiểm tra disjoint event/block IDs, source memberships, chronology,
  complete-context boundaries và parser không reparse quá khứ bằng trạng thái tương lai.
  Xử lý shared source lines nếu có; thống kê dữ liệu bị loại và lý do.
- [x] **V2-02.7** Freeze split/config/checksums và support table. Với HDFS đã xem
  test V1, ghi V2 là exploratory nếu chưa có holdout độc lập phù hợp; không gọi
  re-split cùng dữ liệu đã quan sát là xác nhận độc lập.

**Hoàn tất khi:** có split reproducible, support đạt mức đã chốt hoặc giới hạn được
ghi rõ; nguồn holdout và nhãn availability được xác định trước chạy model selection.

Đầu ra dự kiến: `docs/validation_protocol_v2.md`, split config/manifest,
`reports/tables/validation_v2_support.csv`.

**Evidence 19/11/2026 — V2-02:** [completion](v2_02_05_completion.md),
[validation report](../reports/validation_design_v2.md), `configs/experiments/validation_design_v2.yaml` và
`artifacts/v2_plan/02/validation_design_v2_r1/`. Đã freeze trước đọc thêm development;
chỉ dùng labels/support để chọn cutoff, chưa fit/score/tune model V2-03.

- 02.1/02.2: Thunderbird train2m → detector-val2m (156.363 alerts,63 positive hours)
  → policy-val1,72m (115.922 alerts,84 hours). Đọc5.727.981 dòng trước calendar cutoff,
  giữ5.720.000 complete-window events; 7.981 partial lines được ghi exposure/loại khỏi model inputs.
- 02.3: reserve UTC [01/12/2005,08/12/2005) trước extraction; chưa đọc label/score/support;
  đây là access contract, chưa chứng nhận positive support ở holdout.
- 02.4/02.5: HDFS assignment đủ575.061 traces, chọn **offline recorded-trace task**;
  last-observation chỉ là retrospective proxy. Marker thường đứng trước log về sau,
  không chứng nhận closure online. Source-edge71 blocks được báo riêng, không chọn lọc bỏ.
- 02.6: TB prefix2m bytes và causal parser IDs khớp V1, integer split boundaries/snapshots
  đúng vị trí; HDFS full raw re-audit11.175.629 lines, zero multi-block memberships,
  disjoint block assignment/end-time groups. Materialize full HDFS sequences và actual
  model-context checks trên assignment mới thuộc V2-03, chưa được coi là đã chạy.
- 02.7: split hashes/manifests/support tables và [exposure r2](validation_exposure_v2.csv)
  đã lưu. HDFS vẫn exploratory, không có independent holdout. Anomaly-OOV TB chỉ18/14,
  dưới floor50: **baseline support-ready, subgroup OOV safety chưa đủ support**.

**Trạng thái:** hoàn tất7/7 thiết kế với các giới hạn trên; không đồng nghĩa model/OOV
đạt gates hoặc HDFS sẵn sàng online. V1 exposure ledger được giữ nguyên.

## V2-03 — Baseline detector trước adaptation

- [x] **V2-03.1** Đo lại fixed-V1 anchor trên development split mới; fit normal train,
  chưa bật adaptation. Giữ initial checkpoint chung cho các so sánh cần pairing.
- [x] **V2-03.2** Thêm baseline **OOV-only**; thêm template-frequency nếu phù hợp.
  Cùng train vocabulary/split và đơn vị đánh giá; kiểm tra LSTM bổ sung gì ngoài novelty.
- [x] **V2-03.3** Freeze grid nhỏ cho top-k/context/training budget và selection rule
  trước tuning; ghi số combinations/fit/inference. Chốt validation seeds tách test
  seeds; chọn theo kết quả nhiều seed, không chọn seed tốt nhất.
- [x] **V2-03.4** Thunderbird: so sánh reset context ở ranh giới window với history
  causal liên tục theo host, giữ các yếu tố khác cố định. Test không dùng future events;
  log coverage của host mới, padding và boundary targets.
- [x] **V2-03.5** HDFS: so sánh prefix handling và any-miss với một quy tắc gộp đã
  freeze trên validation. Báo FP/FN theo block length; không silently bỏ short blocks
  hoặc coi thiếu context là normal. Nếu abstain, báo coverage và cách tính metric.
- [x] **V2-03.6** Báo per-seed precision/recall/F1, normal FPR, support, OOV, runtime
  và variance. Chốt baseline theo mục tiêu đã đặt; nếu không đạt, ghi failure và
  điều chỉnh scope thay vì bật adaptation để che vấn đề detector.

**Hoàn tất khi:** baseline có metric/support/coverage và checkpoint rõ; có quyết định
chọn/không chọn dựa trên validation. Không yêu cầu mọi variant phải tốt hơn V1.

Đầu ra dự kiến: `reports/baseline_validation_v2.md`, baseline/config freeze,
per-seed CSV, checkpoints và context tests liên quan.


**Evidence 19/11/2026 — V2-03:** [baseline report](../reports/baseline_validation_v2.md),
[protocol](baseline_validation_protocol_v2.md),
[baseline decision/checkpoints](baseline_detector_freeze_v2.json),
`configs/experiments/baseline_validation_v2.yaml` và
`artifacts/v2_plan/03/baseline_validation_v2_r1/`.

- 03.1: fixed-V1 hyperparameter anchor L10/k9 được refit normal train V2; không gọi
  checkpoint V1 transfer. Adaptation tắt, top-k/context contrasts pairing cùng weights.
- 03.2: OOV-only cùng vocabulary/population, deterministic1 evaluation/domain;
  template-frequency deferred đúng scope, không thêm detector family.
- 03.3: freeze trước fit: contexts10/20, top-k1/3/5/9, five epochs/cap300k,
  seeds101/202/303 và gate/tie rule.12 fits,48 grid+9 contrasts+2 OOV=59 evaluations;
  training budget cố định, không tune seed. Smoke retained, không fit lặp.
- 03.4: Thunderbird reset-window vs continuous causal same-host history trên cùng
  parent weights; warm chỉ prior observed train không đọc label cho inference.
  Context/padding/host/boundary coverage và actual sample arrays đã lưu.
- 03.5: HDFS dựng lại đủ575.061 traces từ raw,423.689 retained sequences khớp V1,
  source memberships disjoint. Prefix-only và fraction>=0.10 contrasts tách riêng;
  short-known abstention explicit, metrics toàn population và coverage/length groups.
- 03.6: per-seed precision/recall/F1/FPR/support/OOV/runtime/variance,59 metric recounts
  và12 unique checkpoint restores đạt. Quyết định gate được ghi trong report/JSON;
  nếu không eligible thì no-adoption, không nới gate hoặc tự mở adaptation.

**Trạng thái:** hoàn tất6/6 đánh giá baseline theo phạm vi; không đồng nghĩa đạt gate.
Chỉ detector-validation dùng selection; policy-validation, HDFS exploratory-eval và
Thunderbird holdout chưa score. HDFS offline exploratory, anomaly-OOV TB n18 chưa đủ
subgroup recall claim. [Exposure r3](baseline_exposure_v2.csv), quality/backup ở
`artifacts/v2_plan/03/baseline_validation_v2_r1/quality/` và `v2_03_backup_verification.json`.
Giám sát RAM ban đầu chỉ đo Windows launcher; observer bổ sung đo descendants từ thời
điểm phát hiện, không chứng nhận peak toàn lượt trước đó. Không thay execution model code.

## V2-04 — Cải thiện OOV có kiểm chứng

- [x] **V2-04.1** Audit OOV lineage: format/normalization, parser cluster mới, template
  mới thực sự, thiếu coverage train hoặc không qua admission. Không gộp mọi nguyên nhân.
- [x] **V2-04.2** Lập bốn nhóm cố định normal-known / normal-OOV / anomaly-known /
  anomaly-OOV theo initial vocabulary; ghi thêm current vocabulary sau update. Với
  HDFS, group theo block truth và OOV presence, không tạo event-level anomaly truth.
- [x] **V2-04.3** Freeze một variant OOV tối thiểu cho vòng đầu: normalization có
  regression checks hoặc novelty triage/admission có điều kiện. Mô tả rõ điểm nào
  thay đổi so với quy tắc V1 `OOV → anomaly`; không kỳ vọng top-k tự sửa OOV.
- [x] **V2-04.4** Nếu admission/quarantine, chỉ dùng thông tin trước thời điểm quyết
  định; kiểm tra recurring benign và recurring/long anomaly. Không dùng nhãn evaluation
  để nhận mẫu, không coi lặp lại là bằng chứng đủ của normal.
- [x] **V2-04.5** Đo FP trên normal OOV, recall trên anomaly OOV/known, thời gian chờ,
  coverage/abstention và selected contamination offline. Không loại OOV khỏi denominator
  rồi báo F1 cải thiện; không tạo mapping template từ dữ liệu tương lai.
- [x] **V2-04.6** Chọn hoặc bác bỏ variant trên validation, lưu mapping/vocabulary
  versions và config. Semantic representation/detector family mới là scope mở rộng
  riêng, không mặc định cần triển khai trong vòng tối thiểu.

**Hoàn tất khi:** có quyết định dựa trên cả FP và recall/coverage; chứng minh được
variant đã làm gì, phần nào vẫn chưa giải quyết, và không học trực tiếp từ test labels.

Đầu ra dự kiến: `reports/oov_study_v2.md`, lineage/group tables, vocabulary snapshots.


**Evidence 19/11/2026 — V2-04:** [OOV report](../reports/oov_study_v2.md),
[protocol](oov_study_protocol_v2.md), [decision](oov_variant_decision_v2.json),
`configs/experiments/oov_study_v2.yaml`, `artifacts/v2_plan/04/oov_study_v2_r1/`.
Seeds101/202/303; code/config/data hashes trong freeze trước catalogue/scoring.

- 04.1: TB56/HDFS21 OOV parser IDs. Train-seen nhưng excluded khỏi normal fit:
  TB2 IDs/10 events; HDFS17 IDs/943 memberships. Parser mới sau source horizon:
  TB54 IDs/2.078 events; HDFS2 IDs/2 memberships; HDFS2 IDs/8 memberships là preexisting
  parser IDs ngoài available train traces. First-source recomputation đạt. Chưa coi
  unresolved canonical signatures là semantic novelty ground truth.
- 04.2: bốn initial groups giữ nguyên denominators, initial/current vocabulary979/18
  không đổi; HDFS truth theo block/OOV presence, không gán block truth cho event truth.
- 04.3: một variant frozen/domain — narrow parameter signature, normal-train-only,
  exact component/signature, >=5 quan sát, >=2 host/block, unique train template.
  Alias chỉ current target trong original logits/context, không thay history/SGD.
- 04.4: N/A admission/quarantine vì variant không có nhánh này. Regression checks:
  repeated unknown không mở catalogue, future observations không sửa mapping,
  severity/status/count giữ nguyên; recurrence audit không dùng làm normal GT.
- 04.5: đủ6 evaluations,0 new detector fits;0/2.088 TB và0/953 HDFS aliases accepted.
  Predictions/known decisions/coverage100% giữ nguyên; groups, FP/FN, bounds, request
  lineage, raw signature proof và source labels joined offline đã lưu. Wait0;
  selected contamination N/A vì không selection/admission/SGD. TB anomaly-OOV18<50,
  HDFS normal-OOV3<100: safety/improvement nhóm này inconclusive, không pass.
- 04.6: reject variant cả2 domains vì không cải thiện OOV FPR, baseline gates vẫn fail.
  TB loại hết normal-OOV FP vẫn FPR2,21–4,43% từng seed; HDFS OOV-only contrast không
  sửa FN known-only, recall tối đa54,26% mean. Không nới normalizer/support sau kết quả.

**Trạng thái:** hoàn tất6/6 phạm vi audit/variant đã đăng ký, là negative/no-op result,
không phải OOV đã được giải quyết. [Exposure r4](oov_exposure_v2.csv);83 tests và
quality logs trong controls. Backup E với SHA-256 readback: `v2_04_backup_verification.json`.
V2-06 chưa đủ prerequisites; V2-07 chưa thực hiện. Holdout/policy-val vẫn chưa score.

## V2-05 — Cô lập tác động của update, ưu tiên Thunderbird

Diagnostic đầu tiên dùng **checkpoint và first/only update V1 của Thunderbird**.
Đây là phân tích trên dữ liệu đã quan sát, không phải một test V2 độc lập. Có thể
làm ngay sau V2-01, không cần chờ thiết kế split mới. Không tự đổi context/threshold
đồng thời với update trong matrix này.

| Arm | Intervention | Các yếu tố cần giữ cố định |
|---|---|---|
| A | Không update | M0, stream và khoảng đánh giá chung |
| B | Mở rộng vocabulary, chưa SGD | Cùng new IDs và expansion seed như C/D/E |
| C | V1 update: incoming tail + recent replay, 5 epochs | Tái tạo đúng IDs/pool/arrays của V1 |
| D | Như C, 1 epoch | Cùng expanded initial state, training arrays, optimizer initialization và shuffle rule |
| E | Như C, representative replay thay recent replay | Cùng incoming, expansion, budget, epochs và quy tắc dựng context |

Arm B chỉ là diagnostic: lớp mới chưa huấn luyện có thể làm thay đổi logits/top-k.
Không gọi nó là vocabulary fix deployable. Arm E chỉ lấy replay từ pool khả dụng
trước t và known-to-M0, ví dụ offline normal train, để tránh vô tình đổi cả vocabulary.
Nếu không giữ được một yếu tố cố định, phải ghi confound và giới hạn diễn giải.

- [x] **V2-05.1** Freeze M0 trước update, thời điểm t, selected UIDs và evaluation
  horizon sau t; cố định old-regime validation probe không dùng fit/update. Nhãn
  chỉ được join offline sau selection. Không chấm hiệu quả chỉ trên chính buffer học.
- [x] **V2-05.2** Reconstruct C từ dữ liệu/checkpoint V1; kiểm tra fingerprint và khớp
  saved post-update predictions/state trong sai số đã chốt trước khi mở các arms mới.
- [x] **V2-05.3** Freeze A–E, seeds và replay sampling rule. Không để các arms trigger
  thêm update hoặc tự chọn lại mẫu trong cùng horizon; reference/rebase giữ cùng rule.
  Tác động model và tác động thay đổi các quyết định về sau là hai thí nghiệm khác nhau.
- [x] **V2-05.4** Log riêng observed → selected → effective incoming → old replay →
  pool/dedup → sampled targets → epoch exposures; lưu UIDs/context arrays/vocabulary,
  optimizer reset, epochs, steps và runtime. V1 lấy tối đa incoming tail 20k + old
  replay 20k trước dedup, không mặc định học toàn bộ selected hoặc cap 300k.
- [x] **V2-05.5** Chạy paired matrix A–E trên đủ 3 V1 seeds; chấm cùng future horizon
  và old-regime probe. Báo ΔFP/ΔFN/ΔF1/recall theo initial-known/OOV; không di chuyển
  group denominator khi vocabulary mở rộng. Kiểm tra copied weights và static no-op.
- [x] **V2-05.6** Lập conclusion table: vocabulary expansion, training intensity hay
  replay intervention thay đổi kết quả gì. Phân biệt quan sát, intervention effect
  trong protocol và giả thuyết cơ chế; không quy nguyên nhân từ contamination = 0.
- [x] **V2-05.7** Nếu cần, đăng ký riêng một follow-up cho incoming crop hoặc context
  reconstruction; mỗi lần đổi một yếu tố. Operator muốn dùng ở V2 phải được chọn/xác
  nhận trên development validation mới, không chọn chỉ vì thắng trên diagnostic test V1.

**Hoàn tất khi:** C tái tạo được V1 và đủ matrix đã freeze hoặc có failure log rõ;
mỗi arm có checkpoint/data lineage/common evaluation. Một outcome xấu vẫn là kết quả.

Đầu ra dự kiến: `docs/update_intervention_protocol_v2.md`,
`reports/update_intervention_v2.md`, arm matrix CSV và before/after snapshots.

**Evidence 19/11/2026 — V2-05:** [update report](../reports/update_intervention_v2.md),
`docs/update_intervention_protocol_v2.md`, `configs/experiments/thunderbird_update_intervention_v2.yaml`,
`artifacts/thunderbird/v2/update_intervention/diagnostic/verification.json`.

- 05.1/05.2: M0/source selected IDs ởwindow85 đã pin, common future86–199 và old-probe40–79.
  C khớp exact V1 final fingerprint/predictions/scores cả3 seeds trước release arms khác;
  A khớp static V1. Chấm trên future/probe, không dùng chính training buffer làm gain.
- 05.3/05.4: đủ15 arms, arrays/UID pools/training exposure/steps/checkpoints được lưu;
  20k incoming +20k replay →40k targets,395 steps/5 epochs hoặc79 steps/1 epoch.
  Labels chỉ join offline; actual pools source-labeled contamination0.
- 05.5: independent metric recount và15 checkpoint restores đạt, C/D arrays giống nhau,
  D weights khớp C epoch1. Vocabulary871 giữ nguyên nên B là exact no-op=A.
- 05.6: future mean F1 A/B .025697, C .018997, D .021393, E .027556;
  E normal FPR vẫn41,06% và anomaly-known support0, không chứng minh đạt gates hoặc
  giữ recall trên known anomalies. Replay intervention không cô lập coverage/context mediation riêng.
- 05.7: đóng **quyết định scope có điều kiện** — chưa mở crop/context follow-up,
  không adopt/chọn operator từ diagnostic test V1. Nếu thử thêm phải đăng ký protocol;
  operator validation/adoption vẫn là prerequisite cho V2-06, chưa được coi đã thực hiện.

**Trạng thái:** hoàn tất7/7 trong scope diagnostic A–E, không phải confirmatory hoặc
operator deployable. Chạy song song với02 có overlap evidence. 75 tests/Ruff/mypy35/45 YAML đạt;
[backup verification](v2_02_05_backup_verification.json) ghi SHA-256 readback E, cùng máy.

## V2-06 — Chính sách thích nghi sau khi baseline/operator sẵn sàng

- [ ] **V2-06.1** Freeze detector/OOV/operator từ validation, chốt fit/refit boundary,
  initial checkpoint pairing và reference initialization. Nếu score/triage semantics
  thay đổi, hiệu chỉnh drift/anomaly evidence trên validation trước so policy.
- [ ] **V2-06.2** HDFS: định nghĩa block availability, window unit, complete-block
  context, candidate selection và replay budget. Không cắt block giữa training buffers
  mà không mô tả tác động; log targets/steps thực tế thay vì chỉ block counts.
- [ ] **V2-06.3** Chốt controlled validation scenarios: ổn định, frequency drift,
  benign emergence, anomaly ngắn và anomaly kéo dài hơn persistence threshold. Ground
  truth tạo/lưu độc lập trước chạy policy; validation/test pools và seeds được tách.
- [ ] **V2-06.4** So static/periodic/naive/proposed trên cùng streams, seeds, detector,
  OOV rule, operator và evaluation horizon. Lúc này mới cho policy tự quyết định thời
  điểm update; không gọi fixed-time diagnostic arms là deployable policy baseline.
- [ ] **V2-06.5** Báo F1, update requests/successes, cost, contamination offline;
  AD/FAR chỉ khi có adaptation GT, với denominator/censoring/misses rõ. Natural
  chronology giữ AD/FAR N/A; labels không vào trigger/selection/model update.

**Hoàn tất khi:** kết luận về policy tách được khỏi việc thay detector/operator,
đúng đơn vị và đúng loại ground truth. Nếu prerequisites không đạt, ghi nhóm này chưa chạy.

Đầu ra dự kiến: per-domain policy protocol, manifests và `reports/adaptation_v2.md`.

## V2-07 — Freeze cuối, report và backup

- [x] **V2-07.1** Trước test confirmatory, khóa configs/code/seeds/checkpoint strategy,
  metric selection và data access; ghi nguồn holdout chưa dùng. Nếu chưa có holdout
  độc lập, báo exploratory kết thúc đúng phạm vi, không đổi nhãn thành confirmatory.
- [x] **V2-07.2** Chạy ma trận cuối theo scope đã chốt, lưu mọi seed/failure; kiểm tra
  source pairing, leakage, metric recount, snapshots và tests thích hợp với code đổi.
- [x] **V2-07.3** Báo riêng frozen-V1 transfer, V2 domain calibration và diagnostics;
  so sánh cùng split/unit khi có thể, không gộp F1 log/block hay coi windows/probes là
  independent n. Số liệu variance theo model seed không thay uncertainty theo thời gian/domain.
- [x] **V2-07.4** Cập nhật kết luận/RQ và limitations dựa trên scope thực chạy; giữ
  failure cases, short-block coverage, prevalence/OOV/lifetime effects và phần chưa cô lập.
- [x] **V2-07.5** Đóng gói code/configs/data references/checkpoints/predictions/report;
  backup E và đọc lại SHA-256. E là bản sao cùng máy, không gọi là off-machine/cloud.
  Cập nhật [checklist tổng](../checklist.md) bằng evidence, không chỉ bằng kế hoạch.

**Hoàn tất khi:** kết quả tái kiểm chứng được và claims khớp evidence, kể cả khi
không chứng minh được V2 cải thiện. Không tự đánh dấu các nhóm chưa chạy là hoàn tất.

## Scope tối thiểu của vòng V2 r1

1. V2-01 và diagnostic V2-05 trên Thunderbird hiện có.
2. V2-02, rồi fixed-V1/OOV-only anchors và một grid baseline nhỏ ở V2-03.
3. Một OOV variant có validation ở V2-04; không mở đồng thời nhiều detector family.
4. Chỉ mở V2-06 khi baseline/operator/protocol availability đáp ứng điều kiện đã chốt.
5. V2-07 luôn cần cho mọi phạm vi đã thực chạy, kể cả kết quả âm hoặc exploratory.

**Vòng bổ sung đã chạy scope NLL/PCA/coverage ngày04/12/2026:** xem [V2R](checklist_baseline_followup_v2.md).
Ưu tiên reuse cached NLL → count/length normal-only → training coverage/sampling;
chỉ mở một model family mới khi cần. Gates FPR≤1%/recall≥80%/coverage≥99%, split,
holdout access và kết quả lịch sử giữ nguyên. Budget V2R-01 đã khóa:2 fits/26 evaluations
bổ sung, không dùng lại trần fits/evaluations V2 r1 như chưa tiêu thụ.


### V2R kết quả04/12/2026

[Report](../reports/baseline_followup_results_v2r.md):2fits/26evals và2train-only audits; no-adoption cả hai domain theo gates cũ. V2R-04 sampler và05 family deferred; V2-06 chưa chạy. Policy-validation/holdout giữ chưa score. [Readiness](baseline_followup_decision_v2r.json); [backup](v2r_results_backup_verification.json). V2 lịch sử31/41 giữ nguyên; tiến độ bổ sung xem checklistV2R.


### V2R-04.3/04.4 ngày05/12/2026

[Sampling report](../reports/coverage_sampling_results_v2r_r2.md):thêm3fits/6evals; progress24/27, family05deferred. [Decision](coverage_sampling_decision_v2r_r2.json); [backup](coverage_sampling_backup_v2r_r2.json). Không mở V2-06/policy/holdout.


### V2R-05 r3 ngày05/12/2026

[Report](../reports/semantic_lsa_results_v2r_r3.md):3LSA compositefits/12evals. [Decision](semantic_lsa_decision_v2r_r3.json);[backup](semantic_lsa_backup_v2r_r3.json). V2R27/27 xử lýscope(05.3deferred/N/A);V2 lịch sử31/41 chưa tựđóng. Policy/holdout chưa mở.


## Chốt08/12/2026 — V2-07 theo scope exploratory đã thực chạy

[Báo cáo cuối](../reports/final_validation_v2.md),
[readiness freeze](final_validation_v2_decision.json),
[RQ update](rq_traceability_v2_closure.md),[restore](final_validation_v2_reproduction.md).

-07.1:freeze archive/readiness của phạmvi thựcchạy,không tạo confirmatory test giả;
  TBholdout reserved/unopened supportunknown,HDFS chưa cóholdout độc lập.
-07.2:đối chiếu các ma trận đã đăng ký/chạy ởV2/V2R cùngquality/restore/recount logs;
  không tạo policy matrix hoặc modelruns mới. Lượt đóng0fits/0evals/0forwards.
-07.3/07.4:báo riêngBGL,V1transfer,V2development,A–E vàV2R;giữnegative/null outcomes,
  sample/unit/support vàhistorical primarycheckpoint gaps. RQcanonical giữ nguyên.
-07.5:đãreadback SHA-256 toàn8archives vàgóimới;[verification](final_validation_v2_backup.json).

V2-06.1…06.5 giữ[]:baseline/operator/reference/availability/adaptationGT chưa đủ.
V2R27scopeđã xửlý có05.3deferred/N/A;không cósupervisedfit hoặcpolicy/holdout mới.
