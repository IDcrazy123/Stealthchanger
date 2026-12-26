# Danh sách Lỗi Đang Mở & Technical Debt (`docs/KNOWN_ISSUES.md`)

> **Quy tắc:** Chỉ lưu các lỗi **đang mở / theo dõi / chờ nghiệm thu** (`≤ 120 dòng / ≤ 16 KB`, kiểm soát tự động bởi `tests/validate_repo.py`). Khi một mục chuyển sang `RESOLVED`, di chuyển chi tiết sang [`docs/archive/RESOLVED_ISSUES.md`](archive/RESOLVED_ISSUES.md).

---

### `KI-001` — Mất kết nối CAN với `mcu 'EBB4'` (P1 - Monitoring)
- **Root Cause:** Jack cắm trên cáp `EBB4` bị lỏng (người vận hành xác nhận `2026-12-22`).
- **Status (`VERIFIED` 2026-12-25):** Ổn định qua 2 bản in 2 màu liên tiếp (`1.29M RX packets`, `0` bus-errors/retries, `T4` in & đổi đầu bình thường). Tiếp tục theo dõi dài hạn và cố định strain relief.

### `KI-004` — Phiên bản firmware không đồng nhất giữa Host Klipper và các MCU (P1 - Tech Debt)
- **Evidence:** Host & `wgb1`/`wgb2`: `v0.14.0-17`; `mcu`, `EBB2`, `EBB4`: `v0.13.0-593`; `EBB0`, `EBB1`: `v0.13.0-628`; `EBB3`: `v0.13.0-636` (`cartographer` dùng FW riêng `6.1.0`).
- **Workaround:** Không tự ý cập nhật Klipper trước khi lên kế hoạch flash đồng bộ qua Katapult khi máy rảnh và có phê duyệt.

### `KI-006` — `klipper-pty-client-gate.patch` chưa áp dụng trên Pi (P2 - Low)
- **Status (`VERIFIED`):** Patch lưu tại `config/scripts/patches/klipper-pty-client-gate.patch` chưa áp vào `~/klipper/klippy/gcode.py`; hệ thống chạy ổn định qua UDS `klippy.sock`. Chờ xác nhận bỏ hay giữ là optional.

### `KI-007` — AFC và Spoolman chưa nghiệm thu toàn tuyến (P2 - BLOCKED)
- **Status:** Mode A đang chạy sản xuất ổn định; Mode B bị chặn phần cứng do chưa lắp đủ 5 ống PTFE để đo `dist_hub`/`tool_stn` và nghiệm thu bypass, runout, đồng bộ cuộn. Xem [`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md).

### `KI-008` — Lỗi nhỏ về tên mesh, log RPC và PA comment (P4 - Low)
- **Symptoms:** `SAVE_CONFIG` lưu tên mesh `Besh_Mesh_PETG_80`; `moonraker.log` từng có `machine.device_power.off (-32601)`; `pressure_advance` đang comment trong `T0..T4.cfg` (slicer quản lý PA theo từng sợi).

### `KI-009` — Nghiệm thu thực tế `PAUSE`/`RESUME` sau bản sửa `_RESUME_FINALIZE` (P1 - Pending HW test)
- **Status:** Đã nạp bản sửa `749c1f1` + `MC-04`/`MC-05`/`MC-07` lên Pi (Mode A) và PASS unit/simulation test; chờ nghiệm thu `PAUSE`/`RESUME` có giám sát trên máy thật.

### `KI-012` — AFC tự ý điều khiển chuyển động XYZ/Z-hop khi `PAUSE`/`RESUME` và `CHANGE_TOOL` (P1 - Fixed local, BLOCKED Mode B)
- **Status:** Đã có cặp bản vá tùy chọn [`afc-stealthchanger-pause-resume.patch`](../config/scripts/patches/afc-stealthchanger-pause-resume.patch) (`extras/AFC_error.py`) và [`afc-stealthchanger-toolchange.patch`](../config/scripts/patches/afc-stealthchanger-toolchange.patch) (`extras/AFC.py`, đóng `MCB-01`/`MCB-04`) cùng bộ macro phòng vệ `MCB-02..07` cho AFC `790e74d` (`VERIFIED` offline + CI). Chưa áp lên Pi; không bật Mode B cho đến khi áp đủ patch và nghiệm thu theo [`docs/DEPLOYMENT.md#ki-012`](DEPLOYMENT.md#ki-012).

### `KI-013` — `PREP` và nút nhả Mode B chưa xét chuyển động ngoài job (P2 - Fixed local, Pending Mode B)
- **Status:** Đã sửa guard trong `afc_welcome`, `_AFC_BTN_PRESS` và `_WGB_BTN_DISPATCH` (`MC-09`, VERIFIED qua `tests/test_afc.py` & `tests/test_multicolor_simulation.py`). Chưa thử khởi động Mode B trên máy thật.

### `KI-014` — Chọn lại cuộn sau retract và ID sai trong AFC (P2 - Fixed local, Pending Mode B)
- **Status:** Đã có patch `06eee7a` (`afc-spool-activation.patch`) cho AFC `790e74d` (VERIFIED offline). Chưa áp lên Pi.

### `KI-015` — Sai cuộn khi RPC lỗi hoặc cập nhật E lệch thứ tự (P2 - Mitigated local, OPEN)
- **Status:** Đã có patch Moonraker tùy chọn + SQLite queue/recovery lab (`a71fc25`, `0cecd5c`, VERIFIED 80 ca offline + 9 bài phục hồi). Chưa áp lên Pi và chưa nghiệm thu trên dịch vụ thật. Xem [`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#ki-015`](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#ki-015).

### `KI-016` — Phát hiện kiểm toán `Voron-Audit-000576` & `Voron-Audit-Windows-9dc4380` (`N1`–`N6`) (P1 - Fixed local / Pending deploy & review)
- **Status:** Đã vá offline trên nhánh `fix/voron-audit-windows-n1-n6` (gộp sau `8b6aa77`) cho toàn bộ `N1`–`N6`, `A2`/`A4`/`B1`–`B8`/`C1`/`C3`/`C4` và nối dây patch 2 trong `config/scripts/install.sh`. Chưa áp lên Pi (`voron-local` vẫn chạy `d8334b1`).
- **Chờ duyệt / giới hạn upstream:** `A6` (`[bed_mesh]` `fade_end=0` bù `+0.104..+0.124 mm` tại dock `T1`/`T2` ở `Z=330–331`, chờ duyệt cơ khí); `A3` (upstream KTC `validate_detected_tool` khi 2 cảm biến cùng bật); `A7` (upstream `gcode:command_error` reset KTC về `uninitialized`, giảm thiểu bằng Soft-Reject theo `ADR-005`); `B4` (phân biệt nguồn gọi `PRINT_END` thủ công vs cuối tệp SD); `C2` (Mode B chờ nghiệm thu phần cứng).
