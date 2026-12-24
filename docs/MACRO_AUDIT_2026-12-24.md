# Đánh giá Toàn diện Macro G-code / Jinja2 (Macro Audit — 2026-12-24)

> **Mục tiêu:** Đánh giá lần lượt từng nhóm macro do người dùng xây dựng trong repository `Stealthchanger`, phân tích rủi ro lỗi phát sinh khi vận hành thực tế theo nguyên tắc **tổng hợp lỗi trước, sửa sau**.
> **Phạm vi kiểm tra:** Toàn bộ file `.cfg` do người dùng sở hữu trên nhánh nguồn `1544ed0` (không sửa file `.cfg`, không tác động máy in production `voron-local` đang in `Boxturtle_ABS_1h42m.gcode` ở Mode A).
> **Trạng thái bằng chứng:** Tất cả các phát hiện dưới đây đều được kiểm chứng trực tiếp từ mã nguồn (`VERIFIED`), không suy đoán hành vi phần cứng chưa đo thực tế.

---

## Tổng quan chất lượng hệ thống Macro hiện tại

Nhìn chung, bộ macro của dự án được thiết kế **rất bài bản và có kỷ luật an toàn cao** hơn mức trung bình của các hệ thống Klipper/StealthChanger:
- Áp dụng nhất quán nguyên tắc **Soft-Reject** (`RESPOND TYPE=error` thay vì `action_raise_error`) khi máy đang in/pause để tránh sự kiện `gcode:command_error` làm KTC-Easy reset `toolchanger` về `uninitialized`.
- Tách bạch trạng thái vòng đời (`_PRINT_STATE`, `_TOOL_RECOVERY`, `_DRYER_STATUS`, `_TOOL_HEATUP_VARS`) khỏi lớp hiển thị LED.
- Có cơ chế pause không di chuyển XY khi crash (`_TOOL_CRASH_SAFE_PAUSE`), kiểm tra lại sau `M109` (`_RESUME_FINALIZE`), và hỗ trợ song song cảm biến Mode A / Mode B.

Tuy nhiên, qua rà soát sâu 9 nhóm macro, phát hiện **23 điểm rủi ro / lỗi tiềm ẩn** (**6 mức P1**, **9 mức P2**, **8 mức P3**), tập trung chủ yếu vào:
1. **Kẹt trạng thái (`stale state lock`)** khi macro con phát sinh `action_raise_error` giữa chừng (`_PRINT_STATE`, `_TOOL_HEATUP_VARS.is_running`).
2. **Bỏ qua chuỗi dọn dẹp hậu kỳ** khi `UNSELECT_TOOL` hoặc kiểm tra dock thất bại trong `PRINT_END` / `_CUSTOM_CANCEL_CLEANUP`.
3. **Bế tắc khôi phục (recovery deadlock) ở Mode B** khi `RESUME` chặn trước `INITIALIZE_TOOLCHANGER` sau sự cố `tool_crash`.
4. **Bất đối xứng điều kiện bảo vệ** giữa Mode A và Mode B (ví dụ trong `PAUSE` và nút bấm BoxTurtle).

---

## Phần 1: Toolchanger Hooks, Nhiệt độ & Alignment

- **Tệp rà soát:** `config/toolchanger/toolchanger-config.cfg`, `config/toolchanger/tools/T0.cfg`–`T4.cfg`.
- **Macro chính:** `before_change_gcode`, `pickup_gcode`, `dropoff_gcode`, `after_change_gcode`, `SET_TEMPERATURE_WITH_DEADBAND`, `M109`, `TOOL_ALIGN_START`, `TOOL_ALIGN_TEST`, `TOOL_ALIGN_DONE`, `TOOL_BED_MESH_CALIBRATE`, `_ACTIVE_INPUT_SHAPER`, `T0`–`T4`.
- **Điểm mạnh:** Lưu cache Input Shaper theo từng tool (`_ACTIVE_INPUT_SHAPER`) tránh gọi `SET_INPUT_SHAPER` thừa; `dropoff_gcode` gọi `STOP_CRASH_DETECTION` đúng lúc trước khi vào dock; `M109` đã vá lỗi `newparameters` của upstream KTC-Easy; các macro căn chỉnh đều soft-reject khi đang in/pause.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-01** | **P1** | `toolchanger-config.cfg:148-151` (`after_change_gcode`) | `after_change_gcode` tự động xóa `_TOOL_RECOVERY.required = 0` trên **mọi** lần đổi tool thành công. Nếu xảy ra `tool_crash` (đặt `_TOOL_RECOVERY=1`, pause) mà người vận hành vô tình bấm `T0` hoặc một macro tự động chọn tool trước khi kiểm tra thực địa, cờ bảo vệ sẽ bị xóa ngoài ý muốn. | Mất khóa bảo vệ recovery; lần `PAUSE`/`PRINT_END`/`RESUME` tiếp theo coi như máy an toàn và có thể thực hiện di chuyển XY/dock gây va chạm. | Không tự xóa `_TOOL_RECOVERY` trong `after_change_gcode` khi `_PRINT_STATE == "paused"`, hoặc chỉ xóa sau khi người vận hành xác nhận rõ ràng / qua `_RESUME_FINALIZE` và `PRINT_END`. |
| **MA-02** | **P2** | `toolchanger-config.cfg:247-250` (`M109`) | Khi gọi `M109` không truyền `T` lúc shuttle rỗng (`active_tool < 0`), macro chuyển tiếp `M109.9999 {rawparams}`. Nếu không có extruder active hoặc `rawparams` có tham số `D=` (deadband) mà `M109.9999` gốc không hiểu, lệnh sẽ báo lỗi `gcode:command_error`. | Có thể gây lỗi giữa macro chuẩn bị hoặc làm KTC reset trạng thái nếu đang trong chuỗi khởi tạo. | Khi `params.T is not defined and active_tool < 0`, kiểm tra `printer.toolhead.extruder != ""` trước khi gọi `M109.9999`, hoặc từ chối gọn bằng `RESPOND TYPE=error` / loại bỏ tham số `D=` khi fallback. |
| **MA-03** | **P3** | `toolchanger-config.cfg:145-147` (`after_change_gcode`) | `after_change_gcode` gọi `_SYNC_INACTIVE_LEDS`, trong đó vòng lặp chèn `G4 P10` cho mỗi đầu in không active (4 đầu × 10 ms = 40 ms dwell). | Chèn lệnh dwell đồng bộ vào hàng đợi chuyển động ngay sau mỗi lần đổi tool khi đang in nhiều màu. | Chấp nhận được để tránh nghẽn CAN bus LED, nhưng có thể tối ưu bằng cách chỉ cập nhật LED của tool vừa dropoff thay vì quét cả 4 tool mỗi lần đổi. |

