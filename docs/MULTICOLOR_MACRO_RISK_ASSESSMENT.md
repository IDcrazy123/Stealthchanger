# Báo cáo Giả lập In Nhiều Màu & Đánh giá Rủi ro Macro Người Dùng (`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`)

> **Ngày thực hiện:** 2026-12-25 (`VERIFIED` phát hiện ban đầu trên `be9bb5b` / commit `91b2e7d`; đã sửa `MC-01`–`MC-07` và khóa hồi quy trên nhánh `fix/multicolor-macro-risks`, chưa push/deploy production `voron-local`).
> **Phạm vi:** Toàn bộ macro do người dùng tự viết trong `config/` (18 file Mode A + 2 file Mode B). **Loại trừ hoàn toàn** macro từ các nguồn clone (`mainsail.cfg`, `toolchanger/readonly-configs/*`, mã nguồn upstream `AFC-Klipper-Add-On`).
> **Bộ giả lập kiểm chứng:** [`tests/test_multicolor_simulation.py`](../tests/test_multicolor_simulation.py) (`13/13 PASS`, chạy trên template Jinja2 thật của Klipper `{}`/`{% %}`).
> **Trạng thái khắc phục:** Đã đóng **9/9 rủi ro (`MC-01`–`MC-09`)** cùng 2 tối ưu thực tế `OBS-01`/`OBS-02`: `MC-01`–`MC-07` đã triển khai Mode A (`57bb876`), `MC-08`/`MC-09`/`OBS-01`/`OBS-02` hoàn tất trên nhánh `fix/live-print-stability` (`75/75 PASS`, chờ phê duyệt push/deploy).

---

## 1. Phạm vi & Phương pháp Giả lập

Bộ giả lập `MultiColorSim` trong [`tests/test_multicolor_simulation.py`](../tests/test_multicolor_simulation.py) nạp trực tiếp các file cấu hình người dùng viết:
- `config/toolchanger/toolchanger-config.cfg`, `config/toolchanger/tools/T0.cfg`–`T4.cfg`
- `config/Printer-Setup/print-macros.cfg`, `tool-crash.cfg`, `prime-lines.cfg`, `nozzle-clean.cfg`, `fans-leds.cfg`, `calibration-probe.cfg`
- `config/Printer-Setup/BoxTurtle/wgb5.cfg`, `bt-controls.cfg`, `legacy-tool-sensors.cfg`
- `config/Printer-Setup/AFC/AFC.cfg`, `AFC_Hardware.cfg` (chỉ các macro người dùng viết trong Mode B: `afc_welcome`, `_AFC_BTN_PRESS`, `BT_AFC_STATUS`)
- `config/Printer-Setup/extras/filament-dryer.cfg`, `test-speed.cfg`, `tool-temp-bench.cfg`

Trình giả lập duy trì trạng thái động (stateful) của toàn bộ vòng đời bản in 5 màu (`T0`–`T4`): nhiệt độ/mục tiêu từng extruder & bàn nhiệt, `can_extrude`, cảm biến sợi Mode A & Mode B, trạng thái `toolchanger` (`ready`/`changing`/`error`/`uninitialized`), tọa độ `toolhead.position`, cờ `_PRINT_STATE`, `_TOOL_RECOVERY`, `pause_resume`, `saved_pause_pos`, bộ đếm `delayed_gcode`, dwell `G4` và lệnh `SET_LED`, cũng như cơ chế reset `toolchanger.status = "uninitialized"` khi phát sinh `CommandError` (`gcode:command_error`).

Cách chạy lại bộ giả lập:
```sh
python tests/validate_repo.py
python -m unittest tests/test_multicolor_simulation.py -v
```

---

## 2. Bảng Tổng hợp Rủi ro Khi In Nhiều Màu

Tổng cộng **9 rủi ro** đã được tái hiện bằng giả lập (`VERIFIED`): **3 mức P1**, **4 mức P2**, **2 mức P3**.

