# Chương 4 — Thiết kế thực nghiệm

**Bản nháp nội dung ngày 09/12/2026, D2-07.6.** Chương mô tả các thí nghiệm đã thực hiện đến lượt chốt V2/V2R, phân biệt thiết kế ban đầu, phân tích bổ sung và development sau khi đã quan sát dữ liệu. Việc biên soạn không tạo thêm model fits, inference hoặc exposure vào holdout. Mẫu trường, ngôn ngữ nộp và lịch chính thức chưa chốt; tiếng Việt là ngôn ngữ làm việc.

Chương nối [Methodology](03_methodology.md) với chương kết quả. Các nguồn protocol/config là evidence truy vết; định dạng citation cuối cùng sẽ theo quy định được cung cấp sau. Không trình bày một extension viết protocol sau primary như một preregistration hồi tố.

## 4.1. Mục tiêu và logic kiểm chứng

Thiết kế tách ba câu hỏi: static detector suy giảm ra sao trước can thiệp template; các tín hiệu characterization đóng góp gì cho hành vi policy; và quyết định whether/when adaptation đem lại lợi ích hay tác hại trong điều kiện nào. RQ/H1/H2 giữ nguyên theo [đề cương local](../proposal_review.md); các phép đo vận hành cụ thể không thay câu chữ RQ chính thức.

| Câu hỏi | So sánh/evidence chính | Giới hạn suy luận |
|---|---|---|
| RQ1 — Ảnh hưởng template emergence/frequency drift lên static detector | Controlled BGL: static S1–S4 so với S6 cùng model seed; phân tích phases | Streams có can thiệp khác nhau; không gọi đây là same-stream comparison hay natural causal drift đã biết |
| RQ2 — Characterization của evolving log streams | Signals và trajectories trên primary; A0–A5 ablation; S7/S8 duration stress; diagnostics | Action equivalence/negative findings phải giữ; nhiều tín hiệu không đồng nghĩa đã phân biệt benign và anomaly chắc chắn |
| RQ3 — Quyết định liệu và khi nào adaptation | Bốn policies trên cùng frozen stream/seed; F1, request AD/FAR; fixed-time A–E và baseline readiness để chẩn đoán | Chỉ các controlled episodes có adaptation GT; external/development không tự xác nhận superiority hoặc tính tổng quát |

Primary BGL là bài toán chính có controlled ground truth. External V1 kiểm tra chuyển giao theo protocol riêng. V2/V2R là development và chẩn đoán điều kiện tiên quyết, không phải một held-out confirmation thứ hai. Cách trả lời cuối cùng cho H1/H2 phải dựa trên cả kết quả có lợi, null và bất lợi, không chỉ chọn scenario thắng.

## 4.2. Dataset, provenance và đơn vị đánh giá

| Dataset / phạm vi | Đầu vào đã dùng | Labels và đơn vị đánh giá | Vai trò |
|---|---|---|---|
| BGL primary | 4.747.963 events, 1.823 Drain3 templates; processed source có checksum trong registry | Alert labels cấp event; controlled adaptation GT được tạo riêng | Dataset chính cho RQ1–3 |
| Thunderbird V1 | Prefix cố định 2.000.000 dòng; không chọn lại prefix theo score | Alert labels cấp event; không có adaptation GT | Exploratory frozen-policy transfer với detector refit |
| HDFS_v1 V1 | Toàn bộ raw log và block-label mapping; purge traces vượt temporal boundaries | Normal/Anomaly của **block**, không phải nhãn đúng của từng message | Static baseline theo block |
| Thunderbird V2 | Bounded development từ source đã đăng ký; first-2m V1 trở thành train development | Event labels; detector-validation và policy-validation tách biệt | Phát triển baseline/OOV/sampling/representation |
| HDFS_v1 V2 | Toàn bộ 575.061 recorded block traces, gán theo last-observed end-time proxy | Block labels; offline complete-trace classification | Development baseline với lifetime-selection design khác V1 |

