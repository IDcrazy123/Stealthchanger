# Thiết kế Tích hợp BoxTurtle (2x WGB V3) + AFC + Spoolman (`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`)

> **Trạng thái:** Tài liệu thiết kế kiến trúc (`DESIGN / PRE-IMPLEMENTATION`). **Chưa cài đặt AFC lên máy in `voron-local`.** Mọi bước cài đặt và kiểm thử phần cứng cần phê duyệt riêng từ người vận hành.

---

## 1. Mục tiêu & Hiện trạng đã xác minh (`VERIFIED` 2026-12-22)

- **Mục tiêu:** Biến hệ thống **BoxTurtle 5-lane trên 2 bo WGB V3 (`wgb1`, `wgb2`)** thành hệ thống cấp/thu sợi tự động hoàn chỉnh thông qua **AFC (`AFCProject/AFC-Klipper-Add-On`)** và đồng bộ kho cuộn sợi **Spoolman** cho cả 5 toolhead `T0`–`T4` của **StealthChanger (KTC-Easy)**.
- **Hiện trạng phần cứng & phần mềm đã sẵn sàng (`VERIFIED`):**
  - 2 bo CAN `wgb1` & `wgb2` (`stm32f446xx`, FW `v0.14.0-17-g9ef7a5b01`) đã kết nối ổn định trên `can0` (`1 Mbps`).
  - 5 bộ feeder BMG (`bt0..bt4`, TMC2209 `0.30 A`, đã hiệu chuẩn `rotation_distance`: `23.175` / `22.95`), 5 motor N20 respooler (`RWD/FWD/DCEN`), 20 công tắc (`PREP`, `LOAD`, `ADV`, `TRL`), 5 nút bấm (`WGB_BTN_0..4`), chuỗi 5 LED (`wgb_led`), quạt `wgb_fan`.
  - 5 cảm biến đầu vào toolhead trên EBB36 (`EBB0/2/3:PB8`, `EBB1/4:PB9`).
  - **Spoolman `v0.27.1` (`ff8efd5`)** đang chạy thực tế tại `http://127.0.0.1:7912` (SQLite tại `/home/voron/.local/share/spoolman`) và đã khai báo `[spoolman]` trong `moonraker.conf`.
  - Hiện tại `Printer-Setup/BoxTurtle/bt-controls.cfg` chỉ đọc trạng thái, hiển thị LED và preview nút bấm (`no motion`).

---

## 2. Kiến trúc tổng thể: Direct-to-Toolhead (1-to-1, Không dùng Hub chung)

Khác với máy in 1 đầu phun dùng MMU (4 lane chập vào 1 hub/splitter), StealthChanger 5 đầu phun vận hành theo mô hình **5 lane độc lập đi thẳng tới 5 extruder (`hub: direct`)**:

```mermaid
flowchart LR
    subgraph BT["BoxTurtle (2x WGB V3 CAN)"]
        L0["Lane L0 (wgb1)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L1["Lane L1 (wgb1)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L2["Lane L2 (wgb1)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L3["Lane L3 (wgb2)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L4["Lane L4 (wgb2)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
    end

    subgraph TH["StealthChanger (KTC-Easy)"]
        T0["T0 / extruder (EBB0:PB8)"]
        T1["T1 / extruder1 (EBB1:PB9)"]
        T2["T2 / extruder2 (EBB2:PB8)"]
        T3["T3 / extruder3 (EBB3:PB8)"]
        T4["T4 / extruder4 (EBB4:PB9)"]
    end

    L0 -->|"hub: direct"| T0
    L1 -->|"hub: direct"| T1
    L2 -->|"hub: direct"| T2
    L3 -->|"hub: direct"| T3
    L4 -->|"hub: direct"| T4

    AFC["AFC-Klipper-Add-On\n(Load/Unload/Buffer Sync/Respooler/LED)"] <--> BT
    AFC <-->|"Active Tool & Extruder Sync"| TH
    AFC <-->|"Moonraker [spoolman]\nhttp://127.0.0.1:7912"| SP["Spoolman v0.27.1"]
```

