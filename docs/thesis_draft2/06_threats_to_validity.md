# Chương 6 — Threats to Validity

Bằng chứng hiện tại hỗ trợ lợi ích có điều kiện của drift-aware adaptation trên controlled BGL, đồng thời ghi nhận phản ví dụ về anomaly kéo dài và khó khăn chuyển giao sang Thunderbird/HDFS. Chương này xác định từng giới hạn ảnh hưởng đến kết luận nào, biện pháp kiểm soát đã thực hiện và phần bất định còn lại. Việc mô tả một giới hạn không có nghĩa giới hạn đó đã được giải quyết.

Phạm vi số liệu giữ nguyên theo [báo cáo chốt](../../reports/final_validation_v2.md), thực nghiệm đến 05/12/2026. Biên soạn ngày 09/12/2026 không fit, inference, tune hay mở holdout. Đây là bản nháp nội dung; mẫu trường, citation style và full-thesis acceptance còn chờ xác nhận.

## 6.1. Construct validity: drift, anomaly và adaptation ground truth

Frequency shift và benign template emergence trong BGL là can thiệp lên stream được thiết kế. Valid adaptation intervals là mục tiêu quyết định của generator/protocol, không phải annotation tự nhiên về thời điểm hệ thống vận hành nên retrain. Thay đổi phân bố template, tỷ lệ template mới hoặc anomaly evidence không tự xác định nguyên nhân là benign change, fault hay thay đổi conditional distribution P(Y|X). Vì vậy RQ1/H1 được diễn giải trong các injections đã thử; RQ2 không được nâng thành bộ phân loại nguyên nhân vận hành tổng quát.

S6 dùng stationary replay trên backbone đã thiết kế, có background anomaly cố định; “không chèn drift” không chứng minh raw BGL chronology stationary. Emergence pools validation/test tách biệt và không có trong fit phase tương ứng, nhưng generator lấy future examples để dựng kịch bản. Đây là quyền truy cập offline của thiết kế thí nghiệm, không mô tả một detector production biết trước template tương lai.

Với Thunderbird và HDFS, natural anomaly labels chỉ đánh giá detector. Không có adaptation GT độc lập để xác nhận nên/không nên update, nên native AD/FAR là N/A. Đặt chúng bằng 0 hoặc coi mọi false positive là benign drift sẽ thay đổi construct cần đo.

Nguồn: [experiment protocol](../experiment_protocol.md), [audit findings](../audit_findings.md), [external validation](../../reports/external_validation_summary_v1.md).

## 6.2. Internal validity: pairing, chronology và quyền truy cập nhãn

Trong một scenario/seed, bốn methods dùng cùng stream và generator settings; đây là cơ sở đối chiếu policy. So static S1–S4 với static S6 là controlled comparison giữa streams khác nhau do can thiệp, không phải same-stream pairing. Stream hashes, metric recount và six diagnostic runs hỗ trợ tính nhất quán, nhưng không thay thế original checkpoint/parser state chưa lưu cho toàn bộ primary.

Primary test initial refit dùng normal labels offline ở windows 0–189, rồi đánh giá 190–259; validation dùng fit 0–94 và đánh giá 95–159. Mô tả test như train-only 0–94 sẽ sai phạm vi giám sát. Các nhãn này thuộc quá khứ trước evaluation; không có test labels trong initial fit. Runtime detector/characterizer/selector hiện tại không đọc evaluation labels, theo counterfactual label-flip smoke checks. Tuy nhiên runner V1 vẫn truyền frame có label columns cho scorer/characterizer: implementation hiện tại không dùng nhãn không đồng nghĩa API đã cưỡng chế isolation cho mọi thay đổi tương lai.

V1 reset scoring context theo window, còn normal-filtered training history có thể nối các sự kiện sau khi loại anomalies. Continuous-history contrast ở V2 là thay đổi detector context, không phải chỉ thay policy. Unknown target bị buộc báo anomaly; template đã xuất hiện trong stream, nằm trong detector vocabulary và thực sự có mặt trong SGD targets là ba trạng thái khác nhau. Không quy mọi FP/FN hoặc cải thiện cho drift policy khi các tầng này chưa được tách.

