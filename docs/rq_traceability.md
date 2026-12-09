# Ma trận truy vết câu hỏi nghiên cứu

Cập nhật: 18/11/2026 (D2-04/05 minimum và D2-06 diagnostic evidence; RQ/H1/H2 giữ nguyên). Nguồn chuẩn về RQ/H1/H2: [đối chiếu đề cương](proposal_review.md). Baseline `e262bba49f18a0f1f6bab38b297b40409cd02295`; kiểm kê bytes không thay thế scientific audit.

## 1. RQ từ đề cương đến bằng chứng

| RQ canonical | Giả thuyết liên quan | Biến độc lập | Biến phụ thuộc / quan sát | Scenario / comparison | Metrics | Evidence hiện có | Chương dự kiến |
|---|---|---|---|---|---|---|---|
| **RQ1:** How do template emergence and template frequency drift affect the performance of static log anomaly detectors? | **H1** | Drift mechanism, sudden/gradual, magnitude, seed; static detector giữ cố định | Chất lượng detection và FP/FN trước/trong/sau drift | Static trên S1–S4; S6 no-injected-drift control, S5 transient-anomaly control có semantics riêng | F1 chính; precision/recall/FP/FN chẩn đoán | E01/E02/E03, generator/configs; D2-03 đã có [per-seed paired effects](../reports/statistical_analysis.md) | Ch.3 detector/metrics; Ch.4 design; Ch.5 RQ1 |
| **RQ2:** How can template emergence and template frequency drift be effectively characterized in evolving log streams? | Không có hypothesis riêng cho RQ2 trong proposal; characterization là cơ sở cho **H2** | Drift mechanism, temporal pattern, magnitude, duration và reference regime | New-template rate, frequency vector, JSD, magnitude, persistence, anomaly evidence theo thời gian | S1/S2 frequency, S3/S4 emergence, S5 transient, S6 control; ablation/stress mở rộng | F1/AD/FAR khi đánh giá hệ quả lên policy; signal trajectories là diagnostics | E04/E05, `drift/characterization.py`, reference rules; D2-04 đã có [180-run ablation](../reports/ablation_study.md), A0/A3 equivalence; D2-05 đã có [minimum S7/S8 stress và controls](../reports/stress_testing.md), n=3; S9/S10/S11 chưa chạy | Ch.3 characterization; Ch.4 design; Ch.5 RQ2 |
| **RQ3:** How can a drift-aware adaptation policy use drift characteristics to determine whether and when an existing log anomaly detector should adapt? | **H2** | Policy static/periodic/naive/proposed; gate/rearm/selection variants chỉ ở extension | Action/timing, detection quality, missed/false updates, selected samples và chi phí | Bốn policies cùng stream/seed và cùng fitted detector theo batch code; S1–S4 cần adapt, S5/S6 không adapt | F1, AD, FAR chính; updates, false-action/missed count, contamination, runtime phụ | E01/E02/E03/E04/E05/E06, `policies/strategies.py`, `experiments/runner.py`; D2-02 đã audit stream pairing, historical checkpoint identity còn thiếu; D2-04 lưu checkpoint/fingerprint mới và paired streams cho đủ 180 runs | Ch.3 decision/update; Ch.4 design; Ch.5 RQ3; Ch.6 limitations |

RQ2 không đồng nhất với một bài toán phân loại drift/anomaly có accuracy riêng. Cần giải thích representation và reference trước, rồi dùng negative controls, ablation và stress để kiểm tra mức hữu ích cho adaptation. Không chỉ dựa vào S5 dài 5 windows để khái quát sang anomaly dài hơn ngưỡng persistence 6.

## 2. Objectives và đóng góp

