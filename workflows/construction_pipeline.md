# Construction pipeline

## Bước 01: import_datasmith
Tạo level theo từng file Datasmith và import vào level tương ứng.
Chỉ thực thi khi script đã được kiểm thử và cấu hình đầy đủ. Ghi kết quả vào logs/.

## Bước 02: create_bp_level
Đặt BP_NameLevel vào level main và khai báo danh sách sublevel để game load.
Script: scripts/step_02_create_bp_level.py. Config: config/blueprint_mapping.json (bp_level_*).

Quy tắc (đã xác nhận với người dùng 2026-11-30):
- Template: /Game/MainContent/Blueprint/WalkingMode/BP_NameLevel, biến `Levels Name` (mảng Name).
- Chỉ đặt ĐÚNG 1 BP_NameLevel, và chỉ trong persistent level của level main (/Game/Maps/L_Main).
  Sublevel KHÔNG được có BP_NameLevel.
- `Levels Name` = tên ngắn (không có đường dẫn) của TẤT CẢ sublevel trong level main, kể cả level
  ánh sáng (L_Light) và sublevel thêm tay (ví dụ LV_EXCA).
- Lý do: BP_MainCharacter khi BeginPlay lấy BP_NameLevel đầu tiên và Load Stream Level từng tên
  trong `Levels Name`; sublevel nào thiếu trong danh sách sẽ không bao giờ được load.
- Đã có BP_NameLevel -> giữ thứ tự, chỉ thêm sublevel còn thiếu; tên lạ thì dừng và hỏi.
- World Settings của level main: GameMode Override = /Game/MainContent/Blueprint/BP_Main_GameMode
  (config: blueprint_mapping.main_game_mode). Đang None -> gán; đang là GameMode khác -> dừng và hỏi.

Chạy trong Unreal Output Log: py "<root>/scripts/step_02_create_bp_level.py" (dry-run), thêm --apply để thực thi.
Lưu ý khi làm qua MCP: set_properties không đổi được cả kích thước và phần tử mảng cùng lúc
-> gán mảng 1 phần tử trước, rồi gán mảng đầy đủ.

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

Input : file datasmith ( xuất từ file sketchup) + file csv data table.
Bước 1: tạo level tương ứng với file datasmith ( ví dụ tạo level struc, cho file datasmith struc)
Bước 2; tạo BP level name tương ứng các level
Bước 3 import data table - sau đó chỉnh ngày bp master theo ngày bắt đầu và kết thúc của dự án ( xác định dựa theo data table)
Bước 4: gắn BP Actor cho đối tượng
Bước 5: trồng cây - tương ứng với các lớp cây ( existing - demo - propose) nếu cần thì chia tách thành các layer tương ứng.
Bước 6: settting sequence - đặt camera