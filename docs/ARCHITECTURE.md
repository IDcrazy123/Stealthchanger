# Kiến trúc hệ thống (`docs/ARCHITECTURE.md`)

Tài liệu mô tả kiến trúc tổng thể phần cứng, mạng truyền thông, phần mềm và chuỗi tải cấu hình của máy in Voron 2.4 350 mm 5-toolhead StealthChanger (`VERIFIED` 2026-12-22).

## 1. Sơ đồ kiến trúc tổng quan

```mermaid
flowchart TB
    subgraph Host["Host: Raspberry Pi CM4 (voron-local / Debian 12 MainsailOS 2.2.2)"]
        UI["Mainsail v2.19.0 (nginx) + KlipperScreen"]
        MR["Moonraker v0.11.0-11 (:7125)"]
        KL["Klipper v0.14.0-17 (klippy-env Python 3.11.2)"]
        CS["Crowsnest v4.2.0 (MF500 WebRTC :8080)"]
        SP["Spoolman (:7912)"]
        UI <--> MR
        MR <-->|"UDS ~/printer_data/comms/klippy.sock"| KL
        MR <--> SP
        UI <--> CS
    end

    subgraph CAN["CAN Bus (can0 @ 1 Mbps, gs_usb, tx_queue_len=128)"]
        MANTA["mcu: BTT Manta M8P V2.0 (STM32H723, USB-to-CAN Bridge)"]
        CARTO["mcu cartographer: Cartographer V3 CAN (STM32F042)"]
        EBB0["mcu EBB0: EBB36 V1.2 (T0)"]
        EBB1["mcu EBB1: EBB36 V1.2 (T1)"]
        EBB2["mcu EBB2: EBB36 V1.2 (T2)"]
        EBB3["mcu EBB3: EBB36 V1.2 (T3)"]
        EBB4["mcu EBB4: EBB36 V1.2 (T4)"]
        WGB1["mcu wgb1: WGB V3 (BoxTurtle L0-L2)"]
        WGB2["mcu wgb2: WGB V3 (BoxTurtle L3-L4)"]
    end

    KL <-->|"USB"| MANTA
    MANTA <--> CAN
```

## 2. Kiến trúc phần mềm & Klipper Extras

Klipper chạy từ `/home/voron/klipper` trong virtualenv `/home/voron/klippy-env` (Python `3.11.2`), khởi động qua `klipper.service` (`EnvironmentFile=/home/voron/printer_data/systemd/klipper.env`).

### Các module Python mở rộng trong `~/klipper/klippy/extras/`

| Module | Nguồn | Hình thức cài đặt | Vai trò |
|---|---|---|---|
| `toolchanger.py`, `tool.py`, `rounded_path.py`, `tool_probe.py`, `tool_probe_endstop.py`, `tools_calibrate.py`, `multi_fan.py`, `manual_rail.py`, `bed_thermal_adjust.py` | `klipper-toolchanger-easy` (`jwellman80`) | Symlink | Lõi KTC-Easy quản lý registry toolhead, pickup/dropoff, rounded path |
| `tool_crash.py` | `cekim-git/tool_crash` | File copy + **local patch** | Watchdog giám sát `detection_pin` của active tool; đã vá active-tool validation |
| `touch_home_retry.py` | Project-local (`config/scripts/klippy_extras/`) | File copy (deploy bởi `install.sh`) | Đăng ký `CARTOGRAPHER_TOUCH_HOME_RETRY`, bắt `CommandError` để lau lại nozzle rồi thử lại mà không reset KTC |
| `axiscope.py` | `nic335/Axiscope` | Symlink | Hỗ trợ camera XY và probe công tắc PF2 (`[axiscope]`) |
| `shaketune` | `Frix-x/klippain-shaketune` | Symlink | Phân tích rung động và Input Shaper (`[shaketune]`) |
| `cartographer3d-plugin` (`1.11.0`) | pip trong `klippy-env` | Python package | Điều khiển Cartographer V3 CAN scan/touch probing |

## 3. Chuỗi Include của `printer.cfg`

Klipper nạp các section và macro theo **thứ tự tuyến tính**; định nghĩa sau ghi đè tùy chọn trùng tên của định nghĩa trước. Thứ tự include trong `printer.cfg` mang tính **bắt buộc về mặt kỹ thuật**:

```mermaid
flowchart TD
    P["printer.cfg"] --> M["1. mainsail.cfg (mainsail-config)"]
    P --> KTC["2. toolchanger/readonly-configs/toolchanger-include.cfg"]
    KTC --> H["2a. homing.cfg (readonly)"]
    KTC --> TC["2b. toolchanger.cfg (readonly)"]
    KTC --> TM["2c. toolchanger-macros.cfg (readonly)"]
    KTC --> CO["2d. calibrate-offsets.cfg (readonly)"]
    KTC --> CD["2e. crash-detection.cfg (readonly)"]
    KTC --> T["2f. ../tools/T0.cfg .. T4.cfg"]
    KTC --> TCC["2g. ../toolchanger-config.cfg (user overrides)"]
    P --> CP["3. Printer-Setup/calibration-probe.cfg"]
    P --> HW["4. Printer-Setup/hardware.cfg"]
    P --> FL["5. Printer-Setup/fans-leds.cfg"]
    P --> IS["6. Printer-Setup/input-shaper.cfg"]
    P --> NC["7. Printer-Setup/nozzle-clean.cfg"]
    P --> PL["8. Printer-Setup/prime-lines.cfg"]
    P --> PM["9. Printer-Setup/print-macros.cfg"]
    P --> TCR["10. Printer-Setup/tool-crash.cfg (PHẢI sau KTC)"]
    P --> BT["11. Printer-Setup/BoxTurtle/wgb5.cfg"]
    BT --> BTC["11a. bt-controls.cfg"]
```

### Các ghi đè quan trọng theo thứ tự nạp

1. `toolchanger-config.cfg` nạp cuối cùng trong chuỗi KTC để ghi đè `params_dropoff_path`, `params_pickup_path`, `before_change_gcode`, `dropoff_gcode`, `after_change_gcode`, `error_gcode`, `M109`, `SET_TEMPERATURE_WITH_DEADBAND`, `TOOL_ALIGN_*`, `TOOL_BED_MESH_CALIBRATE`.
2. `calibration-probe.cfg` vô hiệu hóa các macro legacy KTC không tương thích với Cartographer/Axiscope (`CALIBRATE_NOZZLE_PROBE_OFFSET`, `CALIBRATE_ALL_OFFSETS`, `_SAVE_TOOL_OFFSET`, `_SAVE_Z_TOOL_OFFSET`).
3. `print-macros.cfg` cung cấp phiên bản cuối cùng cho `PAUSE`, `RESUME`, `CANCEL_PRINT`, `QUAD_GANTRY_LEVEL`, `EXCLUDE_OBJECT` và biến `_CLIENT_VARIABLE`.
4. `tool-crash.cfg` đặt sau KTC để ghi đè `START_CRASH_DETECTION` / `STOP_CRASH_DETECTION` trỏ sang `[tool_crash]` thay vì `tool_probe_endstop`.
5. Ba file chẩn đoán tùy chọn (`filament-dryer.cfg`, `test-speed.cfg`, `tool-temp-bench.cfg`) **bị comment mặc định** trong `printer.cfg`, chỉ mở khi kiểm thử có người giám sát.

## 4. Nguyên lý thiết kế cốt lõi (Architectural Patterns)

- **Soft-reject khi đang in/pause:** Các macro bảo trì/chuẩn bị (`CLEAN_NOZZLE`, `PRIME_LINES`, `G32`, `QUAD_GANTRY_LEVEL`, `TOOL_ALIGN_*`, `CALIBRATE_*`, `START_DRYER`, `TEST_SPEED`, `MEASURE_TOOL_HEATUP`) kiểm tra trạng thái bận và trả về `RESPOND TYPE=error` thay vì `action_raise_error` (`CommandError`), vì mọi `gcode:command_error` trong Klipper sẽ làm KTC-Easy reset `toolchanger` về `uninitialized` giữa bản in!
- **Biến pha nội bộ `_PRINT_STATE`:** Do `print_stats.state` chuyển sang `"printing"` ngay khi virtual SD bắt đầu đọc file (kể cả trong `PRINT_START`), hệ thống dùng `_PRINT_STATE.state` (`idle`, `starting`, `printing`, `paused`, `calibrating`, `drying`) để điều phối an toàn giữa các module.
- **Tách biệt bản công khai và máy cục bộ:** Repository công khai dùng placeholder `@VORON_CAN_*@` và không chứa khối `SAVE_CONFIG`; `install.sh` + `render-identities.py` chỉ chèn CAN UUID và giữ nguyên `SAVE_CONFIG` trong thư mục tạm trên máy in.
