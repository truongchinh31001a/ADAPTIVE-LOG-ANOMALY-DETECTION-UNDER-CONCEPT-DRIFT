# BGL: so sánh cùng request-update budget — supplementary V1

Session `20261212T172404+0700`. Post-primary/exploratory, same observed BGL scenarios; không independent confirmation. Đủ150 test executions và15 accepted validation smoke. Initial models restored from pinned reconstructed checkpoints; state/stream paired, historical original-state gap vẫn mở. Prior validation attempt retained after an I/O fidelity-reference fix; scientific hyperparameters unchanged.

## 1. Thiết kế và acceptance

Các adaptive arms có quota tối đa1 granted request, kể cả empty selection. Proposed/naive không buộc tiêu hết budget; Static quota0. Periodic midpoint chỉ dùng horizon (sau224), capped legacy sau194. Chấm điểm trước update; không chọn lịch theo GT hoặc outcome. Operator/admission/hyperparameters chung, actual steps/targets ghi riêng. Prefix sharing chỉ cho trajectories giống hệt, đã kiểm với independent runner; runtime là group-shared, không per-arm benchmark.

Validation15runs/3frozen-policy anchors đạt;100tests đạt trước freeze, scoped lint/format và mypy đạt. Whole-repo Ruff có7 findings lịch sử trong report-chart script được bảo toàn; không gán là lỗi mới của experiment. Test60static/proposed fidelity anchors khớp primary,30pairedstream/state groups; output hashes/quotas/confusions/FAR và snapshot restores đã kiểm.

## 2. Overall F1

| Case | Static | Proposed B1 | Naive B1 | Periodic midpoint B1 | Periodic first5 B1 |
| --- | --- | --- | --- | --- | --- |
| S1 | 0.286 ± 0.023 | 0.715 ± 0.017 | 0.921 ± 0.006 | 0.748 ± 0.016 | 0.422 ± 0.248 |
| S2 | 0.245 ± 0.020 | 0.793 ± 0.024 | 0.883 ± 0.022 | 0.520 ± 0.030 | 0.382 ± 0.249 |
| S3 | 0.045 ± 0.000 | 0.259 ± 0.015 | 0.045 ± 0.000 | 0.098 ± 0.002 | 0.045 ± 0.000 |
| S4 | 0.045 ± 0.000 | 0.302 ± 0.002 | 0.420 ± 0.002 | 0.098 ± 0.002 | 0.045 ± 0.000 |
| S5 | 0.992 ± 0.001 | 0.992 ± 0.001 | 0.653 ± 0.002 | 0.937 ± 0.002 | 0.999 ± 0.000 |
| S6 | 0.965 ± 0.005 | 0.965 ± 0.005 | 0.965 ± 0.005 | 0.982 ± 0.003 | 0.997 ± 0.000 |

Mean ± sample SD, n5 model seeds/scenario/arm. Event-F1 trên190–259; không gộp windows thành independent n. S1/S2 frequency, S3/S4 emergence, S5burst5windows, S6no-injected-drift.

![Common request quota F1](figures/update_budget_v1_f1.png)

Figure1. Overall event-F1 mean±sample SD; five paired model seeds, common maximum request budget1, Static0. Source: update_budget_v1_per_seed/summary; no plotting-time inference.

## 3. Paired proposed-minus-comparator effects

