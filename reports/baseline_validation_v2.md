# V2-03 — Baseline detector validation

Ngày 19/11/2026. Chỉ development; adaptation tắt.
[Protocol](../docs/baseline_validation_protocol_v2.md), [config](../configs/experiments/baseline_validation_v2.yaml).

## Population và quyền truy cập

Thunderbird: fit1.993.410 normal events từ train2m; detector-val2m có156.363 anomalies. Normal-train filtering tạo history qua các anomaly đã loại, giữ đúng V1. Policy-val1,72m và holdout [01/12,08/12/2005) UTC không được score/tune.
HDFS: dựng lại575.061 traces từ11.175.629 lines;423.689 retained V1 sequences khớp exact. Fit108.683 normal train blocks/2.589.194 events; detector-val114.932 blocks có2.579 anomalies. Last-time chỉ retrospective proxy; offline exploratory, không online closure hay independent test. Policy-validation/exploratory-evaluation không score.

## Frozen grid và kết quả

12 fits: context10/20 × seeds101/202/303 ×2 domains; mỗi fit5 epochs,300k sampled normal targets,2.930 Adam steps,1,5m target exposures. 48 grid evaluations dùng top-k1/3/5/9 chung weights;9 contrast evaluations,2 OOV-only, tổng59 logical evaluations và15 full-population inference passes. Không đếm mini-batch calls, train score-scale và reference/sample checks là full-population evaluations. OOV-only deterministic chỉ chạy1/domain, không tăng n bằng lặp lại ba seed. Fixed-V1 anchor là refit hyperparameters L10/k9 trên new normal train, không gọi zero-shot V1 transfer. Budget train cố định; frequency baseline deferred.

### thunderbird


Anchor mean F1=0.758723; OOV-only F1=0.000227. Diagnostic best L20_k9_continuous: FPR=3.1733%, recall=100.0000%. Đây là so sánh cùng population development, không phải với F1 toàn test V1.
Trên anomaly-known, diagnostic best mean recall=100.0000% (n=156345 đơn vị/đánh giá). OOV-only có recall0 trên nhóm này theo định nghĩa; metric này cho biết phần detection ngoài novelty.
Contrast L20_k9_continuous so parent: Δmean F1=+0.090441; Δnormal FPR=-2.4030pp; min coverage=100.0000%.

| Variant | Mean F1 | SD seed | Normal FPR | Recall | Min coverage | Eligible |
|---|---:|---:|---:|---:|---:|---|
| L10_k1 | 0.427522 | 0.022139 | 22.7853% | 100.0000% | 100.0000% | False |
| L10_k3 | 0.634606 | 0.073072 | 10.0212% | 100.0000% | 100.0000% | False |
| L10_k5 | 0.693918 | 0.076644 | 7.6962% | 100.0000% | 100.0000% | False |
| L10_k9 | 0.758723 | 0.085598 | 5.5956% | 100.0000% | 100.0000% | False |
| L20_k1 | 0.426898 | 0.027541 | 22.8788% | 100.0000% | 100.0000% | False |
| L20_k3 | 0.616824 | 0.055675 | 10.6816% | 100.0000% | 100.0000% | False |
| L20_k5 | 0.692345 | 0.030398 | 7.5692% | 100.0000% | 100.0000% | False |
| L20_k9 | 0.753899 | 0.037997 | 5.5763% | 100.0000% | 100.0000% | False |
| L20_k9_continuous | 0.844339 | 0.048733 | 3.1733% | 100.0000% | 100.0000% | False |
| oov_only | 0.000227 | N/A | 0.1123% | 0.0115% | 100.0000% | False |

Quyết định: **no_adoption_gate_failure**; selected=None. Diagnostic best theo rule=L20_k9_continuous; contrast parent=L20_k9.

### hdfs_v1


Anchor mean F1=0.658956; OOV-only F1=0.402722. Diagnostic best L20_k9: FPR=0.2172%, recall=54.2588%. Đây là so sánh cùng population development, không phải với F1 toàn test V1.
Trên anomaly-known, diagnostic best mean recall=38.8140% (n=1928 đơn vị/đánh giá). OOV-only có recall0 trên nhóm này theo định nghĩa; metric này cho biết phần detection ngoài novelty.
Contrast L20_k9_fraction_010 so parent: Δmean F1=-0.079635; Δnormal FPR=-0.2053pp; min coverage=100.0000%.
Contrast L20_k9_full_context so parent: Δmean F1=-0.172508; Δnormal FPR=-0.0991pp; min coverage=39.5660%.

