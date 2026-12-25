# AGENTS.md — Tài liệu Chỉ dẫn Trung tâm Dự án StealthChanger

> **BẮT BUỘC:** Mọi AI Agent tiếp nhận dự án phải đọc tệp này và [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) trước khi phân tích, đề xuất hoặc chỉnh sửa bất kỳ nội dung nào.

---

## 1. Tổng quan & Mục tiêu dự án (Project Overview)

- **Hệ thống:** Máy in 3D **Voron 2.4 350 mm CoreXY 5-toolhead StealthChanger** (`T0`–`T4`), vận hành thực tế trên Raspberry Pi CM4 (`voron-local`, `192.168.1.43`).
- **Mục tiêu:** Quản lý tập trung cấu hình Klipper, mã nguồn tùy chỉnh, patch, kiểm thử tĩnh và bộ nhớ kỹ thuật trên GitHub (`https://github.com/IDcrazy123/Stealthchanger`) để nhiều AI Agent có thể tiếp nối phát triển, sửa lỗi và bảo trì an toàn lâu dài mà không phụ thuộc lịch sử chat.
- **Trạng thái hiện tại:** Hệ thống sản xuất chạy ổn định với **Klipper `v0.14.0-17`**, **Moonraker `v0.11.0-11`**, **KTC-Easy `v0.0.0-258`**, **Cartographer V3 CAN**, **Axiscope**, **ShakeTune** và **BoxTurtle 5-lane (WGB V3 — đang commissioning)**. Xem chi tiết tại [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md).

## 2. Nguồn chân lý (Source of Truth)

- **Thực tế trên máy in (`voron-local`)** là chân lý cho trạng thái vận hành hiện tại, giá trị hiệu chuẩn (`SAVE_CONFIG`), CAN UUID và phiên bản firmware/dependency.
- **Repository GitHub (`Stealthchanger`)** là chân lý cho mã nguồn phát triển, tài liệu, kiểm thử tĩnh và lịch sử thay đổi có kiểm soát.
- **Không bao giờ mặc định GitHub và máy in giống nhau.** Trước mọi nhiệm vụ thay đổi cấu hình, phải đối chiếu phiên bản và diff giữa máy in (`~/printer_data/config/`) với repository.
- **Lưu ý vận hành (`KI-005` đã đóng):** Moonraker trên Pi đã chuyển hẳn sang `[update_manager Stealthchanger]` và `[update_manager afc-klipper-add-on]`. Luôn đối chiếu `~/Stealthchanger` trên Pi với `origin/main` trước khi deploy.

## 3. Kiến trúc & Môi trường (Architecture & Environment)

- **Môi trường phát triển:** Máy cục bộ Windows (`d:\Desktop\Stealthchanger`), chạy `python tests/validate_repo.py` và Git workflow.
- **Môi trường production:** Raspberry Pi CM4 (`voron@192.168.1.43`, SSH key auth, Debian 12 MainsailOS 2.2.2, `aarch64`).
- **Đường dẫn quan trọng trên Pi:**
  - Cấu hình Klipper: `/home/voron/printer_data/config/`
  - Backup triển khai: `/home/voron/printer_data/config_backups/`
  - Logs: `/home/voron/printer_data/logs/` (`klippy.log`, `moonraker.log`)
  - Klipper & Extras: `/home/voron/klipper/` (`klippy/extras/`)
  - KTC-Easy: `/home/voron/klipper-toolchanger-easy/`
- **Tài liệu chuyên sâu:**
  - Kiến trúc, CAN topology & chuỗi include: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
  - Phần cứng, 9 MCU, pinout, stepper, heater, sensor: [`docs/HARDWARE.md`](docs/HARDWARE.md)
  - Phiên bản dependency & ánh xạ đường dẫn: [`manifests/dependencies.json`](manifests/dependencies.json)

## 4. Cấu trúc Repository & Bản đồ Tài liệu (Repository Guide)

