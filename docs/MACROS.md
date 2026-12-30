# Hệ thống Macro G-code và Jinja2 (`docs/MACROS.md`)

Tài liệu tổng hợp luồng hoạt động và mối quan hệ giữa các macro chính trong hệ thống (`VERIFIED` 2026-12-30).

## 1. Luồng vòng đời bản in (`Printer-Setup/print-macros.cfg`)

### `PRINT_START`
Tham số từ OrcaSlicer: `TOOL`, `TOOL_TEMP`, `BED_TEMP`, `T0_TEMP..T4_TEMP` (chỉ cho tool có dùng), tùy chọn `T0_PURGE_TEMP`, `T0_MATERIAL`, `MATERIAL`, `SOAK`, `AUTO_SOAK`, `FULL_BED`.

```mermaid
flowchart TD
    A["1. Validate params, Cartographer models, filament sensors, _TOOL_RECOVERY"] --> B["2. Clear pause/mesh/offsets, INITIALIZE_TOOLCHANGER, _PRINT_STATE=starting, STOP_CRASH_DETECTION"]
    B --> C["3. Async preheat bed & used tools (150C standby) + Full G28 (Cartographer shuttle) + Safe Z=10"]
    C --> D["4. _PRINT_START_SELECT_T0 (chỉ đổi về T0 SAU khi đã G28)"]
    D --> E["5. CLEAN_NOZZLE MODE=DEEP (purge 40mm nếu T0 có sợi & T0_PURGE_TEMP, ngược lại dry wipe 150C)"]
    E --> F["6. Wait bed >= BED_TEMP-1, BED_FAN_ON 0.5, _PRINT_START_HEAT_SOAK"]
    F --> G["7. QUAD_GANTRY_LEVEL tại nhiệt bàn ổn định"]
    G --> H["8. CLEAN_NOZZLE MODE=TOUCH (150C) + CARTOGRAPHER_TOUCH_HOME_RETRY"]
    H --> I["9. BED_MESH_CALIBRATE METHOD=scan (ADAPTIVE=1 nếu có exclude_object)"]
    I --> J["10. PRIME_LINES (prime tool phụ trước, INITIAL_TOOL cuối cùng) + START_CRASH_DETECTION + _PRINT_STATE=printing"]
```

- **Heat soak động (`_PRINT_START_HEAT_SOAK`):**
  - `SOAK=<giây>` ưu tiên cao nhất.
  - Nếu `AUTO_SOAK=1`: Bàn nguội (`diff > 15 °C`) dùng 100% thời gian (PLA/TPU 30 s, PETG 60 s, ABS/ASA/PC/PA 90 s); bàn ấm (`5 < diff <= 15 °C`) giảm còn 20%; bàn nóng (`diff <= 5 °C`) bỏ qua.
- **Tích hợp `EXCLUDE_OBJECT`:** Cho phép query và `RESET`, nhưng **chặn exclude trên bản in multi-tool** (`used_tool_count != 1`) do giới hạn chia sẻ extrusion state trong Klipper runtime.

### `PRINT_END`
1. `TURN_OFF_HEATERS`, `_STOP_AUXILIARY_HEAT_TASKS`, `BED_MESH_CLEAR`, `SET_GCODE_OFFSET X=0 Y=0 Z=0`, `_PRINT_STATE=idle`, reset M220/M221/PA, `STOP_CRASH_DETECTION`.
2. Nếu XYZ homed, KTC ready, sensor khớp và không có `_TOOL_RECOVERY`:
   - Retract 2 giai đoạn (`E-2.0` rồi `E-8.0` kèm Z-hop tối đa 5 mm), nâng Z tối thiểu `max(z+10, 20)`.
   - `_PRINT_FINISH_DOCK_AND_PARK`: tắt mục tiêu nhiệt mọi tool, `UNSELECT_TOOL`, `M400`, rồi `_PRINT_FINISH_PARK` đưa shuttle trống về phía sau (`X_mid, Y_max-20`).
3. `_PRINT_FINISH_TOOL_SHUTDOWN`: đảm bảo tắt toàn bộ heater, part fan và disable extruder steppers.
4. Hẹn tắt `bed_fan` sau 180 s (`bed_fan_off_delay`).
5. Đặt LED `complete` (xanh lá) hoặc `error` (đỏ nếu đang có recovery).

