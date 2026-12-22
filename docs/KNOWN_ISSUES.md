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

### `KI-003` — `render-identities.py` chưa hỗ trợ CAN UUID cho `wgb1` và `wgb2`
- **Severity:** `P0 - High (Deployment Blocker)`
- **Symptoms:** Nếu chạy `install.sh` từ repo công khai đã thay placeholder `@VORON_CAN_WGB1@` / `@VORON_CAN_WGB2@` trong `wgb5.cfg`, `render-identities.py` sẽ không render 2 UUID này, dẫn đến Klipper lỗi khởi động.
- **Evidence:** `config/scripts/render-identities.py` chỉ khai báo `MAIN`, `CARTOGRAPHER`, `T0..T4` trong `FILES` và `LIVE_FILES`, trong khi `config/Printer-Setup/BoxTurtle/wgb5.cfg` ghi rõ `Render WGB1/WGB2 locally. Never publish the machine's CAN identities.`
- **Root Cause:** `wgb5.cfg` được thêm sau nhưng chưa cập nhật `render-identities.py`.
- **Affected Components:** `config/scripts/render-identities.py`, `config/Printer-Setup/BoxTurtle/wgb5.cfg`, `config/scripts/install.sh`.
- **Workaround:** Không dùng `install.sh` từ repo này lên máy in cho đến khi cập nhật `render-identities.py`.
- **Proposed Solution:** Bổ sung `WGB1` và `WGB2` (từ `Printer-Setup/BoxTurtle/wgb5.cfg`) vào `render-identities.py` kèm unit test.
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

### `KI-005` — Song song hai repository cấu hình (`All-Config-Voron` vs `Stealthchanger`)
- **Severity:** `P1 - Medium (Operational Risk)`
- **Symptoms:** Dễ gây drift cấu hình nếu vừa cập nhật qua Moonraker (`All-Config-Voron`, hiện đang chậm 2 commit so với remote) vừa phát triển trên `Stealthchanger`.
- **Evidence:** `moonraker.conf` khai báo `[update_manager All-Config-Voron]` trỏ tới `https://github.com/IDcrazy123/All-Config-Voron.git`.
- **Root Cause:** Đang trong quá trình chuyển tiếp/chuẩn hóa sang repository `Stealthchanger`.
- **Affected Components:** `moonraker.conf`, quy trình deployment.
- **Workaround:** Luôn kiểm tra trạng thái thực tế trên Pi trước mọi thay đổi.
- **Proposed Solution:** Người vận hành đã chốt (`2026-12-22`, xem `ADR-007`) **chuyển hẳn sang sử dụng repo `Stealthchanger`**. Cần cập nhật `[update_manager]` trong `moonraker.conf` trên Pi và `config/scripts/update.sh` (URL archive) ở đợt triển khai được phê duyệt kế tiếp.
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

### `KI-007` — BoxTurtle 5-lane mới hoàn thành phần cứng & chỉ thị, chưa có macro vận hành sợi
- **Severity:** `P2 - Functional Incomplete`
- **Symptoms:** Nút bấm `WGB_BTN_0..4` chỉ in thông báo `BT preview ... - no motion`; chưa có macro load/unload/eject/respooler tự động.
- **Evidence:** `Printer-Setup/BoxTurtle/bt-controls.cfg`.
- **Root Cause:** Đang ở giai đoạn commissioning phần cứng theo chủ đích.
- **Affected Components:** `Printer-Setup/BoxTurtle/wgb5.cfg`, `bt-controls.cfg`.
- **Workaround:** Cấp/thu sợi thủ công.
- **Proposed Solution:** Phát triển từng bước theo Roadmap `P2-1`.
- **Verification Status:** `VERIFIED`.

---

### `KI-008` — Lỗi chính tả tên bed mesh và cảnh báo `machine.device_power.off`
- **Severity:** `P4 - Low`
- **Symptoms:**
  1. `SAVE_CONFIG` lưu tên mesh `Besh_Mesh_PETG_80` (sai chính tả từ `Bed_Mesh_PETG_80`).
  2. `moonraker.log` ghi `JSON-RPC Request Error - Requested Method: machine.device_power.off, Code: -32601`.
  3. `pressure_advance` đang bị comment trong cả 5 file `T0..T4.cfg`.
- **Evidence:** `printer.cfg`, `moonraker.log`, `T0..T4.cfg`.
- **Verification Status:** `VERIFIED`.
