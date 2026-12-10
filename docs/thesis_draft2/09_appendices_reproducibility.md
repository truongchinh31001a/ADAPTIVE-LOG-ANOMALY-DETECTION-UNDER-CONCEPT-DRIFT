# Phụ lục — Evidence, cấu hình và tái lập

Biên soạn ngày 09/12/2026 từ artifacts đã lưu; không fit, scoring, model forwards hoặc mở holdout. Phụ lục là companion cho Chương 1–7, không phải một thực nghiệm xác nhận mới. Số liệu đầy đủ giữ precision trong source; bảng hiển thị làm tròn riêng.

## A. Môi trường và phạm vi tái lập

**Bảng A.1. Môi trường clean audit ngày 17/11/2026; đây là snapshot lịch sử, không suy là phiên bản hiện tại của mọi run.**

| Thành phần | Snapshot đã ghi | Nguồn |
|---|---|---|
| OS / CPU | Windows 11 Pro build 26300; Intel Core i5-12400F | hardware.json trong audit session |
| Python / uv | 3.11.0 / 0.9.5 | environment log và audit report |
| PyTorch / execution | 2.14.0; CPU, torch_num_threads=1; clean build CUDA unavailable | environment log + detector config |
| NumPy / pandas | 2.4.6 / 2.3.3 | environment.stdout.log |
| PyArrow / Drain3 | 23.0.1 / 0.9.11 | environment.stdout.log |
| scikit-learn / Matplotlib | 1.9.1 / 3.11.2 | environment.stdout.log |
| Lock / Python requirement | uv.lock; pyproject yêu cầu Python≥3.10 | Repository snapshot; locked versions riêng với minimum constraints |

Nguồn: [audit report](../../reports/reproducibility_audit.md), [environment JSON log](../../artifacts/bgl/audit_draft2/20261117T185641+0700/logs/environment.stdout.log), [pyproject](../../pyproject.toml), [lock](../../uv.lock). Audit cũ 29 tests không phải kết quả một lượt test mới ngày biên soạn. Chi tiết mỗi study dùng session manifest riêng.

## B. Frozen configs, chronology và information boundaries

**Bảng B.1. Primary BGL V1: resolved configuration/semantics, không lấy constructor defaults thay giá trị thực dùng.**

| Nhóm | Giá trị / ý nghĩa | Nguồn |
|---|---|---|
| Unit / fit / evaluation | 10.000 events/window; test normal refit0–189; score190–259 | frozen_test_v1 + audit correction |
| Seeds | 1101,1202,1303,1404,1505 primary; validation101,202,303 | frozen_test_v1 |
| Main detector | L=10; embedding32; hidden64; one layer; top-k9 | deep_log.yaml |
| Trainer | epochs5/update_epochs5; batch512; lr0.001; max300k sequences | deep_log.yaml |
| Replay / incoming | 20k replay; selected incoming tail20k; actual targets audit riêng | detector + lineage audit |
| Reference | capacity5 nhưng primary reference input một window: val92/test187 | characterization + freeze |
| Gates | divergence0.05; NTR0.03; magnitude0.03; anomaly evidence≤0.10 | policy/default.yaml |
| Persistence / state | minimum6; stable rearm3; cooldown10 với check≤ | policy + implementation |
| Admission | buffer3 windows; recurrence3 windows và200 events; score ceiling0.80 | policy/default.yaml |
| Background / controls | background0.005; S5 burst5 windows; S6 không chèn drift | freeze + scenario configs |
| Labels | normal labels offline fit; evaluation labels/GT chỉ cho assessment; runtime implementations không đọc | audit label checks, API-boundary caveat Ch6 |
| V2 readiness | FPR≤1%, recall≥80%, coverage≥99% mỗi seed/run; chưa eligible | final decision; V2-06 chưa chạy |

Các file: [freeze](../../configs/experiments/frozen_test_v1.yaml), [detector](../../configs/detector/deep_log.yaml), [policy](../../configs/policy/default.yaml), [characterization](../../configs/characterization/default.yaml), [V2 protocol](../validation_protocol_v2.md), [readiness](../final_validation_v2_decision.json). Primary seeds override random_seed trong detector config; không coi default101 là primary seed.

## C. Per-seed primary results và phân tích bổ sung