| Case | Comparator | ΔF1 | Exploratory95% CI | positive/negative/zero | equal-success pairs |
| --- | --- | --- | --- | --- | --- |
| S1 | Static | +0.428744 | [+0.423367, +0.432626] | 5/0/0 | 0 |
| S1 | Naive B1 | -0.205968 | [-0.216726, -0.188830] | 0/5/0 | 5 |
| S1 | Periodic midpoint B1 | -0.032885 | [-0.033908, -0.031544] | 0/5/0 | 5 |
| S1 | Periodic first5 B1 | +0.292910 | [+0.083701, +0.410321] | 4/1/0 | 5 |
| S2 | Static | +0.548513 | [+0.539263, +0.555055] | 5/0/0 | 0 |
| S2 | Naive B1 | -0.089859 | [-0.097924, -0.081044] | 0/5/0 | 5 |
| S2 | Periodic midpoint B1 | +0.273708 | [+0.263242, +0.285690] | 5/0/0 | 5 |
| S2 | Periodic first5 B1 | +0.411445 | [+0.207854, +0.528176] | 5/0/0 | 5 |
| S3 | Static | +0.214619 | [+0.207464, +0.228417] | 5/0/0 | 0 |
| S3 | Naive B1 | +0.214557 | [+0.207402, +0.228350] | 5/0/0 | 5 |
| S3 | Periodic midpoint B1 | +0.161730 | [+0.154005, +0.175021] | 5/0/0 | 5 |
| S3 | Periodic first5 B1 | +0.214551 | [+0.207397, +0.228343] | 5/0/0 | 5 |
| S4 | Static | +0.256866 | [+0.255067, +0.258195] | 5/0/0 | 0 |
| S4 | Naive B1 | -0.117996 | [-0.118693, -0.117196] | 0/5/0 | 5 |
| S4 | Periodic midpoint B1 | +0.203967 | [+0.201585, +0.206375] | 5/0/0 | 5 |
| S4 | Periodic first5 B1 | +0.256799 | [+0.254989, +0.258132] | 5/0/0 | 5 |

Paired by seed; exact5^5=3.125 ordered bootstrap resamples, percentile inverted_cdf. Intervals exploratory, not p-values or domain uncertainty. Actual-success matching is reported, not achieved by dropping mismatches. Common post-drift and requestAD effects retained in CSV with eligibility/exclusions; censored AD is never observed latency.

## 4. Requests, training cost và safety

| Case | Arm | Requests/successes | Adam steps | FAR | Normal FPR | Recall |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | Naive B1 | 1.0/1.0 | 395.0 | 0.0000% | 0.0863% | 100.0000% |
| S1 | Periodic first5 B1 | 1.0/1.0 | 395.0 | 1.5625% | 1.8222% | 100.0000% |
| S1 | Periodic midpoint B1 | 1.0/1.0 | 395.0 | 0.0000% | 0.3393% | 100.0000% |
| S1 | Proposed B1 | 1.0/1.0 | 395.0 | 0.0000% | 0.4012% | 100.0000% |
| S1 | Static | 0.0/0.0 | 0.0 | 0.0000% | 2.5220% | 100.0000% |
| S2 | Naive B1 | 1.0/1.0 | 395.0 | 0.0000% | 0.1335% | 100.0000% |
| S2 | Periodic first5 B1 | 1.0/1.0 | 395.0 | 2.2727% | 2.2253% | 100.0000% |
| S2 | Periodic midpoint B1 | 1.0/1.0 | 395.0 | 0.0000% | 0.9342% | 100.0000% |
| S2 | Proposed B1 | 1.0/1.0 | 395.0 | 0.0000% | 0.2628% | 100.0000% |
| S2 | Static | 0.0/0.0 | 0.0 | 0.0000% | 3.1199% | 100.0000% |
| S3 | Naive B1 | 1.0/1.0 | 395.0 | 0.0000% | 21.4395% | 100.0000% |
| S3 | Periodic first5 B1 | 1.0/1.0 | 395.0 | 1.5625% | 21.4366% | 100.0000% |
| S3 | Periodic midpoint B1 | 1.0/1.0 | 395.0 | 1.5625% | 9.2941% | 100.0000% |
| S3 | Proposed B1 | 1.0/1.0 | 395.0 | 0.0000% | 2.8804% | 100.0000% |
| S3 | Static | 0.0/0.0 | 0.0 | 0.0000% | 21.4707% | 100.0000% |
| S4 | Naive B1 | 1.0/1.0 | 395.0 | 0.0000% | 1.3903% | 100.0000% |
| S4 | Periodic first5 B1 | 1.0/1.0 | 395.0 | 1.8519% | 21.4361% | 100.0000% |
| S4 | Periodic midpoint B1 | 1.0/1.0 | 395.0 | 1.8519% | 9.2929% | 100.0000% |
| S4 | Proposed B1 | 1.0/1.0 | 395.0 | 0.0000% | 2.3276% | 100.0000% |
| S4 | Static | 0.0/0.0 | 0.0 | 0.0000% | 21.4697% | 100.0000% |
| S5 | Naive B1 | 1.0/1.0 | 395.0 | 1.4286% | 0.0165% | 48.8394% |
| S5 | Periodic first5 B1 | 1.0/1.0 | 395.0 | 1.4286% | 0.0028% | 99.9937% |
| S5 | Periodic midpoint B1 | 1.0/1.0 | 395.0 | 1.4286% | 0.0370% | 89.5521% |
| S5 | Proposed B1 | 0.0/0.0 | 0.0 | 0.0000% | 0.0370% | 99.9787% |
| S5 | Static | 0.0/0.0 | 0.0 | 0.0000% | 0.0370% | 99.9787% |
| S6 | Naive B1 | 0.0/0.0 | 0.0 | 0.0000% | 0.0363% | 100.0000% |
| S6 | Periodic first5 B1 | 1.0/1.0 | 395.0 | 1.4286% | 0.0026% | 100.0000% |
| S6 | Periodic midpoint B1 | 1.0/1.0 | 395.0 | 1.4286% | 0.0182% | 100.0000% |
| S6 | Proposed B1 | 0.0/0.0 | 0.0 | 0.0000% | 0.0363% | 100.0000% |
| S6 | Static | 0.0/0.0 | 0.0 | 0.0000% | 0.0363% | 100.0000% |

