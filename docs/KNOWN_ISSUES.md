# Danh sách lỗi đã biết & Technical Debt (`docs/KNOWN_ISSUES.md`)

Mốc khảo sát 22–23/12/2026. Đối chiếu trạng thái triển khai mới nhất trong PROJECT_STATE.md.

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

Bản 4e74ba9 thiếu khai báo extruder trong _RESUME_FINALIZE. VERIFIED 23/12 lúc 19:43, Moonraker xác nhận đã nạp khai báo mới từ 749c1f1. Chưa thử pause/resume trên máy thật. Không bỏ qua kiểm tra bằng RESUME_BASE.

### `KI-010` — Bridge KTC gọi endpoint Spoolman chưa bật (RESOLVED, 23/12/2026)

- 20:03 +07 ngày 23/12, Spoolman 0.27.1 trả lời API riêng. Moonraker không nạp component spoolman, GET /server/spoolman/spool_id trả 404. Đếm 31.052 dòng 404 GET/POST trên đường dẫn này trong moonraker.log hiện có, không phải số lần từ đầu phiên. Cặp yêu cầu localhost lặp khoảng 3,2 giây. Không có bằng chứng ghi thành công hoặc mất dữ liệu.
- Trước xử lý, hai user unit đều active/enabled. ~/Spoolman/tool_spool.py thử xóa ID khi đọc lỗi rồi ngủ 3 giây. Khi phát hiện AFC, script thoát lỗi và Restart=on-failure có thể tạo vòng lặp.
- VERIFIED 20:09:11 +07, đã dừng riêng voron-spool.service rồi tắt tự khởi động bằng systemctl --user disable theo phê duyệt. Trạng thái inactive/disabled. spoolman.service vẫn active/enabled, PID không đổi, API 0.27.1 hoạt động. Không thử reboot.
- Cùng inode moonraker.log, số 404 GET/POST /server/spoolman/spool_id tăng từ 31.256 lên 31.276 trước khi dừng, giữ nguyên 31.276 đến 20:10:12. Không có lỗi mới trong 61 giây. Endpoint vẫn tắt theo chủ đích.
- Rollback chỉ khi được duyệt và đã kiểm tra tích hợp tương thích, dùng systemctl --user enable --now voron-spool.service. Không bật lại khi Moonraker chưa có [spoolman] hoặc khi AFC quản lý cuộn.

### `KI-011` — Nguồn deploy cũ hơn cấu hình đang chạy (RESOLVED, 23/12/2026)

- Trước xử lý, main và Pi ở 4e74ba9, ba file live từ 749c1f1. Cài lại từ nguồn cũ có thể đưa KI-009 trở lại.
- VERIFIED main và checkout Pi fast-forward đến c53b3e6. Ba file khác biệt so với 4e74ba9 khớp live theo cmp và rsync dry-run với checksum. Không có thay đổi config/ từ 749c1f1. Không cần deploy lại. Chạy dry-run install.sh khi rảnh trước lần triển khai cấu hình tiếp theo.

### `KI-012` — AFC có thể yêu cầu chuyển động khi từ chối RESUME (P1, sửa local, BLOCKED nghiệm thu)