```text
Stealthchanger/
├── AGENTS.md                 # Tài liệu này — điểm vào bắt buộc cho mọi AI Agent
├── README.md                 # Tổng quan dự án
├── ROADMAP.md                # Lộ trình P0-P4
├── CHANGELOG.md              # Lịch sử thay đổi
├── config/                   # Cấu hình Klipper đã làm sạch (CAN placeholders, không SAVE_CONFIG)
│   ├── printer.cfg           # Entry point chính (body)
│   ├── Printer-Setup/        # hardware, calibration-probe, fans-leds, input-shaper, nozzle-clean, prime-lines, print-macros, tool-crash, BoxTurtle/, extras/
│   ├── toolchanger/          # toolchanger-config.cfg và tools/T0..T4.cfg
│   └── scripts/              # install.sh, update.sh, cleanup-voron.sh, render-identities.py, klippy_extras/, patches/
├── docs/                     # Toàn bộ tài liệu kỹ thuật chuyên sâu (xem docs/INDEX.md)
├── manifests/                # dependencies.json (versions, MCUs, path mapping)
├── tests/                    # validate_repo.py (static validation + secret scan)
└── backups/                  # [GITIGNORED] Sao lưu cục bộ nguyên bản có CAN UUID & SAVE_CONFIG
```