| Variant | Mean F1 | SD seed | Normal FPR | Recall | Min coverage | Eligible |
|---|---:|---:|---:|---:|---:|---|
| L10_k1 | 0.043578 | 0.000000 | 99.9982% | 99.2633% | 100.0000% | False |
| L10_k3 | 0.102604 | 0.012494 | 21.9442% | 56.5077% | 100.0000% | False |
| L10_k5 | 0.622681 | 0.003608 | 0.4628% | 54.3234% | 100.0000% | False |
| L10_k9 | 0.658956 | 0.005568 | 0.2394% | 54.2588% | 100.0000% | False |
| L20_k1 | 0.043578 | 0.000000 | 99.9982% | 99.2633% | 100.0000% | False |
| L20_k3 | 0.105102 | 0.018033 | 21.3900% | 55.8744% | 100.0000% | False |
| L20_k5 | 0.632723 | 0.014791 | 0.3993% | 54.2975% | 100.0000% | False |
| L20_k9 | 0.662889 | 0.007910 | 0.2172% | 54.2588% | 100.0000% | False |
| L20_k9_fraction_010 | 0.583254 | 0.043442 | 0.0119% | 41.4760% | 100.0000% | False |
| L20_k9_full_context | 0.490380 | 0.007872 | 0.1181% | 34.1605% | 39.5660% | False |
| oov_only | 0.402722 | N/A | 0.0027% | 25.2423% | 100.0000% | False |

Quyết định: **no_adoption_gate_failure**; selected=None. Diagnostic best theo rule=L20_k9; contrast parent=L20_k9.

## Diễn giải và giới hạn

Gate giữ nguyên trên từng seed: FPR≤1%, recall≥80%, coverage≥99%. Selection chỉ trên detector-validation, highest mean F1 trong eligible; within0.005 ưu tiên FPR, cost, config ID. Diagnostic best không phải deployment approval và không được dùng để mở policy nếu gates fail.
Thunderbird continuous contrast giữ nguyên parent weights/train, warm từ toàn observed train không dùng labels, history chỉ lấy prior same-host events; báo padding/new-host/window-boundary và changed context trong context table. HDFS prefix contrast chỉ bỏ miss known khi thiếu full context; OOV vẫn flag, short-known blocks abstain với coverage explicit. Full-population metrics tính abstained anomaly là FN, covered-only metrics ở JSON. Fraction contrast giữ mọi prefix, threshold miss fraction≥0,10 hoặc OOV; không đồng thời đổi prefix.
Anomaly-OOV Thunderbird chỉ18 validation events, dưới floor50; không xác nhận subgroup recall/admission safety từ kết quả này. Normal-OOV và anomaly-known được báo riêng. HDFS nhóm OOV là block có OOV, không coi mọi dòng trong anomalous block là anomalous.
Mean/SD chỉ theo model seed trên cùng population; windows/hours không phải độc lập n. F1 event và block không so như cùng đơn vị; natural AD/FAR N/A. Không có kết quả confirmatory hay chứng minh adaptation ở bước này.

## Evidence

- `artifacts/v2_plan/03/baseline_validation_v2_r1/`: freeze, smoke/jobs/resources, grid, contrast parent, decision, independent verification.
- `artifacts/{dataset}/v2/baseline_validation_v2_r1/development/`: initial checkpoints, training target IDs/arrays, inference evidence/context samples, all variant predictions, runtimes.
- `reports/tables/baseline_validation_v2_*.csv`: per_seed, summary, subgroups, time_bins, training, contexts.
- Every checkpoint restored; sampled predictions cross-checked; 59 metrics independently recounted with sklearn, exact population/OOV groups paired. Quality/backup recorded at stage close.

Bước tiếp: V2-04 audit novelty/OOV theo baseline decision; V2-06 vẫn cần baseline/operator gates và availability protocol. Không tự mở holdout hay adaptation.

## Quality và bảo toàn

79 passed in 17.34s; Ruff check/format đạt, mypy36 source files đạt, 46 YAML configs parse được. Unique12 checkpoints restore và sample predictions/context lineage verified;59 metrics independent recount.

Giữ tối đa2 dispatched CPU workers,1 Torch thread/worker. RAM worker-tree sampled peak từ khi observer bổ sung chạy: 5.178GiB. Supervisor ban đầu chỉ đo Windows venv launcher, chưa đo descendants; không dùng các launcher-only samples để chứng nhận RAM model, không chứng nhận peak toàn lượt trước observer. Source observer thực thi được giữ riêng trước lint-only cleanup.

[Exposure r3](../docs/baseline_exposure_v2.csv), [baseline freeze](../docs/baseline_detector_freeze_v2.json). V1/V2 predecessors được kiểm tra theo manifests trước đóng backup. [Backup verification](../docs/v2_03_backup_verification.json) ghi destination, file counts và SHA-256 readback. E là bản sao cùng máy; incremental package cần các predecessor packages được nêu trong verification.
