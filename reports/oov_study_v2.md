# V2-04 — OOV lineage và parameter-signature alias

Ngày 19/11/2026. Development diagnostic; không phải test độc lập.

[Protocol](../docs/oov_study_protocol_v2.md), [config](../configs/experiments/oov_study_v2.yaml), [baseline V2-03](baseline_validation_v2.md).

## Phạm vi và phương án đã khóa

Một variant/domain, seeds 101/202/303, không fit/SGD. Parent diagnostic: Thunderbird L20/k9 continuous, HDFS L20/k9 padded any-miss; cả hai chưa đạt baseline gates. Chỉ detector-validation được score. Policy-validation, HDFS exploratory-eval và Thunderbird holdout vẫn chưa score; HDFS là offline recorded-trace exploratory.

Catalogue chỉ từ normal train: mask PID, IPv4/port hợp lệ, blk_integer, hex có prefix 0x; giữ severity/error words, status/count số, user/path, case và bare hex. Exact full-message signature + component, ≥5 quan sát, ≥2 host/block, một template train duy nhất. Không dùng centroid/parser template cuối validation hoặc majority label để chọn alias. Catalogue freeze trước lookup; chữ ký được kiểm tra lại độc lập trên raw source.

Chỉ target OOV đủ điều kiện được chấm bằng class đã biết trong logits/context gốc. Không rewrite past context, không đổi known-target decisions, không thêm class/weights. Đây là target-only contrast, không phải full-stream normalized detector. Unknown không map được vẫn anomaly. Không quarantine/admission; thời gian chờ 0, selected contamination N/A. Initial/current vocabulary không đổi: TB 979, HDFS 18.

## Kết quả cùng population

| Dataset / unit | Accepted / requests | Mean F1 | Normal FPR | Recall | ΔF1 |
|---|---:|---:|---:|---:|---:|
| thunderbird / event | 0/2088 | 0.844339 | 3.1733% | 100.0000% | +0.000000 |
| hdfs_v1 / block | 0/953 | 0.662889 | 0.2172% | 54.2588% | +0.000000 |

Requests là event targets/memberships; HDFS metric population là block. Không cộng/so F1 giữa hai đơn vị. Dùng đủ ba seeds, không chọn seed tốt nhất.

## Audit nguyên nhân và nhóm cố định

### thunderbird

- no_train_signature: 2040 OOV requests.
- ambiguous_templates: 48 OOV requests.
- parser_cluster_created_after_train_source_cutoff: 54 parser IDs, 2078 event targets/memberships. Đây là nguồn coverage/parser lineage; không phải semantic novelty ground truth.
- train_seen_excluded_from_normal_fit: 2 parser IDs, 10 event targets/memberships. Đây là nguồn coverage/parser lineage; không phải semantic novelty ground truth.

| Initial group | Units / seed | Baseline → variant FPR | Baseline → variant recall | Support |
|---|---:|---:|---:|---|
| anomaly_known | 156345 | N/A | 100.0000% → 100.0000% | đủ |
| anomaly_oov | 18 | N/A | 100.0000% → 100.0000% | xem giới hạn |
| normal_known | 1841567 | 3.0644% → 3.0644% | N/A | xem giới hạn |
| normal_oov | 2070 | 100.0000% → 100.0000% | N/A | đủ |

Nếu loại được toàn bộ FP normal-OOV mà giữ known decisions, normal FPR tốt nhất theo từng seed vẫn nằm trong [2.2126%, 4.4321%]. Recall tối đa với known decisions cố định là 100.0000%. Mọi anomaly-OOV đã được baseline flag; chỉ alias OOV không sửa các FN known-only.

Quyết định: **reject_for_adoption**. Không có normal-OOV FPR improvement đủ điều kiện, parent baseline chưa đạt gate; không mở policy extension.

### hdfs_v1

- no_train_signature: 953 OOV requests.
- parser_cluster_created_after_train_source_cutoff: 2 parser IDs, 2 event targets/memberships. Đây là nguồn coverage/parser lineage; không phải semantic novelty ground truth.
- preexisting_parser_id_outside_available_train_traces: 2 parser IDs, 8 event targets/memberships. Đây là nguồn coverage/parser lineage; không phải semantic novelty ground truth.
- train_seen_excluded_from_normal_fit: 17 parser IDs, 943 event targets/memberships. Đây là nguồn coverage/parser lineage; không phải semantic novelty ground truth.