| Mục tiêu / đóng góp trong đề cương | RQ | Implementation / deliverable | Phần còn thiếu |
|---|---|---|---|
| O1 — Đo ảnh hưởng hai drift mechanisms lên static detector | RQ1/H1 | Static DeepLog-style LSTM, S1–S4, controls, F1 phase/overall | Audit raw results, per-seed uncertainty, FP/FN analysis |
| O2/C1 — Drift characterization định lượng | RQ2 | `DriftFeatures`, reference freeze/rebase, NTR/JSD/magnitude/persistence | Mô tả đầy đủ, ablation thành phần, kiểm tra anomaly dài/transient benign |
| O3/C2 — Whether/when adaptation policy | RQ3/H2 | Structural/persistence/magnitude gates, cooldown, hysteresis; label-free buffer; `none/update` | Giải thích guard dư thừa, action-space scope, safety–latency và contamination |
| O4/C3 — Reproducible evaluation độc lập policy | Tất cả | Generator/configs, ground truth trước chạy, disjoint seeds, manifests, evaluator | Pairing/leakage audit, thiếu checkpoint/parser state và detailed primary telemetry |

“Detector-neutral interface” là tính chất kiến trúc, chưa phải bằng chứng empirical generalization qua nhiều detector families. Template-frequency baseline không tự động chứng minh các primary claims cũng đúng cho detector khác.

## 3. Evidence index hiện có

Đường dẫn dưới đây là relative từ repository root. Các artifacts nằm ngoài Git; [baseline_inventory.csv](baseline_inventory.csv) lưu checksum/file size và đích backup cho từng file thực có.

| ID | Đường dẫn | Vai trò / trạng thái |
|---|---|---|
| E01 | `artifacts/bgl/test_primary_fixed/results_raw.csv`, `results_raw.parquet`, `summary.csv`, `merge_manifest.json` | Final primary aggregate; đã đếm 120 unique rows ở lượt checklist; chưa audit khoa học |
| E02 | `artifacts/bgl/test_primary_seed{1101,1202,1303,1404,1505}/`, `test_primary/` | Original runs/merge; S3–S6 được giữ theo báo cáo; S1/S2 original là lineage, không dùng thay final fixed |
| E03 | `artifacts/bgl/test_frequency_fixed_seed{1101,1202,1303,1404,1505}/` | Replacement S1/S2 runs, per-run metrics/ground truth/resolved scenario và batch manifest |
| E04 | `artifacts/bgl/test_diagnostics_frequency_fixed_seed1101/runs/` | Fixed S1/S2 detailed predictions, drift features và action audit |
| E05 | `artifacts/bgl/test_diagnostics_seed1101/runs/` | Dùng S3–S6 cho final diagnostics; mọi S1/S2 bản cũ chỉ là lineage |
| E06 | `artifacts/bgl/test_sensitivity_fixed_seed1101/` cùng sensitivity source batches | 44-row aggregate; magnitude .10/.40, một seed; có double-update failure mode trong report |
| E07 | `artifacts/bgl/validation_final/`, `validation_final_seed101/`, `validation_seeds_202_303/` | Validation aggregate/source manifests; report ghi 72 runs, chưa kiểm expected matrix ở D2-01 |
| E08 | `data/bronze/bgl/`, `data/silver/events/`, `data/metadata/dataset_registry/bgl.yaml` | Raw/processed/provenance được sao lưu; scientific integrity đối chiếu registry thuộc D2-02 |
| E09 | `reports/analysis.md`, `reports/final_report.md`, `reports/validation_tuning.md`, `reports/tables/drift_signal_summary.csv`, `reports/figures/` | Narrative/derived evidence; không thay thế raw artifacts |

Primary lineage: `test_primary_fixed` lấy từ `test_primary` và năm frequency-fixed batches. `test_primary` lấy từ năm original seed batches. Giữ cả hai merge manifests và tất cả source directories; chưa coi source hashes ghi trong manifests là đã đối chiếu chỉ vì file tồn tại.

