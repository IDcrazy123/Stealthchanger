# Danh sách lỗi đã biết & Technical Debt (`docs/KNOWN_ISSUES.md`)

Tất cả mục dưới đây dựa trên bằng chứng trực tiếp từ cấu hình, mã nguồn và log ngày `2026-12-22`.

---

### `KI-001` — Mất kết nối CAN với `mcu 'EBB4'` gây shutdown (Đã xác định nguyên nhân)
- **Severity:** `P1 - Monitoring` (hạ từ P0 sau khi xác định nguyên nhân vật lý)
- **Symptoms:** Máy in shutdown đột ngột trong quá trình vận hành.
- **Evidence:** `~/printer_data/logs/klippy.log.2026-12-21` ghi nhận `Lost communication with MCU 'EBB4'` và `gcode.CommandError: mcu 'EBB4': No communication with MCU`.
- **Root Cause:** **Jack cắm trên cáp EBB4 bị lỏng** (được người vận hành chẩn đoán & xác nhận ngày `2026-12-22`).
- **Affected Components:** `mcu EBB4`, `T4`, mạng `can0`.
- **Workaround:** Kiểm tra chắc chắn đầu jack cắm CAN/nguồn EBB4 và cố định strain relief.
- **Proposed Solution:** Cố định lại đầu nối/strain relief trên umbilical `EBB4`, theo dõi `canbus_stats EBB4` và `ip -s link show can0` trong các bản in tới.
- **Verification Status:** `VERIFIED` (nguyên nhân đã được người vận hành xác nhận; tiếp tục theo dõi ổn định).

---

### `KI-002` — Tọa độ dock `T1` sau bảo trì phần cứng (`RESOLVED`)
- **Severity:** `Resolved`
- **Symptoms:** Ghi chú cũ trong `T1.cfg` nhắc xác minh tọa độ dock `T1` (`102, 0, 330`).
- **Evidence:** Người vận hành xác nhận ngày `2026-12-22` rằng tọa độ trong `T1.cfg` (`params_park_x: 102, params_park_y: 0, params_park_z: 330`) **là tọa độ chính xác**.
- **Affected Components:** `toolchanger/tools/T1.cfg`.
- **Proposed Solution:** Có thể bỏ comment cảnh báo cũ trong `T1.cfg` ở lần cập nhật config kế tiếp (không thay đổi số tọa độ).
- **Verification Status:** `VERIFIED` (đã xác nhận chính xác bởi người vận hành).

---

### `KI-003` — `render-identities.py` hỗ trợ CAN UUID cho `wgb1` và `wgb2` (`RESOLVED`)
- **Severity:** `Resolved`
- **Evidence:** Đã cập nhật `config/scripts/render-identities.py` cho đủ 9 MCU (`MAIN`, `CARTOGRAPHER`, `T0..T4`, `WGB1`, `WGB2`), PASS 6/6 unit test (`tests/test_render_identities.py`) và **PASS `VORON_DEPLOY_DRY_RUN=1` trên máy in thực tế `voron-local` (`2026-12-22`)**.
- **Verification Status:** `VERIFIED`.

---

### `KI-004` — Phiên bản firmware không đồng nhất giữa Host Klipper và các MCU
- **Severity:** `P1 - Medium (Technical Debt)`
- **Symptoms:** Hiện vẫn chạy được, nhưng rủi ro lỗi giao thức MCU khi nâng cấp Klipper trong tương lai.
- **Evidence:** Truy vấn `/printer/objects/query` ngày `2026-12-22`:
  - Host Klipper & `wgb1`/`wgb2`: `v0.14.0-17-g9ef7a5b01`
  - `mcu`, `EBB2`, `EBB4`: `v0.13.0-593-g2f05309d5`
  - `EBB0`, `EBB1`: `v0.13.0-628-g373f200ca`
  - `EBB3`: `v0.13.0-636-g293e1e9d5`