**Bảng C.1. Overall event-F1 của toàn bộ120 primary runs, six decimals. Mỗi hàng là một scenario/policy, năm cột là model seeds; không là năm systems độc lập.**

| Scenario | Policy | 1101 | 1202 | 1303 | 1404 | 1505 |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | static | 0.277844 | 0.276091 | 0.326340 | 0.279530 | 0.271423 |
| S1 | periodic | 0.997151 | 0.997151 | 0.997862 | 0.473773 | 0.997151 |
| S1 | naive | 0.925681 | 0.914316 | 0.917311 | 0.927398 | 0.920084 |
| S1 | proposed | 0.707214 | 0.705574 | 0.744998 | 0.711021 | 0.706143 |
| S2 | static | 0.235326 | 0.237731 | 0.279620 | 0.237909 | 0.233318 |
| S2 | periodic | 0.997151 | 0.997151 | 0.997862 | 0.997862 | 0.978747 |
| S2 | naive | 0.884397 | 0.868918 | 0.920205 | 0.877083 | 0.865159 |
| S2 | proposed | 0.784753 | 0.768724 | 0.833730 | 0.787136 | 0.792124 |
| S3 | static | 0.044711 | 0.044707 | 0.044726 | 0.044729 | 0.044707 |
| S3 | periodic | 0.323072 | 0.323430 | 0.314113 | 0.313915 | 0.323475 |
| S3 | naive | 0.179671 | 0.166089 | 0.178731 | 0.180477 | 0.180357 |
| S3 | proposed | 0.252107 | 0.286744 | 0.253302 | 0.252170 | 0.252352 |
| S4 | static | 0.044718 | 0.044706 | 0.044728 | 0.044730 | 0.044708 |
| S4 | periodic | 0.500286 | 0.517751 | 0.513912 | 0.513272 | 0.512670 |
| S4 | naive | 0.418410 | 0.417288 | 0.422195 | 0.419840 | 0.420168 |
| S4 | proposed | 0.301841 | 0.298240 | 0.303556 | 0.302206 | 0.302076 |
| S5 | static | 0.991294 | 0.991201 | 0.993236 | 0.993204 | 0.991109 |
| S5 | periodic | 0.943593 | 0.943213 | 0.944030 | 0.943159 | 0.943143 |
| S5 | naive | 0.649830 | 0.654043 | 0.652861 | 0.654753 | 0.654299 |
| S5 | proposed | 0.991294 | 0.991201 | 0.993236 | 0.993204 | 0.991109 |
| S6 | static | 0.961406 | 0.961538 | 0.970739 | 0.970874 | 0.961274 |
| S6 | periodic | 0.997151 | 0.997151 | 0.997862 | 0.997862 | 0.997151 |
| S6 | naive | 0.961406 | 0.961538 | 0.970739 | 0.970874 | 0.961274 |
| S6 | proposed | 0.961406 | 0.961538 | 0.970739 | 0.970874 | 0.961274 |

Source đầy đủ: [per-seed results](../../reports/tables/per_seed_results.csv), [summary](../../reports/tables/scenario_method_summary.csv), [paired effect summary](../../reports/tables/paired_effect_summary.csv). Script supplement đã kiểm120 unique keys, 24 mean/sample-SD groups khớp stored summary ở tolerance1e-12 trước làm tròn. Không tính effect từ số đã làm tròn; bootstrap n=5 với3.125 ordered resamples là exploratory, không phải3.125 observations.

AD/FAR/counts/masks/provenance từng run nằm trong per_seed_results.csv: ad_status tách observed/right_censored/not_applicable, FAR có mẫu số, streams có hashes. Static censored AD không dùng như observed latency. Common intervals S1/S2 221–259, S3 201–259, S4 206–259; post-update masks phụ thuộc policy. [Statistics protocol](../statistical_analysis_protocol_v1.md) là nguồn định nghĩa.

Các bảng companion giữ units riêng: [stress phase metrics](../../reports/tables/stress_v1_phase_metrics.csv), [stress summary](../../reports/tables/stress_v1_summary.csv), [external synthesis](../../reports/external_validation_summary_v1.md), [V2/V2R synthesis](../../reports/final_validation_v2.md). Không cộng counts từ nhiều scopes thành tổng n chung.

