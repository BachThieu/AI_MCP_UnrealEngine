# Unreal AI Automation

- Đọc config/project_config.json và workflows/construction_pipeline.md trước khi thực hiện.
- Ưu tiên script đã kiểm thử; không sửa logic hoặc tạo script mới nếu chưa được phép.
- Chỉ chạy script có trạng thái verified trong scripts/registry.json.
- Không đoán tên property Blueprint, Row Struct, mapping actor hoặc camera. Hỏi nếu thiếu.
- Kiểm tra input, chạy từng bước theo thứ tự, ghi log, dừng khi lỗi.
- Không ghi đè, xóa asset hoặc lưu thay đổi ngoài phạm vi khi chưa được phép.
- Không báo thành công nếu chưa có kết quả từ Unreal Editor.
- Giữ nguyên file nguồn và thư mục asset đi kèm Datasmith.