---

## Phần 2: Print Lifecycle, Homing/QGL, Pause/Resume/Cancel & Runout

- **Tệp rà soát:** `config/Printer-Setup/print-macros.cfg`.
- **Macro chính:** `_PRINT_STATE`, `_REQUIRE_TOOL_STATE`, `G32`, `QUAD_GANTRY_LEVEL`, `PRINT_START`, `_PRINT_START_PREP`, `_PRINT_START_FINISH`, `PRINT_END`, `_PRINT_FINISH_DOCK_AND_PARK`, `_PRINT_FINISH_TOOL_SHUTDOWN`, `_PRINT_FINISH_PARK`, `_FILAMENT_RUNOUT_HANDLE`, `_FILAMENT_RUNOUT_PAUSE`, `PAUSE`, `_PRINT_PAUSED`, `RESUME`, `_RESUME_AFTER_TOOL_CHECK`, `_RESUME_FINALIZE`, `CANCEL_PRINT`, `_STOP_AUXILIARY_HEAT_TASKS`, `_CUSTOM_CANCEL_CLEANUP`.
- **Điểm mạnh:** Hỗ trợ song song cảm biến Mode A (`filament_sensor_T*`) và Mode B (`extruder*_tool_start`); bản sửa `KI-009` trong `_RESUME_FINALIZE` kiểm tra lại đầy đủ sau `M109`; `CANCEL_PRINT` tắt heater và hủy virtual-SD trước khi dock/park.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-04** | **P1** | `print-macros.cfg:747-756` (`RESUME`) | Ở Mode B (`"AFC" in printer`), `RESUME` từ chối **trước khi** gọi `INITIALIZE_TOOLCHANGER` nếu `_TOOL_RECOVERY.required == 1` hoặc `toolchanger.status != "ready"` hoặc `tool_number != paused_tool`. Trong khi đó ở Mode A, `RESUME` tự chạy `INITIALIZE_TOOLCHANGER` và `_RESUME_FINALIZE` tự xóa `_TOOL_RECOVERY`. | **Bế tắc khôi phục (Deadlock) ở Mode B:** Sau sự cố `tool_crash`, người vận hành lắp lại đầu in đúng vị trí nhưng bấm `RESUME` vẫn bị chặn vĩnh viễn trừ khi gõ tay `INITIALIZE_TOOLCHANGER` và `SET_GCODE_VARIABLE MACRO=_TOOL_RECOVERY VARIABLE=required VALUE=0`. | Bổ sung macro tường minh (ví dụ `CONFIRM_TOOL_RECOVERY`) để người vận hành xác nhận sau khi kiểm tra đầu in, hoặc thống nhất quy trình khởi tạo lại KTC an toàn trong Mode B trước khi kiểm tra `paused_tool`. |
| **MA-05** | **P1** | `print-macros.cfg:557-579, 589, 619` (`PRINT_END`, `_PRINT_FINISH_DOCK_AND_PARK`, `_PRINT_FINISH_PARK`, `_CUSTOM_CANCEL_CLEANUP`) | `_PRINT_FINISH_DOCK_AND_PARK` và `_PRINT_FINISH_PARK` dùng `action_raise_error` khi phát hiện lỗi trạng thái dock/cảm biến. Nếu `UNSELECT_TOOL` hoặc kiểm tra shuttle rỗng thất bại giữa `PRINT_END` hoặc `_CUSTOM_CANCEL_CLEANUP`, ngoại lệ ngắt ngang toàn bộ phần còn lại của macro cha. | **Bỏ qua hậu kỳ an toàn:** `_PRINT_FINISH_TOOL_SHUTDOWN` (tắt lại heater phòng KTC áp standby, tắt toàn bộ `T*_part_fan`, nhả stepper extruder), `bed_fan_off_delay`, `CLEAR_PAUSE` và cập nhật LED lỗi đều bị bỏ qua! | Đổi kiểm tra trong `_PRINT_FINISH_DOCK_AND_PARK` / `_PRINT_FINISH_PARK` sang soft-abort (ghi cờ lỗi + `RESPOND TYPE=error` + không park) để `PRINT_END` / `_CUSTOM_CANCEL_CLEANUP` luôn chạy hết `_PRINT_FINISH_TOOL_SHUTDOWN`, `CLEAR_PAUSE` và `_SET_LED_STATUS_ERROR`. |
| **MA-06** | **P1** | `print-macros.cfg` (`PRINT_START`) + `nozzle-clean.cfg` + `prime-lines.cfg` | `PRINT_START` đặt `_PRINT_STATE.state = 'starting'` rất sớm, trước homing/QGL/Cartographer touch/clean/prime. Nếu bất kỳ bước con nào gọi `action_raise_error` (ví dụ probe lỗi, `CLEAN_NOZZLE` lệch vị trí > 0.2 mm, heater timeout), Klipper hủy macro nhưng không có khối `finally`. | **Kẹt trạng thái `'starting'`:** `_PRINT_STATE.state` kẹt mãi ở `'starting'` khiến mọi lệnh chuẩn bị (`G32`, `CLEAN_NOZZLE`, `START_DRYER`, `CALIBRATE_Z_OFFSETS`, kể cả chạy lại `PRINT_START`) đều bị chặn cho tới khi người dùng biết cách gọi `CANCEL_PRINT` hoặc restart Klipper. | Thêm macro `RESET_PRINT_STATE` (chỉ cho phép khi `print_stats.state` là `standby/cancelled/complete/error` và không pause) hoặc tự động phục hồi `_PRINT_STATE = 'idle'` khi phát hiện `print_stats.state` không còn `printing`/`paused`. |
| **MA-07** | **P2** | `print-macros.cfg:704-708` (`PAUSE`) | Điều kiện kiểm tra `"xyz" not in homed_axes`, `tool_number < 0`, và `detected_tool_number != tool_number` để chuyển sang `_TOOL_CRASH_SAFE_PAUSE` hiện **chỉ bọc trong nhánh `"AFC" in printer` (Mode B)**. | **Bất đối xứng ở Mode A (đang chạy production):** Nếu cảm biến phát hiện đầu in lệch (`detected != tool_number`) nhưng `toolchanger.status` chưa kịp đổi khỏi `"ready"` và `_TOOL_RECOVERY == 0`, `PAUSE` ở Mode A vẫn chạy `_TOOLHEAD_PARK_PAUSE_CANCEL` (di chuyển XY) thay vì chỉ nâng Z an toàn. | Áp dụng chung điều kiện kiểm tra `homed_axes` và `detected_tool_number != tool_number` cho **cả Mode A và Mode B** trong `PAUSE`. |
| **MA-08** | **P2** | `print-macros.cfg:534, 872` (`PRINT_END`, `CANCEL_PRINT`) | (1) `CANCEL_PRINT` gọi `M106 S0`, nhưng cấu hình 5 tool dùng `fan_generic T*_part_fan` (không có `[fan]` chuẩn); nếu `_CUSTOM_CANCEL_CLEANUP` lỗi sớm (`MA-05`), quạt thổi mẫu không tắt. (2) `SET_PRESSURE_ADVANCE ADVANCE=0` trong `PRINT_END`/`_CUSTOM_CANCEL_CLEANUP` chỉ reset PA của extruder hiện tại, bỏ sót các tool đã park. | Quạt part fan có thể chạy tiếp sau lỗi cancel; PA của tool phụ có thể còn lưu sang job sau nếu slicer không reset đầu file. | Gọi `_PRINT_FINISH_TOOL_SHUTDOWN` an toàn (không bị chặn bởi lỗi dock) và vòng lặp reset `SET_PRESSURE_ADVANCE EXTRUDER={tool.extruder} ADVANCE=0` cho toàn bộ 5 tool. |
| **MA-09** | **P3** | `print-macros.cfg` (`PRINT_START`) | `PRINT_START` kiểm tra `print_stats.state == "paused"` ở đầu vào nhưng chưa kiểm tra `printer.toolchanger.status in ["initializing", "changing"]`. | Nếu bấm in đúng lúc KTC đang đổi đầu in thủ công, có thể gây xung đột hàng đợi đổi tool. | Bổ sung kiểm tra `toolchanger.status in ["initializing", "changing"]` vào nhánh soft-reject đầu `PRINT_START`. |

