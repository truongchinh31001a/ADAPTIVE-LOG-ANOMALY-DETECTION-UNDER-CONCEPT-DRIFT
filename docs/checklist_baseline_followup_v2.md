# Checklist V2R — Cải thiện baseline sau V2-03/04

Ngày lập: **19/11/2026**. Trạng thái: **27/27 đã xử lý theo scope (05.3 deferred/N/A, không chạy supervised)**.
V2R-01 đã hoàn tất4/4: [protocol](baseline_followup_protocol_v2r.md), [freeze report](../reports/baseline_followup_freeze_v2r.md).
Protocol/config/execution code cho NLL, count PCA và coverage audit đã khóa;
Cập nhật04/12/2026: V2R-02/03 và04.1 audit đã chạy; thêm2 fits/26 evaluations.
r1/r2 giữ nguyên. Cập nhật05/12:r3LSA family đã chạy; supervised05.3 được đóng theo nhánhdeferred/N/A.

`V2R` phân biệt vòng bổ sung với các mục V2 đã đóng. Giữ nguyên kết quả âm, configs,
checkpoints và manifests của V1/V2; không mở lại checkbox cũ để che lịch sử thử nghiệm.
Checklist chính: [V2](checklist_external_validation_v2.md), [Draft 2](../checklist.md).

## Điểm xuất phát và thứ tự

- [V2-03](../reports/baseline_validation_v2.md): Thunderbird diagnostic L20/k9
  continuous có mean F1 **0,844339**, FPR **3,1733%**, recall **100%**; HDFS L20/k9
  có mean block-F1 **0,662889**, FPR **0,2172%**, recall **54,2588%**. Cả hai chưa
  đạt gate, không gọi là baseline đã được chọn để triển khai.
- [V2-04](../reports/oov_study_v2.md): target-only parameter alias không nhận alias
  nào và giữ nguyên predictions. Sửa riêng OOV, khi known decisions giữ nguyên,
  không đủ giải quyết false positive Thunderbird hoặc FN known-only HDFS. Kết quả
  này không bác bỏ mọi phương pháp dùng ngữ nghĩa hoặc mọi detector family khác.
- NLL liên tục đã có trong event evidence của ba seeds; quy tắc quyết định trước đó
  dùng top-k. Train cap 300.000 targets chưa được audit đầy đủ về coverage mẫu ít gặp.

| Thứ tự | Mục | Ưu tiên | Điều kiện |
|---|---|---|---|
| 1 | V2R-01 — Khóa phạm vi và ngân sách bổ sung | P0 | Trước mọi scoring/tuning mới |
| 2a | V2R-02 — Thunderbird: hiệu chỉnh NLL | P0 | Tái sử dụng cached scores, chưa cần fit mới |
| 2b | V2R-03 — HDFS: count/length baseline | P0 | Cùng frozen block assignment; normal-only |
| 3 | V2R-04 — Training coverage và lấy mẫu | P0 audit; thử variant có điều kiện | Sau audit; ưu tiên nếu hai nhánh trên chưa đủ |
| 4 | V2R-05 — Biểu diễn/mô hình mới | P1, có điều kiện | Chọn tối đa một family, protocol/budget riêng |
| 5 | V2R-06 — Chốt baseline và điều kiện adaptation | P0 | Có đủ kết quả của scope thực chạy |
| 6 | V2R-07 — Report và backup | P0 | Kể cả khi không variant nào đạt gate |

Luồng: **01 → (02, 03) → 04 → 05 nếu cần → 06 → 07**.
Hai nhánh 02/03 độc lập về phương pháp; chỉ chạy đồng thời nếu budget đã freeze cho phép.
V2-06 không tự mở sau V2R: còn phải xác nhận operator và protocol availability.

## Quy tắc giữ nguyên

Chỉ dùng **train và detector-validation V2**. Policy-validation, HDFS exploratory
evaluation và Thunderbird holdout vẫn chưa score; quyền mở chúng phải theo protocol
riêng. Detector-validation đã được quan sát nhiều lần, vòng này vẫn là development,
không phải xác nhận độc lập. Không đổi split, prevalence, nguồn dữ liệu hay threshold
theo kết quả holdout. HDFS giữ phạm vi **offline recorded-trace classification**;
last-observed timestamp không trở thành online closure.