| Mã | Mức độ | File & Macro ảnh hưởng | Tóm tắt rủi ro | Test tái hiện (`VERIFIED`) |
|---|---|---|---|---|
| **MC-01** | **P1** | `legacy-tool-sensors.cfg` (`_FILTER_RUNOUT_T*`), `print-macros.cfg` (`_FILAMENT_RUNOUT_HANDLE`), `toolchanger-config.cfg` (`after_change_gcode`) | **In không khí âm thầm (silent air-printing)** khi hết sợi rơi vào cửa sổ debounce 0.5 s ngay lúc đổi đầu, hoặc sợi gãy/tuột khi đầu đang đậu trên dock — `after_change_gcode` không kiểm tra cảm biến sợi khi mount lại đầu. | `test_mc01_risk_silent_air_printing_on_toolchange_runout_race_and_parked_empty` |
| **MC-02** | **P1** | `toolchanger-config.cfg` (`error_gcode`), `tool-crash.cfg` (`_TOOL_CRASH_SAFE_PAUSE`), `print-macros.cfg` (`_PRINT_PAUSED`, `RESUME`) | **Lưu tọa độ trong dock khi lỗi pickup giữa đổi đầu:** Khi `VERIFY_TOOL_DETECTED` thất bại trong dock (`Y=0, Z=331`), `error_gcode` gọi `_TOOL_CRASH_SAFE_PAUSE` → `PAUSE_BASE` lưu tọa độ dock; nếu KTC giữ `tool_number=2` (hợp lệ), `RESUME` sau đó có thể điều hướng thẳng tới tọa độ dock mà không theo đường `params_safe_y`. | `test_mc02_risk_mid_toolchange_pickup_error_saves_dock_position` |
| **MC-03** | **P1** | `toolchanger-config.cfg` (`SET_TEMPERATURE_WITH_DEADBAND`), `prime-lines.cfg` (`_PRIME_LINES_TOOL`), `print-macros.cfg` (`_RESUME_FINALIZE`) | **Deadband `M109` (±2 °C) gây lỗi đùn nguội ở ngưỡng `170–171 °C`:** `M109 S170` kết thúc ở `168 °C` (`< min_extrude_temp = 170 °C`) → `_PRIME_LINES_TOOL` nổ `CommandError: Extrude below minimum temp` (reset KTC về `uninitialized`, kẹt `_PRINT_STATE='starting'`), hoặc `_RESUME_FINALIZE` từ chối `RESUME` vòng lặp. | `test_mc03_risk_m109_deadband_cold_extrusion_near_min_temp` |
| **MC-04** | **P2** | `print-macros.cfg` (`PAUSE`, `_RESUME_AFTER_TOOL_CHECK`, `_RESUME_FINALIZE`) | **In nguội vật liệu nhiệt cao sau `PAUSE` thủ công:** Nếu người vận hành hạ nhiệt `T2` từ `250 °C` (ABS) xuống `185 °C` (vẫn `>= 170 °C` nên `can_extrude=True`) trong lúc `PAUSE` mà chưa hết `idle_timeout` (`idle_state=False`), bấm `RESUME` sẽ không khôi phục `250 °C` và tiếp tục in ABS ở `185 °C`. | `test_mc04_risk_resume_without_idle_state_prints_abs_cold_above_170c` |
| **MC-05** | **P2** | `print-macros.cfg` (`[idle_timeout]`, `_RESUME_AFTER_TOOL_CHECK`), `tool-crash.cfg` (`_TOOL_CRASH_SAFE_PAUSE`) | **Mất nhiệt standby trên các đầu đang đậu sau `idle_timeout` / `tool_crash`:** Tắt cả 5 hotend về `0 °C`, nhưng `RESUME` chỉ khôi phục nhiệt cho đầu active; 4 đầu đậu giữ nguyên `0 °C` (nhiệt phòng). Nếu slicer chỉ gửi `M104` sớm mà không `M109` (giả định đầu đang ở `150 °C`), đầu kế tiếp có thể vào vùng in khi chưa đủ nhiệt. | `test_mc05_risk_idle_timeout_or_crash_drops_parked_standby_temps_permanently` |
| **MC-06** | **P2** | `prime-lines.cfg` (`PRIME_LINES`, `_PRIME_LINES_TOOL`), `print-macros.cfg` (`PRINT_START`) | **Abort giữa `PRIME_LINES` bỏ lại nhiều hotend ở nhiệt độ in & kẹt `'starting'`:** Khi `T0` prime xong đã gọi `M104 T1 S250`, nếu `T1` báo lỗi cảm biến sợi trống hoặc `VERIFY_TOOL_DETECTED` lỗi, `CommandError` cắt ngang ngay lập tức: `T1=250 °C`, `T0=150 °C`, `heater_bed=100 °C` giữ nguyên tới khi `idle_timeout` (30 phút), `_PRINT_STATE` kẹt `'starting'`, KTC về `uninitialized`. | `test_mc06_risk_mid_prime_lines_abort_leaves_hotends_heated_and_starting_stuck` |
| **MC-07** | **P2** | `print-macros.cfg` (`PAUSE`, `_RESUME_AFTER_TOOL_CHECK`, `_RESUME_FINALIZE`) | **Chụp nhầm nhiệt standby `150 °C` khi `PAUSE` rơi vào cửa sổ chuyển nhiệt:** Nếu `PAUSE` kích hoạt lúc `extruder.target` đang là `150 °C`, `last_extruder_temp` lưu `150.0`. Sau `idle_timeout`, `RESUME` chỉ gia nhiệt lên `150 °C` rồi bị `_RESUME_FINALIZE` từ chối vì `can_extrude=False`. | `test_mc07_risk_pause_during_standby_temp_captures_150c` |
| **MC-08** | **P3** | `toolchanger-config.cfg` (`after_change_gcode`), `fans-leds.cfg` (`_SYNC_INACTIVE_LEDS`) | **Chi phí dwell đồng bộ & CAN LED tích lũy:** Mỗi lần đổi đầu chèn `4 × G4 P10 = 40 ms` dwell và `~18–21` lệnh `SET_LED` dù `dropoff_gcode` đã đặt đầu cũ về `standby`. Qua 100 lần đổi đầu: `4,000 ms` dwell và `>= 1,800` lệnh LED (1,000 lần đổi màu: `+40 s` dwell thừa). | `test_mc08_cumulative_led_sync_dwell_overhead` |
| **MC-09** | **P3** | `BoxTurtle/wgb5.cfg` (`_WGB_BTN_DISPATCH`) | **Mode B ghi nhận `DOWN` khi đang in:** `_WGB_BTN_DISPATCH` chưa kiểm tra trạng thái bận ở cạnh `DOWN`; nếu nhấn nút ở giây cuối bản in và nhả sau khi `PRINT_END` vừa chuyển về `idle` (trong `1.2–6.0 s`), `_AFC_BTN_PRESS` có thể kích hoạt `LANE_UNLOAD`. | `test_mc09_mode_b_button_down_during_print_up_after_end` |