| Initial group | Units / seed | Baseline → variant FPR | Baseline → variant recall | Support |
|---|---:|---:|---:|---|
| anomaly_known | 1928 | N/A | 38.8140% → 38.8140% | đủ |
| anomaly_oov | 651 | N/A | 100.0000% → 100.0000% | đủ |
| normal_known | 112350 | 0.2145% → 0.2145% | N/A | xem giới hạn |
| normal_oov | 3 | 100.0000% → 100.0000% | N/A | xem giới hạn |

Nếu loại được toàn bộ FP normal-OOV mà giữ known decisions, normal FPR tốt nhất theo từng seed vẫn nằm trong [0.1638%, 0.2510%]. Recall tối đa với known decisions cố định là 54.2588%. Mọi anomaly-OOV đã được baseline flag; chỉ alias OOV không sửa các FN known-only.

Quyết định: **reject_for_adoption**. Không có normal-OOV FPR improvement đủ điều kiện, parent baseline chưa đạt gate; không mở policy extension.

## Kết luận và giới hạn

Vòng này bác bỏ việc dùng variant đã khóa để cải thiện detector: giữ nguyên negative/no-op outcome, không nới catalogue support hoặc thử thêm normalizer sau khi xem kết quả. Các chữ ký không khớp có thể là literal/format mới hoặc thiếu train coverage; không suy diễn tất cả là anomaly hay semantic template mới thật sự. Nhãn normal của source cũng không đảm bảo một error message là benign vận hành.

TB anomaly-OOV n18 <50; HDFS normal-OOV n3 <100. Subgroup safety/improvement ở các nhóm này là inconclusive, không pass. HDFS lineage labels chỉ theo block; event memberships trong anomalous block không phải event-level contamination. Các parser-ID/block groups có thể chồng khi cộng template counts.

Không có admission/quarantine nên V2-04.4 áp dụng theo nhánh N/A. Regression checks bảo đảm lặp lại unknown không mở catalogue, future observations không sửa mapping, severity/status/count được giữ và context không lấy current/future event. Recurrence table báo riêng normal/anomalous memberships theo source labels; không dùng recurrence làm normal ground truth hay bằng chứng admission safety.

Các optimistic bounds chỉ áp dụng target-only OOV variant giữ known decisions. Chúng không loại trừ cải thiện bằng baseline/context/training hoặc detector family khác. V2-06 tiếp tục chưa đủ prerequisites; cần chốt scope kết thúc hoặc đăng ký vòng baseline mới trước mọi policy/test. Không tự mở holdout.

## Evidence

- `artifacts/v2_plan/04/oov_study_v2_r1/`: freeze, train-only catalogues, raw signature audit, requests label-free, vocabulary versions, decision, independent verification, resources.
- `artifacts/{dataset}/v2/oov_study_v2_r1/development/seed*/signature_alias/`: full predictions, request labels joined offline, original/alias arrays, fingerprints, metrics.
- `reports/tables/oov_study_v2_*.csv`: per_seed, groups, bounds, mapping, lineage, recurrence.
- Quality, predecessor hashes và backup verification được ghi khi đóng V2-04.


## Kiểm chứng cuối và bảo toàn

Catalogue có 32,173 chữ ký train đủ điều kiện ở Thunderbird và 5,348 ở HDFS; không phải catalogue rỗng. Chỉ 48 Thunderbird requests có chữ ký trùng nhiều ID, bị reject thay vì ép chọn; 2.040 Thunderbird và 953 HDFS không có train signature.

83 passed in 16.32s; Ruff check/format, mypy 37 source files, 47 YAML configs đạt. Sáu parent checkpoints restore, sáu metric recounts, source/raw-signature checks và first-occurrence lineage recomputation đạt. Model state/vocabulary không đổi. Resource sampling đo actual Python worker PID; không phát hiện vượt budget.

[Exposure r4](../docs/oov_exposure_v2.csv), [variant decision](../docs/oov_variant_decision_v2.json), [backup verification](../docs/v2_04_backup_verification.json). E là backup cùng máy; predecessor packages được nêu rõ để phục hồi.