### Phân định quyền sở hữu (Ownership Boundary)
| Thành phần | Sở hữu | Tuyệt đối KHÔNG làm |
|---|---|---|
| **KTC-Easy (`klipper-toolchanger-easy`)** | Vật lý `T0..T4`, tọa độ dock, pickup/dropoff, `gcode_x/y/z_offset`, `tool_crash` | Không điều khiển feeder/respooler trên `wgb1`/`wgb2` |
| **AFC (`AFC-Klipper-Add-On`)** | 5 feeder `AFC_stepper`, 5 buffer `AFC_buffer`, 5 N20 respooler, `PREP/LOAD` switch, `wgb_led`, load/unload/eject, đồng bộ buffer khi in, đồng bộ Spoolman | **Không ghi đè macro `T0..T4` của KTC-Easy**; không di chuyển XYZ; không đẩy/kéo sợi khi KTC đang dock/undock |
| **Spoolman (`v0.27.1`)** | Kho cuộn sợi (ID, loại nhựa, màu, nhiệt độ, khối lượng còn lại) | Không điều khiển phần cứng trực tiếp |

---

## 3. Bảng ánh xạ phần cứng 5 Lane → AFC (`VERIFIED` từ `wgb5.cfg` & `T0..T4.cfg`)

| Lane | Tool / Extruder | Board | `AFC_stepper` (STEP/DIR/EN/UART) | `rot_dist` | N20 (`rwd/fwd/enb`) | `prep` / `load` | `AFC_buffer` (`adv` / `trl`) | `pin_tool_start` (EBB) | Nút nhấn (`wgb2`) | LED (`wgb_led`) |
|---|---|---|---|---|---|---|---|---|---|---|
| `L0` | `T0` / `extruder` | `wgb1` | `L0_STEP/DIR/!EN/UART` | `23.175` | `L0_RWD/FWD/DCEN` | `^wgb1:PA1` / `^wgb1:PA4` | `^wgb1:PA7` / `^wgb1:PC4` | `^EBB0:PB8` | `^!wgb2:PC5` | Pixel 1 |
| `L1` | `T1` / `extruder1` | `wgb1` | `L1_STEP/DIR/!EN/UART` | `23.175` | `L1_RWD/FWD/DCEN` | `^wgb1:PA2` / `^wgb1:PA5` | `^wgb1:PC5` / `^wgb1:PB0` | `^EBB1:PB9` ⚠️ | `^!wgb2:PB0` | Pixel 2 |
| `L2` | `T2` / `extruder2` | `wgb1` | `L2_STEP/DIR/!EN/UART` | `22.95` | `L2_RWD/FWD/DCEN` | `^wgb1:PA3` / `^wgb1:PA6` | `^wgb1:PB1` / `^wgb1:PE7` | `^EBB2:PB8` | `^!wgb2:PB1` | Pixel 3 |
| `L3` | `T3` / `extruder3` | `wgb2` | `L3_STEP/DIR/!EN/UART` *(STP2)* | `23.175` | `L3_RWD/FWD/DCEN` | `^wgb2:PA1` / `^wgb2:PA3` | `^wgb2:PA5` / `^wgb2:PA6` | `^EBB3:PB8` | `^!wgb2:PE7` | Pixel 4 |
| `L4` | `T4` / `extruder4` | `wgb2` | `L4_STEP/DIR/!EN/UART` *(STP1)* | `22.95` | `L4_RWD/FWD/DCEN` | `^wgb2:PA2` / `^wgb2:PA4` | `^wgb2:PA7` / `^wgb2:PC4` | `^EBB4:PB9` ⚠️ | `^!wgb2:PB4` | Pixel 5 |

> **Lưu ý phần cứng (`VERIFIED`):**
> - Trên `wgb2`, `STP1` và `STP2` bị chéo chân — phải giữ nguyên `[board_pins wgb2]` từ `wgb5.cfg`.
> - `T1` và `T4` nối filament switch ở `PB9` (khác `PB8` của `T0/T2/T3`).
> - Tất cả switch `PREP/LOAD/ADV/TRL` đều dùng pull-up `^`; cần kiểm tra cực tính thực tế (`PRESSED` vs `RELEASED`) khi chuyển sang AFC (`TODO` kiểm chứng trong Phase B).

---

## 4. Phân tích 5 điểm xung đột kỹ thuật & Giải pháp thiết kế