### `PAUSE`, `RESUME`, `CANCEL_PRINT` và `idle_timeout`
- **`[idle_timeout]` (1800 s):** Khi đang `is_paused`, **chỉ tắt hotend** các tool, giữ nguyên bàn nhiệt và stepper XYZ để có thể `RESUME` an toàn; đánh dấu `RESUME.idle_state = True`.
- **`PAUSE`:** Nếu đang có `_TOOL_RECOVERY` hoặc KTC không ready → gọi `_TOOL_CRASH_SAFE_PAUSE` (không park XYZ). Ngược lại gọi `PAUSE_BASE`, `_PRINT_PAUSED` (lưu `paused_tool`), và `_TOOLHEAD_PARK_PAUSE_CANCEL` (đỗ thủ công tại **`X180 Y120 Z+5`**, `U3`).
- **`RESUME`:** Ở cả Mode A & B, nếu `_TOOL_RECOVERY=1` hoặc `_PRINT_STATE != "paused"` sẽ soft-reject và bật popup `action:prompt_show` nhắc chạy **`CONFIRM_TOOL_RECOVERY`** trước. Khi hợp lệ: gọi `INITIALIZE_TOOLCHANGER` → `_RESUME_AFTER_TOOL_CHECK` (kiểm tra `paused_tool == active == detected`, XYZ homed, filament sensor, nhiệt độ, tôn trọng `RESTORE=0`) → `_RESUME_FINALIZE` (kiểm tra lại sau `M109`, `VERIFY_TOOL_DETECTED`, bật `START_CRASH_DETECTION` trước `RESUME_BASE`, `_CLIENT_EXTRUDE` chống lặp qua `extrude_done`, đặt `_PRINT_STATE='printing'` và chạy `_RESUME_LED_SYNC` sau 1.5 s).
- **`CANCEL_PRINT`:** Tắt heater & crash detection + `CANCEL_PRINT_BASE` **trước** bất kỳ chuyển động nào; chỉ dock/park khi không có crash recovery. **Không tự xóa `_TOOL_RECOVERY`** trên `CANCEL_PRINT` hoặc `PRINT_END` (chỉ `CONFIRM_TOOL_RECOVERY` mới được xóa sau khi kiểm tra vật lý).

## 2. Lau đầu in (`Printer-Setup/nozzle-clean.cfg`)

- **Chỉ dành cho `T0`** với `BED_MESH_CLEAR`, G-code offset = 0 và XYZ homed.
- **Tọa độ đã xác minh:**
  - Bucket park: `X315, Y1, Z6` | Plate purge: `X315, Y5, Z5` | Breakoff: `X315 → Y-5` ở `Z5`.
  - Silicone pad inset: `X278..311`, 3 rãnh `Y-2 / -5 / -8`, tiếp xúc `CLEAN_Z=0.2` (giới hạn cho phép `0.2..1.0` mm), transit `safe_z=15.0`.
- **Chế độ:**
  - `CLEAN_NOZZLE MODE=DEEP TEMP=150 WIPES=3 PURGE=40 PURGE_TEMP=<temp>`: purge trên plate, hạ nhiệt về 170 °C lau sơ, hạ về ≤150 °C lau chốt, đậu về bucket.
  - `CLEAN_NOZZLE MODE=TOUCH TEMP=150 WIPES=1`: không purge, yêu cầu QGL đã áp dụng, lau khô ở ≤150 °C ngay trước `CARTOGRAPHER_TOUCH_HOME`.
  - `PURGE_AND_CLEAN PURGE_TEMP=<temp>`: wrapper thủ công cho `MODE=DEEP` (mặc định `COOLDOWN=1` khi gọi thủ công để tự tắt heater `T0` sau khi lau, `U6`).

## 3. Prime Lines (`Printer-Setup/prime-lines.cfg`)

- `PRIME_LINES INITIAL_TOOL=<n> T<k>_TEMP=<temp>`: Tự chia slot ngang phía trước bàn (`Y=0.0`, `prime_z=0.28`, `line_length=52`, 3 pass cách nhau `3.0` mm, lề X `30` mm).
- Prime các tool phụ trước (retract `5.0` mm khớp OrcaSlicer `retract_length_toolchange=5`), hạ về standby temp, vừa vẽ tool này vừa preheat tool kế tiếp; prime `INITIAL_TOOL` cuối cùng (retract `0.6` mm) để giữ nguyên trên shuttle vào lớp 1.

## 4. Lọc nhiễu cảm biến hết sợi (3 lớp)

