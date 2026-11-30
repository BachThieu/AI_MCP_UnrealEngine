# Construction pipeline

## Bước 01: import_datasmith
Tạo level theo từng file Datasmith và import vào level tương ứng.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.

## Bước 02: create_bp_level
Tạo BP Level Name tương ứng từng level từ template đã xác nhận.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.

## Bước 03: setup_datatable
Import CSV vào Data Table đúng Row Struct; lấy ngày bắt đầu nhỏ nhất và ngày kết thúc lớn nhất hợp lệ, cập nhật BP Master.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.

## Bước 04: assign_bp_actor
Gắn BP Actor theo quy tắc mapping đã xác nhận.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.

## Bước 05: setup_vegetation
Phân loại Existing, Demo, Propose; tạo layer nếu cần và theo cấu hình.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.

## Bước 06: setup_sequence
Thiết lập Level Sequence và camera theo cấu hình đã xác nhận.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.