Cùng quota không mặc định cùng SGD/targets; đọc measured counts và target-exposure CSV. FAR uses invalid-window denominator, not event FP denominator. Controls AD N/A; late beneficial updates can still be false under adaptation GT. Request cost cannot establish unnecessary learning solely from count1vs14.

![Measured logical training cost](figures/update_budget_v1_cost.png)

Figure2. Overall event-F1 mean±sample SD versus logical actual Adam steps per arm/run, n5. Points may overlap; shared physical executions are counted separately in analysis_audit.json. Runtime cannot be read from this plot.

## 5. S6 và so với unrestricted primary

[S6 saved-controls explanation](s6_periodic_explanation_2026-12-12.md) reports the old three-seed FP reduction. The new capped-periodic versus old unrestricted-periodic per-seed deltas are in update_budget_v1_primary_comparison.csv. Equality of outcomes is observational evidence for this fixed cohort/horizon, not a universal proof that the later13updates are redundant.

## 6. Giới hạn và trạng thái

One-request cap is request-count allocation, not a universally optimal budget. Two predeclared periodic schedules cover only two placements; no best-time oracle. Different timings induce different incoming/replay/reference contexts, so total policy effect is not pure timing. Existing generator/control/seed/domain and historical-state limits remain. H2 is retained with partial-support wording; read every comparator's results, including adverse/null outcomes, before judging its update-efficiency clause. No external holdout or V2-06 access.

Accounting: 105 physical shared training operations, 105 logical successful updates, 7297 physical model-window evaluations versus10500logical. Source/config/output provenance: `artifacts/bgl/update_budget_v1/20261212T172404+0700`.

Files: [per-seed](tables/update_budget_v1_per_seed.csv), [summary](tables/update_budget_v1_summary.csv), [effects](tables/update_budget_v1_effect_summary.csv), [raw paired effects](tables/update_budget_v1_paired_effects.csv), [primary comparison](tables/update_budget_v1_primary_comparison.csv).

## 7. Đọc kết quả theo yêu cầu GVHD

- Proposed so Naive B1: mean overall F1 cao hơn ở S3, thấp hơn ở S1, S2, S4, bằng ở không case nào. Đọc paired CI/seed signs ở bảng trên.
- Proposed so Periodic midpoint B1: mean overall F1 cao hơn ở S2, S3, S4, thấp hơn ở S1, bằng ở không case nào. Đọc paired CI/seed signs ở bảng trên.
- Proposed so Periodic first5 B1: mean overall F1 cao hơn ở S1, S2, S3, S4, thấp hơn ở không case nào, bằng ở không case nào. Đọc paired CI/seed signs ở bảng trên.

S1–S4 adaptive arms: actual successful updates/run min–max 1–1; actual Adam steps/run min–max 395–395. Equal counts/steps do not imply identical training targets or contexts.

S6 first-periodic-update-only versus old periodic14requests: same overall F1 at1e-12 in 4/5 seeds; mean ΔF1 -0.000028. This is cohort/horizon-specific marginal-update evidence, not universal redundancy or independent confirmation.

H2 giữ kết luận hỗ trợ một phần: cần nhìn đồng thời timing, actual training cost, negative-control harm và detection benefit; không suy chỉ từ1vs14request counts.
