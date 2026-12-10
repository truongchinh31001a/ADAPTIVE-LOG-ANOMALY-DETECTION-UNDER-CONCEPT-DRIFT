# Truy vết RQ sau V2/V2R — bản cập nhật 08/12/2026

Bổ sung cho [ma trận lịch sử](rq_traceability.md) và [đề cương canonical](proposal_review.md).
Giữ nguyên câu chữ RQ/H1/H2. Phạm vi chốt: exploratory/development; không thêm kết quả
confirmatory hoặc coi natural anomaly labels là adaptation ground truth.

| RQ canonical | Bằng chứng đã có | Kết luận được hỗ trợ | Giới hạn phải giữ |
|---|---|---|---|
| RQ1: How do template emergence and template frequency drift affect the performance of static log anomaly detectors? | Controlled BGL static S1–S4/S6, five seeds; audited primary and statistical analysis | Static DeepLog suy giảm trong các injections đã thử; có thể định lượng theo scenario/seed | Một parser/detector chính; controlled replay khác natural chronology; external errors có coverage/prevalence/split confounds |
| RQ2: How can template emergence and template frequency drift be effectively characterized in evolving log streams? | Distribution/new-template/persistence features,180 ablations,48 stress executions; OOV/coverage/LSA diagnostics | Features mô tả các thay đổi và hỗ trợ một số quyết định có điều kiện; persistence có trade-off | A0/A3 equivalence không chứng minh guard độc lập; anomaly dài tạo false triggers; LSA r3 không tạo characterization robust |
| RQ3: How can a drift-aware adaptation policy use drift characteristics to determine whether and when an existing log anomaly detector should adapt? | Four policies on controlled BGL; external TB V1; fixed-time A–E intervention; V2 baseline readiness | Có lợi ích có điều kiện và phản ví dụ; update quality phụ thuộc baseline/operator/population | Proposed không luôn F1 cao nhất; S7/S8 failure; chưa có policy matrix V2/HDFS; native AD/FAR N/A |

**H1:** được hỗ trợ trong controlled BGL đã thử, không mở rộng thành mọi hệ thống.
**H2:** giữ kết luận có điều kiện; không hỗ trợ claim superiority/safety trên mọi scenario
hoặc duration. Các mốc positive, null và negative đều phải hiện trong chương kết quả.

Không suy từ kết quả LSA r3 rằng mọi semantic/normal-only family thất bại. Không chọn
operator E từ diagnostic V1 để triển khai. Không dùng seed303 của NLL×2 làm đại diện
thay cho candidate phải đạt gate ở mọi seed. Không gộp F1 event và F1 block.

Trình bày luận văn có thể gồm: controlled BGL cho RQ chính; ablation/stress cho giới
hạn; external V1 cho transfer; V2/V2R và A–E cho các điều kiện tiên quyết/bằng chứng âm.
Đây là ánh xạ nội dung dựa trên scope thực chạy, chưa phải xác nhận nghiệm thu của GVHD.

Evidence: [báo cáo chốt](../reports/final_validation_v2.md),
[quyết định readiness](final_validation_v2_decision.json),
[protocol và kết quả V2R](checklist_baseline_followup_v2.md).