Nguồn dữ liệu là Loghub và các archive được đăng ký trong từng protocol. Full archives được kiểm checksum; parser chỉ nhận message sau deterministic header parsing. Cấu hình Drain3 0.9.11 được pin; dữ liệu parse theo chronology và không dùng cluster state cuối để viết lại lịch sử. Các phép audit source order/UID/line membership và label mapping được lưu riêng. Việc hash một whole source archive không đồng nghĩa đã đọc nhãn hoặc scores của mọi phần trong đó.

BGL giữ event alignment để tính F1; window features chỉ là đầu vào characterization/policy. HDFS dùng block ID làm sequence key và any-target-miss cho baseline V1, nên block-F1 không so trực tiếp với event-F1. HDFS source timezone không được xác định: ordering dùng source wall-clock, không gắn nhãn UTC tùy tiện. Thunderbird reservation dùng UTC được khai báo cụ thể.

Nguồn: [BGL audit](../../reports/reproducibility_audit.md), [Thunderbird protocol](../thunderbird_pilot_protocol_v1.md), [HDFS protocol](../hdfs_baseline_protocol_v1.md), [V2 design](../validation_protocol_v2.md).

## 4.3. Chronology và ranh giới fit/evaluation của BGL V1

Cửa sổ đầy đủ có 10.000 events. Dataset có windows 0–474, cửa sổ cuối không đủ 10.000; primary chỉ đánh giá phần horizon đã freeze. Split danh nghĩa là train 0–94, validation 95–189, test 190–474. Các horizons thực dùng không bao phủ toàn bộ split:

| Stage | Offline initial fit/refit | Evaluation horizon, inclusive | Seeds |
|---|---|---|---|
| Validation V1 | Normal events windows 0–94 | 95–159 | 101, 202, 303 |
| Primary test V1 | Normal events windows **0–189**, gồm validation chronology đã qua | 190–259 | 1101, 1202, 1303, 1404, 1505 |

Labels của historical normal events được dùng offline cho fit/reference. Trong evaluation, future events/labels không được dùng để lựa chọn action, selection hoặc hyperparameters. Vì batch-test refit có dùng normal pre-test validation chronology, không mô tả V1 là train-only 0–94 hoặc là toàn bộ validation labels chưa từng được sử dụng offline. Ngược lại, V2 không refit trên validation; đây là khác biệt protocol, không sửa hồi tố V1.

Trong cùng seed, bốn policies nhận deep copies của cùng initial detector; scenario streams/GT được tạo trước khi policy xử lý, với configs/seeds cố định và hashes để kiểm pairing. Các model seeds dùng cùng chronological population; năm seeds không phải năm datasets hay năm hệ thống độc lập. Hyperparameters primary theo [frozen snapshot](../../configs/experiments/frozen_test_v1.yaml); audit và các sửa lỗi/reruns có provenance được công khai trong [reproducibility report](../../reports/reproducibility_audit.md).

**Hình 4.1. Ranh giới chronology và information exposure.** BGL V1 refit đến window 189 rồi evaluate 190–259. Thunderbird V2 tách normal-train → detector-validation → policy-validation chưa score, sau đó có calendar gap và reserved UTC [01/12/2005, 08/12/2005) chưa mở. HDFS V2 dùng disjoint complete recorded traces theo retrospective end-time assignment, không được vẽ như các raw-event intervals độc lập hoặc một online block-closure detector. Google Docs có sơ đồ tương ứng dạng bảng chỉnh sửa được; menu chèn PNG bị vô hiệu trong anonymous editor, nên chưa chèn ảnh raster. Các nhãn “chưa score/chưa mở” mô tả phạm vi thực chạy.

![Bản PNG lưu kèm để sử dụng khi chèn ảnh khả dụng](../../artifacts/draft2/07/thesis_design_2026-12-09/figure_4_1_exposure.png)

## 4.4. Stationary backbone và scenario ground truth

Untreated chronology không cung cấp thời điểm “đúng” để adaptation. Controlled BGL vì thế dùng **stationary replay backbone**: chọn latest eligible clean pre-evaluation window, có ít nhất 3 templates và ít nhất 2 templates chiếm từ 10% mỗi template; replay backbone cùng background anomaly rate cố định 0,005. Reference window theo freeze là 92 cho validation và 187 cho test; scenario config chọn 1 window, khác characterizer history capacity 5.

