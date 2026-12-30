# Danh sách Lỗi Đã Đóng (`docs/archive/RESOLVED_ISSUES.md`)

> Lưu trữ lạnh (Cold Archive) cho các mục `KI-*` đã được đóng (`RESOLVED`), tách khỏi [`docs/KNOWN_ISSUES.md`](../KNOWN_ISSUES.md) để giữ danh sách lỗi đang mở gọn nhẹ.

---

### `KI-002` — Tọa độ dock `T1` sau bảo trì phần cứng (`RESOLVED` 2026-12-22)
- Người vận hành xác nhận tọa độ trong `toolchanger/tools/T1.cfg` (`params_park_x: 102, params_park_y: 0, params_park_z: 330`) **là tọa độ chính xác** (`VERIFIED`).

### `KI-003` — `render-identities.py` hỗ trợ CAN UUID cho `wgb1` và `wgb2` (`RESOLVED` 2026-12-22)
- Đã cập nhật `config/scripts/render-identities.py` cho đủ 9 MCU (`MAIN`, `CARTOGRAPHER`, `T0..T4`, `WGB1`, `WGB2`), PASS 6/6 unit test (`tests/test_render_identities.py`) và PASS `VORON_DEPLOY_DRY_RUN=1` trên `voron-local` (`VERIFIED`).

### `KI-005` — Chuyển đổi nguồn cấu hình từ `All-Config-Voron` sang `Stealthchanger` (`RESOLVED` 2026-12-22)
- Đã clone `~/Stealthchanger`, sao lưu `moonraker.conf.pre-stealthchanger`, chuyển `[update_manager Stealthchanger]` trên `voron-local`, restart `moonraker` và xác minh `/machine/update/status` báo `is_valid: true`, `pristine: true` (`VERIFIED`).

### `KI-010` — Bridge KTC gọi endpoint Spoolman chưa bật (`RESOLVED` 2026-12-23)
- Trước xử lý: `voron-spool.service` (`~/Spoolman/tool_spool.py`) lặp 404 trên `/server/spoolman/spool_id` mỗi ~3.2 s (31.276 dòng) do Moonraker chưa bật `[spoolman]`.
- `VERIFIED` 2026-12-23 20:09:11 +07: đã dừng và tắt tự khởi động `voron-spool.service` (`inactive/disabled`), giữ `spoolman.service` `active/enabled`; 0 lỗi 404 mới trong 61 giây theo dõi.
- Rollback (chỉ khi được duyệt và không dùng AFC): `systemctl --user enable --now voron-spool.service`.

### `KI-011` — Nguồn deploy cũ hơn cấu hình đang chạy (`RESOLVED` 2026-12-23)
- `VERIFIED`: đã fast-forward `main` và checkout Pi từ `4e74ba9` đến `c53b3e6`, khớp 100% 3 file live từ `749c1f1` theo `cmp` và `rsync` dry-run.

### `KI-009` — Nghiệm thu thực tế `PAUSE`/`RESUME` sau bản sửa `_RESUME_FINALIZE` (`RESOLVED` 2026-12-30)
- `VERIFIED` trên `voron-local` (`51b4edb`, Mode A, bản in `Boxturtle_ABS_1h17m.gcode`, `T1` ABS, lớp 2 `gcode Z = 0.40 mm`, `SD 7.2%`):
  - **`PAUSE` (`U3`):** `T1` nhấc `+5.0 mm` và đỗ chính xác tại `gcode_pos: [180.0, 120.0, 5.4]`, `is_paused=True`, `_PRINT_STATE='paused'`, `paused_tool=1`, `_TOOL_RECOVERY=0`, `toolchanger=ready` (`active=detected=T1`), `0` lỗi log/CAN (xác nhận qua camera).
  - **`RESUME` (`A6`):** `T1` tái khởi tạo `toolchanger`, bật lại `tool_crash: enabled`, quay lại in mượt (`SD 7.2% → 9.3%` trong 20 s, `BED 99.9/100.0 °C`, `T1 249.6/250.0 °C`, `is_paused=False`, `_PRINT_STATE='printing'`, `_TOOL_RECOVERY=0`, `0` lỗi log/CAN, `stalls=1` một lần duy nhất lúc khởi động lại buffer sau pause).
  - **Kiểm tra khóa & guard khi rảnh (`A1`/`A2`/`A4`/`U2`/`U8`):** `RESUME` soft-reject khi `_TOOL_RECOVERY=1`; `CLEAN_NOZZLE` chặn bằng `CommandError`; `CONFIRM_TOOL_RECOVERY` tái khởi tạo KTC về `ready` và xóa khóa (idempotent khi gọi lại); `SELECT_TOOL T=99` và `SELECT_TOOL` soft-reject giữ nguyên `tc_status=ready`; `BT_STATUS` trả đủ 5 lane khi `print_stats=cancelled`.
