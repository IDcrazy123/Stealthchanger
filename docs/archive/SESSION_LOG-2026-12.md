# Nhật ký Hoàn thành Phiên — 2026-12 (`docs/archive/SESSION_LOG-2026-12.md`)

> Tài liệu lưu trữ lạnh (Cold Archive) cho các hạng mục đã hoàn thành trong giai đoạn `2026-12-22` đến `2026-12-24`, tách khỏi [`docs/PROJECT_STATE.md`](../PROJECT_STATE.md) để giữ bộ nhớ trạng thái hiện tại gọn nhẹ và ổn định lâu dài.

## 2026-12-22 — Khởi tạo Repository, Hạ tầng Deploy & Commissioning AFC Phase B/C

- Khảo sát toàn diện hệ thống qua Moonraker API và SSH (100% read-only); sao lưu baseline 40 file cấu hình + SHA256 vào `backups/baseline-20261222/` (gitignored).
- Xây dựng `AGENTS.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `manifests/dependencies.json`, bộ `docs/*.md` và `tests/validate_repo.py`.
- Cập nhật `render-identities.py` hỗ trợ đủ 9 MCU (`WGB1`/`WGB2`, 6/6 unit test PASS), `update.sh`, `moonraker.conf`; xây dựng `docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md` và `examples/afc-phase-b-l0/`. Merge `7e6f0f6`, `e35dd0a`.
- Triển khai `~/Stealthchanger` trên Pi `voron-local`, chuyển `[update_manager Stealthchanger]`, backup `moonraker.conf.pre-stealthchanger`, xác minh `VORON_DEPLOY_DRY_RUN=1` PASS và `klippy_state: ready`.
- Cài đặt `AFC-Klipper-Add-On` (`790e74d`), backup `pre-afc-phase-b-20261222/`, kiểm tra 5 lane `T0..T4 ↔ lane0..4`, cực tính `prep: ^!wgb...`, chiều N20 và bảng màu LED trong `Printer-Setup/AFC/`.
- Tách cấu hình thành **Mode A (Legacy — active production)** và **Mode B (AFC 5-Lane — tạm tắt)**, hỗ trợ dual-sensor trong `print-macros.cfg`, bảo vệ `AFC.var*` trong `install.sh`.

## 2026-12-23 — Sửa `KI-009`..`KI-013`, CI GitHub Actions & Tổng duyệt

- Sửa `KI-009` (`_RESUME_FINALIZE` đọc lại `extruder`), triển khai 3 file từ `749c1f1` lên Pi (giữ Mode A), restart Klipper xác minh runtime (`0 warnings`, không AFC).
- Đóng `KI-010` và `KI-011`: dừng & tắt `voron-spool.service` (giữ `spoolman.service`), không còn 404 `/server/spoolman/spool_id`; fast-forward `main` & Pi tới `c53b3e6`.
- Thêm GitHub Actions CI (`.github/workflows/ci.yml`, Python 3.11, verified push `363330d`).
- Sửa local `KI-012` (patch tùy chọn `afc-stealthchanger-pause-resume.patch` cho AFC `790e74d`) và `KI-013` (`afc_welcome` / `_AFC_BTN_PRESS` kiểm tra trạng thái chuyển động/KTC).

## 2026-12-24 — `KI-014`/`KI-015`, Kiểm toán Macro (Vòng 1–3) & `WGB1/WGB2_MCU`

- Sửa local `KI-014` (`06eee7a`) và `KI-015` (`a71fc25`, `0cecd5c` — SQLite + lab phục hồi, 80 ca đổi tool). Các patch AFC/Moonraker chỉ chép sẵn trong `config/scripts/patches/`, chưa áp lên Pi.
- Kiểm toán toàn diện 9 nhóm macro người dùng (`docs/MACRO_AUDIT_2026-12-24.md`: 23 phát hiện Vòng 1 + 23 phát hiện Vòng 2 + 2 điểm Vòng 3) và triển khai sửa toàn bộ Đợt 1–4 (`MA-01`–`MA-49`) qua `1d76333` (backup `config-install-20261224-204609-Ilcd3P`) và `614eb88` (backup `config-install-20261224-205544-Qc6O9c`), đạt `validate_repo.py` 5/5 PASS và `unittest` 60/60 PASS.
- Bổ sung cảm biến `WGB1_MCU`/`WGB2_MCU` (`wgb5.cfg`) và chuẩn hóa tiếng Anh cho `README.md` + `tool-temp-bench.cfg` (`7b6c752`, backup `config-install-20261224-212954-W9IM3F`, xác minh thực tế `WGB1_MCU = 38.83 °C`, `WGB2_MCU = 35.08 °C`).