Đây là can thiệp bán tổng hợp để tách cơ chế, không phải chứng minh natural BGL stationarity. S6 là “không chèn drift trên backbone đã thiết kế”, không được gọi untreated raw chronology không có drift. Background anomaly và injected anomaly có vai trò khác nhau; không tự cộng tỷ lệ để suy exact anomaly fraction sau replacement.

| Scenario | Can thiệp | Transition/burst windows trong test, inclusive | Valid adaptation interval / target |
|---|---|---|---|
| S1 | Frequency change đột ngột | 220–220 | 220–225; cần adaptation |
| S2 | Frequency change từ từ | 200–220 | 200–225; cần adaptation |
| S3 | Benign held-out template emergence đột ngột | 200–200 | 200–205; cần adaptation |
| S4 | Benign held-out template emergence từ từ | **195–205** | 195–210; cần adaptation |
| S5 | Anomaly burst ngắn | 220–224, 5 windows | Không có valid interval; mọi request là false |
| S6 | Không injected drift | Không có transition/burst | Không có valid interval; mọi request là false |

Magnitude primary là 0,25 cho S1–S5 và 0 cho S6. Magnitude là tham số generator, khác scalar drift magnitude feature của policy. Emergence pools gồm held-out normal templates, validation/test pools disjoint và không xuất hiện trước fit boundary tương ứng theo audit. GT được tạo từ scenario specification, không dùng threshold hoặc quyết định của proposed để định nghĩa drift onset/validity.

Với S1–S4, valid interval bắt đầu ở transition start và kết thúc tại `drift_end + 5`, không mặc định là start+5 cho gradual drift. Evaluator đếm request theo `decision=True`, kể cả `skipped_empty_update`; báo riêng successful update và skipped outcomes. Missed adaptation được giữ trạng thái censored/proxy theo chương 3. Native Thunderbird/HDFS không có episode GT này, nên AD/FAR không áp dụng.

Nguồn: [scenario configs](../../configs/scenarios/bgl_test/s1_sudden_frequency.yaml), [S2](../../configs/scenarios/bgl_test/s2_gradual_frequency.yaml), [S3](../../configs/scenarios/bgl_test/s3_sudden_emergence.yaml), [S4](../../configs/scenarios/bgl_test/s4_gradual_emergence.yaml), [S5](../../configs/scenarios/bgl_test/s5_transient_anomaly.yaml), [S6](../../configs/scenarios/bgl_test/s6_no_drift.yaml), [generator](../../src/adaptive_lad/drift/generator.py).

## 4.5. Primary comparisons và phân tích thống kê

Primary matrix có 6 scenarios × 4 policies × 5 seeds = **120 runs**; validation matrix có 6 × 4 × 3 = **72 runs**. Giữ cùng detector implementation, stream/GT, evaluation code, resolved hyperparameters và seed pairing. Static, periodic, naive và proposed khác ở policy, không được cho một policy chọn lại stream hoặc checkpoint có lợi riêng.

F1, adaptation-delay status và FAR được báo theo scenario/seed; summary có mean, sample SD, min/max và support. Ground-truth valid windows và FAR exposure denominator được lưu. Không đổi N/A thành 0 hoặc coi zero observed FAR là guarantee. Sample size của paired analysis là số **seed pairs** trong từng scenario; events, windows, probes hoặc bootstrap samples không phải độc lập mới.

Supplementary statistical protocol được chốt **sau khi primary đã được xem**, trước khi tính các summaries/effects mới. Paired effects là proposed minus comparator trên cùng scenario/seed/stream. Static S1–S4 minus static S6 trả lời câu hỏi can thiệp nhưng so hai streams khác nhau. Bootstrap resample cả seed pair; n=5 duyệt 5^5=3.125 ordered resamples và báo percentile interval. Số resamples không làm tăng n; uncertainty này chỉ phản ánh seed variation trong population/protocol đã cố định, không ước lượng đầy đủ uncertainty giữa domain/time periods.