---

## Phần 3: Crash Detection & Recovery

- **Tệp rà soát:** `config/Printer-Setup/tool-crash.cfg`.
- **Macro chính:** `_TOOL_RECOVERY`, `START_CRASH_DETECTION`, `STOP_CRASH_DETECTION`, `_TOOL_CRASH_SAFE_PAUSE`.
- **Điểm mạnh:** Khi phát hiện rơi đầu in, tắt toàn bộ heater ngay lập tức, chỉ nâng Z an toàn tại chỗ (không chạy XY vào dock/chi tiết in), xác minh `PAUSE` đang dùng `rename_existing: PAUSE_BASE`.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-10** | **P2** | `tool-crash.cfg` + `tool_crash.py` | Sự kiện `tool_crash` đẩy `_TOOL_CRASH_SAFE_PAUSE` vào cuối hàng đợi G-code (sau các lệnh chuyển động đã được Klipper lookahead buffer). | Không dừng cơ khí tức thời như E-stop; đầu in/shuttle có thể trượt thêm một đoạn ngắn trước khi pause thực sự kích hoạt (giới hạn kiến trúc đã biết của Klipper G-code queue). | Giữ nguyên cấu trúc an toàn hiện tại; chỉ lưu ý trong quy trình vận hành và tránh tăng `buffer_time_high` quá lớn. |
| **MA-11** | **P3** | `tool-crash.cfg:93-122` (`_TOOL_CRASH_SAFE_PAUSE`) | Nếu `START_CRASH_DETECTION` vô tình được bật thủ công trước/trong `PRINT_START` (`_PRINT_STATE == "starting"` trong khi `print_stats.state == "printing"`), crash handler sẽ chạy `PAUSE_BASE` giữa lúc máy đang chuẩn bị in. | `paused_tool` có thể ghi nhận sai tool nếu crash xảy ra trong lúc đổi tool chuẩn bị hoặc homing. | Trong `_TOOL_CRASH_SAFE_PAUSE`, nếu `_PRINT_STATE == "starting"`, nên cảnh báo rõ và ưu tiên yêu cầu `CANCEL_PRINT` thay vì cho phép `RESUME`. |