- **Root Cause:** Các board được flash ở những thời điểm khác nhau.
- **Affected Components:** Toàn bộ 8 Klipper MCU (trừ `cartographer` dùng firmware riêng `CARTOGRAPHER V3 6.1.0`).
- **Workaround:** Không tự ý cập nhật Klipper trước khi lên kế hoạch flash đồng bộ qua Katapult.
- **Proposed Solution:** Lập kế hoạch flash đồng bộ lên cùng commit Klipper khi máy rảnh và có phê duyệt.
- **Verification Status:** `VERIFIED`.

---

### `KI-005` — Chuyển đổi nguồn cấu hình từ `All-Config-Voron` sang `Stealthchanger` (`RESOLVED`)
- **Severity:** `Resolved`
- **Evidence:** Ngày `2026-12-22`, đã clone `~/Stealthchanger`, sao lưu `moonraker.conf.pre-stealthchanger`, chuyển `[update_manager Stealthchanger]` trên `voron-local`, restart `moonraker` và xác minh `/machine/update/status` báo `is_valid: true`, `pristine: true`.
- **Verification Status:** `VERIFIED`.

---

### `KI-006` — `klipper-pty-client-gate.patch` tồn tại trong repo nhưng chưa được áp dụng
- **Severity:** `P2 - Low`
- **Symptoms:** Patch `config/scripts/patches/klipper-pty-client-gate.patch` chưa được áp vào `~/klipper/klippy/gcode.py` (`self.pipe_is_active = True` ở dòng 400) và không có trong `install.sh`.
- **Evidence:** Kiểm tra trực tiếp `grep -n pipe_is_active ~/klipper/klippy/gcode.py` ngày `2026-12-22`.
- **Root Cause:** Patch được lưu tham khảo hoặc bị reset sau lần cập nhật Klipper gần nhất.
- **Affected Components:** `config/scripts/patches/klipper-pty-client-gate.patch`, `~/klipper/klippy/gcode.py`.
- **Workaround:** Hệ thống vẫn chạy bình thường qua UDS `klippy.sock`.
- **Proposed Solution:** Xác nhận với người vận hành xem còn cần patch này không; nếu không thì gỡ bỏ hoặc ghi chú rõ là optional.
- **Verification Status:** `VERIFIED`.

---

### `KI-007` — AFC và Spoolman chưa nghiệm thu toàn tuyến (P2, BLOCKED)

Local 23/12 đã bổ sung bảo vệ bypass, PREP và nút nhả. Đã ghi cấu hình B lên đĩa nhưng không kích hoạt, chưa kiểm tra callback cắm sợi và pause trên máy. Mode A chỉ preview. Mode B có thể chạy PREP và LANE_UNLOAD. Còn thiếu PTFE, kiểm chứng bypass, runout, đồng bộ cuộn và lượng tiêu thụ. Xem [đánh giá](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md).

### `KI-008` — Lỗi chính tả tên bed mesh và cảnh báo `machine.device_power.off`
- **Severity:** `P4 - Low`
- **Symptoms:**
  1. `SAVE_CONFIG` lưu tên mesh `Besh_Mesh_PETG_80` (sai chính tả từ `Bed_Mesh_PETG_80`).
  2. `moonraker.log` ghi `JSON-RPC Request Error - Requested Method: machine.device_power.off, Code: -32601`.
  3. `pressure_advance` đang bị comment trong cả 5 file `T0..T4.cfg`.
- **Evidence:** `printer.cfg`, `moonraker.log`, `T0..T4.cfg`.
- **Verification Status:** `VERIFIED`.

### `KI-009` — RESUME bị từ chối dù đủ điều kiện (P1, VERIFIED trên template)

Moonraker configfile của 4e74ba9 thiếu khai báo extruder trong _RESUME_FINALIZE. Jinja không chia sẻ biến giữa các macro. Cả 10 ca hợp lệ bị từ chối trước sửa. Đã đọc lại toolhead.extruder sau chờ nhiệt trên nhánh local. Đã ghi bản sửa lên Pi 23/12 lúc 17:21. PENDING nạp lại khi máy rảnh, runtime lúc job mới bắt đầu vẫn dùng macro cũ. Không bỏ qua kiểm tra bằng RESUME_BASE. Nếu pause thật, giữ cơ chế bảo vệ và đánh giá trạng thái máy trước khi xử lý.
