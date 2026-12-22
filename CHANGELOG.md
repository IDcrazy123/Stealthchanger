# CHANGELOG

Mọi thay đổi quan trọng của dự án StealthChanger được ghi nhận tại đây theo định dạng [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- Khởi tạo repository `Stealthchanger` với cấu trúc chuẩn hóa cho AI Agent và bảo trì dài hạn.
- Sao lưu baseline cấu hình thực tế tại thời điểm tiếp nhận (`2026-12-22`) vào thư mục cục bộ `backups/baseline-20261222/` (gitignored, kèm `CHECKSUMS.sha256`).
- Đưa bản cấu hình đã làm sạch CAN UUID và tách `SAVE_CONFIG` vào `config/`.
- Tạo `manifests/dependencies.json` ghi nhận đầy đủ phiên bản OS, Klipper, Moonraker, 12 upstream repo, 9 MCU firmware và ánh xạ đường dẫn triển khai.
- Tạo tài liệu trung tâm `AGENTS.md` và bộ tài liệu kỹ thuật trong `docs/` (`INDEX.md`, `PROJECT_STATE.md`, `ARCHITECTURE.md`, `HARDWARE.md`, `TOOLCHANGER.md`, `MACROS.md`, `CALIBRATION.md`, `DEPLOYMENT.md`, `TROUBLESHOOTING.md`, `KNOWN_ISSUES.md`, `DECISIONS.md`, `MIGRATION_KTC_BTC.md`).
- Tạo bộ kiểm thử tĩnh `tests/validate_repo.py` kiểm tra cú pháp Python, chuỗi include, trùng lặp macro/section và rò rỉ CAN UUID / secrets.

### Security
- Đảm bảo không đưa CAN UUID thật, `SAVE_CONFIG` cục bộ, mật khẩu, SSH key, log hay database lên GitHub công khai.

### Deployment Notes
- Không có bất kỳ thay đổi nào được triển khai lên máy in `voron-local` (`192.168.1.43`) trong giai đoạn tiếp nhận này. Máy in giữ nguyên trạng thái sản xuất ổn định.
