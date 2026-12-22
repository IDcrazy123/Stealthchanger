# Trạng thái dự án (`docs/PROJECT_STATE.md`)

> **Quy tắc bắt buộc:** Mọi AI Agent phải đọc file này ngay sau `AGENTS.md` khi bắt đầu phiên làm việc, và cập nhật lại khi kết thúc phiên có thay đổi.

- **Last Updated:** `2026-12-22 15:35 +07:00`
- **Current Stable Version:** `Baseline Onboarding (2026-12-22)` (`VERIFIED`)
- **Current Git Branch / Commit:** `chore/onboarding-baseline` (chưa push lên GitHub, chờ phê duyệt)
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
  - `EBB4` từng mất kết nối CAN gây shutdown vào `2026-12-21` (`KI-001`).
  - Tọa độ dock `T1` (`params_park_x=102, y=0, z=330`) đang có ghi chú cần xác minh thực tế sau bảo trì (`KI-002`).
  - BoxTurtle (`wgb1`, `wgb2`) đã nối dây và định nghĩa stepper/sensor/LED nhưng đang ở chế độ preview, chưa chạy tự động.

## Software Status (`VERIFIED` 2026-12-22)

- **Dịch vụ đang chạy:** `klipper`, `moonraker`, `KlipperScreen`, `crowsnest`, `nginx`.
- **Dịch vụ không chạy:** `sonar` (`inactive/dead`).
- **Dịch vụ cần xác minh unit quản lý:** `Spoolman` (được cấu hình `http://127.0.0.1:7912` trong `moonraker.conf`, chưa thấy system unit — `UNKNOWN` chạy theo user service hay manual).
- **Custom runtime đã cài trên Pi:**
  - `~/klipper/klippy/extras/touch_home_retry.py` (`VERIFIED`, khớp với `config/scripts/klippy_extras/touch_home_retry.py`).
  - `~/klipper/klippy/extras/tool_crash.py` (`VERIFIED`, đã áp dụng `tool_crash-active-tool-validation.patch`).
  - `klipper-pty-client-gate.patch`: **CHƯA áp dụng** vào `~/klipper/klippy/gcode.py` (`VERIFIED`).

## Completed Tasks

- [x] Khảo sát toàn diện hệ thống qua Moonraker API và SSH (100% read-only).
- [x] Sao lưu baseline 40 file cấu hình thực tế + SHA256 checksums vào `backups/baseline-20261222/` (cục bộ, gitignored).
- [x] Chuẩn bị bản cấu hình làm sạch CAN UUID / `SAVE_CONFIG` trong `config/`.
- [x] Xây dựng `AGENTS.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `manifests/dependencies.json`, toàn bộ `docs/*.md` và `tests/validate_repo.py`.

## In Progress

- [ ] Chờ người vận hành xác nhận để push branch `chore/onboarding-baseline` lên GitHub `https://github.com/IDcrazy123/Stealthchanger`.

## Pending Tasks (Ưu tiên cao)

1. Xác nhận danh sách thông tin cần kiểm chứng từ người vận hành (T1 dock, EBB4 CAN stability, nguồn repo chính `Stealthchanger` vs `All-Config-Voron`, chính sách `klipper-pty-client-gate.patch`).
2. Bổ sung `WGB1`/`WGB2` vào `config/scripts/render-identities.py` (`KI-003`) trước khi dùng `install.sh` triển khai từ repo này.
3. Lập kế hoạch đồng bộ firmware MCU trên mạng CAN (`KI-004`).

## Known Issues & Blockers

- Xem chi tiết tại [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) (`KI-001` đến `KI-008`).
- **Blocker cho push GitHub:** `gh auth status` chưa đăng nhập trên máy Windows hiện tại; cần người vận hành xác nhận nội dung commit và thiết lập credential GitHub trước khi push.

## Deployment & Verification Status

- **Deployment Status:** Chưa triển khai thay đổi nào lên máy in production (`voron-local`).
- **Verification Status:** Đã chạy `tests/validate_repo.py` trên máy phát triển (xem báo cáo cuối phiên). Chưa thực hiện hardware test nào (theo quy tắc chỉ đọc của giai đoạn tiếp nhận).