Nguồn: [reproducibility audit](../../reports/reproducibility_audit.md), [audit findings](../audit_findings.md), [Chương 3](03_methodology.md).

## 6.3. Causal attribution: trigger, admission và update operator

Một policy run thay đổi thời điểm update sẽ đồng thời thay candidate population, selected inputs, replay và future reference. Vì vậy thay đổi outcome không chỉ là tác động thuần của latency. Ablation A0/A3 cho cùng decisions/state và predictions trên 30 pairs/2.100 windows xác nhận transient guard không có đóng góp độc lập trong logic đã thử; không được gán công lao riêng cho guard chỉ vì proposed tốt hơn static.

Recurrence filter theo template không xác nhận sự kiện là normal. Buffer ba windows, toàn bộ selected rows, incoming tail 20k và trainer targets là những populations khác nhau. Detector update có thể chỉ dùng tail, trong khi reference rebase dùng toàn selection; kết quả toàn policy không cô lập được riêng weight update hoặc reference update. Emergence lineage audit phân biệt actual training targets và vocabulary coverage, nhưng zero anomaly targets ở những cases đó không chứng minh admission an toàn trước anomaly dài.

Fixed-time A–E can thiệp cùng M0, selected UIDs và future horizon 86–199 trên Thunderbird V1, giúp giảm confounding do timing/reselection. B chỉ gọi vocabulary expansion nhưng vocabulary giữ 871 entries nên B=A là no-op control; không phải bằng chứng expansion đã xử lý OOV. E đổi old replay identities và kéo theo context sequences, nên không diễn giải chênh lệch như tác động thuần của target coverage. Old probe chỉ có normal events; future anomalies đều initial-OOV, nên không kiểm được recall đối với known-template anomalies. E chưa được adopt và kết quả này không thay cho validation policy mới.

Nguồn: [ablation](../../reports/ablation_study.md), [emergence audit](../../reports/emergence_failure_analysis.md), [intervention protocol](../update_intervention_protocol_v2.md), [A–E results](../../reports/update_intervention_v2.md).

## 6.4. Measurement validity: F1, AD, FAR và chi phí

F1 phụ thuộc prevalence, unit và scoring interval. Event-F1 của Thunderbird/BGL không cùng estimand với block-F1 của HDFS; không gộp hoặc xếp hạng trực tiếp. Overall, common post-drift, policy-specific post-update và recovery F1 có masks khác nhau. Post-update bắt đầu sau first valid request, loại current window, nên F1 cao ở đó không xóa chi phí latency đã xảy ra.

**Bảng 6.1. Giới hạn đo lường và quy tắc đọc kết quả.**

| Đại lượng | Giới hạn có thể gây suy sai | Kiểm soát đã áp dụng và phần còn lại |
|---|---|---|
| Adaptation count | V1 đếm decision=True, kể cả skipped_empty_update | Gọi là request; successful update cần action/telemetry. Full primary telemetry chưa đủ để loại trừ skip ở mọi run |
| AD | Missed cases lưu censor horizon; count-window không phải giây | Báo observed/censored/N/A và horizon; không trừ censored static delay để gọi là observed latency benefit |
| FAR | Mẫu số là evaluation windows ngoài union valid intervals; updates thừa trong interval có thể không tăng FAR | Báo false-request count/mẫu số cùng scope; zero-exposure code convention và zero observed FAR không là safety guarantee |
| F1 theo phase | Policy-specific post-update masks không aligned | So paired effects bằng overall/common interval; recovery cùng 240–259 cho S7/S8; giữ FP/FN, recall/FPR và support |
| Update/runtime cost | Ít requests chưa chắc ít SGD steps hoặc wall-clock time tương ứng | Tách requests, effective targets/steps và runtime khi có; kết quả CPU một cấu hình chưa là production SLA |