### Xung đột 1 — Trùng lặp quyền sở hữu Pin trong Klipper (`CRITICAL`)
- **Vấn đề:** Klipper báo lỗi khởi động nếu 2 section khai báo cùng một pin MCU. Hiện tại:
  - `wgb5.cfg` & `bt-controls.cfg` đang giữ toàn bộ pin `PREP/LOAD/ADV/TRL`, `manual_stepper bt0..bt4`, `output_pin bt*_rwd/fwd`, `pwm_tool bt*_en`.
  - `T0..T4.cfg` đang giữ `[filament_switch_sensor filament_sensor_T0..T4]` trên `EBB0..4:PB8/PB9`, và `print-macros.cfg` (`PRINT_START`, `RESUME`, `_FILAMENT_RUNOUT_HANDLE`) đọc trực tiếp `printer["filament_switch_sensor filament_sensor_T" ~ tn].filament_detected`.
- **Giải pháp:**
  1. Khi chuyển sang AFC, **thay thế** `bt-controls.cfg` bằng cấu hình AFC riêng (giữ `wgb5.cfg` làm nơi khai báo `[mcu wgb1]`, `[mcu wgb2]`, `[board_pins]`, `wgb_fan`, `WGB_BTN_0..4`).
  2. Chuyển quyền đọc `EBB0..4:PB8/PB9` sang `[AFC_extruder extruder..extruder4]` (`pin_tool_start: ^EBBx:PB8/PB9`) — AFC tự đăng ký filament sensor tương ứng (`TODO`: xác minh tên object Klipper mà AFC tạo ra để giữ tương thích hoặc cập nhật helper kiểm tra sợi trong `print-macros.cfg`).
  3. Giữ nguyên luật lọc nhiễu và **chỉ pause khi active tool đang in hết sợi** (không bao giờ pause vì tool đang đậu trên dock).

### Xung đột 2 — Va chạm lệnh `T0`..`T4` giữa AFC và KTC-Easy (`CRITICAL`)
- **Vấn đề:** Mặc định AFC có thể tạo macro `T0..T4` (dành cho MMU 1 đầu in) làm ghi đè `T0..T4 -> SELECT_TOOL` của KTC-Easy.
- **Giải pháp (`VERIFIED` từ upstream `AFC_Toolchanger.py` & `AFC_extruder.py`):**
  - `AFC-Klipper-Add-On` đã có module native **`[AFC_Toolchanger StealthChanger]`** (`extras/AFC_Toolchanger.py`) gọi trực tiếp `SELECT_TOOL T=<n>` và `UNSELECT_TOOL` của KTC-Easy, đồng thời tự gọi `self.afc.spool.set_active_spool('')` khi unselect!
  - Tắt toàn bộ macro MMU 1 đầu phun trong `AFC.cfg` (`tool_cut: False`, `park: False`, `poop: False`, `kick: False`, `wipe: False`, `form_tip: False`) để giữ nguyên quy trình `CLEAN_NOZZLE` và `PRIME_LINES` của dự án.
  - `[AFC_extruder extruder..extruder4]` liên kết qua `toolchanger_unit: StealthChanger`, `tool: T0..T4`, và tự tạo `filament_switch_sensor extruder_tool_start` từ `pin_tool_start: ^EBBx:PB8/PB9`.
  - Xem bộ cấu hình mẫu Phase B đã soạn sẵn tại [`../examples/afc-phase-b-l0/`](../examples/afc-phase-b-l0/README.md).

### Xung đột 3 — Đồng bộ `SYNC_EXTRUDER_MOTION` khi đổi đầu in (`HIGH`)
- **Vấn đề:** Nếu `AFC_stepper` vẫn đang sync với `extruder` trong lúc KTC-Easy chạy `dropoff_gcode` / `pickup_gcode`, mọi chuyển động hoặc retract có thể kéo/đẩy sợi bất ngờ gây kẹt ống PTFE hoặc rơi đầu in.
- **Giải pháp:**
  - Trước khi đổi đầu (`before_change_gcode`): tạm ngắt buffer sync của tool cũ (nếu đang chạy) và đảm bảo không có lệnh feed/respool nào đang chờ.
  - Sau khi đổi đầu (`after_change_gcode`): kích hoạt buffer sync cho đúng lane của tool mới (`Tn ↔ Ln`) và chỉ bật khi `_PRINT_STATE.state == "printing"` (hoặc khi người vận hành yêu cầu load/extrude).