Để so chất lượng sau drift trên cùng horizon, dùng mask độc lập policy `window_id > drift_end` đến 259:

| Scenario | Common post-drift interval, inclusive |
|---|---|
| S1/S2 | 221–259 |
| S3 | 201–259 |
| S4 | 206–259 |

Common interval vẫn chứa latency/recovery, không phải steady state thuần túy. Policy-specific post-update F1 được báo riêng vì mỗi method có action time khác nhau. Chỉ so observed AD khi cả hai methods có valid observed action; không lấy censored delay của static trừ observed delay rồi gọi là hiệu ứng latency. Các phases/denominators khác nhau không cộng như disjoint observations.

Nguồn: [statistics protocol](../statistical_analysis_protocol_v1.md), [analysis report](../../reports/statistical_analysis.md), [audit corrections](../../reports/analysis_audit_v1.md).

## 4.6. Post-primary ablation và duration stress

### 4.6.1. Ablation A0–A5

Sáu variants × S1–S6 × năm primary seeds tạo **180 logical test runs**. Initial checkpoints được tái dựng mới, lưu weights/replay/fingerprints; không gọi là historical primary checkpoints. Mọi variant của cùng seed nhận cùng initial state. Shared-prefix execution chỉ tối ưu tính toán khi trạng thái tương đương; vẫn giữ policy states riêng và kiểm kết quả theo sequential reference.

| Variant | Thành phần bị thay đổi | Điều không được suy diễn |
|---|---|---|
| A0 | Full V1 reference | Không phải persisted historical primary state |
| A1 | Tắt riêng persistence gate trong trigger | Guard/recent-emergence vẫn có threshold 6; không phải hạ toàn bộ persistence config |
| A2 | Bỏ NTR khỏi nhánh OR structural signal của policy | Không xóa NTR khỏi magnitude/persistence/bookkeeping |
| A3 | Tắt transient guard | Phải kiểm action/state equivalence, không giả định guard độc lập |
| A4 | Bỏ armed/hysteresis/rearm gate | Giữ cooldown và reference rebase |
| A5 | Chỉ chọn low-risk, không cộng recurrent high-score events | Không thay buffer, labels, update epochs hoặc toàn policy |

Không có A1+A3 factorial trong lượt này. Các outcomes không đổi vẫn được báo. A0 được đối chiếu primary metrics/streams, A0/A3 được kiểm theo window; tương đương trong scope không đồng nghĩa mọi guard thiết kế khác đều vô dụng.

### 4.6.2. Stress S7/S8

Stress chỉ thay duration của anomaly burst: S7 220–229 (10 windows), S8 220–239 (20 windows). S5 220–224 và S6 là matched controls. Bốn cases × bốn policies × ba seeds 1101/1202/1303 = **48 test executions**; validation smoke gồm 3 cases × 4 policies × seed101 = **12 executions**, ghi riêng.

Giữ frozen policy/thresholds/operator/backbone; source checkpoint là các reconstructed states đã lưu ở ablation, có restore/fingerprint checks. Tất cả bốn cases đều **forbid adaptation**, episodes rỗng, FAR denominator toàn bộ 70 test windows. Báo request/success/skipped counts, in-burst/recovery false requests, contamination và recovery quality. “First false request delay” trong stress không phải valid Adaptation Delay.

S9 multi-episode, S10 mixed mechanisms và S11 temporary benign emergence **chưa chạy** trong scope này. Không suy robustness đầy đủ từ minimum duration stress. Các extension này là exploratory post-primary; seed reuse và knowledge of primary results được công khai.

Nguồn: [ablation protocol](../ablation_protocol.md), [ablation config](../../configs/experiments/ablation_v1.yaml), [stress protocol](../stress_test_protocol.md), [stress config](../../configs/experiments/stress_v1.yaml).

## 4.7. Emergence diagnostics và fixed-time update intervention

Emergence audit bổ sung 26 test executions và 4 validation smoke executions. Phân tích tổng cộng 47 sources gồm cả existing runs, lưu 22 actual update traces/44 checkpoint anchors. Không gộp 47 sources hoặc hàng nghìn event probes thành số replicates độc lập. Historical gaps vẫn mở; các saved diagnostic states có provenance mới. Mask diagnostics S3/S4 dùng common interval 206–259, khác common post-drift S3 201–259 của statistical analysis, nên không thay metric primary bằng diagnostics mask.