Trong primary, AD/FAR chỉ được kiểm với tối đa một episode/run. Multi-episode evaluator V1 có thể gộp intervals/gaps; S9 chưa chạy nên không tuyên bố đã đo episode-local delay hoặc false updates đúng cho nhiều lần drift. Anomaly labels không thay thế adaptation GT khi chuyển sang native datasets.

Nguồn: [statistics protocol](../statistical_analysis_protocol_v1.md), [statistics results](../../reports/statistical_analysis.md), [audit findings](../audit_findings.md).

## 6.5. Statistical conclusion validity và mức độc lập của evidence

Năm primary seeds đo biến thiên model/training trong cùng scenario, không phải năm hệ thống, năm periods hay năm domains độc lập. Events và windows phụ thuộc theo stream không được dùng làm independent replicates. Paired-seed bootstrap duyệt 5^5 = 3.125 ordered resamples với percentile interval 95%; đây là exploratory uncertainty với n=5, không phải thêm 3.125 samples độc lập hoặc p-value. Interval zero-width và SD làm tròn 0.000 không chứng minh invariance phổ quát.

Statistical analysis, ablation, stress và V2R được thiết kế sau khi đã quan sát primary hoặc development data. Protocol được freeze trước từng extension giúp minh bạch lựa chọn, nhưng không biến extension thành independent confirmatory test. Nhiều candidates, subgroups và diagnostics làm tăng nguy cơ chọn kết quả thuận lợi; báo cáo vì vậy giữ toàn bộ positive, null và negative outcomes, per-seed gates và support thiếu, thay vì chọn best seed hoặc chỉ nêu F1 cao nhất.

Counts có unit khác nhau: 120 primary runs, 180 ablation logical runs, 48 stress test executions, 47 source runs trong emergence audit và 109 V2/V2R logical evaluations không tạo một tổng n thống kê. Nhiều evaluations tái dùng cùng weights/predictions/cohort; deterministic PCA fit không trở thành ba independent seed fits bằng lặp cùng predictions. Support floors 10k normal/200 anomaly và subgroup floors là coverage checks của project, không phải power calculation. TB anomaly-OOV n=18 và HDFS normal-OOV n=3 chưa đủ subgroup claims theo floors đã khóa.

Nguồn: [statistics protocol](../statistical_analysis_protocol_v1.md), [V2 design](../validation_protocol_v2.md), [final synthesis](../../reports/final_validation_v2.md).

## 6.6. External validity: thời lượng anomaly, dataset và detector family

BGL và Thunderbird cùng bối cảnh HPC; hai datasets không đại diện mọi sản phẩm, ngôn ngữ log, parser hay lỗi vận hành. Main experiments dùng một Drain3/DeepLog-style family; đây không phải full replication của mọi thành phần DeepLog, và không có head-to-head benchmark cùng protocol với các công trình online gần nhất. Kết quả prototype PCA/LSA không bác bỏ toàn bộ semantic, pretrained hoặc normal-only methods.

Primary S5 chỉ kiểm anomaly burst ngắn năm windows. Stress S7/S8 dài 10/20 windows tạo hai false update requests/seed ở cả ba seeds; FAR 2/70 = 2.857%, recovery F1 khoảng 0.099/0.097 trong 240–259 so static khoảng 0.964. Đây là phản ví dụ đã quan sát đối với safety claim tổng quát: persistence có thể nhận anomaly kéo dài như thay đổi đủ bền. Nó không chỉ là một giả thuyết future work. S9 multi-episode, S10 mixed và S11 temporary benign chưa chạy, nên không suy kết quả cho những regimes này.

Thunderbird V1 dùng prefix 2m; train/validation không có alerts, còn 6.590 test alerts đều initial-OOV. Recall 100% được unknown rule bảo đảm trong cohort đó, chưa chứng minh phát hiện known-template anomalies. Detector được refit với frozen policy settings; không gọi là zero-shot checkpoint transfer. HDFS V1 purge 151.372 blocks vượt ranh giới (26.32%), còn 3.327 normal train blocks, tạo selection/lifetime bias. Padding prefix, block length và any-miss aggregation cũng ảnh hưởng FPR; chỉ có static HDFS V1 nên không có bằng chứng policy transfer tại đây.

