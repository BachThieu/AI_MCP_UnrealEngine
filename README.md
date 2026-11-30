# Unreal AI Automation

1. Đặt file .udatasmith và thư mục asset đi kèm vào input/datasmith/.
2. Đặt CSV vào input/datatable/.
3. Điền config/project_config.json và các mapping.
4. Mở Unreal Editor, bật Python Editor Script Plugin và Datasmith Importer.
5. Mở Codex tại thư mục này; yêu cầu kiểm tra input và chuẩn bị pipeline.

Đây là bộ khung, chưa phải pipeline chạy tự động. Script gốc được lưu nguyên trạng trong scripts/reference; có đường dẫn cố định và thao tác lưu package nên không chạy tự động. Các bước 01–06 cần triển khai hoặc bổ sung script thực tế, kiểm thử trong UE và cập nhật registry. MCP chưa được cấu hình.