### Xung đột 4 — `gcode:command_error` làm KTC-Easy reset `uninitialized` (`HIGH`)
- **Vấn đề:** Như đã ghi nhận tại `ADR-005`, bất kỳ `CommandError` nào trong lúc đang in sẽ làm KTC-Easy đặt `toolchanger.status = "uninitialized"`.
- **Giải pháp:**
  - Nút bấm vật lý `WGB_BTN_0..4` tiếp tục giữ nguyên hàng rào bảo vệ trạng thái (`_PRINT_STATE == "idle"`, không `_TOOL_RECOVERY`, không dryer/benchmark) và **soft-reject** (`RESPOND TYPE=error`) khi máy đang bận.
  - Tách biệt rõ lỗi buffer/runout khỏi lỗi `tool_crash`: khi runout thật xảy ra ở active tool, gọi `_FILAMENT_RUNOUT_PAUSE` (park `Y120`), không kích hoạt `_TOOL_RECOVERY`.

### Xung đột 5 — N20 Respooler Software PWM trên WGB V3 (`MEDIUM`)
- **Vấn đề:** Bo WGB V3 dùng software PWM (`hardware_pwm: False`, `cycle_time: 0.005`, `maximum_mcu_duration: 0.8`) trên chân `DCEN` (`bt*_en`), và tuyệt đối không được kích cả `RWD` và `FWD` cùng lúc.
- **Giải pháp (`VERIFIED` từ `kashine6/WGB-Board-For-BoxTurtle-MMU/README.md` mục 5.1):**
  - Tài liệu chính thức WGB V3 xác nhận chân `EN` của N20 **không hỗ trợ Hardware PWM** — bắt buộc đặt **`hardware_pwm: False`** trong mọi section `[AFC_stepper lane0..lane4]`.
  - Bắt buộc test 1 lane (`L0`) với tốc độ thấp (`rwd_speed_multiplier: 0.5`, `fwd_speed_multiplier: 0.5`) trước khi mở sang 5 lane.

---

## 5. Thiết kế tích hợp Spoolman (`v0.27.1`)

- **Hiện trạng (`VERIFIED`):** Moonraker đã kết nối `[spoolman] server: http://127.0.0.1:7912`, `sync_rate: 5`.
- **Luồng hoạt động mục tiêu:**
  1. **Gán cuộn sợi theo Lane (`L0`–`L4`):** Người vận hành chọn Spool ID cho từng lane trên Mainsail (AFC panel) hoặc qua lệnh `SET_SPOOL_ID LANE=lane0 SPOOL_ID=<id>`. AFC lưu bền vững ánh xạ `lane -> spool_id` và tự đọc màu/vật liệu từ Spoolman.
  2. **Tự động chuyển Active Spool khi đổi đầu in (`T0`–`T4`):**
     - Trong `after_change_gcode` (hoặc hook AFC khi đổi tool), đọc `spool_id` của lane tương ứng với `tool.tool_number`:
       - Nếu có `spool_id > 0`: gọi `SET_ACTIVE_SPOOL ID=<spool_id>` (Moonraker Spoolman API).
       - Nếu lane chưa gán spool: gọi `CLEAR_ACTIVE_SPOOL` (không báo lỗi, không chặn in).
  3. **Hiển thị LED theo màu cuộn sợi:** Khi lane ở trạng thái `AT_TOOL` / `READY`, có thể đồng bộ màu RGB của `wgb_led` theo màu Spoolman (vẫn giữ ưu tiên cao nhất cho màu báo lỗi `CONFLICT` đỏ).
  4. **Trừ khối lượng chính xác:** Vì `sync_rate: 5` trên Moonraker đọc lượng đùn của active extruder hiện tại, việc chuyển `SET_ACTIVE_SPOOL` ngay tại `after_change_gcode` đảm bảo mỗi toolhead `T0`–`T4` trừ đúng vào cuộn sợi của lane tương ứng.

---

## 6. Kế hoạch triển khai từng giai đoạn & Kiểm thử phần cứng (Phased Plan)

> **Quy tắc bắt buộc:** Không cài đặt AFC trực tiếp lên máy in trước khi người vận hành phê duyệt từng phase và tạo backup mới trên Pi.

