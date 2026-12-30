# ROADMAP — STEALTHCHANGER

Lộ trình phát triển và xử lý nợ kỹ thuật, phân loại theo mức độ ưu tiên. **Không tự ý triển khai bất kỳ hạng mục nào khi chưa có yêu cầu và phê duyệt từ người vận hành.**

## P0 — Safety Critical & Deployment Blockers

- [x] **P0-1: Cập nhật `render-identities.py` hỗ trợ `WGB1` và `WGB2`** (`KI-003` — đã hoàn thành, PASS 6/6 unit tests và PASS `VORON_DEPLOY_DRY_RUN=1` trên `voron-local` ngày `2026-12-22`).
- [x] ~~**T1 dock verification**~~ (`KI-002` — Người vận hành xác nhận tọa độ trong `T1.cfg` đã chính xác ngày `2026-12-22`).
- [ ] **P0-2 (Monitoring): Theo dõi ổn định kết nối CAN `EBB4` sau khi xử lý jack cắm lỏng** (`KI-001`)
  - Nguyên nhân đã xác định: jack cắm lỏng. Kiểm tra strain relief và giám sát `canbus_stats EBB4`.

## P1 — Stability (Ổn định hệ thống)

- [ ] **P1-6** KI-012 đã sửa offline. Chờ duyệt áp bản vá và nghiệm thu PAUSE/RESUME trước khi in Mode B. Xác minh cả startup và nút nhả sau sửa KI-013.

- [x] **P1-4** Đã đồng bộ main và checkout Pi, xác minh ba file cấu hình live (KI-011).
- [x] **P1-5** Đã nghiệm thu `KI-009` trên `voron-local` (`51b4edb`, Mode A, `2026-12-30`): `PAUSE` đỗ đúng `X180 Y120 Z5.4` (`U3`), `RESUME` quay lại in mượt (`A6`, `0` lỗi log/CAN), các guard khóa rảnh `A1`/`A2`/`A4`/`U2`/`U8` đều PASS.

- [ ] **P1-1: Đồng bộ phiên bản firmware MCU trên mạng CAN** (`KI-004`)
  - Hiện tại host Klipper là `v0.14.0-17`, `wgb1`/`wgb2` là `v0.14.0-17`, trong khi `mcu`, `EBB2`, `EBB4` ở `v0.13.0-593`, `EBB0`/`EBB1` ở `v0.13.0-628`, `EBB3` ở `v0.13.0-636`.
  - Hành động: Lập kế hoạch flash đồng bộ qua Katapult theo từng bước, có backup và kiểm tra từng board khi máy rảnh.
- [x] **P1-2: Hoàn tất chuyển đổi nguồn chính sang repo `Stealthchanger`** (`KI-005`, `ADR-007` — đã clone `~/Stealthchanger` và chuyển `[update_manager Stealthchanger]` trên `voron-local`, xác minh `is_valid: true` ngày `2026-12-22`).
- [ ] **P1-3: Đánh giá việc áp dụng hoặc loại bỏ `klipper-pty-client-gate.patch`** (`KI-006`)
  - Patch tồn tại trong `config/scripts/patches/` nhưng chưa được áp dụng vào `~/klipper/klippy/gcode.py` và chưa được tích hợp vào `install.sh`.

## P2 — Functionality (Mục tiêu tích hợp chính hiện tại)

- [ ] **P2-1 (Ưu tiên chính): Tích hợp BoxTurtle 5-lane (WGB V3) với AFC và Spoolman**
  - Tài liệu thiết kế: [`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`](docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md) và [`docs/REFERENCES.md`](docs/REFERENCES.md).
  - Hiện trạng: Đã hoàn thành thiết kế kiến trúc, phân tích 5 điểm xung đột và kế hoạch triển khai Phase A–D; Spoolman `v0.27.1` đã xác minh chạy thực tế tại `127.0.0.1:7912`.
  - AFC 790e74d đã cài. Giữ Mode A khi thiếu PTFE. Chờ hoàn thiện đường sợi, đo từng lane, nghiệm thu L0/T0 trước khi mở rộng. Xem KI-007.
- [x] **P2-3** Đã dừng và tắt tự khởi động bridge KTC, không phát sinh thêm lỗi 404 (KI-010). Nghiệm thu chọn cuộn còn thuộc P2-1.
- [ ] **P2-2: Nghiên cứu & đánh giá chuyên sâu migration KTC-Easy → BTC**
  - Tham khảo [`docs/MIGRATION_KTC_BTC.md`](docs/MIGRATION_KTC_BTC.md); chỉ thực hiện khi có đầy đủ tiêu chí tương thích Cartographer + `tool_crash` + 5-toolhead.

## P3 — Performance (Tối ưu hiệu năng)

- [ ] **P3-1: Hiệu chuẩn `pressure_advance` cho từng toolhead `T0`–`T4`**
  - Hiện trường `pressure_advance` trong `T0.cfg`–`T4.cfg` đang bị comment (`# pressure_advance: 0.03`).
- [ ] **P3-2: Chuẩn hóa tên bed mesh lưu trữ**
  - Sửa lỗi chính tả tên profile `Besh_Mesh_PETG_80` trong `SAVE_CONFIG` ở lần hiệu chuẩn mesh kế tiếp.

## P4 — Enhancement (Cải tiến & vận hành)

- [x] **P4-1** [GitHub Actions CI](.github/workflows/ci.yml) chạy validator và toàn bộ unittest trên push và pull request. [Lần chạy push đã xác minh](https://github.com/IDcrazy123/Stealthchanger/actions/runs/51341061816).
- [ ] **P4-2: Xử lý cảnh báo `machine.device_power.off` trong `moonraker.log` nếu có thiết bị nguồn thông minh hoặc tắt gọi API power từ client.**
- [x] **P4-3: Kiểm tra trạng thái dịch vụ `Spoolman` và ghi nhận unit quản lý vào manifest.**