---

## 3. Phân tích Chi tiết & Hướng Khắc phục Đề xuất (Chờ phê duyệt)

### 3.1. Nhóm P1 (Ưu tiên sửa trước khi in nhiều màu dài giờ)

1. **`MC-01` — Kiểm tra cảm biến sợi trong `after_change_gcode` khi đang in:**
   - **Nguyên nhân gốc:** Cơ chế lọc runout Mode A chỉ dựa vào cạnh xuống (`runout_gcode`). Khi mất sợi rơi vào cửa sổ 0.5 s lúc đổi đầu hoặc xảy ra trên đầu đang đậu, không có cạnh xuống mới khi đầu đó được mount lại.
   - **Hướng sửa đề xuất:** Trong `after_change_gcode` (`toolchanger-config.cfg`), khi `ps == "printing"`, kiểm tra cảm biến sợi của đúng `tool.tool_number` (hỗ trợ cả `filament_sensor_T<n>` và `<extruder>_tool_start`). Nếu cảm biến đang `enabled` và `filament_detected == False`, gọi ngay `_FILAMENT_RUNOUT_PAUSE T={tool.tool_number}` (hoặc `PAUSE`).

2. **`MC-02` — Chặn `RESUME` nguy hiểm khi crash/error xảy ra trong lúc đổi đầu (`changing` / trong dock):**
   - **Nguyên nhân gốc:** `error_gcode: _TOOL_CRASH_SAFE_PAUSE` chạy cùng một nhánh với crash giữa vùng in. Khi lỗi pickup xảy ra trong dock (`Y=0, Z=331`), `PAUSE_BASE` lưu tọa độ dock; nếu `toolchanger.tool_number` vẫn giữ số đầu đích thì `paused_tool != -1` và không buộc `CANCEL_PRINT`.
   - **Hướng sửa đề xuất:** Truyền cờ phân biệt từ `error_gcode` (ví dụ `_TOOL_CRASH_SAFE_PAUSE FROM_TOOLCHANGE=1`) hoặc kiểm tra `toolchanger.status in ["changing", "error"]` kết hợp vị trí `toolhead.position.y < params_safe_y`: đặt `paused_tool = -1` (hoặc cờ `_TOOL_RECOVERY.dock_error = 1`) để ép người vận hành kiểm tra thực địa và chỉ cho phép `CANCEL_PRINT` thay vì `RESUME` mù từ trong dock.

3. **`MC-03` — Kẹp ngưỡng dưới của `TEMPERATURE_WAIT` theo `min_extrude_temp`:**
   - **Nguyên nhân gốc:** `SET_TEMPERATURE_WITH_DEADBAND` tính `MINIMUM={s-(d/2)}` mà không kẹp với `settings[extruder].min_extrude_temp`.
   - **Hướng sửa đề xuất:** Khi `s >= min_extrude_temp`, tính `wait_min = [s - (d / 2.0), min_extrude_temp]|max` (ví dụ `S=170, D=4` → `MINIMUM=170.0 MAXIMUM=172.0`), đảm bảo sau `M109` thì `can_extrude` luôn là `True`.

### 3.2. Nhóm P2 (Cải thiện độ tin cậy khi pause/resume và startup nhiều màu)