Nguồn: [stress results](../../reports/stress_testing.md), [external V1](../../reports/external_validation_summary_v1.md), [Chương 5](05_results_and_discussion.md).

## 6.7. Data exposure, validation reuse và threshold transfer

V2 Thunderbird train first2m đã gồm một phần V1 test từng quan sát; detector-validation được dùng qua nhiều vòng phát triển. Do đó chênh lệch V1 test so V2 validation không phải held-out improvement. Policy-validation chưa score không làm toàn bộ development trở thành unseen labels. Thêm confirmatory-named seeds cũng không tạo dữ liệu độc lập. Reserved UTC [2005-12-01, 2005-12-08) vẫn chưa mở; support/chronology tại reservation chưa xác nhận, không hứa trước một test đủ support hoặc chọn replacement sau khi xem outcome.

HDFS V2 phân chia 575.061 complete recorded traces bằng last-observed timestamp quantiles, giữ ties cùng interval sau. Đây là retrospective availability proxy cho offline trace classification, không chứng minh hệ thống biết online block closure. Traces của split sau có thể bắt đầu trước cutoff split trước; không gọi các splits là non-overlapping raw-time intervals. Labels/lifetime metadata và V1 outcomes đã quan sát, nên HDFS không có fresh independent holdout ở đây.

**Bảng 6.2. Readiness và giới hạn chuyển giao ngưỡng.**

| Bằng chứng | Kết luận được phép | Kết luận chưa được phép |
|---|---|---|
| Gates FPR≤1%, recall≥80%, coverage≥99% mỗi seed/run | Candidate eligibility theo engineering constraints đã đăng ký | Chuẩn chung cho mọi LAD application hoặc mean đạt thì mọi seed đạt |
| TB NLL×2 mean FPR 0.8960%, per-seed 1.0370/1.0107/0.6403% | Hai seeds fail, chưa eligible | Chọn seed303 để adopt; khẳng định không tồn tại threshold nào tốt hơn ngoài finite grid |
| HDFS DeepLog recall 54.2588%; PCA q0.95 FPR 2.8001% | Trade-off của các operating points đã thử | Detector/operator đã đủ điều kiện cho policy matrix |
| V2-06 chưa chạy; policy-validation/exploratory chưa score | Chưa có new-policy confirmation; giữ stopping condition | Policy mới đã thành công hoặc mọi hướng adaptation đều thất bại |

OOV alias không thay predictions trong sáu paired evaluations; sampler giữ coverage đầy đủ vẫn kém hơn ở cả ba seeds; LSA causal prototype chỉ bắt 18 forced-OOV anomalies và bỏ sót 156.345 known-template anomalies. Các null/negative results giới hạn từng implementation và population đã thử. Chúng không chứng minh OOV, target coverage hay semantics là vô ích nói chung. Train-only calibration và finite registered grid giảm việc điều chỉnh hậu nghiệm, nhưng threshold transfer sang period/domain khác chưa được xác nhận.

Nguồn: [V2 design](../validation_protocol_v2.md), [exposure ledger/scope](../v2_scope_and_exposure.md), [readiness decision](../final_validation_v2_decision.json), [final synthesis](../../reports/final_validation_v2.md).

## 6.8. Implementation validity, reproducibility và môi trường thực thi

Audit đã đối chiếu expected matrix, stream/config/source hashes, metric aggregates và reproduction subset. Các đính chính rounding/narrative giữ riêng; Chương 5 dùng S4 post-update F1 0.483 theo số đã audit. Historical hash-seed issue được sửa và reruns có provenance riêng; không gọi một kết quả tái dựng là snapshot nguyên byte của trạng thái gốc chưa lưu.

Original initial checkpoint, persisted Drain state và full primary predictions/actions chưa được lưu đầy đủ. Reconstructed checkpoints có thể restore và khớp probes trong scope đã kiểm; metric replay/hash/config matches không khôi phục được historical identity proof. D2-02.5 vì vậy còn mở. Newer intervention/diagnostic artifacts có fingerprints và trainer lineage tốt hơn, nhưng không gán bằng chứng mới cho toàn bộ historical primary.

