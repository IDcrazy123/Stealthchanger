# Nguồn tham khảo & Hệ sinh thái dự án (`docs/REFERENCES.md`)

Tổng hợp toàn bộ tài liệu, dự án upstream và nguồn tham khảo kỹ thuật đang được sử dụng hoặc định hướng tích hợp trong dự án **StealthChanger** (`VERIFIED` 2026-12-22).

## 1. StealthChanger & Toolchanger

| Dự án / Tài liệu | Liên kết | Vai trò trong hệ thống |
|---|---|---|
| **StealthChanger** | https://stealthchanger.com/ | Tài liệu chính thức về cơ khí, dock và hệ sinh thái StealthChanger |
| **klipper-toolchanger-easy (KTC-Easy)** | https://github.com/jwellman80/klipper-toolchanger-easy | Framework toolchanger hiện đang vận hành sản xuất (`v0.0.0-258`) |
| **Lineux-Toolchanger** | https://github.com/3dfiyMyLife/Lineux-Toolchanger | Dự án DIY toolchanger tham khảo về kiến trúc / cơ khí / luồng điều khiển |
| **tool_crash** | https://github.com/cekim-git/tool_crash | Klipper extra phát hiện rơi đầu in (`tool_crash.py`, có local patch active-tool validation) |

## 2. Mục tiêu tích hợp hiện tại: BoxTurtle + WGB V3 + AFC + Spoolman

| Dự án / Tài liệu | Liên kết | Vai trò trong hệ thống |
|---|---|---|
| **WGB-Board-For-BoxTurtle-MMU** | https://github.com/kashine6/WGB-Board-For-BoxTurtle-MMU | Thiết kế mạch WGB V3 (2 bo `wgb1` + `wgb2` STM32F446 CAN cho 5 lane BoxTurtle) |
| **AFC Project Documentation** | https://www.afcproject.dev/index.html | Tài liệu Armored Turtle Automated Filament Control (AFC) — mục tiêu tích hợp quản lý sợi 5 lane |
| **Spoolman** | https://github.com/Donkie/Spoolman | Quản lý kho cuộn sợi (`http://127.0.0.1:7912`), tích hợp qua `[spoolman]` trong Moonraker |

## 3. Firmware lõi, Probing & Hiệu chuẩn

| Dự án / Tài liệu | Liên kết | Vai trò trong hệ thống |
|---|---|---|
| **Klipper** | https://github.com/Klipper3d/klipper | Firmware lõi (`v0.14.0-17`) |
| **Moonraker** | https://github.com/Arksine/moonraker | API Server & Update Manager (`v0.11.0-11`) |
| **Cartographer 3D Docs** | https://docs.cartographer3d.com/ | Probe cảm ứng từ Cartographer V3 CAN gắn cố định trên shuttle (`plugin 1.11.0`, `FW 6.1.0`) |
| **Axiscope** | https://github.com/nic335/Axiscope | Hiệu chuẩn XY bằng camera và đo Z sơ bộ qua công tắc PF2 (`v1.1-35`) |
| **Klippain-ShakeTune** | https://github.com/Frix-x/klippain-shaketune | Phân tích rung động và Input Shaper (`v6.0.0`) |
| **Katapult** | `~/katapult` trên Pi (`VERIFIED` thư mục tồn tại) | Bootloader nạp firmware qua CAN bus cho Manta/EBB/WGB |
| **Ellis' Print Tuning Guide** | Tham khảo trong `Printer-Setup/extras/test-speed.cfg` | Cơ sở cho macro `TEST_SPEED` / `TEST_Z_SPEED` |

## 4. Giao diện, Camera & Phụ trợ

| Dự án / Tài liệu | Liên kết | Vai trò trong hệ thống |
|---|---|---|
| **Mainsail** | https://github.com/mainsail-crew/mainsail | Web UI (`v2.19.0`) |
| **mainsail-config** | https://github.com/mainsail-crew/mainsail-config | Macro nền `mainsail.cfg` (`v1.2.1-1`) |
| **KlipperScreen** | https://github.com/KlipperScreen/KlipperScreen | Giao diện màn hình cảm ứng (`v0.4.8-57`, ngôn ngữ `vi`) |
| **Crowsnest** | https://github.com/mainsail-crew/crowsnest | Dịch vụ camera USB MF500 WebRTC (`v4.2.0-1`) |
| **moonraker-timelapse** | https://github.com/mainsail-crew/moonraker-timelapse | Thành phần timelapse (`v0.0.1-143`) |
| **Sonar** | https://github.com/mainsail-crew/sonar | WiFi keepalive (`v0.2.0-2`, hiện inactive) |
| **All-Config-Voron (Legacy)** | https://github.com/IDcrazy123/All-Config-Voron | Repository cấu hình cũ trước khi chuyển hẳn sang `Stealthchanger` |

> **Lưu ý mở rộng (`TODO`):** Khi bổ sung thêm plugin, mạch mở rộng hoặc tài liệu tham khảo mới (ví dụ bản AFC fork/addon cụ thể cho multi-toolhead), AI Agent phải cập nhật trực tiếp vào tệp này.