- 23/12, bản vá [afc-stealthchanger-pause-resume.patch](../config/scripts/patches/afc-stealthchanger-pause-resume.patch) và macro đã qua kiểm thử offline. Chưa áp lên Pi. Bản gốc trên Pi vẫn có lỗi nếu dùng Mode B. Xem [điều kiện triển khai](DEPLOYMENT.md#ki-012).
- Tiêu chí đóng gồm nạp đúng bản vá và macro cùng phiên bản, không di chuyển khi từ chối, không mất dữ liệu phục hồi, một lần khôi phục hợp lệ, crash không park, kiểm tra timeout và thử có giám sát sau phê duyệt. Các phát hiện sau đây mô tả bản gốc.

- VERIFIED bằng đọc mã và mô phỏng cục bộ AFC 790e74d. AFC_prep.py:103 gọi _rename_macros, thay PAUSE và RESUME bằng handler AFC. AFC_error.py:288–320 kiểm tra homing nhưng có thể yêu cầu nâng Z trước khi gọi macro người dùng. Sau đó điều kiện chứa temp_is_paused (trạng thái trước khi gọi) nên dù macro chỉ RESPOND TYPE=error và vẫn pause, handler vẫn có thể xóa lỗi và gọi restore_pos(False). AFC.py:1320–1379 có thể di chuyển XY/Z nếu position_saved. Nhánh PAUSE cũng cần rà thứ tự Z-hop trước khi vào logic KTC.
- Không phải KI-009. Không phát sinh trên Mode A đang chạy. Chưa xác minh chuyển động thực. Xem [ca tái hiện và tiêu chí nghiệm thu](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md). Không gọi RESUME_BASE để né kiểm tra, không triển khai B đến khi giải quyết trình tự này.

### `KI-013` — PREP và nút nhả chưa xét chuyển động ngoài job (P2, sửa local)

- Trước sửa, giả lập standby với idle_timeout.state=Printing hoặc KTC changing/error vẫn render PREP và LANE_UNLOAD. Bản sửa local yêu cầu Idle/Ready và KTC ready/uninitialized. Chặn khi thiếu trạng thái, đang sấy hoặc benchmark. PREP bị từ chối không tự chạy lại, không được ép biến prep_returned.
- VERIFIED qua tests/test_afc.py. Chưa deploy, chưa thử khởi động Mode B. Phạm vi chỉ gồm afc_welcome và _AFC_BTN_PRESS, không bao gồm lệnh trực tiếp hay callback AFC khi cắm sợi.

### KI-014 — Chọn lại cuộn sau retract và ID sai (P2, sửa local)

VERIFIED offline trên AFC 790e74d và Moonraker 73e8d79. E đi 0 → 10 → 8 → chọn lại cùng lane → 10. AFC gốc xóa ID rồi gán lại, Moonraker hạ mốc E xuống 8 và ghi 12 mm. Patch 06eee7a giữ mốc, ghi 10 mm. ID "bad" từng gây ValueError trước khi sync lane, nay yêu cầu xóa ID. Chỉ bảo vệ set_active_spool. Không xử lý trường hợp thực sự tháo rồi lắp lại tool qua trạng thái không có lane. [Cách kiểm tra](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#ki-014).

### KI-015 — Sai cuộn khi RPC lỗi hoặc cập nhật E lệch thứ tự (P2, giảm rủi ro local, OPEN)

VERIFIED mô phỏng, UNKNOWN tần suất thực. RPC chọn cuộn thất bại có thể giữ ID cũ đến khi chọn lại thành công. Mẫu E cuối của T0 đến sau ID T1 ghi nhầm 1 mm vào T1, chiều ngược lại cũng tái hiện. Không có xác nhận giao dịch giữa hai luồng. Chưa coi lượng tiêu hao là chính xác. Khi được duyệt, đối chiếu timestamp, extruder, E, lane và active ID khi đổi tool, sau reconnect và trước đùn tiếp. Không tự retry lượng đã gửi nếu chưa biết server có ghi nhận. Không bật bridge thứ hai.

**Cập nhật a71fc25** — [KI-015](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#ki-015) đã kiểm 80 ca, không ghi nhầm cuộn trong ma trận. GET kiểm tra cuộn 1 trả 404 sau khi đã chuyển sang cuộn 2 từng xóa ID 2 và 3 mm chờ gửi. Guard giữ cả hai. UNKNOWN sai lệch khi thiếu mẫu E, reconnect giữa retract, dữ liệu lane sai nhưng nhất quán, callback thực và mất RAM. Bản a71fc25 chưa tự phục hồi RPC hay lưu bền vững. Chưa duyệt Mode B.

**Cập nhật 0cecd5c** — [Lưu và phục hồi KI-015](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#phục-hồi-ki-015) VERIFIED trong lab. OPEN cho kiểm chứng trên dịch vụ thực, độ bền thiết bị lưu trữ, phần đùn chưa lấy mẫu hoặc chưa commit và tự đồng bộ RPC. Không tự gửi lại số liệu chưa rõ kết quả. Khi SQLite lỗi phải giữ nguyên DB và kiểm tra nguyên nhân trước khi tiếp tục. Chưa thay đổi production.
