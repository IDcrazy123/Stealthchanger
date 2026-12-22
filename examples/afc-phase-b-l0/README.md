# Cấu hình mẫu Phase B — Bench Test 1 Lane (`L0 ↔ T0`) với AFC + WGB V3 + KTC-Easy

> **Cảnh báo:** Thư mục `examples/afc-phase-b-l0/` là **bộ cấu hình mẫu tham khảo cho giai đoạn kiểm thử Phase B**, **KHÔNG** được include tự động bởi `config/printer.cfg`. Chỉ áp dụng lên máy in `voron-local` khi máy rảnh, đã có backup mới và có người vận hành giám sát trực tiếp.

## 1. Kiến thức upstream đã xác minh (`VERIFIED` 2026-12-22)

- Từ `ArmoredTurtle/AFC-Klipper-Add-On`:
  - `extras/AFC_Toolchanger.py` hỗ trợ native `[AFC_Toolchanger ...]` gọi trực tiếp `SELECT_TOOL T=<n>` và `UNSELECT_TOOL` của KTC-Easy, đồng thời tự động gọi `set_active_spool('')` khi unselect.
  - `extras/AFC_extruder.py` dùng `pin_tool_start: ^EBB0:PB8` để tự đăng ký cảm biến `filament_switch_sensor extruder_tool_start`.
  - `extras/AFC_stepper.py` hỗ trợ `hub: direct` cho cấu hình 1 lane đi thẳng 1 toolhead (không dùng hub chung).
- Từ `kashine6/WGB-Board-For-BoxTurtle-MMU`:
  - Chân `EN` (`DCEN`) của mạch N20 trên WGB V3 **không hỗ trợ Hardware PWM** — bắt buộc đặt `hardware_pwm: False` trong `[AFC_stepper lane0]`.

## 2. Những thông số cần đo thực tế trước khi chạy nạp sợi (`TODO`)

| Tham số | File | Giá trị tạm | Cách đo |
|---|---|---|---|
| `tool_stn` | `AFC_Hardware_PhaseB_L0.cfg` | `72` mm | Đo khoảng cách từ công tắc `EBB0:PB8` đến đầu nozzle TZ V6 2.0 |
| `tool_stn_unload` | `AFC_Hardware_PhaseB_L0.cfg` | `100` mm | Đo quãng rút để đầu sợi ra khỏi bánh răng WW BMG |
| `dist_hub` | `AFC_Hardware_PhaseB_L0.cfg` | `60` mm | Kiểm tra hành trình dự phòng khi dùng `hub: direct` |
| Cực tính `prep`/`load`/`advance_pin`/`trailing_pin` | `AFC_Hardware_PhaseB_L0.cfg` | `^wgb1:...` | Xác minh `QUERY_ENDSTOPS` / `AFC_STATUS` trước khi cho motor chạy |

## 3. Quy trình chuyển giao Pin khi thử nghiệm Phase B (Tránh lỗi trùng Pin Klipper)

Trước khi include 2 file mẫu này trên máy thử nghiệm (sau khi đã cài `AFC-Klipper-Add-On` và backup toàn phần):
1. Trong `Printer-Setup/BoxTurtle/wgb5.cfg`: giữ nguyên `[mcu wgb1]`, `[mcu wgb2]`, `[board_pins wgb1]`, `[board_pins wgb2]`, nhưng **tạm comment**:
   - `[gcode_button WGB_L0_PREP]`, `WGB_L0_LOAD`, `WGB_L0_ADV`, `WGB_L0_TRL`
   - `[neopixel wgb_led]`
   - `[include bt-controls.cfg]` (vì `bt-controls.cfg` chiếm `bt0` và `bt0_rwd/fwd/en`)
2. Trong `toolchanger/tools/T0.cfg`: **tạm comment** `[filament_switch_sensor filament_sensor_T0]` (vì `[AFC_extruder extruder]` chiếm `^EBB0:PB8`).
3. Kiểm tra lưu ý tương thích `print-macros.cfg`: `PRINT_START` và `RESUME` đọc `filament_sensor_T0` — trong Phase B chỉ thực hiện **bench test đứng yên**, **KHÔNG chạy `PRINT_START`** cho đến khi hoàn tất lớp tương thích cảm biến ở Phase C.

## 4. Checklist Bench Test Phase B (Có người giám sát, tay sẵn sàng E-Stop)

1. **Khởi động không chuyển động:** Restart Klipper → xác minh `/printer/info` trả về `state: ready`, `configfile.warnings == []`, `INITIALIZE_TOOLCHANGER` đạt `ready`.
2. **Kiểm tra công tắc & LED (không gia nhiệt):**
   - Nhấn tay lần lượt `PREP`, `LOAD`, `ADV`, `TRL` của `L0` và đẩy đoạn sợi qua `EBB0:PB8`.
   - Kiểm tra trạng thái báo trên console (`AFC_STATUS`) và pixel 1 của `AFC_Indicator`.
3. **Kiểm tra chiều quay BMG & N20 (không gia nhiệt, rút ống PTFE khỏi đầu in):**
   - Chạy lệnh dịch sợi ngắn (`LANE_MOVE LANE=lane0 DISTANCE=20`) — xác nhận chiều đẩy đúng hướng vào ống PTFE; nếu ngược thì đảo `dir_pin` (`!wgb1:L0_DIR`).
   - Test nhấp N20 `FWD` và `RWD` ở tốc độ thấp — xác nhận cuộn sợi thu/nhả đúng chiều, không nóng mạch driver.
4. **Kiểm tra Buffer Sync (có gia nhiệt `T0` theo loại nhựa):**
   - Nối ống PTFE vào `T0`, nạp sợi tới `T0`, đùn chậm 50 mm và quan sát buffer `BT_BUF_L0` (`ADV`/`TRL`) điều tốc mượt.
5. **Kiểm tra Spoolman:**
   - Gán `SET_SPOOL_ID LANE=lane0 SPOOL_ID=<id_thử_nghiệm>`, kiểm tra giao diện Mainsail/Spoolman nhận đúng cuộn sợi.

## 5. Rollback nhanh (1 bước)
Khôi phục `wgb5.cfg` và `T0.cfg` từ `~/printer_data/config_backups/<backup-dir>/`, bỏ include file AFC mẫu, restart Klipper khi máy rảnh.