Giữ seeds development **101/202/303**, chọn config/rule từ toàn bộ seeds, không chọn
best seed. Phương pháp deterministic chỉ tính một lần fit/evaluation thực tế;
không lặp predictions để tạo n=3 giả. Giữ bốn initial-known/OOV groups, event/block
denominators, short blocks và báo coverage/abstention. Không gán block truth cho log.

Gate mỗi seed: **normal FPR ≤1%, anomaly recall ≥80%, coverage ≥99%**. Chọn eligible
variant có mean F1 cao nhất; tie trong 0,005 theo FPR, inference cost, config ID như
scope V2. Không có eligible thì ghi failure/no-adoption. Recall subgroup cần ≥50
anomalies; normal-OOV FPR cần ≥100 units. TB anomaly-OOV n18 và HDFS normal-OOV n3
vẫn không đủ cho positive subgroup claims; seed mới không bổ sung support dữ liệu.

## V2R-01 — Freeze vòng bổ sung

- [x] **V2R-01.1** Chốt hypotheses riêng: NLL calibration có giảm FP known ở TB không;
  count/length có bắt FN known-only HDFS không; training sampling có thiếu normal
  contexts ít gặp không. Lập baseline đối chứng và outcome có thể bác bỏ từng giả thuyết.
- [x] **V2R-01.2** Pin source/data/split/checkpoint/cached-score hashes và exposure r4;
  kiểm tra UID, score–label alignment, finite NLL, chronology và label-free model inputs.
  Tạo namespace/output mới, refuse-overwrite; giữ nguyên bản V2 r1.
- [x] **V2R-01.3** Đăng ký budget **bổ sung**, ghi cả cumulative và incremental counts:
  đã có 12 baseline fits/59 evaluations, 6 OOV evaluations/0 fits và 15 historical
  update arms. Đếm từng config/threshold × seed dù dùng chung scores; PCA/prototype
  training cũng là detector fit. Khóa grid nhỏ, trần fits/evaluations và stop rules;
  không coi budget r1 còn nguyên. Kế thừa CPU 1 Torch thread/worker, tối đa2 workers,
  aggregate RSS≤22GiB, Dfree≥15GiB/Efree≥20GiB, smoke≤10min, run≤30min, stage≤2h.
  Chốt cả trần workspace bổ sung; kế thừa mức ban đầu12GiB nếu chưa có revision khác.
- [x] **V2R-01.4** Freeze protocol/config/code cho scope đầu gồm 02/03 và coverage audit;
  quy định selection/tie rule, metric/support và resource monitoring trước dispatch.
  Nhánh 04 có retraining/05 có model family mới cần freeze cụ thể trước khi mở.

**Hoàn tất khi:** có protocol/config/hash/budget kiểm tra được; không đồng nghĩa đã
chạy calibration, count model hoặc được phép mở policy/holdout.


**Evidence 19/11/2026 — V2R-01:** [freeze report](../reports/baseline_followup_freeze_v2r.md),
[protocol](baseline_followup_protocol_v2r.md), `configs/experiments/baseline_followup_v2r.yaml`,
`artifacts/v2r/01/baseline_followup_v2r_r1/`.

- 01.1: H-NLL/H-COUNT/H-COVER có parent controls và failure outcomes riêng trong protocol.
- 01.2:74 input hashes và45 execution files sealed;6 cached populations/UID–truth–OOV
  alignments đạt;6 source +6 upstream E checkpoint restores khớp. NLL finite/nonnegative,
  scale normal-train positive; normal-training target schema/membership và block source
  mapping đạt. Exposure r4 pin nguyên trạng, chưa tạo threshold hoặc predictions mới.
- 01.3: additive cap2 detector fits/26 evaluations: TB6 multipliers×3seeds=18,
  HDFS2 feature views×4 quantiles=8. Cumulative V2/V2R baseline14 fits/85 evaluations,
  baseline+OOV91;15 historical arms ghi riêng. Coverage audit0 fits/0 evaluations;
  sampler retraining/model family mới chưa có allowance trong revision này.