CPU một thread trên một Windows environment là một cấu hình đo, chưa xác nhận scalability, streaming backpressure, restart safety hay latency trên production hardware. Ít update requests không tự chuyển thành cùng tỷ lệ tiết kiệm thời gian hoặc tài nguyên. Source/config/package manifests giúp truy vết phiên làm việc; dirty HEAD không phải release commit chứa đủ mọi output.

Backup E được kiểm SHA-256 tại đích là bản cùng máy. Nó giúp đối chiếu byte nhưng chưa đáp ứng off-machine recovery. Bản local chương và publication record cũng không phải full Google Docs export; cloud save/readback là evidence riêng. Full release packaging, bibliography/template và GVHD acceptance chưa hoàn tất, không được dùng status content draft để chứng nhận các mục đó.

Nguồn: [audit findings](../audit_findings.md), [reproducibility audit](../../reports/reproducibility_audit.md), [final reproduction](../final_validation_v2_reproduction.md), [claim audit](../thesis_claim_audit_2026-12-08.md).

## 6.9. Liên hệ giới hạn với RQ/H1/H2

**Bảng 6.3. Kết luận được giữ và ranh giới suy rộng.**

| Câu hỏi/giả thuyết | Kết luận còn được hỗ trợ | Ranh giới cần giữ |
|---|---|---|
| RQ1 / H1 | Static DeepLog-style suy giảm dưới frequency/emergence injections đã thử | Một main detector family và controlled replay; không quy external errors hoàn toàn cho P(Y|X) drift |
| RQ2 | Distribution/new-template/persistence features hữu ích cho một số decisions có điều kiện | Không có independent guard benefit; anomaly dài có thể vượt admission; chưa có universal cause separation |
| RQ3 / H2 | Proposed có lợi so static trong S1–S4, kèm trade-off timing và chi phí | Không luôn cao F1 nhất, primary FAR0 không chuyển sang S7/S8; baseline/operator V2 chưa eligible, V2-06 chưa chạy |

Các mitigation đã thực hiện gồm stream/seed pairing, counterfactual label checks, audit metric definitions, aligned intervals, ablation/stress, fixed-time interventions và exposure ledger. Những biện pháp này thu hẹp cách giải thích sai; không loại bỏ mọi confound hoặc thay bằng independent confirmation. Câu chữ canonical RQ/H1/H2 giữ nguyên theo [RQ closure](../rq_traceability_v2_closure.md); chương này giới hạn phạm vi trả lời, không đặt lại giả thuyết sau khi xem outcomes.

## 6.10. Ưu tiên kiểm chứng tiếp theo và trạng thái còn mở

Một vòng kiểm chứng mới chỉ hợp lý sau khi baseline/operator đạt readiness trên development, freeze toàn bộ detector/threshold/admission/metrics và đăng ký rõ population, exposure, success/stop rules. Independent evaluation cần giữ support thiếu hoặc failure như kết quả; không tìm holdout thay thế sau khi đã xem scores. Muốn kết luận online HDFS phải có availability/closure protocol riêng; muốn multi-episode cần evaluator episode-local trước khi mở S9. Đây là yêu cầu cho thiết kế tương lai, chưa có kết quả thực nghiệm bổ sung.

Về tái lập, future runs cần lưu checkpoint/parser/reference/replay trước và sau update, requests lẫn successful actions, selected/incoming/actual target UIDs và context arrays. Việc đó tránh lặp historical provenance gap, nhưng không thể hồi tố phục hồi state gốc. S9–S11, V2-06, original-state identity, off-machine backup và full-thesis acceptance vẫn mở đúng trạng thái hiện tại.

D2-07.10 hoàn tất ở mức bản nháp nội dung Chương 6. Kết luận cuối cần giữ đồng thời positive, null và negative evidence: có conditional utility trên controlled BGL, có failure đã quan sát, và chưa có independent external confirmation cho một policy/operator mới. Chương 7 sẽ tổng hợp đóng góp và future work theo các ranh giới này.