## D. Manifests, audit và khôi phục

**Bảng D.1. Evidence index và giới hạn xác nhận.**

| Evidence | Đích trong project | Xác nhận được / giới hạn |
|---|---|---|
| Primary source | artifacts/bgl/test_primary_fixed/results_raw.csv | 120 rows đã audit; không tự phục hồi historical checkpoint |
| Audit session | artifacts/bgl/audit_draft2/20261117T185641+0700/ | matrices, pairing, labels, chronology, metric recount; D2-02.5 còn mở |
| Scientific protected index | artifacts/v2_plan/07/final_validation_v2_r1/protected_source_index.csv | Bytes/hashes theo closure snapshot; không phải standalone archive |
| Restore index | cùng folder: archive_packages.csv + upstream_restore_index.csv | Thứ tự8 upstream packages; baseline layout payload/, incremental layout root |
| Final scientific package | docs/final_validation_v2_backup.json | 249 files/8.012.022 bytes; upstream packages vẫn cần giữ |
| Thesis increments | docs/d2_07_thesis_*_backup.json | Local source/checklist/publication evidence; không là full cloud export |
| State gaps | docs/audit_findings.md + Chương6 | original checkpoint/parser/full primary telemetry chưa đủ; reconstruction có provenance riêng |

Theo [restore guide](../final_validation_v2_reproduction.md), khôi phục vào workspace trống riêng, áp packages đúng thứ tự/layout và kiểm byte/SHA-256 trước dùng. Không overwrite workspace làm việc để test restore. Bản E cùng máy; off-machine backup còn mở. Hash identity, restore model và metric reproduction là ba loại bằng chứng khác nhau. Dirty HEAD không là release commit chứa mọi output.

## E. Reproduction commands và mức tác động

Lệnh dưới là hướng dẫn để người đọc kiểm tra, không phải tất cả đã được chạy trong lượt viết. Chạy tại repo root. Recount từ saved tables không là detector evaluation mới.

```powershell
# Đối chiếu một source file với manifest đã chọn (read-only)
Get-FileHash -Algorithm SHA256 -LiteralPath reports/tables/per_seed_results.csv

# Kiểm invariants của primary/sensitivity đã có; không fit/inference
.venv\Scripts\python.exe scripts/audit_final_results.py

# Tạo supplement từ saved results: figures/per-seed display/bibliography
.venv\Scripts\python.exe artifacts/draft2/07/thesis_appendices_2026-12-09/build_supplement.py
```

Tái lập environment riêng bằng `uv sync --locked --extra dev --extra research` chỉ sau khi chọn Python/environment path và source snapshot phù hợp; không coi lock install là model reproduction. Không đưa batch-bgl/run/model training vào quy trình đọc báo cáo. Muốn chạy lại scientific study cần frozen protocol và output path riêng; policy/holdout V2 hiện chưa sẵn sàng. Old audit quality gates chỉ được dẫn với ngày/scope gốc.

## F. Danh mục hình/bảng, captions và trạng thái xuất bản

**Bảng F.1. Hình và asset dùng cho bản thảo.**

| ID | Nội dung / unit / n | Nguồn / trạng thái |
|---|---|---|
| Hình3.1 | Pipeline decision/evaluator; schematic, n không áp dụng | Native table diagram đã có trong Docs; source implementation V1 |
| Hình4.1 | Chronology/exposure; các hàng khác units, không theo tỷ lệ | Native table diagram đã có; source protocols |
| Hình5.1 — asset chuẩn bị | Overall event-F1 mean±sample SD; n=5 model seeds/scenario/method | PNG/PDF local; chưa nhúng vào Google Docs; numerical view Bảng5.1/C.1 |
| Hình5.2 — asset chuẩn bị | Common recovery event-F1, windows240–259; n=3 seeds/case/method | PNG/PDF local; chưa nhúng Docs; numerical view Bảng5.4 |

![Hình 5.1: primary mean và sample SD](figures/05_primary_f1.png)

**Hình 5.1.** Controlled BGL primary, overall event-F1, mean ± sample SD giữa5 model seeds trong từng scenario/policy; 120 runs/24 groups. SD là dispersion, không là confidence interval; mean+SD có thể vượt1 do summary arithmetic, không là F1 khả thi vượt1. Source: scenario_method_summary.csv, đối chiếu per_seed_results.csv; không model rerun. [PDF](figures/05_primary_f1.pdf).

