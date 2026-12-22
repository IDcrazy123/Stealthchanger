# ROADMAP — STEALTHCHANGER

Lộ trình phát triển và xử lý nợ kỹ thuật, phân loại theo mức độ ưu tiên. **Không tự ý triển khai bất kỳ hạng mục nào khi chưa có yêu cầu và phê duyệt từ người vận hành.**

## P0 — Safety Critical (An toàn phần cứng & vận hành)

- [ ] **P0-1: Điều tra sự cố mất kết nối CAN `mcu 'EBB4'`** (`KI-001`)
  - Bằng chứng: `klippy.log.2026-12-21` ghi nhận `Lost communication with MCU 'EBB4'` gây shutdown toàn máy.
  - Hành động: Kiểm tra vật lý cáp umbilical EBB4, đầu nối CAN/24V, điện trở đầu cuối 120 Ohm, log `can0` error counters trong lúc di chuyển trục.
- [ ] **P0-2: Xác minh thực tế tọa độ dock `T1` sau bảo trì phần cứng** (`KI-002`)
  - Bằng chứng: `T1.cfg` ghi chú `Operator-reported approximate dock location after hardware maintenance. Verify pickup/dropoff with an attendant before printing with T1.`
  - Hành động: Chạy quy trình `TOOL_ALIGN_START` / `TOOL_ALIGN_TEST` có người giám sát cho `T1`.
- [ ] **P0-3: Cập nhật `render-identities.py` hỗ trợ `WGB1` và `WGB2`** (`KI-003`)
  - Bằng chứng: `wgb5.cfg` yêu cầu không công khai CAN UUID, nhưng `config/scripts/render-identities.py` mới chỉ hỗ trợ `MAIN`, `CARTOGRAPHER`, `T0..T4`.
  - Hành động: Bổ sung `WGB1` và `WGB2` vào `FILES` và `LIVE_FILES` của `render-identities.py`, kèm unit test trước khi chạy `install.sh` lần tiếp theo.

## P1 — Stability (Ổn định hệ thống)

- [ ] **P1-1: Đồng bộ phiên bản firmware MCU trên mạng CAN** (`KI-004`)
  - Hiện tại host Klipper là `v0.14.0-17`, `wgb1`/`wgb2` là `v0.14.0-17`, trong khi `mcu`, `EBB2`, `EBB4` ở `v0.13.0-593`, `EBB0`/`EBB1` ở `v0.13.0-628`, `EBB3` ở `v0.13.0-636`.
  - Hành động: Lập kế hoạch flash đồng bộ qua Katapult theo từng bước, có backup và kiểm tra từng board khi máy rảnh.
- [ ] **P1-2: Xác nhận nguồn cấu hình chính giữa `All-Config-Voron` và `Stealthchanger`** (`KI-005`)
  - Hiện Moonraker `update_manager` đang trỏ tới `All-Config-Voron` (chậm 2 commit so với remote).
  - Hành động: Quyết định chuyển hẳn sang `Stealthchanger` hoặc đồng bộ hóa hai repo để tránh drift.
- [ ] **P1-3: Đánh giá việc áp dụng hoặc loại bỏ `klipper-pty-client-gate.patch`** (`KI-006`)
  - Patch tồn tại trong `config/scripts/patches/` nhưng chưa được áp dụng vào `~/klipper/klippy/gcode.py` và chưa được tích hợp vào `install.sh`.

## P2 — Functionality (Chức năng đang dở dang)

- [ ] **P2-1: Hoàn thiện điều khiển BoxTurtle 5-lane trên WGB V3**
  - Hiện `wgb5.cfg` và `bt-controls.cfg` mới có chỉ thị LED, đọc sensor và button preview (chưa có macro load/unload/eject/respooler motion).
  - Hành động: Thiết kế và kiểm thử từng bước quy trình load/unload/buffer sync có giới hạn an toàn cho từng lane L0–L4.
- [ ] **P2-2: Nghiên cứu & đánh giá chuyên sâu migration KTC-Easy → BTC**
  - Tham khảo [`docs/MIGRATION_KTC_BTC.md`](docs/MIGRATION_KTC_BTC.md); chỉ thực hiện khi có đầy đủ tiêu chí tương thích Cartographer + `tool_crash` + 5-toolhead.

## P3 — Performance (Tối ưu hiệu năng)

- [ ] **P3-1: Hiệu chuẩn `pressure_advance` cho từng toolhead `T0`–`T4`**
  - Hiện trường `pressure_advance` trong `T0.cfg`–`T4.cfg` đang bị comment (`# pressure_advance: 0.03`).
- [ ] **P3-2: Chuẩn hóa tên bed mesh lưu trữ**
  - Sửa lỗi chính tả tên profile `Besh_Mesh_PETG_80` trong `SAVE_CONFIG` ở lần hiệu chuẩn mesh kế tiếp.

## P4 — Enhancement (Cải tiến & vận hành)

- [ ] **P4-1: Tích hợp CI (GitHub Actions) chạy `tests/validate_repo.py` trên mỗi PR.**
- [ ] **P4-2: Xử lý cảnh báo `machine.device_power.off` trong `moonraker.log` nếu có thiết bị nguồn thông minh hoặc tắt gọi API power từ client.**
- [ ] **P4-3: Kiểm tra trạng thái dịch vụ `Spoolman` và ghi nhận unit quản lý vào manifest.**