---

## Phần 4: Nozzle Cleaning

- **Tệp rà soát:** `config/Printer-Setup/nozzle-clean.cfg`.
- **Macro chính:** `CLEAN_NOZZLE`, `_CLEAN_NOZZLE_PURGE`, `_CLEAN_NOZZLE_WIPE_PATH`, `_CLEAN_NOZZLE_PARK`, `PURGE_AND_CLEAN`.
- **Điểm mạnh:** Điều kiện an toàn hình học rất chặt (chỉ cho phép `T0`, zero offset, không bed mesh, kiểm tra sai số vị trí ≤ 0.2 mm trước khi `breakoff`, bắt buộc truyền `PURGE_TEMP` rõ ràng khi purge).

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-12** | **P2** | `nozzle-clean.cfg:360-420` (`_CLEAN_NOZZLE_PURGE`, `_CLEAN_NOZZLE_WIPE_PATH`) | Khi được gọi từ `PRINT_START` (`print_state == "starting"`), mọi vi phạm điều kiện (ví dụ đầu phun nguội dưới `min_extrude_temp` hoặc vị trí lệch > 0.2 mm) đều gọi `action_raise_error`. | Kích hoạt `gcode:command_error` (làm KTC-Easy reset về `uninitialized`) đồng thời kích hoạt lỗi **MA-06** (kẹt `_PRINT_STATE = "starting"`). | Phối hợp với hướng sửa **MA-06** (tự động dọn `_PRINT_STATE` khi job hủy/không in), và đảm bảo `PRINT_START` luôn chờ đủ nhiệt (`M109`) trước khi gọi nhánh purge. |
| **MA-13** | **P3** | `nozzle-clean.cfg:381` (`active_tool != 0`) | Toàn bộ trạm lau được khóa cứng chỉ cho `T0` (`extruder`). | Giới hạn thiết kế: `T1`–`T4` không có quy trình lau đầu phun tự động trước khi in, chỉ dựa vào `PRIME_LINES`. | Ghi nhận rõ là giới hạn thiết kế phần cứng/cấu hình hiện tại; không cần sửa nếu trạm lau vật lý chỉ căn chỉnh cho `T0`. |

---

## Phần 5: Multi-Tool Prime Lines

