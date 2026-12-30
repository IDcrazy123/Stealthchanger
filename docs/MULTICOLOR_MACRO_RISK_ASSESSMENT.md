# Báo cáo Giả lập In Nhiều Màu & Đánh giá Rủi ro Macro Người Dùng (`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`)

> **Ngày thực hiện:** 2026-12-25 (`VERIFIED` phát hiện ban đầu trên `be9bb5b` / commit `91b2e7d`; đã sửa `MC-01`–`MC-07` và khóa hồi quy trên nhánh `fix/multicolor-macro-risks`, chưa push/deploy production `voron-local`).
> **Phạm vi:** Toàn bộ macro do người dùng tự viết trong `config/` (18 file Mode A + 2 file Mode B). **Loại trừ hoàn toàn** macro từ các nguồn clone (`mainsail.cfg`, `toolchanger/readonly-configs/*`, mã nguồn upstream `AFC-Klipper-Add-On`).
> **Bộ giả lập kiểm chứng:** [`tests/test_multicolor_simulation.py`](../tests/test_multicolor_simulation.py) (`22/22 PASS`) và [`tests/check_afc_toolchange_patch.py`](../tests/check_afc_toolchange_patch.py) (`5/5 PASS` trên mã gốc `AFC.py` `790e74d`).
> **Trạng thái khắc phục:** Đã đóng **9/9 rủi ro Đợt 1 (`MC-01`–`MC-09`, `OBS-01`/`OBS-02` — đã bao gồm trong bản sản xuất Mode A `51b4edb`)** và dự phán đóng thêm **7/7 rủi ro tương tác đa màu × BoxTurtle AFC Mode B (`MCB-01`–`MCB-07`, `2026-12-26`, `VERIFIED` offline)**.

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

---

## 5. Đợt 2 (2026-12-26): Giả lập Chuyên sâu Đa màu 5 Đầu in × BoxTurtle AFC (Mode B — `MCB-01`..`MCB-07`)

Đối chiếu trực tiếp mã nguồn `AFC v1.3.0-8` (`790e74d`) với bộ giả lập mở rộng cho Mode B đã phát hiện và khắc phục trước **7 lỗi tương tác nghiêm trọng** (`2 P0`, `4 P1`, `1 P2`):

