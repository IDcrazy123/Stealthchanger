# Trạng thái dự án (`docs/PROJECT_STATE.md`)

> **Quy tắc bắt buộc:** Mọi AI Agent phải đọc file này ngay sau `AGENTS.md` khi bắt đầu phiên làm việc, và cập nhật lại khi kết thúc phiên có thay đổi.

- **Last Updated:** 2026-12-25 22:08 +07:00
- **Current Stable Version:** `main` tại `45201e5` (đã đồng bộ local, `origin/main` và `voron-local` — Mode A active, đã đóng 9/9 `MC-01`–`MC-09` + `OBS-01`/`OBS-02`).
- **Current Git Branch / Commit:** `main` (`45201e5` + commit cập nhật tài liệu triển khai). Checkout Pi đồng bộ `origin/main`.
- **Active Project Goal:** Tích hợp **BoxTurtle 5-lane (2x WGB V3) + AFC + Spoolman** trên nền hệ thống 5-toolhead StealthChanger (KTC-Easy).
- **Current Deployed Version (trên máy in `voron-local`):**
  - Klipper: `v0.14.0-17-g9ef7a5b01` (`9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247`) (`VERIFIED`)
  - Moonraker: `v0.11.0-11-g73e8d79` (`73e8d797660c157ba5740820bef4238c5537e731`) (`VERIFIED`)
  - KTC-Easy: `v0.0.0-258-ge881fe40` (`e881fe40949a3999b0d63f59c22df589474eae9b`) (`VERIFIED`)
  - Cartographer3D Plugin / FW: `1.11.0` / `CARTOGRAPHER V3 6.1.0` (`VERIFIED`)
  - Axiscope: `v1.1-35-g6aa6a89a` (`VERIFIED`)
  - ShakeTune: `v6.0.0-0-g354ee4be` (`VERIFIED`)
  - Stealthchanger trên Pi đã đồng bộ main qua c53b3e6. AFC v1.3.0-8-g790e74d đã cài, không nạp trong Mode A.

## Hardware Status (`VERIFIED` 2026-12-23 20:28)

- **Máy in:** Voron 2.4 350 mm CoreXY, 5 toolhead StealthChanger (`T0`–`T4`), trạng thái `ready` (`klippy_connected: true`), đang in `Boxturtle_ABS_25m56s.gcode` trên `T4` (`KTC=ready`).
- **Mạng CAN (`can0` @ 1 Mbps, `gs_usb`):** Đang UP, `ERROR-ACTIVE`, `7,298,337` RX / `4,497,710` TX packets, `0` bus-errors/dropped/missed.
- **Lưu trữ:** 29 GiB, còn trống `8.9 GiB` (67% đã dùng), 8 thư mục trong `~/printer_data/config_backups/`.
- **9 MCU đang kết nối:** `mcu` (Manta M8P V2.0), `EBB0`–`EBB4` (EBB36 V1.2), `cartographer` (V3 CAN), `wgb1` & `wgb2` (WGB V3 BoxTurtle).
- **Cảnh báo phần cứng cần lưu ý:**
  - `EBB4` từng mất kết nối CAN vào `2026-12-21` — người vận hành đã chẩn đoán do **jack cắm lỏng** (`KI-001`, tiếp tục theo dõi).
  - Tọa độ dock `T1` (`102, 0, 330`) đã được người vận hành xác nhận **chính xác** (`KI-002` đã đóng).
  - BoxTurtle (`wgb1`, `wgb2`) đã nối dây và định nghĩa stepper/sensor/LED nhưng đang ở chế độ preview; mục tiêu hiện tại là tích hợp với **AFC và Spoolman**.

## Software Status (`VERIFIED` 2026-12-22)

- **Dịch vụ đang chạy:** `klipper`, `moonraker`, `KlipperScreen`, `crowsnest`, `nginx`.
- **Dịch vụ không chạy:** `sonar` (`inactive/dead`).
- **Dịch vụ Spoolman:** `VERIFIED` — **Spoolman `v0.27.1` (`ff8efd5`)** đang chạy tại `http://127.0.0.1:7912` (SQLite `/home/voron/.local/share/spoolman`).
- **Custom runtime đã cài trên Pi:**
  - `~/klipper/klippy/extras/touch_home_retry.py` (`VERIFIED`, khớp với `config/scripts/klippy_extras/touch_home_retry.py`).
  - `~/klipper/klippy/extras/tool_crash.py` (`VERIFIED`, đã áp dụng `tool_crash-active-tool-validation.patch`).
  - `klipper-pty-client-gate.patch`: **CHƯA áp dụng** vào `~/klipper/klippy/gcode.py` (`VERIFIED`).

## Completed Tasks