![Hình 5.2: duration stress recovery](figures/05_stress_recovery.png)

**Hình 5.2.** Stress S7/S8 dài10/20 windows, common recovery240–259, event-F1 mean ± sample SD, n=3 paired model seeds/method/case. Không thay recovery bằng overall F1. Source: stress_v1_phase_metrics.csv; mọi request là false theo independent negative-control GT. [PDF](figures/05_stress_recovery.pdf).

Hai assets đã render và kiểm trực quan local. Anonymous editor hiện disable Insert Image/Chart; không claim PNG đã xuất hiện trong Docs. Phần chèn hai hình và final caption cross-references còn mở. D2-07.12 vì vậy là tiến độ phần nội dung, chưa tick hoàn tất toàn mục.

**Bảng F.2. Index các bảng đánh số đang có trong body Docs.** Các bảng phương pháp/config khác có nội dung trong Ch3/4 và appendix; numbering theo mẫu trường vẫn chờ.

| ID | Nội dung | Unit / n / nguồn |
|---|---|---|
| 2.1–2.3 | Taxonomy, closest work, comparison axes | Literature synthesis, không empirical sample; references working keys |
| 5.1 | Primary overall F1 | Event,5 seeds; scenario_method_summary.csv |
| 5.2 | Paired proposed-static | Δevent-F1,5 paired seeds; paired_effect_summary.csv |
| 5.3 | Timing/post-update | Request windows/FAR exposure,5 seeds; per_seed_results.csv |
| 5.4 | Duration stress | Event recovery240–259,3 seeds; stress phase/summary |
| 5.5 | External V1 | Event TB/block HDFS,3 seeds; external report |
| 5.6 | V2 operating points | Development;3 seed candidates/1 deterministic PCA fit; final synthesis |
| 5.7 | Fixed-time A–E | Same future86–199,3 historical seeds/arm; intervention report |
| 6.1–6.3 | Threats/readiness/RQ boundaries | Evidence synthesis, không n độc lập mới |
| 7.1–7.2 | Conclusions/future work | Synthesis/design proposal; future rows chưa chạy |

## G. Thuật ngữ, citations và full-draft consistency

**Bảng G.1. Quy ước làm việc chung.**

| Thuật ngữ | Cách dùng xuyên bản thảo |
|---|---|
| Observable log-distribution drift | Thay đổi log/template quan sát được; chưa tự chứng minh P(Y|X) drift |
| Seen / vocabulary / target coverage | Ba tầng khác nhau; NTR không đồng nhất OOV |
| Request / successful update | decision=True khác action cập nhật thực; skipped_empty_update có thể vẫn count |
| AD / FAR / FPR | Request delay / false-request exposure rate / detector false positives; native AD/FAR N/A |
| Mean±SD / paired CI | Model-seed dispersion / exploratory bootstrap; không domain uncertainty |
| Event / block | Units khác nhau, không gộp F1 hoặc samples |
| Development / reserved | Reused labels/scores khác unopened holdout; thêm seed chưa tạo independence |
| NR / N/A / missing | Chưa xác minh / không áp dụng / thiếu evidence; không đổi thành0 hay absence |

Citation working keys Lxx giữ cùng metadata index, thêm L18p cho OMLog preprint cơ chế, L18 cho journal2025. [Danh mục tham khảo](08_references_working.md) có19 entries; L08 final issue2019 được đối chiếu publisher indexed record ngày09/12, online2018 lưu riêng. Citation style trường, page ranges còn thiếu ở các entries và final numbering/layout được xử lý sau khi có mẫu; không dùng chúng để thay đổi scientific claims.

Consistency checks của lượt này: canonical RQ/H1/H2 giữ nguyên; gains dùng số unrounded; S4 post-update0.483; primary n5/stress n3 tách; recovery interval và request semantics rõ; TB/HD event/block riêng; native AD/FAR N/A; V2 gates mỗi seed/run; no-adoption/V2-06 unrun; holdout unopened; historical identity và same-machine backup limitations giữ nguyên. Bản local chapters cũ được bảo toàn; cloud editorial version có source mapping riêng, không tự tuyên bố byte-identical giữa hai dạng.