### Đọc gì theo từng loại nhiệm vụ?
- **Bắt đầu phiên mới:** `AGENTS.md` → [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) → [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md).
- **Sửa lỗi / phát triển Toolchanger:** [`docs/TOOLCHANGER.md`](docs/TOOLCHANGER.md) + [`docs/DECISIONS.md`](docs/DECISIONS.md).
- **Sửa macro in / clean / prime / LED / BoxTurtle:** [`docs/MACROS.md`](docs/MACROS.md) + [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- **Hiệu chuẩn / Cartographer / Axiscope / Input Shaper:** [`docs/CALIBRATION.md`](docs/CALIBRATION.md).
- **Chẩn đoán sự cố máy in:** [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md).
- **Triển khai / Backup / Rollback:** [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).
- **Nghiên cứu chuyển đổi KTC → BTC:** [`docs/MIGRATION_KTC_BTC.md`](docs/MIGRATION_KTC_BTC.md).
- **Tích hợp BoxTurtle + AFC + Spoolman:** [`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`](docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md) + [`docs/REFERENCES.md`](docs/REFERENCES.md).

## 5. Luồng hoạt động & Quan hệ giữa Macro, Module và Service

- **Chuỗi include `printer.cfg` có thứ tự nghiêm ngặt:** `mainsail.cfg` → `toolchanger-include.cfg` (nạp `readonly-configs/*`, `T0..T4.cfg`, `toolchanger-config.cfg`) → `Printer-Setup/*` → `tool-crash.cfg` (bắt buộc sau KTC) → `BoxTurtle/wgb5.cfg`.
- **Trạng thái dùng chung:** `_PRINT_STATE.state` (`idle`/`starting`/`printing`/`paused`/`calibrating`/`drying`), `_TOOL_RECOVERY.required` (`0`/`1`), `_DRYER_STATUS.is_drying`, `_TOOL_HEATUP_VARS.is_running`.
- **Chi tiết đầy đủ:** Xem [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/TOOLCHANGER.md`](docs/TOOLCHANGER.md) và [`docs/MACROS.md`](docs/MACROS.md).

## 6. Quy ước lập trình & Đặt tên (Coding Standards)

- **Ngôn ngữ:** Tài liệu kỹ thuật bằng tiếng Việt; giữ nguyên thuật ngữ kỹ thuật, tên biến, tên macro, tên module, tên file và commit message bằng tiếng Anh. Comment trong mã nguồn/config ưu tiên tiếng Anh.
- **Macro G-code / Jinja2:**
  - Macro công khai dùng `UPPER_SNAKE_CASE` (ví dụ `PRINT_START`, `CLEAN_NOZZLE`, `BT_STATUS`).
  - Macro nội bộ bắt đầu bằng dấu gạch dưới `_UPPER_SNAKE_CASE` (ví dụ `_PRINT_STATE`, `_TOOL_CRASH_SAFE_PAUSE`, `_SET_TOOL_LED`).
  - **Bắt buộc có `description:`** cho mọi `[gcode_macro]`.
  - **Quy tắc Soft-Reject:** Mọi macro bảo trì/chuẩn bị **phải kiểm tra trạng thái đang in/pause trước tiên** và dùng `RESPOND TYPE=error` thay vì `action_raise_error` khi máy đang bận, nhằm tránh sự kiện `gcode:command_error` làm KTC-Easy reset `toolchanger` về `uninitialized`.
  - **Jinja2 scope:** Khi cần biến đổi giá trị qua vòng lặp, bắt buộc dùng `namespace(...)`. Khi cần đọc trạng thái thực sau lệnh chờ (`M109`, `UNSELECT_TOOL`), phải tách sang một macro helper riêng vì Klipper render toàn bộ Jinja trước khi chạy G-code.
- **Python (`klippy_extras`, `scripts`, `tests`):** Tuân thủ PEP 8, Python 3.11+ tương thích `klippy-env`, không để ngoại lệ chưa xử lý làm crash reactor Klipper.
- **Nhãn độ tin cậy trong tài liệu:** Dùng rõ `VERIFIED`, `UNVERIFIED`, `ASSUMPTION`, `UNKNOWN`, `TODO`, `BLOCKED`. Không bao giờ ghi thông tin suy đoán như sự thật.

## 7. Quy tắc an toàn bắt buộc & Giới hạn không được vi phạm (Safety Rules)

AI Agent **TUYỆT ĐỐI KHÔNG ĐƯỢC TỰ Ý**:
1. Thay đổi pin MCU, chiều motor (`dir_pin`), `rotation_distance`, `gear_ratio`, dòng TMC, giới hạn hành trình (`position_min/max`), hoặc giới hạn `[printer]`.
2. Thay đổi tọa độ dock (`params_park_x/y/z`), `params_safe_y` (`120`), `params_close_y` (`30`), quỹ đạo `params_dropoff_path` / `params_pickup_path`, tool offset (`gcode_x/y/z_offset`), probe offset (`Cartographer x=0, y=35`), hoặc tọa độ `CLEAN_NOZZLE` / PF2 switch (`X81, Y-7`).
3. Thay đổi giới hạn nhiệt độ (`max_temp`, `verify_heater`), vô hiệu hóa cảm biến (`detection_pin`, `filament_switch_sensor`, `tool_crash`), hoặc bỏ qua cơ chế chống va chạm.
4. Sửa trực tiếp các symlink trong `toolchanger/readonly-configs/` (do `klipper-toolchanger-easy` sở hữu) hoặc `mainsail.cfg`.
5. Gửi lệnh di chuyển trục, gia nhiệt, kích hoạt toolchange, restart `klipper`/`moonraker`, flash firmware hoặc cập nhật dependency khi chưa có yêu cầu rõ ràng và phê duyệt từ người vận hành.
6. Lưu mật khẩu, SSH key, API token, CAN UUID thật của máy, `SAVE_CONFIG` cục bộ, log hay database lên GitHub công khai.

> Nếu không xác định chắc chắn trạng thái an toàn của máy in, **DỪNG LẠI NGAY** và báo cáo người vận hành.

## 8. Quy trình phát triển tính năng & Sửa lỗi (Development Workflow)

1. Đọc `AGENTS.md` và [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) + tài liệu miền liên quan.
2. Kiểm tra `git status`, branch hiện tại và đối chiếu trạng thái máy in (chỉ đọc).
3. Phân tích nguyên nhân / yêu cầu, liệt kê chính xác file ảnh hưởng và đánh giá rủi ro (chỉ sửa trong phạm vi được duyệt, không refactor hàng loạt ngoài phạm vi).
4. Lập kế hoạch kiểm thử và phương án rollback trước khi sửa.
5. Chỉnh sửa trên nhánh phát triển (`feature/*`, `fix/*`, `docs/*`, `migration/*`).
6. Chạy kiểm thử tĩnh (`python tests/validate_repo.py`) và review `git diff`.
7. Commit theo **Conventional Commits** (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `perf:`, `safety:`).
8. Cập nhật `docs/PROJECT_STATE.md`, `CHANGELOG.md` (và `DECISIONS.md` / `KNOWN_ISSUES.md` nếu có).
9. **Yêu cầu người vận hành phê duyệt** trước khi push GitHub (nếu cần), trước khi triển khai lên Pi, và trước mọi bài test phần cứng.

## 9. Quy trình kiểm thử & Debug (Testing Rules)

- **Kiểm thử tĩnh bắt buộc:** Chạy `python tests/validate_repo.py` để kiểm tra:
  - Cú pháp Python (`py_compile`) cho mọi `.py`.
  - Tính hợp lệ của chuỗi `[include ...]` từ `config/printer.cfg`.
  - Trùng lặp `[gcode_macro]` / section ngoài danh sách override có chủ đích.
  - Rò rỉ CAN UUID thật, private key, password, API token, khối `SAVE_CONFIG`.
  - Tính hợp lệ JSON của `manifests/dependencies.json`.
- **Giới hạn kiểm thử tĩnh:** Không mô phỏng được thời gian thực Klipper MCU, chuyển động cơ khí hay trạng thái cảm biến vật lý. **Không bao giờ tuyên bố hardware test đạt nếu chưa chạy và xác minh trên máy thật.**
- **Debug trên máy thật:** Xem các lệnh chỉ đọc và xử lý lỗi tại [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md).

## 10. Quy trình Backup, Triển khai, Rollback & Git Rules

- **Chi tiết triển khai & rollback:** Bắt buộc tuân theo [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) (`VORON_DEPLOY_DRY_RUN=1` trước, backup tự động trước khi ghi, không dùng `rsync --delete`, không tự restart).
- **Git Rules:**
  - Nhánh: `main` (ổn định), `develop` (tích hợp), `feature/*`, `fix/*`, `docs/*`, `migration/*`.
  - Cấm: `git push --force`, xóa lịch sử Git, ghi đè thay đổi của người dùng, merge code chưa kiểm thử vào `main`.

## 11. Các lỗi đã biết & Technical Debt

Xem danh sách đầy đủ tại [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md) và ưu tiên xử lý tại [`ROADMAP.md`](ROADMAP.md). Nổi bật:
- `KI-001` (P1 - Monitoring): `EBB4` từng mất kết nối CAN (`2026-12-21`) do jack cắm lỏng — tiếp tục theo dõi ổn định (`2026-12-23`: 7.29M RX packets, 0 errors khi đang in `T4`).
- `KI-004` (P1): Firmware MCU không đồng nhất (`v0.13.0-593/628/636` vs `v0.14.0-17`).
- `KI-009` (P1): Bản sửa `_RESUME_FINALIZE` đã nạp lên Pi (`749c1f1`) và PASS unittest, nhưng **chưa nghiệm thu `PAUSE`/`RESUME` trên máy thật**.
- `KI-007` (P2 - BLOCKED phần cứng): Phần mềm AFC + Mode A/B + dual-sensor đã hoàn tất, chờ lắp đủ 5 ống PTFE để đo `dist_hub`/`tool_stn` và nghiệm thu toàn tuyến Mode B + Spoolman.

## 12. Hướng dẫn bàn giao phiên & Kỷ luật Tài liệu 3 Tầng (Session Handoff)

Để tránh các file `.md` phình to vô hạn theo thời gian (`ADR-008`), hệ thống áp dụng **kỷ luật 3 tầng** có kiểm soát tự động bằng `tests/validate_repo.py`:
- **Tầng Nóng (Hot — đọc đầu mỗi phiên, giới hạn cứng):** `AGENTS.md` (≤ 180 dòng / 20 KB), `docs/PROJECT_STATE.md` (≤ 120 dòng / 16 KB, chỉ giữ ảnh chụp hiện tại + tối đa 5–7 mốc gần nhất), `docs/KNOWN_ISSUES.md` (≤ 120 dòng / 16 KB, chỉ lỗi đang mở), `CHANGELOG.md` (≤ 160 dòng / 20 KB).
- **Tầng Ấm (Warm — đọc theo miền):** `docs/ARCHITECTURE.md`, `HARDWARE.md`, `TOOLCHANGER.md`, `MACROS.md`, `CALIBRATION.md`, `DEPLOYMENT.md`, `TROUBLESHOOTING.md`, `DECISIONS.md` — **cập nhật tại chỗ (in-place)**, không append lịch sử dài.
- **Tầng Lạnh (Cold Archive — `docs/archive/`):** Khi tệp nóng gần chạm ngưỡng, xoay vòng lịch sử cũ sang `docs/archive/SESSION_LOG-YYYY-MM.md`, `docs/archive/RESOLVED_ISSUES.md`, `docs/archive/CHANGELOG-YYYY-MM.md`.

Khi kết thúc bất kỳ phiên làm việc nào có thay đổi, AI Agent **bắt buộc**:
1. Cập nhật gọn [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) (xoay vòng mốc cũ sang `docs/archive/` nếu cần) và `CHANGELOG.md`.
2. Ghi nhận quyết định kiến trúc mới vào [`docs/DECISIONS.md`](docs/DECISIONS.md), lỗi mới vào [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md) (chuyển lỗi đã đóng sang `docs/archive/RESOLVED_ISSUES.md`).
3. Trong báo cáo cuối phiên, nêu rõ: **đã làm gì, tại sao, file nào đổi, commit nào, kiểm tra gì & kết quả, chưa kiểm tra gì, rủi ro còn lại, bước tiếp theo và trạng thái deployment**.
