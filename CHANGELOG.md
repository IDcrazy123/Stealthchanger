# CHANGELOG

Mọi thay đổi quan trọng của dự án StealthChanger được ghi nhận tại đây theo định dạng [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### 2026-12-25 — Đo lặp 5 lần độ lệch Z sơ bộ có `CARTOGRAPHER_TOUCH_HOME` (Đợt 3) & so sánh 13 lần đo

- Chạy 5 vòng `QUAD_GANTRY_LEVEL` → `M104 T0 S145` → `CARTOGRAPHER_TOUCH_HOME` → `G0 Z15` → `CALIBRATE_ALL_Z_OFFSETS` (Touch Z adjust `+0.086/+0.090/+0.089/+0.081/+0.091 mm`, spread `0.010 mm`):
  - `T1`: `-0.3513 / -0.3574 / -0.3536 / -0.3630 / -0.3679` (TB `-0.3586`, spread `0.0166 mm`, Δ vs `SAVE_CONFIG` `-0.0269 mm`)
  - `T2`: `-0.2165 / -0.2298 / -0.2040 / -0.2314 / -0.2331` (TB `-0.2230`, spread `0.0291 mm`, Δ vs `SAVE_CONFIG` `+0.0002 mm`)
  - `T3`: `-0.3361 / -0.3450 / -0.3500 / -0.3506 / -0.3519` (TB `-0.3467`, spread `0.0158 mm`, Δ vs `SAVE_CONFIG` `-0.0422 mm`)
  - `T4`: `-0.1173 / -0.1018 / -0.1152 / -0.1106 / -0.0975` (TB `-0.1085`, spread `0.0198 mm`, Δ vs `SAVE_CONFIG` `+0.0495 mm`)
- So với 8 lần đo trước (không Touch Home), thêm `CARTOGRAPHER_TOUCH_HOME` giảm spread gần 2 lần trên `T1`/`T3`/`T4` xuống `0.016–0.020 mm` và triệt tiêu cú nhảy đồng pha trên `T0`.
- Theo phê duyệt của người vận hành, đã backup `/home/voron/printer_data/config/printer.cfg` (`printer.cfg.pre-zoffset-20261225-2207`), cập nhật 4 giá trị `gcode_z_offset` trung bình Đợt 3 (`T1=-0.3586`, `T2=-0.2230`, `T3=-0.3467`, `T4=-0.1085`) vào `SAVE_CONFIG` trên `voron-local`, restart Klipper và cập nhật bảng tham chiếu tại `docs/TOOLCHANGER.md`.

### 2026-12-25 — Đo lặp 5 lần độ lệch Z sơ bộ `T0`–`T4` (Đợt 2, PF2 + QGL trước mỗi lần)

- Chạy 5 vòng `QUAD_GANTRY_LEVEL` → `CALIBRATE_ALL_Z_OFFSETS` (lần 1 có `G28`; QGL hội tụ `0.002058 / 0.005325 / 0.007268 / 0.002597 / 0.004743 mm`):
  - `T1`: `-0.3661 / -0.3633 / -0.3691 / -0.3932 / -0.3705` (TB `-0.3724`, spread `0.0299 mm`, Δ vs `SAVE_CONFIG` `-0.0407 mm`)
  - `T2`: `-0.2501 / -0.2313 / -0.2375 / -0.2544 / -0.2297` (TB `-0.2406`, spread `0.0247 mm`, Δ vs `SAVE_CONFIG` `-0.0174 mm`)
  - `T3`: `-0.3661 / -0.3521 / -0.3587 / -0.3792 / -0.3517` (TB `-0.3616`, spread `0.0275 mm`, Δ vs `SAVE_CONFIG` `-0.0570 mm`)
  - `T4`: `-0.1433 / -0.1177 / -0.1235 / -0.1468 / -0.1197` (TB `-0.1302`, spread `0.0291 mm`, Δ vs `SAVE_CONFIG` `+0.0278 mm`)
- Phát hiện độ dịch chuyển đồng pha (common-mode shift) tập trung ở mốc `T0` (`~0.085 mm` giữa Đợt 1 và Đợt 2, `~0.022 mm` ở riêng Lần 4/5) trong khi chênh lệch tương đối giữa `T1`–`T4` với nhau rất ổn định (`T2−T1` chỉ lệch `0.006 mm` giữa 2 đợt). Chưa sửa `SAVE_CONFIG`.

### 2026-12-25 — Đo lặp 3 lần độ lệch Z sơ bộ `T0`–`T4` (PF2 + QGL trước mỗi lần, không sửa `SAVE_CONFIG`)

- Thực hiện 3 vòng đo tiêu chuẩn qua console Moonraker (`G28` + `QUAD_GANTRY_LEVEL` + `CALIBRATE_ALL_Z_OFFSETS`, không dùng Python):
  - `T1`: `-0.2722 / -0.2856 / -0.2872` (TB `-0.2817`, spread `0.0150 mm`, Δ vs `SAVE_CONFIG` `+0.0501 mm`)
  - `T2`: `-0.1698 / -0.1532 / -0.1448` (TB `-0.1559`, spread `0.0250 mm`, Δ vs `SAVE_CONFIG` `+0.0673 mm`)
  - `T3`: `-0.2870 / -0.2804 / -0.2872` (TB `-0.2849`, spread `0.0068 mm`, Δ vs `SAVE_CONFIG` `+0.0197 mm`)
  - `T4`: `-0.0806 / -0.0476 / -0.0536` (TB `-0.0606`, spread `0.0330 mm`, Δ vs `SAVE_CONFIG` `+0.0974 mm`)
- Độ lặp lại ổn định giữa R2–R3 đạt `0.0016–0.0084 mm` trên cả 4 đầu. Chưa ghi `SAVE_CONFIG`; chờ first-layer test kiểm chứng.

### 2026-12-25 — Tối ưu ổn định hậu giám sát 2 bản in thật (`OBS-01`, `OBS-02`, `MC-08`, `MC-09`) (`fix/live-print-stability`)

- **OBS-01 (`config/toolchanger/toolchanger-config.cfg`):** `SET_TEMPERATURE_WITH_DEADBAND` vẫn luôn cập nhật `SET_HEATER_TEMPERATURE`, nhưng bỏ qua `TEMPERATURE_WAIT` lặp khi nhiệt độ hiện tại đã nằm trong `[wait_min, wait_max]` (giảm đứng chờ/ooze trên wipe tower khi OrcaSlicer hoặc `_PRIME_LINES_TOOL` gọi `M109` ngay sau `T<n>`).
- **OBS-02 & MC-08 (`config/toolchanger/toolchanger-config.cfg`):** Dời `START_CRASH_DETECTION` và kiểm tra cảm biến sợi `MC-01` xuống cuối `after_change_gcode` sau `SET_INPUT_SHAPER` (tránh bật watchdog sớm ~4 s khi đầu in đang rời dock); bỏ `_SYNC_INACTIVE_LEDS` dư thừa khỏi `after_change_gcode` (tiết kiệm `40 ms` dwell và 12 lệnh CAN LED mỗi lần đổi màu vì `dropoff_gcode` đã chuyển đầu cũ sang `standby`).
- **MC-09 (`config/Printer-Setup/BoxTurtle/wgb5.cfg`):** `_WGB_BTN_DISPATCH` (Mode B) bỏ qua cạnh `DOWN` khi máy đang bận/in/pause.
- **Display fix (`config/Printer-Setup/print-macros.cfg`):** Sửa `M117 Stopped; inspect tool` → `M117 Stopped - inspect tool` trong `_PRINT_END_FINALIZE` để tránh bị bộ phân tích comment `;` của Klipper cắt chữ.
- Bổ sung 2 test mới + cập nhật 2 test tại `tests/test_multicolor_simulation.py` (`validate_repo.py` 5/5 PASS, `unittest` 75/75 PASS, GitHub Actions CI run `51789559079` PASS). Đã merge `main` (`45201e5`), chạy `VORON_DEPLOY_DRY_RUN=1` và triển khai Mode A lên `voron-local` (backup `config-install-20261225-200650-XNfsRQ`, Klipper `ready`, `0 warnings`, `AFC_LOADED: False`).

### 2026-12-25 — Giám sát chỉ đọc 2 bản in test 2 màu liên tiếp (`Dia_ABS_2m37s.gcode` `T1`+`T2` & `Dia_PETG_2m31s.gcode` `T3`+`T4`) trên `voron-local` (`2d6ba3f`)

- Theo dõi trọn vẹn 2 bản in liên tiếp phủ đủ cả 5 đầu `T0`–`T4` sau khi triển khai `57bb876` (`MC-01`–`MC-07`):
  1. `Dia_ABS_2m37s.gcode` (`T1`+`T2` ABS `260→250 °C`, bàn `105 °C`, `T0` purge PETG `235 °C`, `Heat soak 90s`).
  2. `Dia_PETG_2m31s.gcode` (`T3`+`T4` PETG `240→235 °C`, bàn `80 °C`, `T0` purge PETG `240 °C`, `Heat soak skipped` do bàn ấm `bed rise=3.3 °C`).
- Xác minh thực tế: **`0` lỗi / `0` cảnh báo Klipper** (không cần sửa `.cfg`), `can0` đạt `1,293,150 RX / 355,109 TX` với `0` errors/dropped/retries trên cả 9 MCU (`EBB0`–`EBB4`, `cartographer`, `wgb1`–`wgb2`), QGL 2 retry (`0.00686 mm` / `0.006122 mm`), Touch Home đạt ngay lần đầu (`-0.063 mm` / `-0.048 mm`), `PRINT_END` dock đầu in & park shuttle rỗng an toàn, reset PA `0.0` cho cả 5 extruder và xóa `used_tools`.
- Ghi nhận các điểm theo dõi cho bản in ABS dài giờ: `M109` lặp từ OrcaSlicer sau `T<n>`, `cartographer_coil` đạt `56.7 °C` sau 13 phút bàn `105 °C`, và `START_CRASH_DETECTION` bật ~4 s trước khi `Selected tool` kết thúc.

### 2026-12-25 — Sửa rủi ro in nhiều màu P1 (`MC-01`–`MC-03`) & P2 (`MC-04`–`MC-07`) (`fix/multicolor-macro-risks`)

- **MC-01 (`config/toolchanger/toolchanger-config.cfg`):** `after_change_gcode` kiểm tra cảm biến sợi (Mode A & Mode B) của đầu vừa mount khi `_PRINT_STATE == "printing"` và gọi `_FILAMENT_RUNOUT_PAUSE` ngay nếu cảm biến trống, chặn in không khí âm thầm sau cửa sổ debounce đổi đầu hoặc đứt sợi trên dock.
- **MC-02 (`config/toolchanger/toolchanger-config.cfg`, `config/Printer-Setup/tool-crash.cfg`, `config/Printer-Setup/print-macros.cfg`):** `error_gcode` truyền `FROM_TOOLCHANGE=1` vào `_TOOL_CRASH_SAFE_PAUSE`; khi lỗi xảy ra trong lúc đổi đầu (`FROM_TOOLCHANGE=1` hoặc `status == "changing"`), `_PRINT_PAUSED UNKNOWN_TOOL=1` đặt `paused_tool = -1` để chặn `RESUME` từ tọa độ dock và yêu cầu `CANCEL_PRINT`.
- **MC-03 (`config/toolchanger/toolchanger-config.cfg`):** `SET_TEMPERATURE_WITH_DEADBAND` kẹp ngưỡng dưới `wait_min >= min_extrude_temp` khi mục tiêu `>= min_extrude_temp`, ngăn lỗi `Extrude below minimum temp` ở ngưỡng `170–171 °C`.
- **MC-04 (`config/Printer-Setup/print-macros.cfg`):** `_RESUME_AFTER_TOOL_CHECK` tự động khôi phục `last_extruder_temp` nếu nhiệt/mục tiêu hiện tại tụt > 5 °C dưới nhiệt đã lưu trong `PAUSE` không qua `idle_timeout`.
- **MC-05 (`config/Printer-Setup/print-macros.cfg`):** `_PRINT_STATE` lưu danh sách `used_tools`; khi resume sau `idle_timeout` hoặc `tool_crash`, `_RESUME_AFTER_TOOL_CHECK` tự bật lại `M104` standby (`150 °C`) cho các đầu đậu tham gia bản in.
- **MC-06 (`config/Printer-Setup/prime-lines.cfg`):** `_PRIME_LINES_TOOL` tắt toàn bộ tool hotend (`M104 T* S0`) và trả `_PRINT_STATE='idle'` trước khi gọi `_PRIME_LINES_ABORT` khi phát hiện cảm biến sợi trống.
- **MC-07 (`config/Printer-Setup/print-macros.cfg`, `config/Printer-Setup/tool-crash.cfg`):** `PAUSE` / `_TOOL_CRASH_SAFE_PAUSE` cảnh báo rõ khi target chụp < `min_extrude_temp`; `_RESUME_AFTER_TOOL_CHECK` từ chối sớm mà không chạy `M109` vô ích.
- Cập nhật assertion khóa hồi quy tại `tests/test_multicolor_simulation.py`, `tests/test_macro_audit_round2.py` và `tests/test_macro_audit_batch2_3.py` (`validate_repo.py` 5/5 PASS, `unittest` 73/73 PASS, GitHub Actions CI run `51759618281` PASS). Đã merge `main` (`57bb876`), chạy `VORON_DEPLOY_DRY_RUN=1` và triển khai Mode A lên `voron-local` (backup `config-install-20261225-161719-WpGans`, Klipper `ready`, `0 warnings`, `AFC_LOADED: False`).

### 2026-12-25 — Giả lập trạng thái in nhiều màu & Đánh giá rủi ro macro người dùng (chỉ kiểm thử/tài liệu)

- Bổ sung bộ giả lập trạng thái in 5 màu (stateful Klipper/KTC-Easy Jinja2) tại `tests/test_multicolor_simulation.py` (`13/13 PASS`), chỉ nạp các file `.cfg` do người dùng viết (loại trừ hoàn toàn macro từ các nguồn clone upstream).
- Lập báo cáo đánh giá rủi ro tại [`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`](docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md) tổng hợp 9 rủi ro đã tái hiện (`MC-01`–`MC-09`: 3 P1, 4 P2, 2 P3) cùng các bất biến đã xác minh an toàn khi in nhiều màu (Mode A & Mode B).
- Không chỉnh sửa `config/*.cfg` và không tác động production (`voron-local` giữ nguyên `be9bb5b`, Mode A, `standby`).

### 2026-12-24 — Cảm biến nhiệt độ `WGB1_MCU`/`WGB2_MCU` & chuẩn hóa tiếng Anh (`7b6c752`)

- Xác minh `wgb1`/`wgb2` (`stm32f446xx`) hỗ trợ `temperature_mcu` trong Klipper `v0.14.0-17`; bổ sung `[temperature_sensor WGB1_MCU]` và `[temperature_sensor WGB2_MCU]` vào `config/Printer-Setup/BoxTurtle/wgb5.cfg`.
- Chuyển toàn bộ `README.md` và các thông báo còn sót trong `config/Printer-Setup/extras/tool-temp-bench.cfg` sang tiếng Anh (giữ đồng nhất tiếng Anh trên cả GitHub và CM4).
- Đã push `7b6c752` lên `origin/main`, triển khai lên `voron-local` (backup `config-install-20261224-212954-W9IM3F`), restart Klipper và xác minh: `state: ready`, `0 warnings`, `WGB1_MCU = 38.83 °C`, `WGB2_MCU = 35.08 °C`.

### 2026-12-24 — Sửa 2 điểm P2 cuối Vòng 3 (`MA-47`, `MA-49`)

- **MA-47 (`config/Printer-Setup/print-macros.cfg`):** Soft-reject `PAUSE` thủ công khi `_PRINT_STATE == "starting"` và hướng dẫn dùng `CANCEL_PRINT` để tránh hỏng chuỗi `PRINT_START`.
- **MA-49 (`config/Printer-Setup/print-macros.cfg`):** Dời `SET_GCODE_VARIABLE MACRO=RESUME VARIABLE=idle_state VALUE=False` từ `_RESUME_AFTER_TOOL_CHECK` sang sau `RESUME_BASE` trong `_RESUME_FINALIZE` thống nhất cho cả Mode A và Mode B.
- Bổ sung 2 unit test trong `tests/test_macro_audit_round2.py` (`validate_repo.py` 5/5 PASS, `unittest` 60/60 PASS). Đã push `614eb88` lên `origin/main` và triển khai lên `voron-local` (backup `config-install-20261224-205544-Qc6O9c`, Klipper `ready`, `0 warnings`, `MA47_LOADED: True`, `MA49_LOADED: True`).

### 2026-12-24 — Merge `main` (`1d76333`) & Triển khai Mode A lên `voron-local`

- Xác minh GitHub Actions CI run `51597038856` PASS 100%, fast-forward `main` đến `1d76333` và đồng bộ `~/Stealthchanger` trên `voron-local`.
- Triển khai cấu hình Mode A (toàn bộ Macro Audit Đợt 1–4) qua `install.sh` sau `VORON_DEPLOY_DRY_RUN=1` (backup tại `/home/voron/printer_data/config_backups/config-install-20261224-204609-Ilcd3P`), restart Klipper và xác minh `state: ready`, `0 warnings`, 5 sensor legacy Mode A hoạt động, AFC không nạp.

### 2026-12-24 — Sửa lỗi Macro Vòng 2 / Đợt 4 (`fix/macro-audit-batch-2-3`)

- **MA-35 & MA-36 (`config/Printer-Setup/prime-lines.cfg`):** Sửa regression P1 từ `c994d7f`: `_PRIME_LINES_TOOL` gọi `action_raise_error` thay vì âm thầm bỏ qua khi cảm biến báo hết sợi (tránh vào lớp 1 bằng sai tool/đầu nguội), đồng thời bổ sung `VERIFY_TOOL_DETECTED T={t}` ngay sau `T{t}`.
- **MA-32 & MA-11 (`config/Printer-Setup/tool-crash.cfg`):** Khi `tool_crash` kích hoạt `_TOOL_CRASH_SAFE_PAUSE`, lập tức tắt nhiệt toàn bộ tool hotend (giữ nguyên bàn nhiệt để có thể resume) và đặt `RESUME.idle_state = True` để `RESUME` tự gia nhiệt lại an toàn; bỏ `_CLIENT_RETRACT` khi crash xảy ra trong `PRINT_START` (`starting`) hoặc khi đầu phun chưa đủ nhiệt.
- **MA-26, MA-27, MA-28, MA-29, MA-30, MA-31 (`config/Printer-Setup/print-macros.cfg`):** Xóa `SET_PRESSURE_ADVANCE ADVANCE=0` trần trong `PRINT_END` và `_CUSTOM_CANCEL_CLEANUP` (để `_PRINT_FINISH_TOOL_SHUTDOWN` reset an toàn theo từng `EXTRUDER=`); thêm `INITIALIZE_TOOLCHANGER` + `_REQUIRE_TOOL_STATE` trước `G28` trong `G32`; tách thông báo `CANCEL_PRINT` rõ ràng khi `paused_tool == -1` trong `_CONFIRM_TOOL_RECOVERY_VERIFY`; yêu cầu `_PRINT_STATE == "printing"` trong `_FILAMENT_RUNOUT_HANDLE`; chặn `PRINT_START` khi KTC đang `initializing`/`changing`; đồng bộ guard `is defined` cho `_TOOL_RECOVERY`.
- **MA-44 (`config/Printer-Setup/extras/tool-temp-bench.cfg`):** Tách biến `abort_requested` và dời `is_running = 1` vào `_TOOL_HEATUP_START_TIMER` để lỗi trong `TEMPERATURE_WAIT` không làm kẹt khóa `is_running = 1`.
- **MA-24, MA-25, MA-37, MA-39, MA-45, MA-46 (`toolchanger-config.cfg`, `calibration-probe.cfg`, `fans-leds.cfg`, `filament-dryer.cfg`, `test-speed.cfg`):** Giữ `_TOOL_RECOVERY` trong `after_change_gcode` khi không ở `idle`; chặn `calibrating` ở `TOOL_ALIGN_*`/`TOOL_BED_MESH_CALIBRATE`; gỡ `START_CRASH_DETECTION` khỏi `[axiscope] finish_gcode`; chuẩn hóa `|lower` ở `_RESUME_LED_SYNC`; khôi phục LED active tool sau `STOP_DRYER`; kiểm tra KTC + `VERIFY_TOOL_DETECTED` trong `TEST_SPEED`/`TEST_Z_SPEED`.
- Thêm 12 unit test Jinja2 tại `tests/test_macro_audit_round2.py` và cập nhật `tests/test_macro_audit_batch2_3.py` (`validate_repo.py` 5/5 PASS, `unittest` 58/58 PASS). Chưa push và chưa deploy lên `voron-local`.

### 2026-12-24 — Hậu kiểm toàn diện 9 nhóm Macro Vòng 2 (`fix/macro-audit-batch-2-3`, chỉ đọc)

- Bổ sung mục **Vòng 2** vào [`docs/MACRO_AUDIT_2026-12-24.md`](docs/MACRO_AUDIT_2026-12-24.md) đánh giá độc lập toàn bộ 9 nhóm macro trên commit `2da650c` (sau các bản vá Đợt 1–3), tổng hợp thêm 23 điểm rủi ro (`MA-24`–`MA-46`: 6 P1, 14 P2, 3 P3) theo nguyên tắc tổng hợp lỗi trước, sửa sau.
- Phát hiện **regression P1 (`MA-35`)** trong `config/Printer-Setup/prime-lines.cfg` từ commit `c994d7f` (`_PRIME_LINES_TOOL` âm thầm skip `INITIAL_TOOL` khi cảm biến báo hết sợi) và **lỗ hổng an toàn nhiệt P1 (`MA-32`)** trong `config/Printer-Setup/tool-crash.cfg` (`_TOOL_CRASH_SAFE_PAUSE` không tắt hotend khi rơi đầu in, sai lệch với `docs/MACROS.md`).
- Cập nhật `docs/PROJECT_STATE.md`. Chưa sửa file `.cfg` và chưa tác động production (`voron-local` đang in `Boxturtle_ABS_1h42m.gcode`).

### 2026-12-24 — Tổng duyệt & Đánh giá rủi ro trước khi Push (`fix/macro-audit-batch-2-3`)

- Đối chiếu toàn bộ 13 commit (34 tệp) vượt trước `origin/main`, kiểm tra tương thích Python `3.11.2` / Jinja2 `2.11.3` và xác minh trực tiếp mux command `SET_PRESSURE_ADVANCE EXTRUDER=...` trên Klipper `v0.14.0-17` của `voron-local` (chỉ đọc).
- Kết quả: `validate_repo.py` 5/5 PASS, `unittest` 46/46 PASS, 0 lỗi rò rỉ secret/CAN UUID, không thay đổi tọa độ/pin/giới hạn nhiệt. Sẵn sàng push nhánh `fix/macro-audit-batch-2-3` lên GitHub để chạy CI (chờ phê duyệt trước khi push/merge vào `main`).

### 2026-12-24 — Sửa lỗi Macro Đợt 2 & 3 (`fix/macro-audit-batch-2-3`)

- **MA-04 (`config/Printer-Setup/print-macros.cfg`):** Thêm `CONFIRM_TOOL_RECOVERY` + `_CONFIRM_TOOL_RECOVERY_VERIFY` giúp người vận hành khởi tạo lại KTC và xác nhận đúng đầu in sau sự cố `tool_crash` ở Mode B (giải quyết deadlock trước `RESUME` mà vẫn giữ nguyên bảo vệ `KI-012`).
- **MA-19 (`config/Printer-Setup/BoxTurtle/wgb5.cfg`):** Bổ sung cơ chế giữ nút 1.2–6.0 giây (`afc_down`) trong `_WGB_BTN_DISPATCH` cho Mode B trước khi gọi `_AFC_BTN_PRESS`, chống xả sợi nhầm khi chạm nhẹ nút DIP.
- **MA-02 (`config/toolchanger/toolchanger-config.cfg`):** Chặn mềm `M109` không có `T` khi không có extruder active và chỉ truyền `S=` (bỏ `D=`) khi fallback về `M109.9999`.
- **MA-15 (`config/Printer-Setup/prime-lines.cfg`):** Kiểm tra cảm biến sợi nhựa (dual-sensor Mode A/B) trong `_PRIME_LINES_TOOL` trước khi gia nhiệt và đùn prime.
- **MA-17 (`config/Printer-Setup/fans-leds.cfg`):** Bổ sung cảnh báo trong `BED_FAN_OFF`/`BED_FAN_ON` khi sấy nhựa hoặc in đang chạy.
- **MA-20 (`config/Printer-Setup/BoxTurtle/bt-controls.cfg`, `config/Printer-Setup/AFC/AFC_Hardware.cfg`):** Thêm `description:` và lọc dội tiếp điểm `< 50 ms` cho `_BT_KEY`; thêm guard `"AFC" in printer` cho `BT_AFC_STATUS`.
- **MA-21 (`config/Printer-Setup/extras/tool-temp-bench.cfg`):** Đưa lệnh đặt `_TOOL_HEATUP_VARS.is_running = 1` xuống sau bước park đầu in để tránh kẹt khóa khi park lỗi.
- **MA-22 (`config/Printer-Setup/extras/test-speed.cfg`):** Mặc định `Y_MIN >= 120 mm` (`params_safe_y`) trên StealthChanger trong `TEST_SPEED` và in sẵn lệnh khôi phục `SET_VELOCITY_LIMIT` khi bắt đầu `TEST_SPEED`/`TEST_Z_SPEED`.
- **MA-23 (`config/Printer-Setup/extras/filament-dryer.cfg`):** Đổi LED sấy sang màu cam sau khi `M140` và `SET_FAN_SPEED` chạy xong.
- Thêm 9 unit test Jinja2 tại `tests/test_macro_audit_batch2_3.py` (`validate_repo.py` 5/5 PASS, `unittest` 46/46 PASS). Chưa push và chưa deploy lên Pi.

### 2026-12-24 — Sửa lỗi Macro Đợt 1 (`fix/macro-audit-batch-1`)

- **MA-01 (`config/toolchanger/toolchanger-config.cfg`):** Không tự xóa `_TOOL_RECOVERY.required` trong `after_change_gcode` khi máy đang ở trạng thái `paused`; giữ khóa recovery cho tới khi `RESUME` hoặc `CANCEL_PRINT` xác minh.
- **MA-05 (`config/Printer-Setup/print-macros.cfg`, `config/Printer-Setup/fans-leds.cfg`):** Chuyển kiểm tra từ chối trong `_PRINT_FINISH_DOCK_AND_PARK` và `_PRINT_FINISH_PARK` sang soft-abort kèm cờ `_PRINT_STATE.finish_error`, bổ sung `_PRINT_END_FINALIZE` và cập nhật `_CANCEL_LED_FINALIZE` để đảm bảo `_PRINT_FINISH_TOOL_SHUTDOWN`, `bed_fan_off_delay`, `CLEAR_PAUSE` và LED lỗi luôn được thực thi khi dock thất bại.
- **MA-06 (`config/Printer-Setup/print-macros.cfg`):** Bổ sung macro công khai `RESET_PRINT_STATE` (chỉ chạy khi không in/pause) để thoát trạng thái kẹt `'starting'`/`'calibrating'` và cập nhật thông báo hướng dẫn trong `PRINT_START` / `_REQUIRE_MOTION_PREPARATION`.
- **MA-07 (`config/Printer-Setup/print-macros.cfg`):** Mở rộng guard kiểm tra `homed_axes`, `tool_number < 0`, và `detected_tool_number != tool_number` trong `PAUSE` cho cả Mode A và Mode B.
- **MA-08 (`config/Printer-Setup/print-macros.cfg`):** Tắt trực tiếp toàn bộ `fan_generic T*_part_fan` trong `CANCEL_PRINT` (chỉ gọi `M106 S0` nếu có `[fan]`) và reset `SET_PRESSURE_ADVANCE EXTRUDER=... ADVANCE=0` cho tất cả 5 đầu in trong `_PRINT_FINISH_TOOL_SHUTDOWN`.
- **MA-16 (`config/Printer-Setup/calibration-probe.cfg`):** Tự động phục hồi trạng thái `'calibrating'` cũ bị kẹt khi gọi lại `CALIBRATE_Z_OFFSETS` lúc máy đang rảnh (`standby`/`complete`/`cancelled`/`error`), vẫn giữ khóa khi đang pause hoặc đổi tool.
- Thêm bộ 13 unit test Jinja2 tại `tests/test_macro_audit_batch1.py` (`validate_repo.py` 5/5 PASS, `unittest` 37/37 PASS). Chưa push và chưa deploy lên Pi.

### 2026-12-24 — Kiểm toán toàn diện 9 nhóm Macro người dùng (`docs/macro-audit-20261224`)

- Thêm báo cáo kiểm toán chi tiết từng phần [`docs/MACRO_AUDIT_2026-12-24.md`](docs/MACRO_AUDIT_2026-12-24.md) đánh giá toàn bộ macro G-code/Jinja2 tự viết (`toolchanger-config.cfg`, `print-macros.cfg`, `tool-crash.cfg`, `nozzle-clean.cfg`, `prime-lines.cfg`, `calibration-probe.cfg`, `fans-leds.cfg`, `BoxTurtle/*`, `AFC/*`, `extras/*`) với 23 phát hiện phân loại P1–P3 theo nguyên tắc tổng hợp lỗi trước, sửa sau.
- Cập nhật `docs/INDEX.md` và `docs/PROJECT_STATE.md`. Chưa sửa file `.cfg` và chưa tác động production.

### 2026-12-24 — Phục hồi KI-015 (local 0cecd5c)

- Thêm SQLite tùy chọn cho Moonraker guard. Khôi phục hàng đợi, tách PUT bị gián đoạn để đối soát và chặn gửi khi ghi đĩa lỗi.
- Thêm lab HTTP loopback, SQLite tạm và tiến trình con thoát đột ngột. CI chạy thêm 9 bài kiểm tra. Chưa deploy.

### 2026-12-24 — KI-015 (local a71fc25)

- Thêm patch Moonraker tùy chọn đối chiếu tool, lane và ID cuộn, tách lượng chưa xác định, tránh gửi lặp PUT khi mất phản hồi và bỏ qua GET 404 cũ khi đã đổi cuộn.
- Mở rộng mô phỏng 80 ca đổi tool, nối lại Klipper, dữ liệu lane thiếu, mất RPC, 404/503/599 và đối soát mm. Chưa deploy.

### 2026-12-24 — AFC và Spoolman (local 06eee7a)

- KI-014 bổ sung patch cho AFC 790e74d, tránh tính lại phần rút sợi khi chọn lại cùng cuộn và xử lý ID lỗi trong set_active_spool. Mode A giữ nguyên.
- Thêm tests/check_print_scenarios.py và bước CI kiểm tra runout, bypass, chuyển cuộn và báo tiêu hao. KI-015 ghi nhận nguy cơ sai cuộn khi RPC lỗi hoặc sự kiện lệch thứ tự.

### 2026-12-23

- KI-012, sửa local cho AFC 790e74d. Giao lưu và khôi phục vị trí cho Klipper, chỉ xóa lỗi AFC sau xác nhận RESUME_BASE. Bổ sung kiểm thử Jinja và đối chiếu handler upstream trước/sau vá. Chưa deploy.

- Quan sát Mode A khi in T4. Ghi nhận rủi ro khôi phục vị trí sau khi từ chối RESUME trong AFC 790e74d (KI-012). Bổ sung kiểm tra trạng thái chuyển động và KTC cho PREP tự động và nút nhả Mode B, thêm kiểm thử (KI-013). Chưa deploy.

- Thêm GitHub Actions CI cho push và pull request. Tách hai job kiểm tra cấu hình và chạy toàn bộ unittest trên Python 3.11. Ghim phiên bản dependency trong tests/requirements.txt.

- Đóng KI-010 và KI-011. Dừng và tắt tự khởi động riêng voron-spool.service, giữ Spoolman hoạt động. Không phát sinh thêm 404 định kỳ trong cửa sổ kiểm tra. Đồng bộ main và checkout Pi qua c53b3e6, giữ nguyên Mode A.

- Tổng duyệt chỉ đọc, cập nhật manifest, roadmap và hồ sơ bàn giao. Ghi nhận bridge KTC lặp 404 (KI-010) và nguồn deploy cũ (KI-011). Validator kiểm tra cây include để từ chối profile BoxTurtle thiếu hoặc trộn A/B.

- Đã triển khai ba file từ 749c1f1 và nạp bản sửa RESUME bằng một Klipper RESTART khi máy nguội, giữ Mode A. Kiểm tra runtime đạt, chưa thử pause/resume thực tế.

- AFC Mode B (local) kiểm soát PREP, PRINT_START và nút nhả, bật runout khi bypass, thêm BT_AFC_STATUS và kiểm thử hai phiên bản Jinja. Mode A vẫn được chọn.

### 2026-12-22

- Sửa KI-009 và chặn in/tiếp tục khi thiếu xác nhận cảm biến tool. Bổ sung kiểm thử Jinja hai mode và đánh giá AFC/Spoolman. Chưa deploy.


### Added
- Chuẩn hóa và đưa cấu hình 5-lane AFC vào `config/Printer-Setup/AFC/` (`AFC.cfg`, `AFC_Hardware.cfg`): bảng màu LED đồng bộ `bt-controls.cfg`, đảo cực tính `prep` (`^!wgb...`), ghép đúng `T0`–`T4` ↔ `lane0`–`lane4` (`force_assign_map: True`), nghiệm thu `BoxTurtle_1: READY` + `Toolchanger Ready` + 0 lỗi trên `voron-local`.
- Thêm cấu hình Phase C 5-lane (`examples/afc-phase-c-5lane/AFC_Hardware_5Lane.cfg`) cho đầy đủ 5 lane `L0`–`L4` ↔ `T0`–`T4` (đã triển khai và xác minh `ready`, 0 lỗi trên `voron-local`).
- Thêm bộ cấu hình mẫu Phase B (`examples/afc-phase-b-l0/README.md`, `AFC.cfg`, `AFC_Hardware_PhaseB_L0.cfg`) cho bench test 1 lane `L0 ↔ T0` dựa trên mã nguồn upstream `ArmoredTurtle/AFC-Klipper-Add-On` (`AFC_Toolchanger.py`) và `kashine6/WGB-Board-For-BoxTurtle-MMU` (`hardware_pwm: False`).
- Tạo `docs/REFERENCES.md` tổng hợp toàn bộ nguồn tham khảo và hệ sinh thái dự án.
- Tạo `docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md` thiết kế kiến trúc tích hợp BoxTurtle (2x WGB V3) + AFC + Spoolman 5-lane `hub: direct` kèm phân tích 5 điểm xung đột và kế hoạch Phase A–D.
- Thêm bộ unit test `tests/test_render_identities.py` (6 test cases) kiểm tra render/roundtrip đủ 9 MCU bao gồm `WGB1`/`WGB2`.

### Changed
- Tổng duyệt toàn dự án ngày `2026-12-23`: cập nhật các ghi chú lệch pha trong `AGENTS.md` (`KI-005` đã đóng, bổ sung `KI-009`), làm mới mốc xác minh phần cứng/CAN/lưu trữ trong `docs/PROJECT_STATE.md` (không thay đổi production).
- Cập nhật `config/Printer-Setup/print-macros.cfg` hỗ trợ dual-sensor (`filament_sensor_T0..T4` và `extruder*_tool_start`).
- Tách cấu hình BoxTurtle thành cơ chế chuyển đổi 1 chỗ trong `config/printer.cfg` (Mode A Legacy để in ổn định vs Mode B AFC 5-Lane), bổ sung `_WGB_BTN_DISPATCH` / `_AFC_BTN_PRESS`, thêm `--exclude "*.var*"` vào `install.sh`, thêm `[update_manager afc-klipper-add-on]` và tạm comment `[spoolman]` trong `moonraker.conf`.
- Cập nhật `config/scripts/render-identities.py` hỗ trợ multi-MCU (`[mcu wgb1]`, `[mcu wgb2]` trong `wgb5.cfg`) — xử lý `KI-003`.
- Cập nhật `config/scripts/update.sh` và mẫu `config/moonraker.conf` trỏ về repository `IDcrazy123/Stealthchanger` (`ADR-007`).
- Cập nhật `docs/DEPLOYMENT.md`, `docs/KNOWN_ISSUES.md`, `docs/PROJECT_STATE.md`, `ROADMAP.md` và `AGENTS.md`.
- Khởi tạo repository `Stealthchanger` với cấu trúc chuẩn hóa cho AI Agent và bảo trì dài hạn.
- Sao lưu baseline cấu hình thực tế tại thời điểm tiếp nhận (`2026-12-22`) vào thư mục cục bộ `backups/baseline-20261222/` (gitignored, kèm `CHECKSUMS.sha256`).
- Đưa bản cấu hình đã làm sạch CAN UUID và tách `SAVE_CONFIG` vào `config/`.
- Tạo `manifests/dependencies.json` ghi nhận đầy đủ phiên bản OS, Klipper, Moonraker, 12 upstream repo, 9 MCU firmware và ánh xạ đường dẫn triển khai.
- Tạo tài liệu trung tâm `AGENTS.md` và bộ tài liệu kỹ thuật trong `docs/` (`INDEX.md`, `PROJECT_STATE.md`, `ARCHITECTURE.md`, `HARDWARE.md`, `TOOLCHANGER.md`, `MACROS.md`, `CALIBRATION.md`, `DEPLOYMENT.md`, `TROUBLESHOOTING.md`, `KNOWN_ISSUES.md`, `DECISIONS.md`, `MIGRATION_KTC_BTC.md`).
- Tạo bộ kiểm thử tĩnh `tests/validate_repo.py` kiểm tra cú pháp Python, chuỗi include, trùng lặp macro/section và rò rỉ CAN UUID / secrets.

### Security
- Đảm bảo không đưa CAN UUID thật, `SAVE_CONFIG` cục bộ, mật khẩu, SSH key, log hay database lên GitHub công khai.

### Deployment Notes
- Không có bất kỳ thay đổi nào được triển khai lên máy in `voron-local` (`192.168.1.43`) trong giai đoạn tiếp nhận này. Máy in giữ nguyên trạng thái sản xuất ổn định.