- **Tệp rà soát:** `config/Printer-Setup/prime-lines.cfg`.
- **Macro chính:** `PRIME_LINES`, `_PRIME_LINES_TOOL`.
- **Điểm mạnh:** Phân bổ dải prime riêng cho từng đầu in tham gia job, giữ nhiệt độ in cho đầu cuối cùng (`final_tool`) và hạ về standby cho các đầu đã prime xong.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-14** | **P2** | `prime-lines.cfg` (`PRIME_LINES`, `_PRIME_LINES_TOOL`) | Tương tự `nozzle-clean.cfg`, lỗi `action_raise_error` trong `_PRIME_LINES_TOOL` giữa `PRINT_START` sẽ cắt ngang chuỗi khởi động và để kẹt `_PRINT_STATE = "starting"` (**MA-06**). | Khóa mềm các macro tiếp theo cho tới khi chạy `CANCEL_PRINT` hoặc restart Klipper. | Giải quyết đồng bộ qua cơ chế phục hồi `_PRINT_STATE` ở **MA-06**. |
| **MA-15** | **P3** | `prime-lines.cfg` (`_PRIME_LINES_TOOL`) | Không kiểm tra cảm biến sợi nhựa (`filament_sensor_T*` / `extruder*_tool_start`) trước khi đùn prime cho từng tool trong danh sách. | Nếu quên nạp sợi nhựa vào một đầu in phụ (`T1`–`T4`), máy vẫn gia nhiệt, đổi đầu, chạy đường prime "rỗng" rồi mới phát hiện runout khi bắt đầu lớp in đầu tiên (trễ thêm thời gian debounce). | Kiểm tra cảm biến sợi nhựa của từng tool sử dụng ngay đầu `PRINT_START` hoặc trước khi prime (hỗ trợ cả 2 chuẩn tên cảm biến Mode A/B). |

---

## Phần 6: Calibration & Axiscope

- **Tệp rà soát:** `config/Printer-Setup/calibration-probe.cfg`.
- **Macro chính:** `AXISCOPE_START_GCODE`, `AXISCOPE_BEFORE_PICKUP_GCODE`, `AXISCOPE_AFTER_PICKUP_GCODE`, `AXISCOPE_FINISH_GCODE`, `CALIBRATE_OFFSETS`, `CALIBRATE_ALL_Z_OFFSETS`, `CALIBRATE_Z_OFFSETS`, `_CALIBRATE_COARSE_REPORT`.
- **Điểm mạnh:** Vô hiệu hóa `CALIBRATE_OFFSETS` cũ để tránh nhầm lẫn; kiểm tra `cartographer scan_model default`; xác minh `VERIFY_TOOL_DETECTED` sau mỗi lần chọn đầu in; không tự ý `SAVE_CONFIG` giá trị Z sơ bộ.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-16** | **P1** | `calibration-probe.cfg:226-243` (`CALIBRATE_Z_OFFSETS`) | Macro đặt `_PRINT_STATE.state = 'calibrating'` ở dòng `226`, chạy vòng lặp đổi tool + `PROBE_ZSWITCH` cho từng đầu in, và chỉ trả về `'idle'` ở dòng `243`. Nếu bất kỳ lần đổi tool, `VERIFY_TOOL_DETECTED`, hay `PROBE_ZSWITCH` nào phát sinh lỗi giữa vòng lặp, dòng `243` không bao giờ chạy. | **Kẹt trạng thái `'calibrating'`:** Khóa hoàn toàn `PRINT_START`, `G32`, `CLEAN_NOZZLE`, `START_DRYER`, và chính `CALIBRATE_Z_OFFSETS` cho đến khi người vận hành chạy `CANCEL_PRINT` hoặc restart Klipper. | Kết hợp với cơ chế `RESET_PRINT_STATE` (từ **MA-06**) hoặc cho phép `CALIBRATE_Z_OFFSETS` / `PRINT_START` cảnh báo rõ cách thoát nếu `state == 'calibrating'` trong khi máy đang rảnh (`standby`/`complete`/`cancelled`). |

---

## Phần 7: Fans & LED State Machine

- **Tệp rà soát:** `config/Printer-Setup/fans-leds.cfg`.
- **Macro chính:** `BED_FAN_ON`, `BED_FAN_OFF`, `bed_fan_off_delay`, `CHAMBER_LIGHTS_ON/OFF`, `_SET_TOOL_LED`, `_ALL_TOOLHEADS_LED_SET`, `_SYNC_INACTIVE_LEDS`, `_SET_ACTIVE_TOOL_READY`, `LED_INIT`, `_SET_LED_STATUS_*`, `_RESUME_LED_SYNC`, `_CANCEL_LED_FINALIZE`.
- **Điểm mạnh:** Không trộn logic trạng thái in vào macro LED; có retry `LED_INIT` khi KTC khởi động chậm; `_RESUME_LED_SYNC` giải quyết tốt race condition với `after_change_gcode`.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-17** | **P2** | `fans-leds.cfg` (`BED_FAN_OFF`, `BED_FAN_ON`) | `BED_FAN_OFF` / `BED_FAN_ON` không kiểm tra `_DRYER_STATUS.is_drying == 1` và cũng không cảnh báo khi đang in ABS/ASA. | Nếu bấm nhầm `BED_FAN_OFF` trong lúc sấy nhựa, quạt tắt tạm (tới 10 giây sau `DRYER_TIMER` mới bật lại); nếu bấm nhầm lúc đang in buồng kín, không có cảnh báo. | Bổ sung cảnh báo nhẹ (echo/warning) nếu `is_drying == 1` hoặc đang in, giữ quyền điều khiển thủ công cho người vận hành nhưng tránh nhầm lẫn. |
| **MA-18** | **P3** | `fans-leds.cfg` (`_ALL_TOOLHEADS_LED_SET`, `_SYNC_INACTIVE_LEDS`) | Chèn `G4 P10` giữa mỗi lệnh `SET_LED` cho từng đầu in. | Khi được gọi từ `after_change_gcode` hoặc `_RESUME_LED_SYNC` lúc đang in, `G4 P10` chen dwell ngắn vào hàng đợi chuyển động (liên quan **MA-03**). | Tối ưu gọi chọn lọc hoặc giữ nguyên nếu cần giảm xung đột gói tin CAN bus cho 5 MCU EBB36. |

