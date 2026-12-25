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