Không tìm thấy serialized detector checkpoint hay parser-state file trong `artifacts/` và `data/`. Batch code fit model theo seed và `deepcopy` trong bộ nhớ; chưa có checkpoint hash lịch sử để kiểm tra độc lập. Detailed predictions/actions có trong diagnostics và một số runs khác, không có đầy đủ ở các primary source runs đã kiểm tra.

## 4. Scenario và metric mapping

| Scenario | Intervention / control | Ground-truth adaptation | RQ chính | Cách diễn giải |
|---|---|---|---|---|
| S1 | Sudden persistent frequency | Trong valid interval | RQ1–3 | Quan sát loss F1, divergence/persistence và delay/update |
| S2 | Gradual persistent frequency | Trong valid interval | RQ1–3 | Phân biệt transition start, detection delay và rearm |
| S3 | Sudden benign emergence | Trong valid interval | RQ1–3 | NTR/vocabulary/context và post-update failures |
| S4 | Gradual benign emergence | Trong valid interval | RQ1–3 | Emergence signal theo thời gian và recovery |
| S5 | Transient anomaly burst | Không adapt | RQ2–3 | Negative control; không phải no-anomaly baseline |
| S6 | No injected drift trên stationary backbone | Không adapt | RQ1–3 | Negative control có ground truth; raw chronology không thay thế S6 |

Event-level F1 khác window-level decision metrics. AD không có ý nghĩa với control không có drift; missed AD đang được code gán censored horizon nên phải báo cùng missed count. FAR không đo hết repeated/unnecessary updates trong valid interval; cần update count và episode diagnostics để diễn giải H2.

## 5. Những gì chưa được chứng minh

| Claim / khoảng trống | Evidence bổ sung cần có | Checklist |
|---|---|---|
| Mọi con số primary chính xác và tái lập được | Raw/summary/lineage/pairing/checksum + quality gates | D2-02 |
| H1 được hỗ trợ nhất quán theo seed | Static paired comparisons, phase errors và uncertainty | D2-03, D2-06 |
| RQ2 characterization hữu ích ngoài S5 ngắn | Ablation A0/A1/A2/A3, stress S7/S8; phạm vi thực chạy phải công khai | D2-04, D2-05 |
| Transient guard có tác động độc lập | Logic hiện tại dự đoán A0/A3 cùng triggers; cần regression/ablation và sửa diễn giải | D2-04 |
| H2: proposed tốt hơn fixed updates trên mọi trường hợp | Bảng report hiện không hỗ trợ phát biểu rộng này; báo trade-off và kết quả bất lợi sau audit | D2-03, D2-07 |
| Buffer luôn an toàn | Multi-seed contamination audit, anomaly dài và mixed scenarios nếu có | D2-05, D2-06 |
| Kết quả tổng quát nhiều datasets/detectors | Protocol độc lập; giải quyết scope HDFS trước | D2-08, quyết định GVHD |

## 6. Đầu ra Draft 2 dự kiến

`reports/reproducibility_audit.md`, `reports/statistical_analysis.md`, `reports/ablation_study.md`, `reports/stress_testing.md`, `reports/emergence_failure_analysis.md` và per-seed/paired/contamination tables là deliverables **chưa hoàn thành** ở D2-01. Không dùng đường dẫn dự kiến như evidence đã có.

Mọi thay đổi câu chữ RQ chính thức hoặc phạm vi đề tài cần ghi vào [decision register](draft2_scope_decisions.md). Quy tắc giữ primary và phân loại extension nằm tại [draft2_research_freeze.md](draft2_research_freeze.md).

Cập nhật D2-06 ngày 18/11/2026: [emergence failure/contamination audit](../reports/emergence_failure_analysis.md) có 26 source-matched replays, 47 analysis source runs, 22 actual update traces và 44 checkpoint anchors. S3/S4/S5 trên 5 seeds, S7/S8 trên 3 seeds; S10 chưa có artifacts. RQ/H1/H2 giữ nguyên, historical gaps chưa được khôi phục bởi các checkpoint mới.