Để phân biệt **thời điểm policy chọn** và **tác động của operator**, một diagnostic khác trên Thunderbird V1 cố định M0, selected UIDs và thời điểm sau window85, rồi so future windows 86–199. Không có trigger/reselection thứ hai hoặc reference change trong horizon. Năm arms × ba historical seeds = **15 arms**, ghi riêng với baseline evaluation accounting:

| Arm | Can thiệp từ cùng M0 và incoming input |
|---|---|
| A | Không update, zero SGD |
| B | Chỉ ensure/expand vocabulary từ cùng effective incoming tail; không SGD/replay update |
| C | V1 operator: old replay 20k + incoming tail 20k, 5 epochs |
| D | Như C nhưng 1 epoch; kiểm weights trùng C sau epoch đầu |
| E | Thay riêng old replay bằng 20k normal-train samples có template quota + fill; incoming và 5 epochs giữ nguyên |

C phải khớp fingerprint/predictions của saved proposed update; A phải khớp static; B không có novel ID phải được giữ là no-op, không tự thêm expansion giả để tạo hiệu ứng. E thay replay cũng có thể thay causal training contexts, nên không phải một thử nghiệm chỉ riêng representation. Labels chỉ join offline sau selection freeze. Design này cô lập các can thiệp đã định nghĩa nhưng không chứng minh mọi nguyên nhân causal hoặc cho phép chọn “best arm” để adopt trên cohort đã biết.

Nguồn: [emergence protocol](../emergence_audit_protocol_v1.md), [emergence report](../../reports/emergence_failure_analysis.md), [A–E protocol](../update_intervention_protocol_v2.md).

## 4.8. External V1: Thunderbird và HDFS

### 4.8.1. Thunderbird frozen-policy transfer

Prefix 2m events được chia 20% train, 20% validation, 60% test: windows 0–39/40–79/80–199. Detector refit trên normal train; không dùng V1 BGL checkpoint để gọi là zero-shot transfer. Bốn policies × ba seeds 1101/1202/1303 = 12 runs; giữ V1 hyperparameters và buffer semantics, không chọn lại prefix hay thresholds theo test.

Train/validation prefix không có alerts; test có 6.590 alerts, tất cả initial-OOV theo audit. Đây là support/coverage confound phải trình bày khi diễn giải recall, không phải bằng chứng detector phân biệt tốt known-template anomalies. Native chronology không tạo adaptation GT; AD/FAR N/A, không thêm controlled emergence/long-anomaly scenarios trong pilot này.

### 4.8.2. HDFS block baseline V1

Quét toàn raw source để có lifetime từng block; boundaries theo 20% và 40% source duration, không theo score. Chỉ giữ block có toàn bộ lifetime trong một interval; purge 151.372 crossing blocks (26,32%). Kiểm disjoint block IDs và source lines, normal-only retained train, ba seeds static. Purging để bảo vệ chronology đồng thời tạo selection bias; không xem cohort retained là đại diện không lệch của mọi block.

Block ID được dùng làm sequence key; mọi padded-prefix target được giữ, block anomaly nếu bất kỳ target miss top-k/OOV. Inference không reset context giữa chừng một block. Nhãn block không được truyền thành ground-truth anomaly của từng event. Chưa có bốn-policy matrix trên HDFS; baseline này không xác nhận chuyển giao adaptation. Native AD/FAR N/A.

Nguồn: [Thunderbird config](../../configs/experiments/thunderbird_pilot_v1.yaml), [pilot protocol](../thunderbird_pilot_protocol_v1.md), [HDFS protocol](../hdfs_baseline_protocol_v1.md), [external summary](../../reports/external_validation_summary_v1.md).

## 4.9. Development V2 và ranh giới holdout