---

## Phần 8: BoxTurtle Legacy & AFC Mode A/B

- **Tệp rà soát:** `config/Printer-Setup/BoxTurtle/wgb5.cfg`, `bt-controls.cfg`, `legacy-tool-sensors.cfg`, `config/Printer-Setup/AFC/AFC.cfg`, `AFC_Hardware.cfg`.
- **Macro chính:** `_WGB_BTN_DISPATCH`, `_BT_KEY`, `BT_STATUS`, `BT_FEED`, `BT_RETRACT`, `BT_LOAD`, `BT_UNLOAD`, `BT_LED_SYNC`, `_BT_LED_SET`, `_FILTER_RUNOUT_T0..T4`, `_AFC_BTN_PRESS`, `BT_AFC_STATUS`.
- **Điểm mạnh:** Kiến trúc chuyển đổi Mode A/B qua 1 khối include duy nhất trong `printer.cfg`; `_AFC_BTN_PRESS` đã được vá guard chống bấm lúc đang in/đổi tool (`KI-013`); debounce runout 2 tầng hoạt động ổn định.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-19** | **P2** | `BoxTurtle/wgb5.cfg` (`_WGB_BTN_DISPATCH`) + `AFC_Hardware.cfg` (`_AFC_BTN_PRESS`) | Trong Mode B (`"AFC" in printer`), `_WGB_BTN_DISPATCH` kích hoạt ngay `_AFC_BTN_PRESS` tại cạnh nhấn `EDGE=DOWN` để chạy `LANE_UNLOAD` — **không có giữ xác nhận 1.2 giây** như `_BT_KEY` ở Mode A. | **Dễ xả sợi nhựa ngoài ý muốn:** Chạm nhẹ vào nút DIP 1–5 khi thao tác gần hộp BoxTurtle lúc máy rảnh sẽ lập tức kích hoạt `LANE_UNLOAD` rút sợi ra khỏi đầu in. | Bổ sung yêu cầu giữ nút (ví dụ ≥ 1.0–1.2 giây trên cặp `EDGE=DOWN`/`EDGE=UP`) cho Mode B tương tự cơ chế `_BT_KEY` của Mode A trước khi gọi `LANE_UNLOAD`. |
| **MA-20** | **P3** | `BoxTurtle/bt-controls.cfg` (`_BT_KEY`), `AFC_Hardware.cfg` (`BT_AFC_STATUS`) | (1) `_BT_KEY` thiếu trường `description:` (vi phạm quy ước `AGENTS.md` mục 6). (2) `BT_AFC_STATUS` truy cập `printer.AFC.current_state` mà không kiểm tra `"AFC" in printer`. (3) `_BT_KEY` phân biệt nhấn ngắn/dài dựa trên thời gian sự kiện phần mềm; nếu nút bị nhiễu dội tiếp điểm (bounce), có thể nhận sai giữa `BT_FEED` và `BT_UNLOAD`. | Lỗi nhỏ về chuẩn mã nguồn và khả năng nhạy nhiễu nút bấm ở Mode A. | Thêm `description:` cho `_BT_KEY`, thêm guard `"AFC" in printer` cho `BT_AFC_STATUS`, và thêm ngưỡng debounce tối thiểu (ví dụ bỏ qua xung < 50 ms) trong `_BT_KEY`. |

---

## Phần 9: Optional Diagnostic Extras (Dryer, Speed Test, Heatup Bench)

- **Tệp rà soát:** `config/Printer-Setup/extras/filament-dryer.cfg`, `test-speed.cfg`, `tool-temp-bench.cfg` (hiện đang tắt mặc định trong `printer.cfg`, chỉ bật khi người dùng include).
- **Macro chính:** `START_DRYER`, `STOP_DRYER`, `DRYER_STATUS`, `_DRYER_STATUS`, `_DRYER_PARK`, `_DRYER_HANDOFF_TO_PRINT`, `TEST_SPEED`, `TEST_Z_SPEED`, `MEASURE_TOOL_HEATUP`, `_TOOL_HEATUP_START_TIMER`, `_TOOL_HEATUP_TIMER`, `STOP_TOOL_HEATUP`.
- **Điểm mạnh:** Cơ chế bàn giao quyền sở hữu heater/fan giữa dryer/benchmark với `PRINT_START` rất chặt chẽ (`_DRYER_HANDOFF_TO_PRINT`, kiểm tra thay đổi `target` trong `_TOOL_HEATUP_TIMER`); `STOP_DRYER` không tắt nhầm giường đang gia nhiệt thủ công; `TEST_SPEED`/`TEST_Z_SPEED` kiểm tra QGL, zero offset và không vượt giới hạn `[printer]`.