4. **`MC-04`:** Trong `_RESUME_AFTER_TOOL_CHECK`, nếu `last_extruder_temp.restore` là `True` và `last_extruder_temp.temp >= min_extrude_temp` nhưng nhiệt độ/target hiện tại thấp hơn `last_extruder_temp.temp - 5 °C` (kể cả khi `idle_state == False`), tự động khôi phục nhiệt về `last_extruder_temp.temp` (hoặc cảnh báo & yêu cầu xác nhận).
5. **`MC-05`:** Khi `PRINT_START` lưu danh sách `used_tools` (hoặc mask 5 bit), `[idle_timeout]` / `_TOOL_CRASH_SAFE_PAUSE` tắt hết hotend, và khi `RESUME` thành công có thể tùy chọn bật lại `M104 T<k> S150` cho các đầu thuộc `used_tools` (trừ đầu active đã đặt nhiệt in) để giảm trễ gia nhiệt ở lần đổi màu kế tiếp.
6. **`MC-06`:** Trong `_PRIME_LINES_TOOL`, trước khi gọi `action_raise_error` khi cảm biến sợi trống, hạ mục tiêu nhiệt các đầu in đang nóng về `0` (hoặc đổi sang soft-abort gọi `CANCEL_PRINT` / tắt nhiệt đầu phụ) để tránh bỏ quên hotend `250 °C` trong 30 phút.
7. **`MC-07`:** Trong `PAUSE` và `_TOOL_CRASH_SAFE_PAUSE`, nếu `target < min_extrude_temp` (ví dụ `150 °C` standby), ghi cảnh báo rõ trên console rằng `last_extruder_temp` đang ở mức standby và người vận hành cần đặt lại nhiệt in trước khi `RESUME`.

### 3.3. Nhóm P3 (Tối ưu hiệu năng & vệ sinh biên)

8. **`MC-08`:** Giữ `_SYNC_INACTIVE_LEDS` cho `PRINT_START` / `_LED_RESUME_WRAPPER` / `LED_INIT`, nhưng cân nhắc bỏ gọi lặp `_SYNC_INACTIVE_LEDS` trong `after_change_gcode` vì `dropoff_gcode` đã đặt đầu vừa trả về `standby` ngay lập tức (tiết kiệm `40 ms` và `12` lệnh LED mỗi lần đổi màu).
9. **`MC-09`:** Bỏ qua cạnh `DOWN` trong `_WGB_BTN_DISPATCH` (Mode B) khi máy đang bận (`_PRINT_STATE != 'idle'` hoặc `print_stats.state not in ['standby','complete','cancelled']` hoặc `is_paused`).

---

## 4. Các Cơ chế Đã Được Giả lập Xác minh An Toàn (`VERIFIED SAFE`)

- **Vòng đời in 5 màu đầy đủ (`TOOL=2`, dùng cả `T0`–`T4`):** `PRINT_START` → `G28` → `_PRINT_START_SELECT_T0` → `CLEAN_NOZZLE` → `QGL` → Touch → Adaptive Mesh → `PRIME_LINES` (prime `T0, T1, T3, T4` về standby `150 °C`, prime `T2` cuối cùng giữ `250 °C`) → `START_CRASH_DETECTION` → 5 lần đổi đầu liên tiếp → `PRINT_END` (tắt 5 heater, 5 `T*_part_fan`, reset PA 5 extruder, nhả 5 stepper extruder, hẹn `bed_fan_off_delay=180s`).
- **Soft-Reject toàn diện khi nhấn nhầm UI lúc đang in nhiều màu:** Toàn bộ 18 lệnh bảo trì/hiệu chuẩn (`G32`, `QUAD_GANTRY_LEVEL`, `PRINT_START`, `CLEAN_NOZZLE`, `PRIME_LINES`, `TOOL_ALIGN_*`, `TOOL_BED_MESH_CALIBRATE`, `CALIBRATE_*`, `EXCLUDE_OBJECT NAME=...`, `RESET_PRINT_STATE`, `START_DRYER`, `TEST_SPEED`, `MEASURE_TOOL_HEATUP`, `_BT_KEY`) đều từ chối mềm bằng `RESPOND TYPE=error` và **giữ nguyên `toolchanger.status == "ready"`** (không gây `gcode:command_error`).
- **Lỗi dock lúc `PRINT_END`:** Kể cả khi `UNSELECT_TOOL` thất bại (`finish_error=1`), `_PRINT_FINISH_TOOL_SHUTDOWN` vẫn chạy đầy đủ cho cả 5 đầu và chuyển LED sang `error` (`_SET_LED_STATUS_ERROR`).
- **Chuỗi khôi phục crash Mode B:** `_TOOL_CRASH_SAFE_PAUSE` tắt cả 5 hotend (giữ bàn nhiệt) → `RESUME` bị chặn cho tới khi `CONFIRM_TOOL_RECOVERY` xác minh đúng đầu `T2` → `RESUME` tự gia nhiệt lại `T2` lên `250 °C`, xóa `idle_state` và tăng `resume_count`.
