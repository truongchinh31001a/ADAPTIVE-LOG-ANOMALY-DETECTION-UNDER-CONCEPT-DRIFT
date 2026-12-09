# Ablation study Draft 2 V1

Ngày: 18/11/2026. Session `{session_id}` tại `artifacts/bgl/ablation_v1/{session_id}/`.
[Protocol](../docs/ablation_protocol.md) chốt trước chạy. Đây là post-primary exploratory
mechanistic extension trên known seeds; không independent confirmation hay policy V2 tuning.

## 1. Scope và pairing

Đủ 180 logical runs: A0–A5 × S1–S6 × 5 seeds. A0 tái dựng mới, không tái sử dụng historical
primary checkpoint. Tất cả 30 scenario/seed groups có cùng stream và initial fingerprint
giữa six variants; A0 metrics và stream hashes khớp primary tại rtol=0, atol=1e-12.
Historical checkpoint identity gap D2-02.5 vẫn mở.

| Variant | Thay đổi được kiểm |
|---|---|
| A0 | Full proposed V1, original policy class |
| A1 | Bỏ riêng persistence gate; giữ threshold/guard/recent-emergence dependencies |
| A2 | Bỏ nhánh NTR khỏi structural OR; magnitude/persistence/recent-emergence vẫn dùng NTR |
| A3 | Bỏ transient guard |
| A4 | Bỏ hysteresis/rearm, giữ cooldown 10 windows và reference rebase |
| A5 | Bỏ recurrent high-score eligibility; predicted-normal/score gate giữ nguyên |

Mỗi experimental unit là paired seed trong từng scenario, n=5. Không coi 180 runs hay
{logical_windows} policy-window decisions là independent sample size cho một effect.

## 2. Overall outcomes

Mean/sample SD trên five seeds; observed AD chỉ ở runs có valid adaptation, missed/censored
được báo riêng. Controls AD=N/A. V1 đếm decision requests, kể cả skipped-empty-update;
successful/skipped counts có trong raw table. FAR denominator vẫn theo frozen valid intervals.
Observed AD ở đây theo valid decision request của evaluator V1; request có thể bị skip vì
selection rỗng, nên AD không tự chứng minh model đã update thành công.

{overview}

![F1 by variant](figures/ablation_v1_f1.png)

Raw metrics được tính lại từ saved predictions/actions bằng evaluator V1 và đối chiếu trước
phân tích. Common post-drift F1 được kiểm trên fixed interval sau drift_end đến window 259.
[Raw results](tables/ablation_v1_raw_results.csv), [summary](tables/ablation_v1_summary.csv).

### Kết quả của từng intervention

{interpretation}

## 3. Paired F1 effects

Positive difference có lợi cho variant so A0; negative có lợi cho full policy. Percentile
95% intervals dùng exhaustive paired-seed bootstrap, 5^5=3.125 resamples, inverted CDF;
exploratory vì n nhỏ, không p-value và không pooling scenarios. Zero-width interval không
chứng minh invariant trên domain/stress khác.

{paired}

![Paired ablation effects](figures/ablation_v1_paired_effects.png)

[Paired metrics](tables/ablation_v1_paired_effects.csv) còn có common-interval F1, observed AD,
FAR, request count, missed count và contamination; chỉ finite paired values được dùng.
Post-update F1 có policy-specific interval nên không diễn giải như aligned causal effect.

## 4. A0/A3 và cơ chế transient guard

Đã kiểm **{a0_a3_checks} windows**, 30 paired scenario/seed runs: cùng trigger decisions và
last_adaptation/last_emergence_signal/stable_windows/armed; action/audit fields bằng nhau,
predictions Parquet byte-identical. Reason strings/variant IDs không dùng làm equality gate.

Điều này khớp Boolean logic V1: trigger cần persistence >= minimum, guard chỉ đúng khi
persistence < minimum; vì vậy guard không chặn thêm action đã thỏa persistence gate.
Không được gán independent trigger contribution cho guard trong primary V1. Kết quả là
kiểm chứng logic/hành vi trên protocol đã chốt, không chứng minh một guard thiết kế khác
không hữu ích. Long-anomaly stress D2-05 vẫn cần thực hiện.

Các A2/A4 không đổi outcome nếu có phải được ghi như null effects trong protocol hiện tại,
không gọi mọi signal/hysteresis là không cần thiết tổng quát. A1 chỉ bỏ một gate nên guard
còn lại vẫn có thể chặn các short/high-anomaly cases; A5 chỉ thay sample eligibility.
Không chọn variant tốt nhất trong bảng để thay frozen V1 sau khi đã xem test.

## 5. Safety, update cost và contamination

![Requests and FAR](figures/ablation_v1_requests_far.png)

Labels không được truyền vào policy/selection/model.update. Selected anomaly labels chỉ
được join sau selection cho audit offline. Counts dưới đây là event exposures qua các
actions, không nhất thiết unique log events. Per-run rate có denominator selected exposures;
không action/selected empty thì N/A, không gán contamination=0 cho case chưa update.