- 01.4: engine và CLI cho calibrate/count/coverage đã implement, unit fixtures/quality
  đạt;88 tests, mypy38,48 YAML configs. Gates/split/units/OOV/support giữ nguyên.
  Raw length=sum counts; contrast HDFS khóa relative counts vs relative counts+log1p(length),
  StandardScaler normal-only/full-SVD PCA95%; không gọi là raw-count LogAnomaly reproduction.

**Trạng thái tại mốc19/11/2026:** hoàn tất4/4 freeze/preflight, chưa thực hiện V2R-02/03/04. Toy model
fits trong tests không phải scientific runs. Backup mới với source/control evidence,
upstream data/checkpoint references và SHA-256 readback: `v2r_01_backup_verification.json`.

## V2R-02 — Thunderbird: hiệu chỉnh score NLL

- [x] **V2R-02.1** Lấy cached NLL của parent L20/k9 continuous cho đủ ba seeds; xác minh
  cùng event UIDs, original host history, initial vocabulary và detector-validation.
  Dùng NLL liên tục, không nhầm `normalized_score()` nhị phân với probability/NLL.
- [x] **V2R-02.2** Freeze một grid ngưỡng nhỏ và rule chọn chung trước sweep. Chỉ thay
  quyết định trên known targets; giữ rule OOV→anomaly để tách calibration khỏi OOV.
  Không chọn ngưỡng theo seed thắng nhất hoặc nới FPR/recall sau khi thấy failure.
- [x] **V2R-02.3** Báo frontier FPR–recall, precision/F1, FP/FN, coverage và bốn groups
  theo seed/time bin. So với top-k9 trên cùng population; ghi rõ trade-off khi recall
  giảm để đổi lấy FPR. Chọn theo gate từng seed, không chỉ best F1 pooled.
- [x] **V2R-02.4** Lưu threshold/config/version, per-event predictions, per-seed tables,
  recount và quyết định feasible/no-feasible. Ghi actual new fits=0 nếu chỉ reuse scores;
  không gọi phép sweep là một lần evaluation duy nhất hoặc một kết quả test mới.

**Hoàn tất khi:** biết cached score có operating point đạt gate hay không. Đây là
phương án calibration của project, chưa phải reproduction nguyên bản một paper.

## V2R-03 — HDFS: baseline count và độ dài block

- [x] **V2R-03.1** Dựng features từ toàn recorded trace: relative template counts và
  log1p(block length) theo protocol r1; giữ frozen assignment/source memberships. Feature vocabulary, scaler/IDF
  chỉ fit trên normal train; freeze cách biểu diễn OOV/OTHER, không học cột từ tương lai.
- [x] **V2R-03.2** Chọn **một** detector normal-only chi phí thấp: PCA reconstruction
  hoặc distance-to-normal prototypes. Freeze cách chuẩn hóa/count transform, hyperparameters,
  threshold grid và runtime budget. Không mở đồng thời nhiều thuật toán để chọn kết quả đẹp.
- [x] **V2R-03.3** So relative-count-only với relative-count+log-length theo contrast đã freeze, cùng detector
  và population. Báo actual fits; dùng deterministic seed treatment đúng thực tế.
  Đối chiếu L20/k9 và OOV-only đã có; không lặp lại thí nghiệm bỏ prefix/miss fraction.
- [x] **V2R-03.4** Báo block precision/recall/F1/FPR, bốn groups, length bins, short-block
  coverage và FN known-only được bắt thêm/mất đi. Không bỏ short blocks, không biến
  block-length correlation thành bằng chứng online completion hay anomaly semantics.
- [x] **V2R-03.5** Lưu feature schema, fitted state, scaler/threshold và predictions;
  kiểm tra restore/recount, source pairing và quyết định chọn/bác bỏ theo gates.
  Nếu model dùng toàn block, kết luận tiếp tục giới hạn ở offline classification.

**Hoàn tất khi:** có bằng chứng tín hiệu count/length có bổ sung cho next-event model
trên split V2 hiện tại hay không, không suy từ F1 của paper hoặc random split.

## V2R-04 — Coverage training targets và một sampling contrast