| Mã | Mức độ | Thành phần tác động | Rủi ro khi in nhiều màu + AFC | Giải pháp đã triển khai & Kiểm chứng (`VERIFIED` offline) |
|---|---|---|---|---|
| **MCB-01** | **P0** | `extras/AFC.py` (`CHANGE_TOOL`, `TOOL_UNLOAD`), `AFC.cfg` (`z_hop`) | `T0..T4` qua `CHANGE_TOOL` mặc định `restore_pos=True` + `z_hop: 5`, tự ý nâng Z và kéo đầu mới (đang `150 °C`) từ `Y=120` quay ngược XY+Z đè lên vật in / đường prime trước khi `M109` gia nhiệt. | Đặt `z_hop: 0` trong `AFC.cfg`; bổ sung patch tùy chọn [`afc-stealthchanger-toolchange.patch`](../config/scripts/patches/afc-stealthchanger-toolchange.patch) bỏ `save_pos`/`restore_pos`/Z-hop khi đổi tool vật lý (`tc_unit_obj != None`). Kiểm chứng qua `tests/check_afc_toolchange_patch.py` (`5/5 PASS`). |
| **MCB-02** | **P0** | `print-macros.cfg` (`_PRINT_START_SELECT_T0`, `PRINT_START`), `prime-lines.cfg` (`_PRIME_LINES_TOOL`) | `AFC.cmd_CHANGE_TOOL` bắt mọi lỗi nội bộ, bật `AFC.error_state=True`, gọi `PAUSE` rồi trả về bình thường; nhưng lúc `_PRINT_STATE='starting'`, `PAUSE` lại từ chối mềm → máy tiếp tục prime và in hàng giờ với `AFC.error_state=True`. | Tách helper hậu-swap `_PRINT_START_VERIFY_AFC_STATE` và `_PRIME_LINES_VERIFY_AFTER_SWAP` (+ helper abort riêng để không vướng Jinja2 render-time): tắt ngay 5 hotend bằng `SET_HEATER_TEMPERATURE`, `CLEAR_PAUSE`, `RESET_FAILURE`, đưa `_PRINT_STATE='idle'` và hủy startup. (`test_mcb02`) |
| **MCB-03** | **P1** | `print-macros.cfg` (`PRINT_START`) | Chỉ kiểm tra công tắc EBB `tool_start` mà không kiểm `AFC_stepper lane{n}` & `AFC_extruder.lane_loaded`: nếu mẩu sợi gãy kẹt ở EBB hoặc `lane_loaded=None`, tới `PRIME_LINES` AFC chạy `load_sequence` đùn nhồi `900+72 mm` sợi vào hotend đã đầy. | Đầu `PRINT_START` (khi không bật `AFC.bypass_state`), kiểm tra bắt buộc mọi tool có đùn (`print_temps` và `T0` khi `purge_t0`) phải có `prep=True`, `load=True`, `tool_loaded=True`, `status != 'Error'` và `lane_loaded == 'lane' ~ tn`. (`test_mcb03`) |
| **MCB-04** | **P1** | `extras/AFC.py` (`cmd_AFC_M104`/`M109`), `print-macros.cfg`, `prime-lines.cfg`, `AFC.cfg` | AFC chiếm quyền `M104`/`M109`: bỏ rơi lệnh tắt nhiệt `M104 T{n} S0` khi chưa map; đun nhầm `T0` trên dock khi gọi `M109 S>0` lúc shuttle rỗng; `temp_wait_tolerance` (`5 °C`) không kẹp sàn `min_extrude_temp` (`170 °C`) gây đùn lạnh reset KTC. | Thêm `SET_HEATER_TEMPERATURE HEATER=... TARGET=0` trực tiếp ở mọi nhánh tắt nhiệt, thêm `TEMPERATURE_WAIT MINIMUM={min_ext}` ở Mode B, hạ `temp_wait_tolerance: 2.0`, và vá `cmd_AFC_M109` trong `afc-stealthchanger-toolchange.patch`. (`test_mcb04` + `check_afc_toolchange_patch.py`) |
| **MCB-05** | **P1** | `print-macros.cfg` (`_PRINT_FINISH_DOCK_AND_PARK`, `_AFC_FINISH_CLEANUP`), `AFC_Hardware.cfg` | `PRINT_END` gọi `UNSELECT_TOOL` thẳng làm motor `AFC_stepper` giữ dòng, `AFC_buffer` & `SYNC_EXTRUDER_MOTION` không ngắt, Spoolman ghim cuộn cũ; `CANCEL_PRINT` sau lỗi AFC không xóa `AFC.error_state` làm khóa nút BoxTurtle và lần in kế tiếp. | Khai báo `custom_unselect: UNSELECT_TOOL RESTORE_AXIS=` cho 5 `[AFC_extruder]` và gọi `AFC_UNSELECT_TOOL` khi kết thúc ở Mode B; bổ sung `_AFC_FINISH_CLEANUP` gọi `RESET_FAILURE` (0 chuyển động) khi dọn dẹp kết thúc/hủy in. (`test_mcb05`) |
| **MCB-06** | **P2** | `print-macros.cfg` (`_RESUME_AFTER_TOOL_CHECK`) | Khi in nhiệt thấp (`171–174 °C`) mà nhiệt tụt xuống `168–169.5 °C` (`can_extrude=False` nhưng độ tụt `< 5 °C`), `temp_dropped` bằng `False` khiến `RESUME` từ chối thay vì tự gia nhiệt lại (ảnh hưởng cả Mode A & B). | Mở rộng điều kiện `temp_dropped` bao gồm `not printer[extruder].can_extrude or cur_target < min_ext_temp`. (`test_mcb06` xác minh PASS cả Mode A và Mode B) |
| **MCB-07** | **P1** | `toolchanger-config.cfg` (`after_change_gcode`, `_AFC_DEFERRED_RUNOUT`) | Trong Mode B, `after_change_gcode` chạy bên trong `SELECT_TOOL` khi `AFC.in_toolchange=True`; gọi `PAUSE` lúc đó bị patch `KI-012` đẩy sang `_TOOL_CRASH_SAFE_PAUSE` (tắt 5 hotend, khóa `_TOOL_RECOVERY=1` không park). | Hoãn báo hết sợi qua `_AFC_DEFERRED_RUNOUT` + `_AFC_POST_SWAP_RUNOUT_CHECK` (`0.01 s`) và xả đồng bộ đầu `SET_TEMPERATURE_WITH_DEADBAND` ngay khi `AFC.current_state == 'Idle'` để chạy `PAUSE` chuẩn tại `(180, 120, Z>=30)`. (`test_mcb07`) |