V2 tách normal-train, detector-validation, policy-validation và phần evaluation/reservation, vì lựa chọn baseline và lựa chọn policy trên cùng dữ liệu sẽ làm khó quy trách nhiệm lỗi. Các partitions được chốt từ chronology/support theo protocol trước model tuning; không lựa chọn lại boundary theo F1.

| Population thực dùng | Thunderbird | HDFS_v1 |
|---|---:|---:|
| Normal train đưa vào fit | 1.993.410 events | 108.683 blocks |
| Detector-validation | 2.000.000 events | 114.932 blocks |
| Normal / anomaly trong detector-validation | 1.843.637 / 156.363 | 112.353 / 2.579 |
| Policy-validation, chưa score | 1.720.000 events | 115.096 blocks |
| Evaluation/reservation | UTC [01/12/2005, 08/12/2005), chưa mở | 230.111 exploratory blocks, chưa score |

Với Thunderbird, train là first2m đã gồm dữ liệu V1 test được xem trước đây; V2 không biến chúng thành unseen train/test bằng đổi tên. Development bị giới hạn source-read budget và calendar cutoff; chọn detector-validation boundary là candidate đầu đáp ứng support floors cho cả detector/policy partitions bằng EDA/labels, không dùng model scores. Policy-validation chưa score nhưng không được gọi toàn bộ development là holdout chưa biết labels.

Support floors yêu cầu mỗi validation partition ít nhất 10k normal units, 200 anomaly units và hai source-clock hour bins với ít nhất 20 anomalies/bin. Positive subgroup claims cần ít nhất 50 anomaly units hoặc 100 normal-OOV units tương ứng. Đây là coverage checks, không phải power calculation. Support thiếu được ghi unsupported/N/A, không thay split hoặc hạ gate để tạo kết luận.

Reserved Thunderbird interval được đăng ký trước access; không đọc label/content/support/score ở đó để chọn replacement holdout. Calendar reservation chưa chứng minh đủ support hoặc chronology của vùng chưa mở. HDFS không có fresh independent holdout: source labels/lifetimes và V1 scores đã được quan sát.

Với HDFS V2, toàn bộ 575.061 complete recorded traces được gán train/detector-validation/policy-validation/exploratory bằng quantiles 20/40/60% của end-time proxy, ties giữ cùng phía interval sau. Traces có thể bắt đầu trước cutoff của split khác; không gọi là disjoint raw-time intervals. Last-observed timestamp chỉ là retrospective proxy, không có nghĩa hệ thống biết online khi block thật sự đóng. Nhiệm vụ là **offline recorded-trace classification**.

Nguồn: [V2 design](../validation_protocol_v2.md), [exposure/scope](../v2_scope_and_exposure.md), [báo cáo chốt populations](../../reports/final_validation_v2.md).

## 4.10. Baseline-readiness, OOV và follow-up V2R

Gate giữ cố định ở detector-validation: **normal FPR ≤1%, anomaly recall ≥80%, coverage ≥99% cho từng seed/run**. Một candidate có mean đạt nhưng seed fail vẫn không eligible. Các gates là tiêu chí engineering của project, không phải chuẩn chung cho mọi ứng dụng LAD. Chỉ khi baseline/operator đủ điều kiện mới mở policy matrix; không chọn best seed hoặc dùng policy update để che lỗi baseline.

Grid V2-03 dùng contexts 10/20 × top-k 1/3/5/9 × ba seeds × hai domains: 12 fits và 48 logical grid evaluations. Thêm deterministic OOV-only anchor một lần/domain và các contrast đã đăng ký tạo tổng **59 logical evaluations**. Thunderbird contrast dùng cùng weights nhưng continuous causal host history; HDFS contrasts tách prefix handling/abstention và miss fraction. Không nhân bản deterministic predictions thành independent seeds hoặc coi inference reductions là fits mới.

OOV study dùng alias/admission rules đóng băng và paired comparisons; không được dùng future anomaly labels để chấp nhận alias. OOV status theo initial vocabulary và các nhóm known/OOV phải báo với denominator riêng. Subgroup thiếu support không dùng để kết luận hiệu quả robust.