- [x] Khảo sát toàn diện hệ thống qua Moonraker API và SSH (100% read-only).
- [x] Sao lưu baseline 40 file cấu hình thực tế + SHA256 checksums vào `backups/baseline-20261222/` (cục bộ, gitignored).
- [x] Chuẩn bị bản cấu hình làm sạch CAN UUID / `SAVE_CONFIG` trong `config/`.
- [x] Xây dựng `AGENTS.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `manifests/dependencies.json`, toàn bộ `docs/*.md` và `tests/validate_repo.py`.

- [x] Cập nhật hạ tầng triển khai cho repo `Stealthchanger`: sửa `render-identities.py` hỗ trợ đủ 9 MCU (`WGB1`/`WGB2`), viết `tests/test_render_identities.py` (6/6 PASS), cập nhật `config/scripts/update.sh` và `config/moonraker.conf`.
- [x] Xây dựng tài liệu thiết kế kiến trúc tích hợp BoxTurtle + AFC + Spoolman tại `docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`.

- [x] Merge và push `feat/deploy-infra-and-afc-design` lên `origin/main` (`7e6f0f6`).
- [x] Khảo sát mã nguồn upstream `ArmoredTurtle/AFC-Klipper-Add-On` (`AFC_Toolchanger.py`, `AFC_extruder.py`, `AFC_stepper.py`) + `kashine6/WGB-Board-For-BoxTurtle-MMU` và soạn bộ cấu hình mẫu Phase B (`examples/afc-phase-b-l0/`).

- [x] Merge và push `feat/afc-phase-b-template` lên `origin/main` (`e35dd0a`).
- [x] Triển khai hạ tầng `Stealthchanger` trên Pi `voron-local`: clone `~/Stealthchanger`, xác minh `VORON_DEPLOY_DRY_RUN=1` PASS (render đủ 9 MCU kể cả `WGB1`/`WGB2`, giữ nguyên `SAVE_CONFIG`, 0 runtime patch/extra diff), backup `moonraker.conf.pre-stealthchanger`, chuyển `[update_manager Stealthchanger]` và xác minh Moonraker (`is_valid: true`, `pristine: true`, `klippy_state: ready`).

- [x] **Bước 0–2 + Cấp 3.1 Phase B (1 lane `L0 ↔ T0`) trên `voron-local` (`2026-12-22`):** Backup toàn phần (`~/printer_data/config_backups/pre-afc-phase-b-20261222/`), clone `AFC-Klipper-Add-On` (`790e74d`), symlink 34 file extras, nạp `AFC.cfg` + `AFC_Hardware_PhaseB_L0.cfg` (đã xác minh thực tế: `tool: tool T0`, `pwm: True` + `hardware_pwm: False`, `hub: direct` trên `lane0`), restart Klipper đạt `state: ready`, 0 warnings, toàn bộ object `AFC` + `AFC_Toolchanger StealthChanger` + `toolchanger` hoạt động song song.

- [x] **Kiểm tra cấu hình, LED và chiều N20 AFC 5-Lane trong `Printer-Setup/AFC/` (`2026-12-22 19:24`):**
  - Chuyển toàn bộ cấu hình AFC vào `Printer-Setup/AFC/` (`AFC.cfg`, `AFC_Hardware.cfg`, `AFC.var.*`).
  - Chuẩn hóa màu & độ sáng LED theo `bt-controls.cfg` (`0.24–0.32` bình thường, `0.50` lỗi, xanh dương dịu `0,0,0.30` rỗng).
  - Sửa cực tính 5 công tắc `prep:` thành `^!wgb...` (khớp thực tế: `lane0/1/2/4` = `EMPTY READY FOR SPOOL`, `lane3` = `LOCKED AND LOADED`).
  - Ghép đúng 1-1: `T0→lane0`, `T1→lane1`, `T2→lane2`, `T3→lane3`, `T4→lane4` (`force_assign_map: True`, xóa `T5..T9` cũ).
  - Xác nhận chiều quay motor DC N20 đúng trên cả 5 lane (`TEST LANE=lane0..4`).
  - `BoxTurtle_1: READY`, `Toolchanger StealthChanger: Toolchanger Ready`, `0 warnings`, `0 lỗi`.

- [x] **Tách Mode A/B và cài phần mềm (20:42), chưa nghiệm thu end-to-end.**
  - Cập nhật `print-macros.cfg` hỗ trợ song song cả 2 chế độ cảm biến (`filament_sensor_T0..T4` và `extruder*_tool_start`).
  - Tách phần cứng BoxTurtle thành **Mode A (Legacy — đang BẬT để in ổn định)** (`wgb5-legacy.cfg` + `legacy-tool-sensors.cfg`) và **Mode B (AFC 5-Lane — tạm TẮT bằng comment trong `printer.cfg`)** (`Printer-Setup/AFC/AFC.cfg` + `AFC_Hardware.cfg`), kèm dispatcher nút bấm `_WGB_BTN_DISPATCH` / `_AFC_BTN_PRESS`.
  - Bảo vệ `AFC.var*` trong `install.sh` (`--exclude "*.var*"`) và `.gitignore`; thêm `[update_manager afc-klipper-add-on]` và tạm comment `[spoolman]` trong `moonraker.conf`.
  - Triển khai sạch lên `voron-local` bằng `install.sh` (Mode A active — sẵn sàng in ngay, không lỗi).

- [x] Tái hiện KI-009, sửa cục bộ và kiểm thử hai bộ tên cảm biến T0–T4.

- [x] 2026-12-23, local sau 7f3a8af. Bật bảo vệ bypass trong profile B, bỏ dịch chuyển thử PREP, kiểm soát nút nhả và PRINT_START, thêm BT_AFC_STATUS. Xem tests/test_afc.py và đánh giá 23/12.

- [x] 17:21 +07 ngày 23/12, triển khai 3 file từ 749c1f1 qua staging Git độc lập, giữ Mode A. Backup và quy trình đối chiếu trong [DEPLOYMENT](DEPLOYMENT.md).

- [x] 19:43 +07 ngày 23/12, job hoàn thành, hàng đợi trống, heater target 0 và nhiệt độ dưới 40°C. Đối chiếu ba file với 749c1f1 và printer.cfg với backup đạt. POST /printer/restart đúng một lần trả ok. Moonraker xác nhận _RESUME_FINALIZE đọc extruder và PRINT_START mới, 0 cảnh báo, không AFC. Đã xóa lịch.

- [x] Tổng duyệt 23/12 lúc 20:03 +07. VERIFIED ready/standby, không cảnh báo Klipper, 9 MCU khớp manifest, 5 cảm biến legacy bật, AFC không nạp. Ba file khớp 749c1f1 và nội dung lệnh PRINT_START, _RESUME_AFTER_TOOL_CHECK, _RESUME_FINALIZE khớp runtime sau khi bỏ comment/khoảng trắng. Cập nhật manifest hai user unit Spoolman. Không thay đổi production.

- [x] 20:09–20:10 +07 ngày 23/12. KI-010 và KI-011 RESOLVED. Đã dừng, tắt tự khởi động user unit voron-spool.service, giữ spoolman.service active/enabled. Không có thêm 404 trên endpoint spool_id trong 61 giây sau khi dừng. Fast-forward main trên Windows, GitHub và Pi tới c53b3e6. Xem [bằng chứng và rollback](KNOWN_ISSUES.md).

- [x] P4-1 — [CI](../.github/workflows/ci.yml) chạy trên push và pull_request. VERIFIED [push 363330d](https://github.com/IDcrazy123/Stealthchanger/actions/runs/51341061816) đạt hai job độc lập trên Ubuntu 24.04, Python 3.11. Chưa chạy sự kiện PR thực tế. Xem [hướng dẫn chạy local](../README.md#kiểm-thử-tự-động). Chỉ đọc repository, không dùng thông tin đăng nhập Pi, không triển khai. Phiên CI không cập nhật checkout Pi hoặc cấu hình Mode A.
- [x] **Tổng duyệt toàn dự án (`2026-12-23 20:28 +07`, read-only production):** Xác nhận `validate_repo.py` 5/5 PASS, `unittest` 17/17 PASS; Pi đang in `Boxturtle_ABS_25m56s.gcode` trên `T4` ổn định (0 CAN error sau 7.29M RX packets, 0 Klipper/Moonraker warnings, 0 `EBB4` disconnect); cập nhật thông tin lệch pha tại `AGENTS.md` (`KI-005`/`KI-009`) và tổng hợp danh sách hạng mục chưa hoàn thiện.

- [x] Kiểm tra chỉ đọc khi T4 in ở Mode A. 31 mẫu ổn định trong 98 giây. KI-010 không tái diễn trong log khảo sát. Tái hiện KI-012 qua mock và sửa KI-013 trên nhánh local.

- [x] KI-012 đã sửa local trên fix/afc-print-interlocks. Bản vá có tùy chọn cho AFC 790e74d, kiểm tra KTC trước và sau chờ nhiệt, một đường phục hồi vị trí và xác nhận bằng resume_count. [Quy trình và rollback](DEPLOYMENT.md#ki-012).
- [x] **Kiểm toán toàn diện 9 nhóm macro người dùng (`2026-12-24 19:05 +07`, chỉ đọc — tổng hợp lỗi trước sửa sau):** Rà soát toàn bộ `toolchanger-config.cfg`, `T0..T4.cfg`, `print-macros.cfg`, `tool-crash.cfg`, `nozzle-clean.cfg`, `prime-lines.cfg`, `calibration-probe.cfg`, `fans-leds.cfg`, `BoxTurtle/*`, `AFC/*` và `extras/*`; lập báo cáo 23 phát hiện (`6 P1`, `9 P2`, `8 P3`) tại [`docs/MACRO_AUDIT_2026-12-24.md`](MACRO_AUDIT_2026-12-24.md). Không sửa `.cfg` và không tác động production (`voron-local` đang in `Boxturtle_ABS_1h42m.gcode` trên `T0`, Mode A).
- [x] **Sửa lỗi Macro Đợt 1 (`2026-12-24 20:15 +07`, local trên `fix/macro-audit-batch-1`):** Đã sửa `MA-01` (`toolchanger-config.cfg`), `MA-05`/`MA-06`/`MA-07`/`MA-08` (`print-macros.cfg`, `fans-leds.cfg`), `MA-16` (`calibration-probe.cfg`) và bổ sung 13 unit test Jinja2 tại `tests/test_macro_audit_batch1.py`. Kết quả: `validate_repo.py` 5/5 PASS, `unittest` 37/37 PASS. Chưa push GitHub và chưa deploy lên `voron-local`.
- [x] **Sửa lỗi Macro Đợt 2 & 3 (`2026-12-24 20:22 +07`, local trên `fix/macro-audit-batch-2-3`):** Đã hoàn tất Đợt 2 (`MA-04` thêm `CONFIRM_TOOL_RECOVERY`, `MA-19` giữ nút 1.2–6.0s cho Mode B trong `_WGB_BTN_DISPATCH`) và Đợt 3 (`MA-02`, `MA-15`, `MA-17`, `MA-20`, `MA-21`, `MA-22`, `MA-23`) kèm 9 unit test Jinja2 tại `tests/test_macro_audit_batch2_3.py`. Kết quả: `validate_repo.py` 5/5 PASS, `unittest` 46/46 PASS. Chưa push GitHub và chưa deploy lên `voron-local`.
- [x] **Tổng duyệt & Đánh giá rủi ro trước khi Push GitHub (`2026-12-24 20:32 +07`, chỉ đọc Pi):** Xác nhận `validate_repo.py` 5/5 PASS, `unittest` 46/46 PASS, `klippy-env` trên Pi dùng Python `3.11.2` + Jinja2 `2.11.3`, `SET_PRESSURE_ADVANCE EXTRUDER=...` có hỗ trợ mux command trong Klipper `v0.14.0-17`, không lộ CAN UUID/secret, máy in `voron-local` vẫn đang in ổn định `Boxturtle_ABS_1h42m.gcode` trên `T4` (`ready`, Mode A). Ghi nhận lưu ý tách nhánh khi push (`fix/macro-audit-batch-2-3` đang chứa 10 commit `KI-012`–`KI-015` + 3 commit Macro Audit; thư mục `tests/staging/` chưa track được giữ nguyên ngoài commit).
- [x] **Hậu kiểm toàn diện 9 nhóm Macro — Vòng 2 (`2026-12-24 20:40 +07`, chỉ đọc — tổng hợp lỗi trước sửa sau):** Rà soát lại toàn bộ mã nguồn macro trên `fix/macro-audit-batch-2-3` (`2da650c`) sau các bản vá Đợt 1–3; bổ sung 23 phát hiện mới (`MA-24`–`MA-46`: **6 P1**, **14 P2**, **3 P3**) vào [`docs/MACRO_AUDIT_2026-12-24.md`](MACRO_AUDIT_2026-12-24.md). Nổi bật: phát hiện **regression P1 `MA-35`** từ bản vá `MA-15` (`_PRIME_LINES_TOOL` bỏ qua `INITIAL_TOOL` khi sensor trống khiến `PRINT_START` vào lớp 1 với sai đầu in/đầu nguội) và **lỗ hổng an toàn nhiệt P1 `MA-32`** (`_TOOL_CRASH_SAFE_PAUSE` không tắt hotend khi rơi đầu in, sai lệch so với `docs/MACROS.md`). Không sửa `.cfg` và không tác động production (`voron-local` đang in `Boxturtle_ABS_1h42m.gcode`).
- [x] **Sửa lỗi Macro Vòng 2 / Đợt 4 (`2026-12-24 20:50 +07`, local trên `fix/macro-audit-batch-2-3`):** Đã sửa toàn bộ 6 mục P1 (`MA-35`, `MA-32` tắt ngay hotend các tool giữ bàn nhiệt + đặt `RESUME.idle_state=True`, `MA-26`, `MA-27`, `MA-28`, `MA-44`) cùng 11 mục P2/P3 liên quan (`MA-11`, `MA-24`, `MA-25`, `MA-29`, `MA-30`, `MA-31`, `MA-36`, `MA-37`, `MA-39`, `MA-45`, `MA-46`), bổ sung 12 unit test tại `tests/test_macro_audit_round2.py` và cập nhật `tests/test_macro_audit_batch2_3.py`. Kết quả: `validate_repo.py` 5/5 PASS, `unittest` 58/58 PASS.
- [x] **Merge `main` & Triển khai Mode A lên `voron-local` (`2026-12-24 20:46 +07`):** Xác nhận GitHub Actions CI run `51597038856` PASS cả 2 job (`Validate repository` + `Unit tests`), fast-forward `main` đến `1d76333`, push `origin/main`, pull trên Pi, chạy `VORON_DEPLOY_DRY_RUN=1` PASS (render đủ 9 MCU, giữ nguyên `SAVE_CONFIG`, 0 diff runtime), triển khai bằng `install.sh` (backup tại `/home/voron/printer_data/config_backups/config-install-20261224-204609-Ilcd3P`), restart Klipper (`POST /printer/restart` → `ok`). Xác minh runtime: `state: ready`, `warnings: []`, `print_stats: standby`, `AFC_LOADED: False`, 5 sensor legacy bật (`T0..T4`), và các macro mới (`CONFIRM_TOOL_RECOVERY`, `RESET_PRINT_STATE`, `_TOOL_CRASH_SAFE_PAUSE` tắt hotend + `idle_state=True`, `_PRIME_LINES_TOOL`) đã nạp đúng.
- [x] **Hậu kiểm Vòng 3 & Triển khai `MA-47`/`MA-49` lên `voron-local` (`2026-12-24 20:56 +07`):** Đã sửa `MA-47` (soft-reject `PAUSE` thủ công giữa `PRINT_START`) và `MA-49` (dời xóa `RESUME.idle_state=False` sang `_RESUME_FINALIZE` cho cả Mode A và Mode B) ở commit `614eb88` (`validate_repo.py` 5/5 PASS, `unittest` 60/60 PASS), push `origin/main`, pull Pi, chạy `VORON_DEPLOY_DRY_RUN=1` PASS (chỉ đổi `print-macros.cfg`), triển khai bằng `install.sh` (backup `/home/voron/printer_data/config_backups/config-install-20261224-205544-Qc6O9c`), restart Klipper (`ok`) và xác minh runtime: `state: ready`, `warnings: []`, `AFC_LOADED: False`, `MA47_LOADED: True`, `MA49_LOADED: True`.
- [x] **Khai báo & triển khai cảm biến nhiệt độ `WGB1_MCU`/`WGB2_MCU` + chuẩn hóa tiếng Anh (`2026-12-24 21:30 +07`):** Xác nhận `wgb1`/`wgb2` (`stm32f446xx`) hỗ trợ `temperature_mcu`; khai báo trong `config/Printer-Setup/BoxTurtle/wgb5.cfg`, chuẩn hóa `README.md` và `tool-temp-bench.cfg` sang tiếng Anh (giữ đồng nhất tiếng Anh trên cả GitHub và CM4 theo quyết định của người vận hành). Đã push `7b6c752`, dry-run + triển khai qua `install.sh` (backup `/home/voron/printer_data/config_backups/config-install-20261224-212954-W9IM3F`), restart Klipper và xác minh đọc nhiệt độ thực tế: `WGB1_MCU = 38.83 °C`, `WGB2_MCU = 35.08 °C`, `state: ready`, `warnings: []`.
- [x] **Giả lập trạng thái in nhiều màu & Đánh giá rủi ro macro người dùng (`2026-12-25 15:40 +07`, chỉ đọc Pi, không sửa `.cfg`):** Xây dựng bộ giả lập có trạng thái (stateful Klipper/KTC-Easy Jinja2) tại `tests/test_multicolor_simulation.py` (nạp toàn bộ 18 file `.cfg` người dùng viết ở Mode A + 2 file Mode B, loại trừ hoàn toàn macro clone upstream) và lập báo cáo [`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`](MULTICOLOR_MACRO_RISK_ASSESSMENT.md). Đã commit `91b2e7d` trên `main`.
- [x] **Sửa rủi ro in nhiều màu P1 (`MC-01`–`MC-03`) & P2 (`MC-04`–`MC-07`) trên nhánh `fix/multicolor-macro-risks` (`2026-12-25 16:00 +07`, local):**
  - `MC-01` (`toolchanger-config.cfg`): `after_change_gcode` kiểm tra cảm biến sợi (Mode A & Mode B) của đầu vừa mount khi `ps == "printing"` và pause ngay nếu trống.
  - `MC-02` (`toolchanger-config.cfg`, `tool-crash.cfg`, `print-macros.cfg`): `error_gcode` gọi `_TOOL_CRASH_SAFE_PAUSE FROM_TOOLCHANGE=1`, ghi `paused_tool = -1` (qua `_PRINT_PAUSED UNKNOWN_TOOL=1`) khi lỗi xảy ra trong lúc đổi đầu để chặn `RESUME` từ tọa độ dock và hướng dẫn `CANCEL_PRINT`.
  - `MC-03` (`toolchanger-config.cfg`): `SET_TEMPERATURE_WITH_DEADBAND` kẹp `wait_min >= min_extrude_temp` khi `s >= min_extrude_temp`.
  - `MC-04` (`print-macros.cfg`): `_RESUME_AFTER_TOOL_CHECK` tự khôi phục `last_extruder_temp` nếu nhiệt/mục tiêu hiện tại tụt > 5 °C dưới nhiệt lưu ngay cả khi không qua `idle_timeout`.
  - `MC-05` (`print-macros.cfg`): `_PRINT_STATE` lưu `used_tools`, `_RESUME_AFTER_TOOL_CHECK` hâm lại `M104` standby `150 °C` cho các đầu thuộc `used_tools` khi resume sau `idle_timeout` / `tool_crash`.
  - `MC-06` (`prime-lines.cfg`): `_PRIME_LINES_TOOL` tắt toàn bộ hotend (`M104 T* S0`) và trả `_PRINT_STATE='idle'` trước khi gọi `_PRIME_LINES_ABORT`.
  - `MC-07` (`print-macros.cfg`, `tool-crash.cfg`): `PAUSE` / `_TOOL_CRASH_SAFE_PAUSE` cảnh báo khi target chụp < `min_extrude_temp`; `_RESUME_AFTER_TOOL_CHECK` từ chối sớm không chờ `M109` vô ích.
  - Cập nhật assertion khóa hồi quy tại `tests/test_multicolor_simulation.py`, `tests/test_macro_audit_round2.py`, `tests/test_macro_audit_batch2_3.py`. Kết quả: `validate_repo.py` 5/5 PASS, `unittest` 73/73 PASS.
- [x] **Merge `main` & Triển khai Mode A (`57bb876`) lên `voron-local` (`2026-12-25 16:18 +07`):** Xác nhận GitHub Actions CI PASS trên cả `main` (`51759618281`) và `fix/multicolor-macro-risks` (`51759611281`), pull `~/Stealthchanger` về `57bb876`, chạy `VORON_DEPLOY_DRY_RUN=1` PASS (đúng 4 file `.cfg` thay đổi, render đủ 9 MCU, giữ nguyên `SAVE_CONFIG`), triển khai qua `install.sh` (backup `/home/voron/printer_data/config_backups/config-install-20261225-161719-WpGans`), restart Klipper (`POST /printer/restart` → `ok`). Xác minh runtime: `state: ready`, `0 warnings`, `print_stats: standby`, `AFC_LOADED: False`, `_PRIME_LINES_ABORT` + `_PRINT_STATE.used_tools` + `MC-01`/`MC-02` đã nạp đúng.
- [x] **Giám sát chỉ đọc bản in test 2 màu ABS (`Dia_ABS_2m37s.gcode`, `2026-12-25 19:16–19:29 +07`, `voron-local` ở `2d6ba3f`):** Theo dõi trọn vẹn chu trình 2 màu `T1`+`T2` (bắt đầu từ `T4` đang gắn → `G28` → đổi `T0` purge PETG `235 °C` → gia nhiệt bàn `20.9→105 °C` → `Heat soak 90s` → QGL 2 retry `0.00686 mm` → Touch Home đạt lần đầu `-0.063 mm` → Adaptive Mesh → `PRIME_LINES` `T2`→`T1` → đổi màu `T1→T2→T1` → `PRINT_END` dock `T1` & park shuttle rỗng `X174 Y316 Z20`). Kết quả: `state: ready`, `0` lỗi/cảnh báo Klipper, `can0` `889,776 RX / 230,174 TX` với `0` errors/dropped/retries trên cả 9 MCU (`EBB4` ổn định), `MC-01`–`MC-07` hoạt động không false-positive (`_PRINT_STATE.used_tools=[1,2]` → `[]`, PA reset `0.0`).
- [x] **Giám sát chỉ đọc bản in test 2 màu PETG (`Dia_PETG_2m31s.gcode`, `2026-12-25 19:37–19:44 +07`, `voron-local` ở `2d6ba3f`):** Theo dõi trọn vẹn chu trình 2 màu `T3`+`T4` (bắt đầu từ shuttle rỗng → `G28` → `T0` purge PETG `240 °C` → `Heat soak skipped` do bàn ấm `bed rise=3.3 °C` → QGL 2 retry `0.006122 mm` → Touch Home đạt lần đầu `-0.048 mm` → Adaptive Mesh → `PRIME_LINES` `T3`→`T4` → đổi màu `T4→T3→T4` → `PRINT_END` dock `T4` & park shuttle rỗng `X174 Y316 Z20`, `Complete`). Kết quả: **`0` lỗi/cảnh báo Klipper** (không cần sửa `.cfg`), `can0` đạt `1,293,150 RX / 355,109 TX` với `0` errors/dropped/retries trên cả 9 MCU (xác nhận `EBB4`/`KI-001` in & đổi đầu ổn định), `print_stall` chỉ tăng `+1` (`23→24`), nhiệt độ khỏe (`EBB0..4 = 45.3–50.3 °C`, `cartographer_coil = 50.6 °C`, `WGB1/2 = 32.7/29.5 °C`). Qua 2 bản in liên tiếp đã nghiệm thu thực tế đủ cả 5 đầu `T0`–`T4` trên `57bb876`.
- [x] **Tối ưu ổn định hậu giám sát 2 bản in thật (`2026-12-25 19:53 +07`, local trên `fix/live-print-stability`):**
  - `OBS-01` (`toolchanger-config.cfg`): `SET_TEMPERATURE_WITH_DEADBAND` luôn cập nhật `SET_HEATER_TEMPERATURE`, nhưng bỏ qua `TEMPERATURE_WAIT` thừa khi nhiệt độ thực tế đã nằm trong `[wait_min, wait_max]` (triệt tiêu đứng chờ lặp `M109` trên wipe tower từ OrcaSlicer & `_PRIME_LINES_TOOL`).
  - `OBS-02` + `MC-08` (`toolchanger-config.cfg`): Dời `START_CRASH_DETECTION` (và kiểm tra cảm biến sợi `MC-01`) xuống cuối `after_change_gcode` sau `SET_INPUT_SHAPER` để không bật crash watchdog sớm ~4 s khi đầu in vẫn đang rời dock; bỏ gọi lặp `_SYNC_INACTIVE_LEDS` (`4 × G4 P10 = 40 ms` dwell + 12 lệnh CAN LED thừa mỗi lần đổi đầu, vì `dropoff_gcode` đã đặt đầu cũ về `standby`).
  - `MC-09` (`BoxTurtle/wgb5.cfg`): `_WGB_BTN_DISPATCH` (Mode B) bỏ qua cạnh `DOWN` khi máy đang bận/in/pause.
  - Sửa cắt chuỗi `M117 Stopped; inspect tool` → `M117 Stopped - inspect tool` trong `_PRINT_END_FINALIZE` (`print-macros.cfg`).
  - Bổ sung & cập nhật test khóa hồi quy tại `tests/test_multicolor_simulation.py` (`validate_repo.py` 5/5 PASS, `unittest` 75/75 PASS).
- [x] **Merge `main` & Triển khai Mode A (`45201e5`) lên `voron-local` (`2026-12-25 20:07 +07`):** Xác nhận GitHub Actions CI run `51789559079` PASS (`completed / success`), pull `~/Stealthchanger` về `45201e5`, chạy `VORON_DEPLOY_DRY_RUN=1` PASS (đúng 3 file `.cfg` đổi, render đủ 9 MCU, giữ nguyên `SAVE_CONFIG`), triển khai qua `install.sh` (backup `/home/voron/printer_data/config_backups/config-install-20261225-200650-XNfsRQ`), restart Klipper (`POST /printer/restart` → `ok`). Xác minh runtime: `state: ready`, `0 warnings`, `print_stats: standby`, `AFC_LOADED: False`, `OBS01_LOADED: True`, `MC08_NO_SYNC: True`, `MC09_LOADED: True`.
- [x] **Đo lặp 3 lần độ lệch Z sơ bộ giữa `T0`–`T4` qua console Moonraker (`2026-12-25 20:39–20:54 +07`, Đợt 1):** `T1 = -0.2817`, `T2 = -0.1559`, `T3 = -0.2849`, `T4 = -0.0606` (spread `0.0068–0.0330 mm`).
- [x] **Đo lặp 5 lần độ lệch Z sơ bộ giữa `T0`–`T4` qua console Moonraker (`2026-12-25 21:07–21:29 +07`, Đợt 2, QGL only):** `T1 = -0.3724` (`0.0299`), `T2 = -0.2406` (`0.0247`), `T3 = -0.3616` (`0.0275`), `T4 = -0.1302` (`0.0291`).
- [x] **Đo lặp 5 lần độ lệch Z sơ bộ có `CARTOGRAPHER_TOUCH_HOME` trước mỗi lần (`2026-12-25 21:38–22:00 +07`, Đợt 3, giả lập quy trình in thực tế):** QGL (`0.0016–0.0072 mm`, 4/5 vòng 0 retry) + `M104 T0 S145` + `CARTOGRAPHER_TOUCH_HOME` (`+0.086 / +0.090 / +0.089 / +0.081 / +0.091 mm`, TB `+0.0874 mm`, spread `0.010 mm`) + `CALIBRATE_ALL_Z_OFFSETS`. Kết quả TB 5 lần (spread): `T1 = -0.3586` (`0.0166 mm`), `T2 = -0.2230` (`0.0291 mm`), `T3 = -0.3467` (`0.0158 mm`), `T4 = -0.1085` (`0.0198 mm`).
- [x] **Cập nhật `gcode_z_offset` theo Trung bình Đợt 3 vào `SAVE_CONFIG` trên `voron-local` (`2026-12-25 22:07 +07`, theo phê duyệt):** Backup `printer.cfg` tại `/home/voron/printer_data/config_backups/printer.cfg.pre-zoffset-20261225-2207`, cập nhật 4 dòng `gcode_z_offset` (`T1=-0.3586`, `T2=-0.2230`, `T3=-0.3467`, `T4=-0.1085`), restart Klipper (`ok`) và cập nhật bảng tham chiếu `docs/TOOLCHANGER.md` lên GitHub (`SAVE_CONFIG` vẫn giữ cục bộ trên máy in theo quy tắc an toàn).

## In Progress

- [ ] BLOCKED Mode B do người vận hành xác nhận chưa lắp đủ PTFE và nghiệm thu từng lane theo [đánh giá](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md).

## Pending Tasks (Ưu tiên cao)

1. KI-009 đã nạp. Chờ nghiệm thu pause/resume thực tế khi được phê duyệt riêng.
2. BLOCKED Mode B cho đến khi áp bản vá và nghiệm thu KI-012 (AFC PAUSE/RESUME), xác minh KI-013, đủ PTFE và được phê duyệt. Giữ bridge KTC tắt, xác minh AFC là nguồn chọn cuộn duy nhất khi tích hợp Spoolman.
3. KI-001 theo dõi EBB4. Tại thời điểm kiểm tra can0 không báo bus-off, lỗi hoặc drop, klippy.log hiện tại không có dòng mất kết nối EBB4. Chưa kết luận ổn định dài hạn.
4. Lập kế hoạch đồng bộ firmware MCU trên mạng CAN (`KI-004`).
5. Nghiệm thu thực tế có giám sát (khi được phê duyệt): `PAUSE`/`RESUME` (`KI-009`), và `tool_crash` tắt hotend + `RESUME` tự gia nhiệt lại (`MA-32`).

## Known Issues & Blockers

- Xem [KI-007 và KI-009 đến KI-015](KNOWN_ISSUES.md).
- Đã duyệt dừng và tắt tự khởi động bridge, merge/push và đồng bộ checkout. Không kích hoạt AFC hoặc thử phần cứng.

- **Hoàn thành local 24/12** — KI-014 đã có patch và [mô phỏng AFC + Moonraker](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#ki-014). KI-015 đã giảm rủi ro bằng [patch Moonraker tùy chọn](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#ki-015), đã có [SQLite và lab phục hồi](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#phục-hồi-ki-015) local, chờ nghiệm thu trên dịch vụ thật và đo cửa sổ mất dữ liệu. Cần đối chiếu trình tự sự kiện RPC và E khi nghiệm thu, chưa xác nhận lượng tiêu hao thực. Không bật Mode B hay bridge.

## Deployment & Verification Status

- **VERIFIED local 24/12** — Python 3.14.7, validate_repo 5/5, unittest 24/24, check_afc_patch 10/10, check_print_scenarios 12/12 (80 ca đổi tool có kiểm tổng mm), check_usage_recovery 9/9. CI bổ sung chưa chạy trên GitHub. Chưa push, deploy hoặc thử phần cứng. Hai patch AFC và patch Moonraker chưa áp trên Pi.

- **Deployment Status:** `VERIFIED` Mode A lúc `2026-12-25 20:07 +07`, Klipper `ready`, `0 warnings`, `AFC_LOADED: False`, `OBS-01`/`OBS-02`/`MC-01`–`MC-09` đã nạp. Pi đồng bộ `main` (`45201e5`, backup `/home/voron/printer_data/config_backups/config-install-20261225-200650-XNfsRQ`). Các patch AFC/Moonraker chỉ chép sẵn vào `scripts/patches/`, chưa áp dụng.
- **Verification Status (`2026-12-25 20:07`):** `validate_repo.py` 5/5 PASS, `unittest` 75/75 PASS, GitHub Actions CI PASS (`51789559079`), live Klipper runtime `ready` (`0 warnings`). Đã nghiệm thu 2 bản in test 2 màu phủ đủ `T0`–`T4` trên `57bb876`; chưa nghiệm thu phần cứng `PAUSE`/`RESUME` thật hoặc `tool_crash` thật.
