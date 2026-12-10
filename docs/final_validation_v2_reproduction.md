# Khôi phục phạm vi V2/V2R đã chốt

Ngày08/12/2026. Đây là gói tổng hợp source/control/report vàtham chiếu8payload cũ đã
readback SHA-256, không phải standalone copy mọi dataset. E cùng máy, không off-machine.

1. Giữ đủ8packages theo `archive_packages.csv` ởcontrol cuối, cùng gói đóng hiện tại.
2. Khôi phục vào một workspace trống riêng. Gói baseline đầu có source dưới `payload/`;
   các incremental packages có source ngay dưới package root. Không ghép nhầm hai layout.
3. Áp dụng packages theo thứ tự trong bảng, sau cùng payload của gói đóng cuối để nhận
   source/report/checklist mới. Không ghi đè workspace hiện tại để kiểm tra phục hồi.
4. Dùng `upstream_restore_index.csv` để tìm chính xác checkpoint/prediction/data ởgói
   nào, và`protected_source_index.csv` để kiểm tra SHA-256/bytes. Final payload manifest
   bổ sung source/control/report hiện tại; progress docs cũ được override bởi final payload.
5. Môi trường theo pyproject/uv.lock vàcác dependency snapshots đã lưu. Seed-specific
   checkpoints,config,training UIDs/arrays vàsaved predictions là evidence; không tự
   chạy các runner khi mục tiêu chỉ là đọc report. Old checkpoints đã có restore
   verification trong các lượt gốc; lượt đóng này chỉ kiểm tra bytes vàevidence.

Không chạy policy/holdout từ các lệnh ví dụ cũ: chưa có acceptedbaseline/operator
vàprotocol availability. Restore thành công không đồng nghĩa primary BGL historical
checkpoint identity đã được khôi phục. Không gọi workspace dirty/currentHEAD là
release commit chứa toàn bộ source mới; git-state capture đi cùng byte-level manifests.

Evidence: [report](../reports/final_validation_v2.md),
[readiness](final_validation_v2_decision.json),
[backup](final_validation_v2_backup.json). Các kết quả đều development/exploratory.