V2R r1 tái dùng saved TB NLL với multipliers {0,5; 1; 2; 4; 8; 16} trên train-only score scale, không inference lại toàn population. HDFS so hai feature views composition và composition+log-length bằng train-only scaler/PCA; không gọi đó là reproduction của LogAnomaly. Sampler r2 chỉ đổi training-target sampling dưới cùng 300k unique targets, epochs/steps và parent architecture; LSA r3 là prototype normal-only riêng, không đại diện mọi semantic/pretrained detector.

Detector-validation đã được xem qua nhiều vòng; toàn bộ follow-up là development/exploratory, không independent confirmation dù có protocol trước từng vòng. Thêm seed không tăng số examples/domain/time periods độc lập. Chưa có candidate đủ cả ba gates ở mọi seed trong scope đã chạy, vì vậy **policy matrix V2-06 chưa chạy**, policy-validation/exploratory scores và reserved holdout chưa mở. Đây là stopping condition được giữ, không phải một test dương tính bị thiếu trong báo cáo.

Nguồn: [baseline protocol](../baseline_validation_protocol_v2.md), [OOV protocol](../oov_study_protocol_v2.md), [V2R r1](../baseline_followup_protocol_v2r.md), [sampler r2](../coverage_sampling_protocol_v2r_r2.md), [LSA r3](../semantic_lsa_protocol_v2r_r3.md), [readiness decision](../final_validation_v2_decision.json).

## 4.11. Tổng hợp phạm vi, tái lập và điều kiện báo cáo

| Nhóm evidence | Số lượng và unit | Vai trò thống kê/diễn giải |
|---|---|---|
| Primary BGL | 120 test runs; 72 validation runs riêng | Năm paired model seeds trong mỗi scenario |
| Ablation | 180 logical test runs | Post-primary component studies; không thêm independent datasets |
| Duration stress | 48 test + 12 validation smoke executions | Ba seeds/case/method, negative adaptation targets |
| Emergence audit | 26 new test + 4 smoke; phân tích 47 source runs | Mechanistic diagnostics; sources/probes không là n độc lập chung |
| External Thunderbird V1 | 12 runs | Exploratory frozen-policy transfer, refit detector |
| HDFS V1 | 3 static seed fits, val/test block predictions | Static baseline; không adaptation trial |
| V2/V2R tích lũy | 20 detector fits; 103 baseline evaluations + 6 OOV = 109 logical evaluations | Development accounting; reuse/reduction không tương đương independent fits |
| Fixed-time A–E | 15 historical intervention arms | Ghi riêng với V2/V2R baseline count; không policy selection |

Giữ configs, source hashes, predictions/decisions, checkpoint/replay/vocabulary khi có, actual target UIDs/arrays và exposure ledger. Kiểm metric recount, stream/seed pairing và restore fingerprints theo từng scope. V1 historical original checkpoint/parser/full telemetry gaps vẫn còn; reconstructed checkpoints không tự đóng khoảng trống đó. Source hiện tại và các packages được truy vết bằng manifests, không gọi dirty HEAD là release commit đã chứa mọi output.

Các unit của bảng khác nhau, không cộng thành một “tổng mẫu” thống kê hoặc suy số fits từ số evaluations. Sensitivity/diagnostics lịch sử khác được giữ trong artifacts/phụ lục và không gộp vào primary n=5. Quality gates của từng lượt được dẫn với đúng thời điểm; không dùng test log cũ để tuyên bố một full thesis release mới đã kiểm xong.

Khi trình bày kết quả, mỗi bảng/hình cần scenario/population, units, seeds, denominator/support, definition của interval và source. Giữ failures, censored/missing/N/A, costs và null effects; không chọn hậu nghiệm những rows ủng hộ proposed. Các mục formal format, GVHD feedback, final release và backup ngoài máy còn mở. Backup ổ E được xác minh là bản cùng máy, không phải off-machine archive.

Nguồn tổng hợp: [báo cáo chốt](../../reports/final_validation_v2.md), [RQ closure](../rq_traceability_v2_closure.md), [reproduction](../final_validation_v2_reproduction.md). D2-07.6 hoàn tất ở mức bản nháp nội dung, chưa thay cho full-thesis acceptance.