- [x] **V2R-04.1** Audit all normal train → candidate contexts → sampled300k → epoch
  exposures theo template, host/block và time bin. Báo nhóm ít gặp, coverage bị mất,
  duplicate exposures và rule nối context sau normal filtering; đây là audit, chưa
  chứng minh frequency bias gây ra lỗi trên validation.
- [x] **V2R-04.2** Dựa trên audit, quyết định có thử **một** normal-train sampler cân
  bằng template/context hay không; ưu tiên Thunderbird. Freeze rule/support/cap trước
  chạy. Nếu không có evidence phù hợp, ghi không mở retraining và lý do.
- [x] **V2R-04.3** Nếu chạy, giữ architecture/context/vocab, 300k targets, epochs, steps,
  learning rate và seeds như đối chứng; chỉ đổi sampler. Lưu UIDs/arrays/exposures;
  oversampling phải báo unique targets lẫn số lần tiếp xúc, không coi là dữ liệu mới.
- [x] **V2R-04.4** Chấm paired FP/FN/F1/recall/FPR và support từng group; tách tác động
  sampler khỏi calibration bằng decision rule đã freeze. Giữ cả seed bất lợi và
  quyết định reject nếu không đạt gate. Gọi đây là sampling contrast lấy cảm hứng
  chống frequency bias, **không gọi là tái hiện LogSD đầy đủ**.

**Hoàn tất khi:** có coverage ledger và quyết định có evidence về sampler; nếu mở
retraining thì có đủ paired results/checkpoints, nếu không mở phải ghi rõ phạm vi.

## V2R-05 — Biểu diễn/mô hình mới, chỉ khi cần

- [x] **V2R-05.1** Nếu 02/03/04 chưa đủ, chọn tối đa **một** family normal-only mới cho vòng kế:
  LogSD đầy đủ hoặc semantic-input normal-only detector. Ghi lý do chọn, pretrained
  encoder/corpus/version nếu có, label regime, compute budget và protocol mới trước fit.
- [x] **V2R-05.2** Freeze train-only representation/IDF và regression cases error/negation;
  không dùng semantic similarity đơn thuần để whitelist normal. TB event tại t chỉ dùng
  current message/prior history; full-sequence bidirectional inference chỉ áp dụng cho
  HDFS offline hoặc một task/latency khác được công khai, không trộn metric populations.
- [x] **V2R-05.3** Nếu cần, chọn một RF/LogRobust làm đối chứng có nhãn, đăng ký riêng
  protocol/budget và normal+
  anomaly labels từ **train**, cùng split/unit; không lấy validation anomalies vào fit.
  Báo là supervised reference, không thay ngầm normal-only objective hoặc coi là
  bằng chứng cải thiện adaptation. Nhánh không mở ghi deferred/N/A kèm lý do.

**Hoàn tất khi:** nhánh được chọn có protocol và kết quả theo đúng label regime,
hoặc quyết định không mở nhánh có lý do. Checklist này không tự dispatch model family mới.

## V2R-06 — Chốt baseline và kiểm tra điều kiện V2-06

- [x] **V2R-06.1** Tổng hợp các candidates thực chạy trên cùng split/unit, đủ seeds
  hoặc đúng deterministic treatment; chọn/bác bỏ theo gates và tie rule đã freeze.
  Báo mean/SD theo model seed, time bins chỉ là mô tả, không coi là independent n.
- [x] **V2R-06.2** Freeze detector/score/threshold/feature versions, checkpoint strategy
  và known/OOV semantics của baseline đủ điều kiện. Không có eligible thì giữ failure,
  ghi no-adoption và rút scope; không đổi gate để cho qua.
- [x] **V2R-06.3** Đánh giá nhu cầu xác nhận lại operator/reference/trigger khi score hoặc
  detector đổi. Operator E thắng diagnostic V1 chưa đủ để adopt; detector count/semantic
  cũng không mặc nhiên dùng được SGD operator của DeepLog. Operator validation phải
  có protocol riêng trước khi dùng policy-validation hoặc chạy policy matrix.