{contamination}

[Action contamination audit](tables/ablation_v1_contamination_actions.csv) ghi numerator,
denominator, selected/rejected, skipped/success và action windows. Zero observed contamination
trong các runs này không bảo đảm recurrence filter an toàn với recurrent/long anomalies.
FAR=0 cũng không có nghĩa không có request thừa bên trong valid interval.

## 6. Execution sharing và runtime

Policy state riêng được evaluate ở mọi window. Chỉ detector/characterizer/buffer có cùng
update history mới được dùng chung; clone trước khi một nhánh update khác. Unit tests so
mọi variant với original runner chạy riêng trên TF và tiny DeepLog; real validation smoke
S1/S3/S5 seed 101 so A0 với original runner trước khi full test chạy.

Có {model_windows} model-window evaluations cho {logical_windows} logical policy evaluations.
Đây là compute sharing, không thêm replicates và không phải isolated runtime benchmark
của từng variant. Runtime ledger ghi parent evaluation IDs, actual branch updates và wall
time; nếu cộng ledger phải deduplicate parent score time theo ID.

{runtime}

Hai seed workers tối đa đồng thời, mỗi worker torch CPU one thread. Generating full stream,
fit và output I/O có chi phí riêng; per-scenario runtime tách generation. Không đổi epochs,
CPU/GPU hay sample cap để làm ablation thuận lợi sau khi biết kết quả.

## 7. RQ và limitations

RQ1 primary effects trên static giữ nguyên. RQ2 được củng cố bằng controlled component
removal và A0/A3 equivalence; chỉ outcome changes/không changes theo variants cụ thể mới
được quy cho intervention đó. RQ3 cần đọc F1 cùng observed AD/misses, FAR và update cost;
quality recovery còn phụ thuộc selection/update operator, không chỉ trigger.

Một BGL backbone, một primary detector family, five previously observed seeds và fixed
duration/magnitude hạn chế external validity. Đây không phải independent confirmatory
holdout, không chứng minh detector-agnostic performance rộng. D2-05 stress và D2-06 emergence
analysis vẫn còn; không dùng ablation này thay cho chúng. Historical original checkpoint/
parser-state/full telemetry gaps không được gọi là đã khôi phục bởi reconstructed runs.

## 8. Provenance và bàn giao

`configs/experiments/ablation_v1.yaml`, six isolated variant configs và
`scripts/run_ablation.py` là entrypoints. Original strategies/runner/generator/metrics/default
configs và primary artifacts giữ nguyên. Config/code/protocol hashes, initial checkpoints,
resolved scenarios, predictions/features/actions và per-scenario completion hashes được lưu
trong session; validation và test outputs tách riêng.

Tái chạy trong PowerShell từ repo bằng frozen environment đã dùng (chạy tuần tự nếu không
cần controller hai workers). Lệnh tạo session mới, không ghi đè session đã báo cáo:

```powershell
$env:PYTHONHASHSEED = '0'
$ablationPython = 'C:/Users/ADMIN/research-envs/adaptive-lad/d2-02-20261117T185641+0700/Scripts/python.exe'
$ablationSession = 'artifacts/bgl/ablation_v1/' + (Get-Date -Format 'yyyyMMddTHHmmsszzz').Replace(':', '')
& $ablationPython -X utf8 scripts/run_ablation.py --session $ablationSession --phase validation --seed 101
if ($LASTEXITCODE -ne 0) {{ throw "Ablation smoke failed" }}
foreach ($ablationSeed in 1101, 1202, 1303, 1404, 1505) {{
    & $ablationPython -X utf8 scripts/run_ablation.py --session $ablationSession --phase test --seed $ablationSeed
    if ($LASTEXITCODE -ne 0) {{ throw "Ablation worker failed" }}
}}
& $ablationPython -X utf8 scripts/build_ablation_analysis.py --session $ablationSession
```

Analysis builder ghi lại các derived report/table/figure paths hiện hành; muốn giữ nguyên
bản bàn giao thì chạy trong bản sao repo. Historical primary inputs chỉ đọc, không được ghi đè.

Phần diễn giải guard trong analysis/final report được cập nhật có ngày và liên kết đến bản
này; numerical errata vẫn xem [analysis audit V1](analysis_audit_v1.md). Bản báo cáo trước
revision được lưu trong baseline backup và session provenance.
Repo chưa có full thesis draft riêng; D2-07 phải đưa đính chính cơ chế này vào luận văn.
Hoàn tất D2-04 không có nghĩa đã hoàn tất việc viết/review luận văn.

Backup: `E:\backups\adaptive-lad\draft2-ablation\{session_id}`;
[verification record](../docs/d2_04_backup_verification.json) ghi số files/bytes và kết quả
SHA-256 readback sau copy. E vẫn cùng máy, không coi là off-machine/cloud backup.