### Phase A — Chuẩn bị & Xác minh tương thích phần mềm (Trên máy phát triển / Read-only)
1. Triển khai xong hạ tầng `Stealthchanger` (`render-identities.py` hỗ trợ `WGB1/WGB2`, `update.sh`, `moonraker.conf`).
2. Kiểm tra chính xác phiên bản/commit mới nhất của `AFCProject/AFC-Klipper-Add-On` và xác nhận:
   - Tương thích với Klipper `v0.14.0-17` và `klipper-toolchanger-easy v0.0.0-258`.
   - Hỗ trợ `hub: direct` + 5x `[AFC_extruder]` + 5x `[AFC_buffer]` + WGB V3 `afc_motor_enb` software PWM.
   - Cơ chế không ghi đè `T0..T4` của KTC-Easy.
3. Soạn cấu hình AFC tách gọn trong `config/Printer-Setup/BoxTurtle/AFC/` (giữ khả năng rollback về `bt-controls.cfg` chỉ bằng 1 dòng `[include]`).

### Phase B — Bench Test 1 Lane (`L0 ↔ T0`, có người giám sát)
- **Điều kiện ban đầu:** Máy rảnh, không in, đầu `T0` gắn trên shuttle, hotend nguội (chưa gia nhiệt) cho test công tắc/LED/stepper khô; có backup mới trong `~/printer_data/config_backups/`.
- **Các bước kiểm tra:**
  1. Xác minh Klipper boot `ready`, 0 `configfile.warnings`, KTC `INITIALIZE_TOOLCHANGER` hoạt động bình thường.
  2. Test tay 4 công tắc `L0` (`PREP`, `LOAD`, `ADV`, `TRL`), nút `WGB_BTN_0` và sensor `EBB0:PB8`.
  3. Test nạp/rút sợi `L0` tới trước `EBB0:PB8` (kiểm tra chiều quay BMG và chiều quay N20 `FWD/RWD` — dừng ngay nếu ngược chiều).
  4. Test `AFC_buffer` sync khi đùn thử `T0` (gia nhiệt `T0` theo loại sợi, đùn chậm 50 mm, quan sát buffer `ADV`/`TRL` điều tốc mượt).
- **Điều kiện dừng:** Ngược chiều motor, kẹt cơ khí, xung đột `ADV+TRL`, hoặc bất kỳ lỗi CAN nào trên `wgb1`/`EBB0`.

### Phase C — Mở rộng 5 Lane (`L0..L4`) + Tích hợp KTC-Easy & Spoolman
1. Bật đủ 5 lane `L0..L4` (`wgb1` + `wgb2`), xác minh chiều quay và cảm biến từng lane (chú ý `wgb2` STP1/STP2 và `EBB1/4:PB9`).
2. Gán `spool_id` thử nghiệm cho `L0..L4`, chạy chuyển đầu `T0` → `T1` → `T2` → `T3` → `T4` → `T0`:
   - Xác minh AFC **không đẩy/kéo sợi** trong quá trình dock/undock.
   - Xác minh Moonraker `[spoolman]` cập nhật đúng `active_spool_id` sau mỗi lần đổi đầu.
3. Test an toàn: giả lập hết sợi trên tool đang in (phải pause `Y120`), giả lập rút sợi trên tool đang đậu (tuyệt đối không pause), test `CANCEL_PRINT` và `tool_crash`.

### Phase D — Nghiệm thu sản xuất
- Chạy 1 bản in mẫu đa đầu nhỏ (2–5 toolhead) có người giám sát.
- Kiểm tra Spoolman trừ khối lượng chính xác cho từng cuộn và không có lỗi trong `klippy.log` / `moonraker.log`.

### Phương án Rollback nhanh (1 bước)
Nếu phát sinh lỗi bất kỳ ở Phase B/C:
1. Dừng kiểm thử, đổi lại dòng `[include]` trong `wgb5.cfg` về `bt-controls.cfg` và khôi phục `T0..T4.cfg` + `print-macros.cfg` từ `~/printer_data/config_backups/<backup-dir>/`.
2. Restart Klipper khi máy rảnh; xác minh máy trở về trạng thái baseline sản xuất.