### Rủi ro & Lỗi phát hiện

| Mã | Mức độ | Vị trí (`VERIFIED`) | Mô tả lỗi / Kịch bản kích hoạt | Tác động vận hành | Hướng sửa đề xuất |
|---|---|---|---|---|---|
| **MA-21** | **P1** | `extras/tool-temp-bench.cfg:174-222` (`MEASURE_TOOL_HEATUP`) | `MEASURE_TOOL_HEATUP` đặt `_TOOL_HEATUP_VARS.is_running = 1` ở dòng `176` **trước khi** park đầu in (`L181-191`) và chờ ổn định nhiệt `TEMPERATURE_WAIT` (`L202-222`). Nếu quá trình park lỗi hoặc `TEMPERATURE_WAIT` bị ngắt trước khi tới `_TOOL_HEATUP_START_TIMER`, timer không được kích hoạt nhưng `is_running` **vẫn kẹt ở `1`**. | **Khóa mềm toàn hệ thống bảo trì:** Vì `START_DRYER`, `TEST_SPEED`, `TEST_Z_SPEED`, `CLEAN_NOZZLE`, `CALIBRATE_Z_OFFSETS` và `MEASURE_TOOL_HEATUP` đều kiểm tra `_TOOL_HEATUP_VARS.is_running == 1`, tất cả sẽ bị chặn cho tới khi người dùng chạy tay `STOP_TOOL_HEATUP`. | Chỉ đặt `is_running = 1` sau khi park thành công, hoặc thêm timeout/kiểm tra `target == 0` để tự giải phóng, hoặc nhắc rõ lệnh `STOP_TOOL_HEATUP` ngay trong thông báo lỗi khóa ở các macro gọi tới nó. |
| **MA-22** | **P2** | `extras/test-speed.cfg:121-156, 255` (`TEST_SPEED`, `TEST_Z_SPEED`) | (1) Nếu bài test bị gián đoạn giữa vòng lặp sau `SET_VELOCITY_LIMIT`, giới hạn tốc độ/gia tốc cũ không được khôi phục tự động (dù đã ghi chú trong comment). (2) `TEST_SPEED` mặc định `BOUND=20` đưa đầu in tới `Y = 20 mm` ở độ cao `Z = 30 mm` (`L121`), nằm sâu trong vùng phía trước `params_safe_y = 120 mm` (vùng dock/trạm lau `Y=-7`). | Nguy cơ chạy in tiếp với giới hạn tốc độ test chưa khôi phục; nguy cơ va chạm dây umbilical / phụ kiện vùng trước nếu chạy `TEST_SPEED` với `BOUND` mặc định mà không dọn trống vùng `Y < 120`. | Tăng mặc định `Y_MIN` an toàn trong `TEST_SPEED` lên `>= params_safe_y` (hoặc cảnh báo bắt buộc `Y_MIN=120` cho StealthChanger) và hiển thị nhắc khôi phục `SET_VELOCITY_LIMIT` khi bắt đầu test. |
| **MA-23** | **P3** | `extras/filament-dryer.cfg:230, 415` (`START_DRYER`, `_DRYER_STATUS`) | (1) `DRYER_TIMER` trừ `time_remaining` theo số lần callback (`10s`/tick) chứ không theo đồng hồ monotonic; nếu reactor bận, thời gian sấy thực tế có thể kéo dài nhẹ. (2) `_SET_LED_STATUS_DRYING` chạy trước `M140` — nếu `M140` lỗi thì LED đã đổi sang màu cam sấy. | Sai lệch nhỏ về tổng thời gian sấy và hiển thị LED khi lỗi khởi động. | Đưa `_SET_LED_STATUS_DRYING` xuống sau `M140` và `SET_FAN_SPEED`. |

---

## Bảng Tổng hợp Ưu tiên Sửa lỗi (Đề xuất cho Người vận hành phê duyệt)

