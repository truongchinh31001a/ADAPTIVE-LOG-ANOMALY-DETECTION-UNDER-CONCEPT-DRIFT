# Protocol phân tích thống kê Draft 2 V1

Chốt ngày 18/11/2026 trước khi tính paired effects/uncertainty. Đây là supplementary analysis trên primary đã được quan sát và audit, không phải preregistration hồi tố, independent confirmation hay thí nghiệm policy mới.

## 1. Input và đơn vị phân tích

Primary duy nhất: `artifacts/bgl/test_primary_fixed/results_raw.csv`, SHA-256 `9e78bbe5399c8a5543a94d7c2cf71988e0038468a89dff022ae97af707045f72`. Sáu scenarios × bốn methods × năm seeds 1101/1202/1303/1404/1505; magnitude .25 cho S1–S5, .0 cho S6. D2-02 audit session `20261117T185641+0700` cung cấp expected matrix, stream pairing, source paths và provenance.

Mỗi đơn vị là một experimental seed trong một scenario. Pair proposed với từng comparator trên cùng scenario/seed/magnitude/stream. Không coi events/windows là independent replicates, không gộp scenarios thành một mẫu lớn và không đếm hai processes reproduction như seeds bổ sung.

Historical checkpoint/parser state và full primary telemetry vẫn thiếu theo D2-02. Statistics giữ nguyên giới hạn này, không biến raw metric audit thành proof checkpoint identity. Chỉ đọc primary/configs; không tune hoặc sửa detector/policy/metrics V1.

## 2. Outputs và summary

- `reports/tables/per_seed_results.csv`: 120 rows, metrics gốc, provenance, stream hash, episode/denominator/window definitions và explicit AD status.
- `scenario_method_summary.csv`: từng metric có n, mean, sample SD (`ddof=1`), min/max; thêm detected/missed episode counts và observed-delay n.
- `paired_effects.csv`: proposed minus static/periodic/naive, theo seed, gồm eligibility và exclusion reason; không biến N/A thành 0.
- `paired_effect_summary.csv`: effect mean/SD/min/max, n eligible/excluded, bootstrap bounds và sign counts trong từng scenario/comparator/metric.
- `static_drift_effects.csv` và summary: static S1–S4 minus static S6 theo cùng seed để trả lời RQ1. Đây là controlled intervention comparison giữa streams khác nhau, không gọi là same-stream comparison.
- `common_interval_validation.csv`: coverage/tính lại từ detailed predictions có sẵn; thiếu historical telemetry phải ghi thiếu, không gán dữ liệu reproduction cho historical run.
- Figures PNG/PDF và `reports/statistical_analysis.md`; session manifest ghi input/output/script/protocol hashes, package versions và commands.

## 3. Metrics và eligibility

Giữ `adaptation_delay` V1 làm `ad_v1_stored`: missed case chứa censor horizon, không phải observed successful delay. Tạo `ad_observed` chỉ khi có episode và không missed; `ad_status = observed/right_censored/not_applicable`. S5/S6 AD là N/A. Báo AD cùng detected/missed counts và horizon. Primary chỉ có tối đa một episode/run; nếu input multi-episode thì dừng thay vì áp dụng ngầm các quy tắc này.

Paired metrics: overall F1; common fixed post-drift F1; FAR; update count; false-action count; missed-adaptation count; observed AD. Chỉ tính AD effect khi cả hai policies có valid observed adaptation. Static missed không được lấy censored delay trừ observed delay rồi gọi là latency effect. Control AD/common post-drift không áp dụng. Post-update F1 V1 được mô tả riêng vì mỗi policy có interval khác nhau; không dùng làm aligned paired effect.

FAR = false-action count / evaluation windows ngoài union valid adaptation intervals, lấy intersection với evaluation horizon. Lưu denominator và false-action count, đối chiếu với rate V1 ở `atol=1e-12`. Không coi zero observed FAR là an toàn tuyệt đối hoặc dùng các windows phụ thuộc làm n cho uncertainty. Updates thừa trong valid interval không nhất thiết làm FAR tăng.

## 4. Common fixed interval chốt trước tính effects

Dùng `f1_post_drift` đã có trong raw results: cùng mask V1 `window_id > drift_end` và evaluation end 259, không phụ thuộc action window. Chốt theo scenario configs:

| Scenario | Common interval, inclusive | Windows |
|---|---|---:|
| S1 | 221–259 | 39 |
| S2 | 221–259 | 39 |
| S3 | 201–259 | 59 |
| S4 | 206–259 | 54 |
| S5/S6 | N/A, không có ground-truth drift episode | N/A |

Khoảng này bao gồm cả latency trước adaptation và recovery, không phải steady-state recovery thuần túy. So overall F1, common-interval F1 và policy-specific post-update F1, nêu rõ khác biệt. Không rerun 120 models chỉ để tạo lại metric đã lưu. Kiểm definition từ code/ground truth cho mọi primary row; tính lại trên mọi detailed primary diagnostic hoặc verified reproduction hiện có, tách provenance/coverage.

## 5. Uncertainty và diễn giải

Trong từng scenario/comparator, bootstrap toàn cặp seed; tương đương resample vector paired differences. Duyệt toàn bộ `n^n` ordered resamples kích thước n với replacement: n = 5 có **3.125** resamples. Percentile interval 95% dùng quantiles .025/.975, `method="inverted_cdf"` trên exact resampling distribution. Không có Monte Carlo RNG nên không có random seed. n < 2 không xuất interval; không âm thầm đổi estimator khi có missing pairs.

Intervals chỉ exploratory vì n = 5; không bảo đảm nominal population coverage và không mô tả production uncertainty hay dataset/domain transfer. Zero-width interval với constant paired effects không chứng minh universal invariance. Báo effect direction/size, min/max, seed count và cả kết quả bất lợi; không p-value hay SOTA/universal superiority claims.

RQ2 vẫn cần ablation/stress: statistics về outcomes không xác định independent contribution của transient guard. RQ3 trình bày safety–latency–update-cost trade-off; n = 1 sensitivity S2 magnitude .40 double-update chỉ là diagnostic đã biết, không gộp vào primary n = 5.

## 6. Validation và bảo toàn

Meaningful tests kiểm pairing theo seed khi rows bị đảo, loại AD censored/control, denominator intersection, common interval không dựa trên action, exact bootstrap và missing-pair semantics. Run quality gates sau khi thêm script/tests. Kiểm source primary/frozen configs/metrics và figures Draft 1 giữ nguyên.

Backup session, script/tests, protocol, report, tables/figures và checksums sang `E:\backups\adaptive-lad\draft2-statistics\<session_id>`; kiểm SHA-256 tại đích. Giữ riêng D2-01/D2-02 backups và không claim đây là backup ngoài máy.
