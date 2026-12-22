# ROADMAP — STEALTHCHANGER

Lộ trình phát triển và xử lý nợ kỹ thuật, phân loại theo mức độ ưu tiên. **Không tự ý triển khai bất kỳ hạng mục nào khi chưa có yêu cầu và phê duyệt từ người vận hành.**

## P0 — Safety Critical & Deployment Blockers

- [ ] **P0-1: Cập nhật `render-identities.py` hỗ trợ `WGB1` và `WGB2`** (`KI-003`)
  - Bằng chứng: `wgb5.cfg` yêu cầu không công khai CAN UUID, nhưng `config/scripts/render-identities.py` mới chỉ hỗ trợ `MAIN`, `CARTOGRAPHER`, `T0..T4`.
  - Hành động: Bổ sung `WGB1` và `WGB2` vào `FILES` và `LIVE_FILES` của `render-identities.py`, kèm unit test trước khi chạy `install.sh` lần tiếp theo.
- [x] ~~**T1 dock verification**~~ (`KI-002` — Người vận hành xác nhận tọa độ trong `T1.cfg` đã chính xác ngày `2026-12-22`).
- [ ] **P0-2 (Monitoring): Theo dõi ổn định kết nối CAN `EBB4` sau khi xử lý jack cắm lỏng** (`KI-001`)
  - Nguyên nhân đã xác định: jack cắm lỏng. Kiểm tra strain relief và giám sát `canbus_stats EBB4`.

## P1 — Stability (Ổn định hệ thống)

- [ ] **P1-1: Đồng bộ phiên bản firmware MCU trên mạng CAN** (`KI-004`)
  - Hiện tại host Klipper là `v0.14.0-17`, `wgb1`/`wgb2` là `v0.14.0-17`, trong khi `mcu`, `EBB2`, `EBB4` ở `v0.13.0-593`, `EBB0`/`EBB1` ở `v0.13.0-628`, `EBB3` ở `v0.13.0-636`.
  - Hành động: Lập kế hoạch flash đồng bộ qua Katapult theo từng bước, có backup và kiểm tra từng board khi máy rảnh.
- [ ] **P1-2: Hoàn tất chuyển đổi nguồn chính sang repo `Stealthchanger`** (`KI-005`, `ADR-007`)
  - Đã chốt chuyển hẳn từ `All-Config-Voron` sang `Stealthchanger`.
  - Hành động: Cập nhật URL trong `config/scripts/update.sh` và `[update_manager]` trong `moonraker.conf` trên Pi khi được phê duyệt.
- [ ] **P1-3: Đánh giá việc áp dụng hoặc loại bỏ `klipper-pty-client-gate.patch`** (`KI-006`)
  - Patch tồn tại trong `config/scripts/patches/` nhưng chưa được áp dụng vào `~/klipper/klippy/gcode.py` và chưa được tích hợp vào `install.sh`.

## P2 — Functionality (Mục tiêu tích hợp chính hiện tại)

- [ ] **P2-1 (Ưu tiên chính): Tích hợp BoxTurtle 5-lane (WGB V3) với AFC và Spoolman**
  - Tài liệu tham khảo: [`docs/REFERENCES.md`](docs/REFERENCES.md) (WGB V3, AFC Project Docs, Spoolman).
  - Hiện trạng: `wgb5.cfg` và `bt-controls.cfg` mới có định nghĩa phần cứng 5 lane (`wgb1`/`wgb2`), LED trạng thái và button preview.
  - Hành động: Nghiên cứu tương thích giữa **AFC** (`afc-klipper-add-on`) với **KTC-Easy 5-toolhead** + **2x WGB V3** + **Spoolman** (gán spool theo lane/tool, load/unload/buffer sync, không xung đột với `tool_crash` và `filament_switch_sensor`).
- [ ] **P2-2: Nghiên cứu & đánh giá chuyên sâu migration KTC-Easy → BTC**
  - Tham khảo [`docs/MIGRATION_KTC_BTC.md`](docs/MIGRATION_KTC_BTC.md); chỉ thực hiện khi có đầy đủ tiêu chí tương thích Cartographer + `tool_crash` + 5-toolhead.

## P3 — Performance (Tối ưu hiệu năng)

- [ ] **P3-1: Hiệu chuẩn `pressure_advance` cho từng toolhead `T0`–`T4`**
  - Hiện trường `pressure_advance` trong `T0.cfg`–`T4.cfg` đang bị comment (`# pressure_advance: 0.03`).
- [ ] **P3-2: Chuẩn hóa tên bed mesh lưu trữ**
  - Sửa lỗi chính tả tên profile `Besh_Mesh_PETG_80` trong `SAVE_CONFIG` ở lần hiệu chuẩn mesh kế tiếp.

## P4 — Enhancement (Cải tiến & vận hành)

- [ ] **P4-1: Tích hợp CI (GitHub Actions) chạy `tests/validate_repo.py` trên mỗi PR.**
- [ ] **P4-2: Xử lý cảnh báo `machine.device_power.off` trong `moonraker.log` nếu có thiết bị nguồn thông minh hoặc tắt gọi API power từ client.**
- [ ] **P4-3: Kiểm tra trạng thái dịch vụ `Spoolman` và ghi nhận unit quản lý vào manifest.**
