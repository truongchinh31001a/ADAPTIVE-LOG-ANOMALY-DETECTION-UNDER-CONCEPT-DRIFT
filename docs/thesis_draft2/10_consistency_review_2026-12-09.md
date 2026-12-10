# Rà soát consistency và D2-07.12 — 09/12/2026

Đã bổ sung working bibliography và phụ lục A–G vào [Google Docs đích](https://docs.google.com/document/d/1iEBJWbMjs-oMKliLbSZrJS_F6zCIIop20SduTU3dR4g/edit). Readback106.077 ký tự; body trước giữ nguyên ngoài11 citation-key additions và1 progress-line update. Đây là kiểm tra nội dung có scope, chưa là nghiệm thu full thesis.

| Kiểm tra | Evidence / kết quả |
|---|---|
| Primary per-seed | Đủ120 unique scenario/method/seed keys;24 mean/SD groups khớp stored summaries ở1e-12;24-row display có120 values khớp thứ tự trong Docs |
| Historical result invariants | scripts/audit_final_results.py đạt120 primary +44 sensitivity; chỉ recount saved outputs, không fit/score |
| RQ/H1/H2 | Các chương cũ không đổi; canonical câu hỏi/giả thuyết và conditional H2 giữ nguyên |
| Metric masks | Overall/common/post-update/recovery phân biệt; S7/S8 recovery240–259, native AD/FAR N/A |
| Units / uncertainty | Event/block riêng; primary5 model seeds, stress3; không pooling windows/domains; SD khác CI |
| Numeric claims | Gains unrounded +0.429/+0.549/+0.215/+0.257, S4 post-update0.483, stressFAR2/70=2.857% giữ nguyên; source figures dùng saved unrounded values |
| Validation status | TB reservation chưa mở, HDFS offline/no independent holdout, V2-06 unrun/no candidate adopted |
| Citations | 19 unique working entries;11 body edits nối keys, OMLog journal/preprint riêng; LogCDM preprint; metadata verification không là full-text review |
| Metadata exception | L08 final issue2019 vs online2018 được xác nhận bằng indexed IEEE record, direct open thất bại; historical audit không ghi đè |
| Provenance | Original checkpoint/parser/full telemetry gaps không đóng; byte-level manifests và same-machine backup được phân biệt |
| Visual | Native per-seed table và bibliography/hyperlinks kiểm trong Docs; hai PNG local đã xem trực quan |
| Không thực hiện | Không new fits/forwards/scientific evaluations, không holdout access, không đổi sharing hoặc gửi GVHD |

## Còn mở

- Hai hình5.1/5.2 đã có PNG/PDF local, chưa nhúng Docs vì Insert Image/Chart disabled trong anonymous editor. Các numerical tables tương ứng đã có trong Docs; không coi đó là đã chèn PNG.
- Template/citation style/ngôn ngữ nộp/lịch chưa chốt; bibliography còn cần fields/page ranges/style hoàn thiện và final numbering/layout/cross-references.
- D2-07.12 chưa tick hoàn tất toàn mục; D2-07.4 và07.13 vẫn mở, D2-07 giữ10/13.

Nguồn: [publication record](google_docs_appendices_publication_2026-12-09.json), [appendix source](09_appendices_reproducibility.md), [working bibliography](08_references_working.md), [figure/recount evidence](../../artifacts/draft2/07/thesis_appendices_2026-12-09/figure_verification.json). Các chapters source cũ được bảo toàn; không tự suy byte identity giữa source Markdown và cloud editorial.