- Lớp 1 Mode A (`BoxTurtle/legacy-tool-sensors.cfg`): `debounce_delay: 0.5`, `event_delay: 0.5`, `pause_on_runout: False`.
- Lớp 2: `runout_gcode` kích hoạt `delayed_gcode _FILTER_RUNOUT_T<n>` sau 0.5 s; `insert_gcode` hủy timer.
- Lớp 3 (`_FILAMENT_RUNOUT_HANDLE`): Đọc lại trạng thái thực; chỉ gọi `_FILAMENT_RUNOUT_PAUSE` (park `X180 Y120 Z_MIN=30`) nếu `T == active_tool` và `print_stats.state == "printing"`. Tuyệt đối không pause vì đầu đang đậu trên dock.

## 5. Đèn LED trạng thái (`Printer-Setup/fans-leds.cfg`)

- Kiến trúc **event-driven** (không polling), dùng `TRANSMIT=0` cho index 1 & 2, `TRANSMIT=1` cho index 3, và **`SYNC=0`** trong `_SET_TOOL_LED` để tránh chặn chuyển động; đã gỡ `G4 P10` khỏi `_SYNC_INACTIVE_LEDS` (`A6`).
- 11 trạng thái: `standby`, `ready`, `heating`, `toolchange`, `leveling`, `calibrating`, `cleaning`, `printing`, `pause`, `complete`, `error`.
- `LED_INIT` chạy 2 s sau boot để đưa toàn bộ đầu về `standby` và đầu đang gắn về `ready`.

## 6. BoxTurtle (`Printer-Setup/BoxTurtle/bt-controls.cfg`)

- `BT_STATUS [LED=0|1] [QUIET=0|1]`: Đọc trạng thái 5 lane (`CONFLICT`, `UNKNOWN`, `PRINTING`, `AT_TOOL`, `AT_LOAD`, `AT_PREP`, `EMPTY`) và cập nhật 5 pixel `wgb_led`.
- `BT_LIGHTS MODE=AUTO|OFF`: Bật/tắt `delayed_gcode bt_refresh` (chu kỳ 2 s).
- `_BT_KEY`: Xử lý nút nhấn `WGB_BTN_0..4` (nhấn ngắn = preview `LOAD`/`UNLOAD`; giữ 1.2–6 s = preview `EJECT`/`UNLOAD_AND_EJECT`). **Hiện chỉ preview, chưa sinh chuyển động.**

## 7. Các file chẩn đoán tùy chọn (`Printer-Setup/extras/`, mặc định TẮT)

- `filament-dryer.cfg`: `START_DRYER`, `STOP_DRYER`, `DRYER_STATUS`, `_DRYER_HANDOFF_TO_PRINT` (sấy sợi bằng bàn 1000W + `bed_fan`, có preset PLA/TPU/PETG/ABS/ASA/NYLON/PC).
- `test-speed.cfg`: `TEST_SPEED`, `TEST_Z_SPEED` (kiểm tra mất bước XY/Z trong giới hạn `[printer]`).
- `tool-temp-bench.cfg`: `MEASURE_TOOL_HEATUP`, `STOP_TOOL_HEATUP` (đo thời gian gia nhiệt hotend giữa 2 mức nhiệt).

## 8. Cảm biến theo chế độ

Ba lớp lọc legacy chỉ áp dụng Mode A. Mode B giao sự kiện cho AFC. `PRINT_START` kiểm tra các tool có nhiệt độ yêu cầu dương. `RESUME` kiểm tra trước và sau chờ nhiệt, đọc lại extruder ở bước cuối. Thiếu object, thiếu trạng thái, disabled hoặc hết sợi đều chặn. `T0` phụ chỉ purge khi xác nhận có sợi và có nhiệt độ purge (`KI-009` đã nghiệm thu đóng ngày `2026-12-30`).

## 9. AFC Mode B

`BT_AFC_STATUS` chỉ xuất `RESPOND` cho năm lane. `BT_AFC_PREP` kiểm tra sẵn sàng PREP trước khi in; `_AFC_WELCOME_CHECK` và `_AFC_DEFERRED_RUNOUT` có cơ chế retry tránh race lúc khởi động/đổi đầu. `_WGB_BTN_DISPATCH` gọi `_AFC_BTN_PRESS` trên cạnh DOWN. Nếu nhả bị từ chối, kiểm tra trạng thái EBB, `load`, `prep`, `tool_loaded` và `lane_loaded`. Không cưỡng bức nhả. Xem [giới hạn PREP và bảng nghiệm thu](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md).
