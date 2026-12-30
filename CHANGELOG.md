# CHANGELOG

Mọi thay đổi quan trọng của dự án StealthChanger được ghi nhận tại đây theo định dạng [Keep a Changelog](https://keepachangelog.com/).
> **Quy tắc xoay vòng:** Giữ tệp này gọn **≤ 160 dòng / ≤ 20 KB** (kiểm soát bởi `tests/validate_repo.py`). Lịch sử chi tiết các giai đoạn cũ hơn lưu tại [`docs/archive/CHANGELOG-2026-12-22-24.md`](docs/archive/CHANGELOG-2026-12-22-24.md).

## [Unreleased]

### 2026-12-30 — Nghiệm thu thực tế `KI-009`/`U3`/`A6` & dọn điều kiện `PRINT_START`

- **Nghiệm thu live (`voron-local`, `51b4edb`, Mode A):** PASS `PAUSE` → `RESUME` trên `Boxturtle_ABS_1h17m.gcode` (`T1`, lớp 2 `gcode Z=0.40 mm`, đỗ `X180 Y120 Z5.4`, in tiếp mượt `SD 7.2%→9.3%`, `0` lỗi log/CAN, `stalls=1` khi khôi phục buffer sau pause) — đóng `KI-009`. PASS các guard rảnh (`A1`/`A2`/`A4`/`U2`/`U8`: `_TOOL_RECOVERY` + `CONFIRM_TOOL_RECOVERY`, `SELECT_TOOL` soft-reject, `BT_STATUS`).
- **Dọn `PRINT_START` (`config/Printer-Setup/print-macros.cfg`):** Gộp nhánh kiểm tra `phase not in ["idle", "drying"]` lên khối đầu, cập nhật thông báo `_TOOL_RECOVERY` sang `CONFIRM_TOOL_RECOVERY`, chú thích trần `170..280 °C` của `T0_PURGE_TEMP`, gỡ `M140` và `TEMPERATURE_WAIT` lặp lại sau `BED_MESH_CALIBRATE`.

### 2026-12-29 — Sửa lỗi rà soát mù 2 vai trò (`A1`–`A12`, `U1`–`U6`, `U8`; giữ nguyên `U7`)

- **An toàn `_TOOL_RECOVERY` & vòng đời (`A1`–`A5`, `A10`, `U2`–`U4`):** Gỡ bỏ tự xóa `_TOOL_RECOVERY=0` ở `PRINT_END`/`CANCEL_PRINT`/`PRINT_START`/`PRIME_LINES` (chỉ `CONFIRM_TOOL_RECOVERY` được phép xóa); bắt buộc `CONFIRM_TOOL_RECOVERY` + `_PRINT_STATE=="paused"` trong `RESUME` cho **cả Mode A & B** kèm popup `action:prompt_show`; đặt `UNKNOWN_TOOL=1` khi crash lúc `phase=="starting"`; validate `T=`/`TOOL=` và soft-reject trong `SELECT_TOOL` & `SET_TEMPERATURE_WITH_DEADBAND` khi đang in; tắt thêm `heater_bed` (`M140 S0`) ở các nhánh abort `PRINT_START`/`PRIME_LINES` và `TURN_OFF_HEATERS` trong `RESET_PRINT_STATE`; đồng bộ guard `tool_number == detected` trước `_CLIENT_RETRACT` ở `CANCEL_PRINT`; bật park thủ công `X180 Y120 Z+5` trong `_CLIENT_VARIABLE`.
- **Motion, LED, Mode B, hiệu chuẩn & UX (`A6`–`A9`, `A11`, `A12`, `U1`, `U5`, `U6`, `U8`):** Thêm `SYNC=0` vào `_SET_TOOL_LED` và gỡ `G4 P10` khỏi `_SYNC_INACTIVE_LEDS`; thêm retry `0.2 s` (tối đa 25 lần) cho `_AFC_DEFERRED_RUNOUT` và retry cho `_AFC_WELCOME_CHECK` + `BT_AFC_PREP`; sửa `TOOL_ALIGN_START`/`TEST` xóa offset sau `EXIT_DOCKING_MODE`, nới biên `dock_y_limit` (`park_y+5`, min `5 mm`), nhắc `SAVE_CONFIG`; sửa `START_DRYER` dùng sentinel `-1.0` tránh Mainsail ép `CHAMBER`/`FAN` về `0.0`; thêm `COOLDOWN=1` cho `PURGE_AND_CLEAN` thủ công; coi `print_stats=="error"` là idle ở 4 macro BoxTurtle/AFC; cải thiện hướng dẫn `TOOL_UNLOAD`/Mode A preview; cập nhật `install.sh` loại trừ `scripts/`, `__pycache__/`, `*.pyc` và check `_TOOL_RECOVERY`/`AFC` trong `check_printer_idle`.
- **Giữ nguyên (`U7`):** Người vận hành xác nhận công tắc PF2 không va chạm khi `G28`/`QGL` nên giữ nguyên tự động `G28` trong `CALIBRATE_Z_OFFSETS`.

### 2026-12-28 — Sửa `W1`–`W3` (`Voron-Audit-Rattle-20261228`) & dọn mã trùng lặp trong macro `.cfg`

- **Sửa `.cfg`-only (`W1`, `W2`, `W3`):** `SELECT_TOOL` hỗ trợ cả `TOOL=<name>` và `T=<num>`, từ chối tên sai/xung đột và truyền số đầu chuẩn hóa vào `_VERIFY_POST_SELECT_TOOL` (`W1`); `M109` truyền `HAS_PENDING_TEMP=1` để `_TOOL_CRASH_SAFE_PAUSE` phân loại rõ nhiệt `< min_extrude_temp` và `> max_temp` thay vì tự lấy lại nhiệt cũ nóng (`W2`); tách `[gcode_macro _PRINT_TOOL_GUARD_CHECK]` khỏi `[delayed_gcode _PRINT_TOOL_GUARD]` và kiểm tra thêm khớp `toolhead.extruder` (`W3`).
- **Gọn hóa & dễ đọc:** Xóa 25 biến hình học thừa trong `_PRIME_LINES_TOOL` và gộp 4 khối tắt nhiệt lặp lại trong `_PRIME_LINES_EXTRUDE` thành 1 nhánh `fail_reason` duy nhất (`-56` dòng); gộp nhánh lỗi trong `M109`; tách biến boolean rõ nghĩa (`tool_matched`, `target_in_range`, `temp_in_range`) trong `_RESUME_AFTER_TOOL_CHECK` / `_RESUME_FINALIZE`.

### 2026-12-27 — Sửa lỗi giả lập `.cfg`-only `Voron-Audit-CM4-9054594` (`CM4-01`, `CM4-02`, `CM4-04`–`CM4-06`, `C2`)

- **Nhiệt & phục hồi (`CM4-01`, `CM4-02`, `CM4-04`):** `_RESUME_AFTER_TOOL_CHECK` tôn trọng cờ `restore=False` của `PAUSE RESTORE=0` (không tự gia nhiệt lại khi đầu nguội/đích `0 °C`); `M109` truyền `PENDING_TEMP` sang `_TOOL_CRASH_SAFE_PAUSE` để giữ đích đang chờ khi mất tín hiệu đầu; `_RESUME_FINALIZE` siết cả biên trên `+5 °C` cho `cur_target` và `cur_temp`.
- **Giám sát KTC & đổi đầu (`CM4-05`, `CM4-06`, `C2`):** Thêm `[delayed_gcode _PRINT_TOOL_GUARD]` (`2 s`) tự dừng an toàn nếu KTC mất đầu/về `uninitialized` sau lỗi khi đang in (dừng ở `PAUSE`/`_TOOL_CRASH_SAFE_PAUSE`/`PRINT_END`/`CANCEL_PRINT`); thêm `_VERIFY_POST_SELECT_TOOL` hậu `SELECT_TOOL` kiểm tra chặt `status`, `tool_number`, `detected_tool_number`, `extruder`; sửa `MultiColorSim` Mode B kiểm tra `tool_number == target_tn` và tra đúng khóa `_AFC_DEFERRED_RUNOUT`.
- **Ghi chú:** Không động vào bất kỳ tệp `.py` gốc nào; `CM4-03` (`E1`, upstream `heaters.py`) tiếp tục ghi nhận tại `KI-016`.

### 2026-12-27 — Chính sách chỉ chỉnh sửa macro `.cfg`, không đụng tệp `.py` upstream

- **`config/scripts/install.sh` & `AGENTS.md`:** Gỡ bỏ bước preflight/áp patch tự động lên `~/klipper/klippy/extras/tool_crash.py` (chỉ kiểm tra tệp tồn tại read-only) để đảm bảo `install.sh` chỉ triển khai cấu hình `.cfg`, không chỉnh sửa hay vá các tệp `.py` gốc từ dự án bên ngoài. Ghi nhận thành quy tắc an toàn cứng số 7 trong `AGENTS.md`.

### 2026-12-27 — Xác minh & khắc phục phát hiện kiểm toán `Voron-Audit-9647182` (`000577`: `D1`/`D2`, `R1`–`R5`, `E2`)

- **Nạp module & `install.sh` (`D1`, `D2`):** Thêm dòng log `monotonic+multidetect patch v2 (v_sd.is_active guard)` vào `tool_crash-monotonic-and-multidetect.patch` và dùng chuỗi này làm marker riêng trong `config/scripts/install.sh`; in đủ cờ patch 1 & patch 2 khi dry-run và nhắc bắt buộc **full `klipper.service` restart** (cập nhật `.agents/skills/deploying-to-voron/SKILL.md`).
- **An toàn `M109`, `RESUME`, mồi & crash muộn (`R1`–`R5`, `E2`):** `M109` không `T=` khi đang in mà lệch đầu gọi `_TOOL_CRASH_SAFE_PAUSE` (`R1`); `_RESUME_AFTER_TOOL_CHECK` so sánh `cur_target` với `resume_temp` cả khi chưa idle và truyền `TARGET=` sang `_RESUME_FINALIZE` (`R2`); `_RESUME_FINALIZE` bật `START_CRASH_DETECTION` **trước** `RESUME_BASE`, cập nhật `_PRINT_STATE`/`M117` ngay sau `RESUME_BASE` và gọi `{client.user_resume_macro}` sau cùng (`R3`); thêm cờ `RESUME.extrude_done` tránh đùn bù 2 lần khi thử lại `RESUME` (`E2`); `_PRIME_LINES_EXTRUDE` chỉ tắt hotend khi `_TOOL_RECOVERY=1`, còn gọi sai lúc đang in bình thường giữ nguyên nhiệt (`R4`); `_TOOL_CRASH_SAFE_PAUSE` loại trừ `complete`/`cancelled`/`error` (`R5`); sửa `MultiColorSim` Mode B gọi qua `SELECT_TOOL` thật (`C2`).
- **Giới hạn upstream (`E1`):** Ghi nhận `TEMPERATURE_WAIT` trong `heaters.py` upstream giữ khóa G-code nếu target về `0` giữa lúc chờ `M109` vào `KI-016`.

### 2026-12-26 — Xác minh & khắc phục 6 phát hiện mới `Voron-Audit-Windows-9dc4380` (`N1`–`N6`) + nối dây `install.sh`

- **P0 `N1` (thứ tự SD dừng trước macro crash):** Bọc `pause_resume.send_pause_command()` bằng kiểm tra `virtual_sdcard.is_active()` trong `tool_crash-monotonic-and-multidetect.patch`; sửa `_TOOL_CRASH_SAFE_PAUSE` xử lý cả `print_stats.state == "paused"` khi `is_paused == False`, chốt `_TOOL_RECOVERY=1` và tắt toàn bộ hotend trước `PAUSE_BASE` / kiểm tra tiên quyết (tách `_TOOL_CRASH_PREREQ_ABORT` để đảm bảo lệnh tắt nhiệt & chốt khóa luôn chạy trước ngoại lệ).
- **P1 `N2`–`N4` & `A2`/`B2`/`B3`/`B5`/`B7`:** Chờ đủ `resume_temp` (`saved_temp` hoặc đích thủ công hợp lệ) trước khi đùn/resume (`N2`); kiểm tra `VELOCITY` hữu hạn & dương trước khi gia nhiệt (`B7`); bọc `SELECT_TOOL`/`UNSELECT_TOOL` chặn khi `_TOOL_RECOVERY=1` (`A2`) và gọi `_AFC_DEFERRED_RUNOUT` đồng bộ ngay sau đổi đầu để chặn lệnh `G1 E` đi trước (`N3`); chặn `_PRIME_LINES_EXTRUDE` khi paused/khóa phục hồi (`N4`) và kiểm tra lại `detected_tool_number`, homing, extruder, cảm biến hợp lệ (`B2`); truyền `REASON` rõ ràng vào `_PRIME_LINES_ABORT` (`N5`); dời `_TOOL_RECOVERY=0`, `idle_state=False` và `{client.user_resume_macro}` (`M117 Printing`) xuống sau `_CLIENT_EXTRUDE` và `RESUME_BASE` (`N6`/`B8`); siết `M109` không `T=` khi `detected_tool != active_tool` (`B3`); nâng lỗi khi `PRINT_START` gặp `_PRINT_STATE=paused` cũ lúc mở job SD mới (`B5`).
- **P2 `C4` & triển khai (`install.sh`):** Sửa `TEST_SPEED` nâng Z bằng `[cur_z, bound+10]|max` để không hạ Z sớm trước XY (`C4`); bổ sung kiểm tra preflight tuần tự, sao lưu và áp `tool_crash-monotonic-and-multidetect.patch` vào `config/scripts/install.sh`.

### 2026-12-26 — Xác minh & khắc phục phát hiện kiểm toán `Voron-Audit-000576` (`KI-016`)

- **Runtime `tool_crash.py` (`A1`, `A3`, `A5`):** Tạo patch tăng dần `config/scripts/patches/tool_crash-monotonic-and-multidetect.patch` kèm `tests/test_tool_crash_patch.py`: dùng đồng hồ đơn điệu host `reactor.monotonic()` thay cho MCU `print_time` khi đặt callback (loại bỏ trễ ~10.98 s), gọi `pause_resume.send_pause_command()` ngay khi xác nhận crash để dừng `virtual_sdcard`, coi phát hiện nhiều đầu đồng thời (`active_count > 1`) là lỗi, và chống đếm đôi callback sát nhau (`>= watchdog_interval * 0.5`).
- **An toàn macro & đổi đầu (`A2`, `A4`, `B1`–`B8`, `C1`, `C3`, `C4`):** Khóa `T0..T4` khi `_TOOL_RECOVERY.required == 1` (`A2`); tắt 5 hotend ngay sau `PAUSE_BASE` trước LED/retract (`A4`); mở rộng hoãn runout hậu-swap cho cả Mode A khi `toolchanger.status != "ready"` (`B1`); tách `_PRIME_LINES_EXTRUDE` kiểm lại cảm biến/nhiệt sau `M109` (`B2`); chặn `M109 S>0` không có `T=` khi shuttle rỗng (`B3`); đặt `finish_error=1` khi `PRINT_END` bỏ qua chuyển động (`B4`); bọc nháy `MATERIAL="{MATERIAL}"` và nâng lỗi khi `starting` cũ trong job SD (`B5`); cho phép `RESUME` khi đã hâm tay `>= min_extrude_temp` dù lưu standby `150 °C` (`B6`); kiểm tra `VELOCITY > 0` trước khi xóa cờ phục hồi/đùn bù (`B7`); xóa banner lỗi cũ bằng `M117 Printing` (`B8`); siết `Y_MIN >= default_y_min` và nâng Z trước XY đầu trong `TEST_SPEED` (`C4`); dùng đồng hồ thực `estimated_print_time` trong `tool-temp-bench.cfg` (`C3`); cập nhật thông số thật (`348×336×347`, `350 mm/s`, `7000 mm/s²`) và thứ tự hook `status == "changing"` trong `tests/test_multicolor_simulation.py` (`C1`).
- **Ghi nhận chưa tự sửa (`A6`, `A7`, `C2`):** `C2` đã được sửa sẵn trên `main` (`a43f9c6`); `A6` (bed mesh `fade_end=0` bù `+0.10..0.12 mm` tại dock) ghi nhận vào `KI-016` chờ người vận hành duyệt; `A7` là giới hạn upstream KTC-Easy (`ADR-005`).

### 2026-12-26 — Giả lập & sửa dự phán 7 lỗi đa màu 5 đầu in × BoxTurtle AFC Mode B (`MCB-01`–`MCB-07`)

- **Phát hiện & vá tầng Python AFC (`MCB-01`, `MCB-04`):** Tạo patch tùy chọn `config/scripts/patches/afc-stealthchanger-toolchange.patch` cho `extras/AFC.py` (`790e74d`) và bộ test AST `tests/check_afc_toolchange_patch.py` (tích hợp CI): tắt `save_pos`/`restore_pos` và Z-hop ngoài ý muốn khi đổi đầu vật lý KTC-Easy (`z_hop: 0`, `temp_wait_tolerance: 2.0` trong `AFC.cfg`), chặn `M109 S>0` đun `T0` trên dock khi shuttle rỗng, fallback tắt nhiệt `M104 T{n} S0` khi chưa map và kẹp sàn chờ `min_extrude_temp`.
- **Phát hiện & vá tầng Macro vòng đời (`MCB-02`..`MCB-07`):** Bổ sung kiểm tra liên kết `lane{n} ↔ extruder{n}` đầu `PRINT_START` (`MCB-03`); tách helper hủy an toàn & tắt 5 hotend khi AFC báo lỗi giữa `PRINT_START`/`PRIME_LINES` (`MCB-02`); dùng `AFC_UNSELECT_TOOL` (`custom_unselect: UNSELECT_TOOL RESTORE_AXIS=`) và `_AFC_FINISH_CLEANUP` (`RESET_FAILURE`) để ngắt motor/buffer/Spoolman và cờ lỗi sau `PRINT_END`/`CANCEL_PRINT` (`MCB-05`); vá khe hở `5 °C` gần `min_extrude_temp` khi `RESUME` cho cả Mode A & B (`MCB-06`); hoãn báo hết sợi hậu-swap qua `_AFC_DEFERRED_RUNOUT` đến khi `AFC.CHANGE_TOOL` thoát để không kích nhầm `_TOOL_CRASH_SAFE_PAUSE` (`MCB-07`).
- Mở rộng `tests/test_multicolor_simulation.py` lên `22` bài giả lập (`85/85` unittest PASS) và cập nhật `docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`, `docs/DEPLOYMENT.md`, `docs/KNOWN_ISSUES.md`.

### 2026-12-26 — Kiến trúc AI Agent 3 lớp tối ưu suy luận Gemini (`ADR-009`)

- **Lớp 1 (`AGENTS.md`):** Tái cấu trúc theo cơ chế **Adaptive Triage 3 tầng** (`Tier 1` Tra cứu nhanh, `Tier 2` Dev offline, `Tier 3` Production Gate) và quy tắc tách pha đọc/ghi song song tối ưu cho `Orchestrator` (`Neon`/`Carbon` + `Helium`), giữ gọn dưới ngưỡng ngân sách dòng.
- **Lớp 2 (`.agents/skills/`):** Xây dựng 3 Workspace Skills tự kích hoạt theo ngữ cảnh (`editing-klipper-macros`, `deploying-to-voron`, `closing-session-handoff`), kiểm chứng RED/GREEN bằng subagent và bổ sung mục kiểm tra thứ 7 (`Workspace agent skills`) vào `tests/validate_repo.py`.
- **Lớp 3 (`docs/AI_AGENT_PROMPTS.md`):** Biên soạn sổ tay 6 mẫu prompt ngắn hướng mục tiêu và ma trận chọn Model/Thinking Level cho dự án StealthChanger; cập nhật `docs/INDEX.md` và `docs/DECISIONS.md` (`ADR-009`).

### 2026-12-25 — Chuẩn hóa vòng đời tài liệu 3 tầng & khóa ngân sách kích thước (`ADR-008`)

- Tách lưu trữ lạnh vào `docs/archive/` (`SESSION_LOG-2026-12.md`, `RESOLVED_ISSUES.md`, `CHANGELOG-2026-12-22-24.md`) và thu gọn các hot doc (`PROJECT_STATE.md`, `KNOWN_ISSUES.md`, `CHANGELOG.md`) để chống phình ngữ cảnh AI dài hạn.
- Bổ sung kiểm tra thứ 6 (`Doc size & line budgets`) vào `tests/validate_repo.py`, cập nhật `AGENTS.md`, `docs/INDEX.md` và ghi nhận `ADR-008` trong `docs/DECISIONS.md`.

### 2026-12-25 — Đo lặp 13 lần độ lệch Z sơ bộ `T0`–`T4` & cập nhật `SAVE_CONFIG` (`d8334b1`)

- Thực hiện 3 đợt đo PF2 qua console Moonraker (Đợt 1: 3 lần QGL; Đợt 2: 5 lần QGL; Đợt 3: 5 lần QGL + `M104 T0 S145` + `CARTOGRAPHER_TOUCH_HOME`). Thêm Touch Home giảm spread gần 2 lần xuống `0.0158–0.0198 mm` và triệt tiêu nhảy đồng pha trên `T0`.
- Theo phê duyệt, đã backup `printer.cfg` (`printer.cfg.pre-zoffset-20261225-2207`), cập nhật 4 giá trị trung bình Đợt 3 (`T1=-0.3586`, `T2=-0.2230`, `T3=-0.3467`, `T4=-0.1085`) vào `SAVE_CONFIG` trên `voron-local`, restart Klipper (`ready`, `0 warnings`) và đồng bộ `docs/TOOLCHANGER.md` + `docs/CALIBRATION.md`.
- Dọn dẹp CM4 giải phóng `~7.0 GB` (xóa 432 `.gcode` >14 ngày, log xoay vòng cũ, `~/.cache` và 3 backup thừa; ổ đĩa từ `68%` xuống `42%`, trống `16 GB`).

### 2026-12-25 — Tối ưu ổn định hậu giám sát 2 bản in thật (`OBS-01`, `OBS-02`, `MC-08`, `MC-09`, `45201e5`)

- **OBS-01 (`toolchanger-config.cfg`):** `SET_TEMPERATURE_WITH_DEADBAND` bỏ qua `TEMPERATURE_WAIT` thừa khi nhiệt độ đã nằm trong `[wait_min, wait_max]` (vẫn cập nhật `SET_HEATER_TEMPERATURE`).
- **OBS-02 & MC-08 (`toolchanger-config.cfg`):** Dời `START_CRASH_DETECTION` và kiểm tra sợi `MC-01` xuống cuối `after_change_gcode` sau `SET_INPUT_SHAPER`; bỏ `_SYNC_INACTIVE_LEDS` dư thừa (`-40 ms` dwell và `-12` lệnh CAN LED mỗi lần đổi đầu).
- **MC-09 (`BoxTurtle/wgb5.cfg`) & Display (`print-macros.cfg`):** Bỏ qua cạnh `DOWN` khi máy bận ở Mode B; đổi `M117 Stopped; inspect tool` → `M117 Stopped - inspect tool`.
- Đạt `unittest` 75/75 PASS, CI run `51789559079` PASS, triển khai Mode A lên `voron-local` (backup `config-install-20261225-200650-XNfsRQ`, Klipper `ready`, `0 warnings`).

### 2026-12-25 — Giám sát 2 bản in test 2 màu liên tiếp (`T0`–`T4`, `3e8840b`)

- Theo dõi `Dia_ABS_2m37s.gcode` (`T1`+`T2`) và `Dia_PETG_2m31s.gcode` (`T3`+`T4`) trên `57bb876`: `0` lỗi/cảnh báo Klipper, `can0` đạt `1,293,150 RX / 355,109 TX` (`0` errors/retries trên cả 9 MCU).

### 2026-12-25 — Giả lập in nhiều màu & sửa `MC-01`–`MC-07` (`91b2e7d`, `57bb876`)

- Bổ sung bộ giả lập stateful 5 màu `tests/test_multicolor_simulation.py` và báo cáo [`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`](docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md).
- Sửa `MC-01`–`MC-07` (kiểm tra cảm biến sợi sau đổi đầu, chặn `RESUME` từ dock khi `error_gcode`, kẹp `wait_min >= min_extrude_temp`, khôi phục nhiệt tụt khi `PAUSE`, hâm standby `used_tools` sau timeout, tắt hotend khi abort `PRIME_LINES`, cảnh báo/từ chối sớm target `< min_extrude_temp`). Triển khai Mode A lên `voron-local` (backup `config-install-20261225-161719-WpGans`, CI `51759618281` PASS).

---

- **Lưu trữ lịch sử `2026-12-22` đến `2026-12-24`:** Xem [`docs/archive/CHANGELOG-2026-12-22-24.md`](docs/archive/CHANGELOG-2026-12-22-24.md).