- [x] **V2R-06.4** Ghi readiness riêng từng domain: baseline gate, operator validation,
  causal availability, windowing và controlled adaptation GT. Chỉ mở V2-06 khi đủ;
  HDFS offline không được gọi là online adaptation. Nếu chưa đủ, ghi phần chưa chạy
  và chuyển sang V2-07 để chốt phạm vi đã thực hiện, không tự mở test.

## V2R-07 — Report, preservation và backup

- [x] **V2R-07.1** Viết report baseline follow-up với hypothesis → experiment → outcome
  → limitation; tách nguồn paper, đề xuất lấy cảm hứng và reproduction thực sự.
  Giữ toàn bộ negative/no-op outcomes, accounting từng nhánh chạy/deferred và label regime.
- [x] **V2R-07.2** Lưu config/code/data hashes, actual fits/evaluations/threshold candidates,
  predictions/checkpoints/features và exposure revision. Chạy checks phù hợp với code
  đổi, metric recount/restore khi có model mới; không cập nhật test thành development.
- [x] **V2R-07.3** Cập nhật checklist V2/Draft 2 theo evidence; inventory và backup E có
  SHA-256 readback, không sửa payload backups cũ. Ghi E cùng máy, artifacts cần để
  reproduce và prerequisites nào vẫn mở trước policy/confirmatory evaluation.

## Cơ sở nghiên cứu và phạm vi áp dụng

Các tài liệu dưới đây đã được đối chiếu trong lượt tra cứu **19/11/2026**. Chúng là
cơ sở chọn giả thuyết, không phải evidence rằng project đã đạt gate:

| Nguồn gốc | Ý tưởng dùng cho checklist | Giới hạn |
|---|---|---|
| [LogAnomaly, IJCAI 2019](https://ijcai.org/proceedings/2019/658) | Kết hợp sequential và quantitative patterns; gợi ý tín hiệu count cho HDFS | Count/length baseline không phải bản tái hiện đầy đủ LogAnomaly |
| [Critical Review, 2023](https://arxiv.org/abs/2309.02854) | Phân tích event counts, sequence lengths và giới hạn benchmark | Không suy rằng count model chắc chắn thắng trên split V2 |
| [LogSD, FSE 2024](https://arxiv.org/abs/2404.11294) | Frequency-based masking để giảm bias do log phổ biến; gợi ý coverage audit | Sampler cân bằng không đồng nghĩa dual-network/self-supervised LogSD |
| [LogRobust, FSE 2019 — author PDF](https://hongyujohn.github.io/FSE19b.pdf) | Semantic vectors và attention BiLSTM cho log instability | Bản gốc dùng nhãn huấn luyện; full-sequence context không tự phù hợp TB event-online |
| [Comprehensive Study, EMSE 2025](https://link.springer.com/article/10.1007/s10664-025-10669-3) | RF là đối chứng có nhãn chi phí thấp đáng xét | Supervised reference phải tách normal-only baseline |
| [Comparative Study, CNSM 2025](https://dl.ifip.org/db/conf/cnsm/cnsm2025/1571164872.pdf) | So sánh shuffled/sequential và ảnh hưởng preprocessing | Giữ split/units V2; không lấy F1 benchmark làm cam kết |

NLL calibration ở V2R-02 là đề xuất dựa trên cached continuous scores của project;
không gán phương pháp cụ thể này cho một paper ở bảng trên. Mọi cải thiện vẫn phải
được kiểm tra trên detector-validation; holdout không được dùng để chọn hướng tiếp.


## Cập nhật 04/12/2026 — Scope đã được người dùng xác nhận cho tiếp tục

[Kết quả](../reports/baseline_followup_results_v2r.md),
[decision/readiness](baseline_followup_decision_v2r.json),
[exposure revision mới](baseline_followup_exposure_v2r.csv).

-02:18 cached-NLL evaluations,0fits/forwards. NLL×2 F1mean0,947326; recall99,4807%;
  meanFPR0,8960%, nhưng seeds101/202 FPR1,0370%/1,0107%. No-adoption từng-seed gate.
-03:2 actual deterministic PCA fits/8evaluations. q0,95 recall97,8286% nhưngFPR2,8001%;
  q0,99 đạtFPR nhưng recall47,93–49,24%. Không feature view nào đủ gate.
-04.1:2training-only audits; TB mất170/979train templates, HDFS giữ18/18 nhưng
  thiếu context/block sampling coverage. Hash64 không chứng minh uniqueness tuyệt đối.
-04.2:đã quyết định chưa mở retraining trong r1. Có deficits cần điều tra, chưa có
  evidence nhân quả; sampler rule/budget mới chưa đăng ký.04.3/04.4 giữ mở/deferred.
-05:cả3tasks deferred, không mở family mới trong scope được phép. Chưa đánh dấu x.
-06:đánh giá readiness hoàn tất theo nhánh failure:không chọn/freeze baseline mới,
  không đổi gates. Operator/reference/availability/adaptationGT chưa sẵn sàng;
  V2-06,policy-validation,HDFS exploratory-eval vàTB holdout chưa mở.
-07:report,26metric/104group recounts,42paired checks,exposure vàpreservation đã có.
  Cumulative baseline14fits/85evals; baseline+OOV91evals;15historicalarms ghi riêng.
  Backup/readback được ghi tại `v2r_results_backup_verification.json` sau khi hoàn tất.

Các đoạn Evidence19/11 ở trên mô tả mốc freeze lịch sử, không phải trạng thái thực thi hiện tại.
Checklist còn5tasks conditional/deferred sau khi backup hoàn tất; không gọi27/27.


## Cập nhật05/12/2026 — Sampling contrast r2 đã thực hiện

Sau yêu cầu tiếp tục, mở riêng3fits/6evals cho V2R-04.3/04.4, khóa protocol/config,
sampler/data/code hashes trước outcomes. [Report](../reports/coverage_sampling_results_v2r_r2.md),
[protocol](coverage_sampling_protocol_v2r_r2.md),[decision](coverage_sampling_decision_v2r_r2.json).
Giữ đủ979normal-train templates/7701rare targets trong300k unique targets;5epochs/
2930steps/seed vàcontexts/vocab/init như parent. So top-k9 vàfrozen-parent-NLL×2.
Kết quả gate/selection đọc theo decision, không suy chỉ từ việc coverage tăng.
Thêm3fits/6evals/3validation population forwards; cumulative17baselinefits/91evals,
baseline+OOV97;historical15arms riêng. V2R-05 còn3tasks deferred, không đánh dấu x.
Readiness vẫn yêu cầu operator/reference/availability trước policy. Policy/holdout
chưa mở. [Backup verified](coverage_sampling_backup_v2r_r2.json),E cùng máy.
Các đoạn defer sampler/ngân sách r1 ở trên là lịch sử04/12, được thay bởi r2 này.


## Cập nhật05/12/2026 — V2R-05 normal-only family r3 vàđóng scope

[Report](../reports/semantic_lsa_results_v2r_r3.md),[protocol](semantic_lsa_protocol_v2r_r3.md),
[decision](semantic_lsa_decision_v2r_r3.json),[backup](semantic_lsa_backup_v2r_r3.json).
-05.1:chọn đúngmộtfamily LSA causal ridge +lexical residual,không pretrained encoder.
-05.2:normal-only IDF/SVD/ridge,lexicalerror/negation cases,causal/regression/restore;
 3actualfits/12evals theo protocol khóa trước outcomes. Kết quả đọc theo decision.
-05.3:đã xử lý theo nhánhdeferred/N/A;không có RF/LogRobust/supervised fit. Checkbox
 đánh dấu quyết định phạm vi, không khẳng định đã chạy3supervised experiments.
-Cumulative baseline20fits/103evals,baseline+OOV109;15historicalarms riêng. IDF1/SVD3/
 ridge3 làfitted components trong3composite detectorfits, không giấu representation fitting.
-27/27 làscope checklistV2R đã xử lý, gồm một nhánhN/A; không phải27experiments,
 không chứng minh detector đủdeploy hoặc toànproject đã xong. Operator/policy/V2-06,
 independentholdout vàHDFS online availability vẫn chưa sẵn sàng/chưa chạy.
Các đoạn familydeferred và24/27 ở mốc trước là lịch sử, được cập nhật bởi r3 này.