| Ưu tiên | Mã lỗi | Tệp ảnh hưởng | Tóm tắt ngắn gọn | Ảnh hưởng Mode A (Production) | Ảnh hưởng Mode B (AFC) |
|---|---|---|---|---|---|
| **P1** | **MA-05** | `print-macros.cfg` | Lỗi dock trong `PRINT_END`/`CANCEL_PRINT` làm bỏ qua tắt quạt, nhả stepper, `CLEAR_PAUSE` và LED | **Cao (trực tiếp)** | **Cao** |
| **P1** | **MA-06** | `print-macros.cfg` | Lỗi giữa `PRINT_START` làm kẹt `_PRINT_STATE = 'starting'` | **Cao (trực tiếp)** | **Cao** |
| **P1** | **MA-16** | `calibration-probe.cfg` | Lỗi giữa `CALIBRATE_Z_OFFSETS` làm kẹt `_PRINT_STATE = 'calibrating'` | **Cao (khi hiệu chuẩn)** | **Cao** |
| **P1** | **MA-01** | `toolchanger-config.cfg` | `after_change_gcode` tự xóa `_TOOL_RECOVERY=0` trên mọi lệnh đổi tool | **Trung bình–Cao** | **Trung bình–Cao** |
| **P1** | **MA-04** | `print-macros.cfg` | Mode B `RESUME` chặn trước `INITIALIZE_TOOLCHANGER` sau `tool_crash` (deadlock) | Không | **Cao (khi bật Mode B)** |
| **P1** | **MA-21** | `extras/tool-temp-bench.cfg` | `is_running=1` kẹt nếu `MEASURE_TOOL_HEATUP` lỗi lúc park / `TEMPERATURE_WAIT` | Khi bật extra | Khi bật extra |
| **P2** | **MA-07** | `print-macros.cfg` | `PAUSE` ở Mode A thiếu guard `homed_axes` & `detected != tool_number` như Mode B | **Trung bình (trực tiếp)** | Đã có |
| **P2** | **MA-08** | `print-macros.cfg` | `CANCEL_PRINT` dùng `M106 S0` + `PRINT_END` chỉ reset PA của tool active | **Trung bình** | **Trung bình** |
| **P2** | **MA-19** | `BoxTurtle/wgb5.cfg` | Nút DIP Mode B xả sợi ngay khi chạm (`EDGE=DOWN`), không cần giữ 1.2s | Không | **Trung bình–Cao** |
| **P2** | **MA-02** | `toolchanger-config.cfg` | `M109` không có `T` lúc shuttle rỗng gọi `M109.9999 {rawparams}` dễ lỗi | Thấp–Trung bình | Thấp–Trung bình |
| **P2** | **MA-12 / MA-14** | `nozzle-clean.cfg`, `prime-lines.cfg` | `action_raise_error` trong `starting` kích hoạt `MA-06` + reset KTC | Trung bình | Trung bình |
| **P2** | **MA-17** | `fans-leds.cfg` | `BED_FAN_OFF` thiếu cảnh báo khi đang sấy nhựa / đang in | Thấp | Thấp |
| **P2** | **MA-22** | `extras/test-speed.cfg` | `TEST_SPEED` mặc định `Y_MIN=20 < safe_y=120` và không tự khôi phục limit khi ngắt | Khi bật extra | Khi bật extra |
| **P2** | **MA-10** | `tool-crash.cfg` | Độ trễ lookahead của G-code queue khi `tool_crash` (giới hạn kiến trúc Klipper) | Đã ghi nhận | Đã ghi nhận |
| **P3** | **MA-03, 09, 11, 13, 15, 18, 20, 23** | Nhiều file | Tối ưu nhẹ: kiểm tra sợi trước prime, `description:` cho `_BT_KEY`, guard `BT_AFC_STATUS`, thứ tự LED dryer, dwell `G4 P10` | Thấp | Thấp |

---

## Đề xuất lộ trình sửa lỗi (Trạng thái thực hiện)

- **Đợt 1 (An toàn vận hành cốt lõi — ưu tiên cao nhất cho Mode A & B):** **[ĐÃ SỬA LOCAL — `fix/macro-audit-batch-1` `d97e26e`, `tests/test_macro_audit_batch1.py` 13/13 PASS, chưa deploy]** Sửa **MA-05**, **MA-06**, **MA-16**, **MA-01**, **MA-07**, **MA-08**.
- **Đợt 2 (Chuẩn bị trước khi mở Mode B):** **[ĐÃ SỬA LOCAL — `fix/macro-audit-batch-2-3`, `tests/test_macro_audit_batch2_3.py` PASS, chưa deploy]** Sửa **MA-04** (`CONFIRM_TOOL_RECOVERY`) và **MA-19** (hold-time 1.2–6.0s cho nút DIP Mode B).
- **Đợt 3 (Hoàn thiện extras & chuẩn mã nguồn):** **[ĐÃ SỬA LOCAL — `fix/macro-audit-batch-2-3`, `tests/test_macro_audit_batch2_3.py` PASS, chưa deploy]** Sửa **MA-21**, **MA-22**, **MA-02**, **MA-15**, **MA-17**, **MA-20**, **MA-23**.

> **Lưu ý:** Toàn bộ Đợt 1–3 đã được sửa và kiểm thử tĩnh/Jinja2 (`validate_repo.py` 5/5, `unittest` 46/46) ở môi trường phát triển cục bộ (`fix/macro-audit-batch-2-3`), **chưa push GitHub, chưa triển khai lên `voron-local` và chưa thử nghiệm phần cứng thực tế**. Các mục còn lại (`MA-03`, `MA-09`, `MA-10`, `MA-11`, `MA-12`, `MA-13`, `MA-14`, `MA-18`) là giới hạn kiến trúc/thiết kế hoặc đã được giảm thiểu gián tiếp qua `MA-06`.
