# Trạng thái dự án (`docs/PROJECT_STATE.md`)

> **Quy tắc bắt buộc:** Mọi AI Agent phải đọc file này ngay sau `AGENTS.md` khi bắt đầu phiên làm việc, và cập nhật lại khi kết thúc phiên có thay đổi.

- **Last Updated:** `2026-12-22 17:58 +07:00`
- **Current Stable Version:** `main @ 7e6f0f6` (`VERIFIED`, đã đẩy lên GitHub)
- **Current Git Branch / Commit:** `feat/afc-phase-b-template` (soạn sẵn mẫu Phase B 1 lane `L0 ↔ T0`, chưa merge vào `main`)
- **Active Project Goal:** Tích hợp **BoxTurtle 5-lane (2x WGB V3) + AFC + Spoolman** trên nền hệ thống 5-toolhead StealthChanger (KTC-Easy) và chuyển hẳn quản lý nguồn về repo `Stealthchanger`.
- **Current Deployed Version (trên máy in `voron-local`):**
  - Klipper: `v0.14.0-17-g9ef7a5b01` (`9ef7a5b018ce7e5c35ea1a5f25ffe332d9bf9247`) (`VERIFIED`)
  - Moonraker: `v0.11.0-11-g73e8d79` (`73e8d797660c157ba5740820bef4238c5537e731`) (`VERIFIED`)
  - KTC-Easy: `v0.0.0-258-ge881fe40` (`e881fe40949a3999b0d63f59c22df589474eae9b`) (`VERIFIED`)
  - Cartographer3D Plugin / FW: `1.11.0` / `CARTOGRAPHER V3 6.1.0` (`VERIFIED`)
  - Axiscope: `v1.1-35-g6aa6a89a` (`VERIFIED`)
  - ShakeTune: `v6.0.0-0-g354ee4be` (`VERIFIED`)
  - `All-Config-Voron` (trên Pi): `v0.0.0-23-gc088c09d` (chậm 2 commit so với remote) (`VERIFIED`)

## Hardware Status (`VERIFIED` 2026-12-22)

- **Máy in:** Voron 2.4 350 mm CoreXY, 5 toolhead StealthChanger (`T0`–`T4`), trạng thái `ready` (`klippy_connected: true`).
- **Mạng CAN (`can0` @ 1 Mbps, `gs_usb`):** Đang UP, `ERROR-ACTIVE`, 0 bus error/dropped tại thời điểm khảo sát.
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

## In Progress

- [ ] **Hoãn triển khai hạ tầng trên Pi vì máy đang in** (`Boxturtle_ABS_1h37m.gcode` trên `T4` lúc `17:54`) — chờ máy in hoàn tất và ở trạng thái `idle` để clone `Stealthchanger`, chạy `VORON_DEPLOY_DRY_RUN=1` và chuyển `[update_manager]` trên `moonraker.conf`.
- [ ] Review & merge nhánh `feat/afc-phase-b-template` lên `main`.

## Pending Tasks (Ưu tiên cao)

1. Chạy dry-run `install.sh` trên Pi và chuyển `[update_manager]` trên `~/printer_data/config/moonraker.conf` sang `Stealthchanger` (cần phê duyệt người vận hành).
2. Thực hiện Phase A & B của `docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md` (xác minh tương thích commit `AFC-Klipper-Add-On` mới nhất và bench test 1 lane `L0 ↔ T0`).
3. Lập kế hoạch đồng bộ firmware MCU trên mạng CAN (`KI-004`).

## Known Issues & Blockers

- Xem chi tiết tại [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) (`KI-001` đến `KI-008`).
- **Blocker cho push GitHub:** `gh auth status` chưa đăng nhập trên máy Windows hiện tại; cần người vận hành xác nhận nội dung commit và thiết lập credential GitHub trước khi push.

## Deployment & Verification Status

- **Deployment Status:** Chưa triển khai thay đổi nào lên máy in production (`voron-local`).
- **Verification Status:** Đã chạy `tests/validate_repo.py` trên máy phát triển (xem báo cáo cuối phiên). Chưa thực hiện hardware test nào (theo quy tắc chỉ đọc của giai đoạn tiếp nhận).
