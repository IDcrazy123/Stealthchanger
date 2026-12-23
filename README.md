# Voron 2.4 350 mm — 5-Tool StealthChanger

Repository quản lý cấu hình, mã nguồn tùy chỉnh, patch, công cụ kiểm thử tĩnh và hệ thống tài liệu kỹ thuật cho máy in 3D **Voron 2.4 350 mm CoreXY 5-toolhead StealthChanger** chạy **Klipper** và **KTC-Easy (`klipper-toolchanger-easy`)**.

> **Dành cho AI Agent và kỹ sư tiếp nhận dự án:** Hãy đọc [`AGENTS.md`](AGENTS.md) và [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) trước khi thực hiện bất kỳ thay đổi nào.

## Tóm tắt hệ thống (`VERIFIED` 2026-12-22)

- **Host:** Raspberry Pi Compute Module 4 Rev 1.1 (`voron-local`), Debian 12 (MainsailOS 2.2.2), `aarch64`, 3.5 GiB RAM.
- **Mainboard:** BTT Manta M8P V2.0 (`stm32h723xx`, CAN bus bridge `can0` @ 1 Mbps).
- **Toolheads (5x):** `T0`–`T4`, mỗi đầu sử dụng BTT EBB36 V1.2 (`stm32g0b1xx` CAN), extruder WW BMG (`gear_ratio: 50:10`), hotend TZ V6 2.0, ADXL345, 3x WS2812 Neopixel, cảm biến presence (`detection_pin`) và filament switch sensor.
- **Bed Probing:** Cartographer V3 CAN gắn cố định trên shuttle (`x_offset=0`, `y_offset=35`) cho Z homing, QGL, adaptive bed mesh và touch home (kèm Klipper extra tùy chỉnh `touch_home_retry.py`).
- **Calibration:** Axiscope (camera XY + công tắc PF2 tháo rời cho Z sơ bộ), first-layer test cho Z sản xuất.
- **Toolchanger:** `klipper-toolchanger-easy` (`v0.0.0-258`) + `tool_crash.py` (đã vá active-tool validation).
- **Filament Feeder (đang commissioning):** BoxTurtle 5-lane trên 2 mạch WGB V3 (`wgb1`, `wgb2` — `stm32f446xx` CAN), hiện ở chế độ chỉ thị trạng thái + button preview (chưa cài macro cấp/thu sợi tự động).

## Cấu trúc Repository

```text
Stealthchanger/
├── AGENTS.md                 # Tài liệu chỉ dẫn trung tâm cho AI Agent
├── README.md                 # Tổng quan dự án
├── ROADMAP.md                # Lộ trình kỹ thuật theo độ ưu tiên P0-P4
├── CHANGELOG.md              # Lịch sử thay đổi
├── config/                   # Bản cấu hình đã làm sạch (không chứa CAN UUID thật / SAVE_CONFIG)
│   ├── printer.cfg
│   ├── moonraker.conf
│   ├── crowsnest.conf
│   ├── KlipperScreen.conf
│   ├── Printer-Setup/        # Các module phần cứng, print lifecycle, clean, prime, crash, BoxTurtle, extras
│   ├── toolchanger/          # User-owned toolchanger-config.cfg và tools/T0..T4.cfg
│   └── scripts/              # install.sh, update.sh, render-identities.py, klippy_extras/, patches/
├── docs/                     # Bộ tài liệu kỹ thuật chuyên sâu và bộ nhớ dự án
├── manifests/                # Manifest phiên bản dependency, MCU firmware và ánh xạ đường dẫn
└── tests/                    # Bộ kiểm thử tĩnh (Python, config includes, macro duplicates, secret scan)
```

## Kiểm thử tự động

[GitHub Actions CI](https://github.com/IDcrazy123/Stealthchanger/actions/workflows/ci.yml) chạy hai job độc lập trên Ubuntu 24.04 và Python 3.11 khi push hoặc mở, mở lại hay cập nhật mã trong pull request. Xem [workflow](.github/workflows/ci.yml) và mở job bị lỗi để đọc kết quả từng bước.

Khi đẩy commit lên nhánh có PR đang mở, GitHub có thể tạo hai lần chạy CI cho cùng một commit. Trong Actions, lọc theo sự kiện `pull_request` và đối chiếu mã commit mới nhất của PR để phân biệt với lần chạy `push`. Kiểm tra cả hai job `Validate repository` và `Unit tests`.

Để chạy lại trên máy phát triển, dùng môi trường Python riêng đặt ngoài repository vì validator quét toàn bộ thư mục dự án.

```sh
python tests/validate_repo.py
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests -v
```

CI kiểm tra mã và cấu hình offline, không triển khai lên Pi. Chuyển động, nhiệt và cảm biến vật lý vẫn cần nghiệm thu riêng.

## Tài liệu chính

- [`AGENTS.md`](AGENTS.md) — Quy tắc bắt buộc, quy trình phát triển, an toàn và bàn giao phiên.
- [`docs/INDEX.md`](docs/INDEX.md) — Mục lục toàn bộ tài liệu kỹ thuật.
- [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) — Trạng thái hiện tại của dự án và máy in.
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — Quy trình backup, render CAN UUID, triển khai và rollback.
