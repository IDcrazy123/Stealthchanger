# Kiến trúc phần cứng (`docs/HARDWARE.md`)

Tất cả thông số dưới đây được xác minh từ cấu hình đang chạy và truy vấn Moonraker/SSH ngày `2026-12-22` (`VERIFIED`). **Nghiêm cấm tự ý thay đổi pin MCU, chiều motor, `rotation_distance`, dòng TMC hoặc giới hạn nhiệt/hành trình.**

## 1. Máy tính chủ (Host)

- **Phần cứng:** Raspberry Pi Compute Module 4 Rev 1.1 (`aarch64`, 4 core, 3.5 GiB RAM, lưu trữ 29 GiB — còn trống 9.3 GiB / 66% đã dùng).
- **Hệ điều hành:** Debian GNU/Linux 12 (bookworm) / MainsailOS 2.2.2, Kernel `6.12.119+rpt-rpi-v8`.
- **Camera:** USB MF500 (`1280x720@30fps MJPEG`, WebRTC `camera-streamer`, `power_line_frequency=1` cho lưới điện 50 Hz Việt Nam).

## 2. Danh sách 9 MCU và phiên bản firmware

> CAN UUID thật **không lưu trong tài liệu công khai**; xem bản sao lưu cục bộ `backups/baseline-20261222/` hoặc truy vấn trực tiếp trên máy in.

| Klipper MCU | Bo mạch | Chip | Clock | Firmware hiện tại | Ghi chú |
|---|---|---|---|---|---|
| `mcu` | BTT Manta M8P V2.0 | `stm32h723xx` | 520 MHz | `v0.13.0-593-g2f05309d5` | USB-to-CAN bridge (`can0` @ 1 Mbps) |
| `mcu EBB0` | BTT EBB36 V1.2 | `stm32g0b1xx` | 64 MHz | `v0.13.0-628-g373f200ca` | Toolhead T0 (reference) |
| `mcu EBB1` | BTT EBB36 V1.2 | `stm32g0b1xx` | 64 MHz | `v0.13.0-628-g373f200ca` | Toolhead T1 |
| `mcu EBB2` | BTT EBB36 V1.2 | `stm32g0b1xx` | 64 MHz | `v0.13.0-593-g2f05309d5` | Toolhead T2 |
| `mcu EBB3` | BTT EBB36 V1.2 | `stm32g0b1xx` | 64 MHz | `v0.13.0-636-g293e1e9d5` | Toolhead T3 |
| `mcu EBB4` | BTT EBB36 V1.2 | `stm32g0b1xx` | 64 MHz | `v0.13.0-593-g2f05309d5` | Toolhead T4 (`KI-001` từng mất CAN) |
| `mcu cartographer` | Cartographer V3 CAN | `stm32f042x6` | 48 MHz | `CARTOGRAPHER V3 6.1.0` | Shuttle fixed probe (`x=0, y=35`) |
| `mcu wgb1` | WGB V3 | `stm32f446xx` | 180 MHz | `v0.14.0-17-g9ef7a5b01` | BoxTurtle Lanes L0, L1, L2 |
| `mcu wgb2` | WGB V3 | `stm32f446xx` | 180 MHz | `v0.14.0-17-g9ef7a5b01` | BoxTurtle Lanes L3, L4 + 5 nút bấm |

## 3. Hệ thống chuyển động (CoreXY — Voron 2.4 350 mm)

### Giới hạn `[printer]` (`printer.cfg`)
- `kinematics: corexy`
- `max_velocity: 350` mm/s | `max_accel: 7000` mm/s²
- `max_z_velocity: 80` mm/s | `max_z_accel: 1000` mm/s²
- `square_corner_velocity: 5.0` mm/s

### Các trục Stepper (trên Manta M8P V2.0 — `Printer-Setup/hardware.cfg`)

| Trục | Motor | Step / Dir / En / UART | Endstop | Hành trình (mm) | Gear / Rotation | Driver (TMC2209) |
|---|---|---|---|---|---|---|
| `stepper_x` | Motor 1 (B), 0.9° (400 steps) | `PE6` / `PE5` / `!PC14` / `PC13` | `PF0` (mechanical, max) | `0` .. `348` (`endstop=348`) | `rot=40`, 16 µsteps | `0.8 A`, SpreadCycle (`stealthchop=0`) |
| `stepper_y` | Motor 2 (A), 0.9° (400 steps) | `PE2` / `PE1` / `!PE4` / `PE3` | `PF4` (mechanical, max) | `-10` .. `336` (`endstop=336`) | `rot=40`, 16 µsteps | `0.8 A`, SpreadCycle (`stealthchop=0`) |
| `stepper_z` (Z0 FL) | Motor 3 | `PG9` / `PD7` / `!PG11` / `PG10` | `probe:z_virtual_endstop` | `-5` .. `347` | `rot=32`, `gear=80:16` | `0.8 A`, SpreadCycle (`stealthchop=0`) |
| `stepper_z1` (RL) | Motor 4 | `PB4` / `!PB3` / `!PB6` / `PB5` | — | — | `rot=32`, `gear=80:16` | `0.8 A`, SpreadCycle |
| `stepper_z2` (RR) | Motor 5 | `PG13` / `PG12` / `!PG15` / `PG14` | — | — | `rot=32`, `gear=80:16` | `0.8 A`, SpreadCycle |
| `stepper_z3` (FR) | Motor 6 | `PB8` / `!PB7` / `!PE0` / `PB9` | — | — | `rot=32`, `gear=80:16` | `0.8 A`, SpreadCycle |

## 4. Bàn nhiệt, cảm biến và quạt hệ thống

- **Heater Bed:** 1000W AC Silicone Pad qua SSR trên `PA5`; thermistor `NTC 100K MGB18-104F39050L32` trên `PB0`; `min_temp=0`, `max_temp=120`; `[verify_heater heater_bed]` (`max_error=200`, `check_gain_time=240`, `hysteresis=5`, `heating_gain=1`).
- **Chamber Thermistor:** `Generic 3950` trên `PB1` (`gcode_id: C`, `0..100 °C`). Không có cảm biến độ ẩm (humidity).
- **Công tắc hiệu chuẩn tháo rời (PF2):** `[axiscope] pin: ^PF2` tại `X81.0, Y-7.0`, tiếp xúc T0 khoảng `Z3.0`, bắt đầu probe `Z4.0`, transit an toàn `Z15.0`.
- **Quạt & Đèn trên Manta M8P V2.0 (`fans-leds.cfg`):**
  - `controller_fan tmc_fan`: `PF9` (Fan1), 100% khi stepper chạy + duy trì 3600 s sau khi idle.
  - `temperature_fan cm4_fan`: `PF6` (Fan2), `temperature_host`, watermark `50 °C` (`max_delta=3.0`).
  - `temperature_fan enclosure_fan`: `PF7` (Fan0), `temperature_mcu`, watermark `55 °C` (`max_delta=3.0`).
  - `fan_generic bed_fan`: `PF8` (Fan3), quạt tuần hoàn buồng in (giống Nevermore).
  - `neopixel chamber_lights`: `PD15`, 40 LED WS2812B (GRB).

## 5. Phần cứng 5 Toolhead (`T0`–`T4`, BTT EBB36 V1.2)

Mỗi đầu in đều dùng **Extruder WW BMG** (`gear_ratio: 50:10`, 200 steps, 16 µsteps, TMC2209 `run_current=0.6 A`), **Hotend TZ V6 2.0** (nozzle `0.4 mm`, thermistor `Generic 3950`, `min_temp=0`, `max_temp=290`, `max_extrude_only_distance=101`), **ADXL345** (`axes_map: x,z,-y`), **3x WS2812 LED** (`PD3`, index 1=logo, 2&3=nozzle).

| Tool | MCU | Extruder | `rotation_distance` | `detection_pin` | Filament Sensor Pin | Hotend / Part Fan |
|---|---|---|---|---|---|---|
| `T0` | `EBB0` | `extruder` | `22.321` | `^!EBB0:PB6` | `^EBB0:PB8` | `PA0` / `PA1` |
| `T1` | `EBB1` | `extruder1` | `22.50` | `^!EBB1:PB6` | `^EBB1:PB9` ⚠️ | `PA0` / `PA1` |
| `T2` | `EBB2` | `extruder2` | `22.277` | `^!EBB2:PB6` | `^EBB2:PB8` | `PA0` / `PA1` |
| `T3` | `EBB3` | `extruder3` | `22.727` | `^!EBB3:PB6` | `^EBB3:PB8` | `PA0` / `PA1` |
| `T4` | `EBB4` | `extruder4` | `22.059` | `^!EBB4:PB6` | `^EBB4:PB9` ⚠️ | `PA0` / `PA1` |

> **Lưu ý chân khác biệt:** `T0`, `T2`, `T3` nối filament switch ở `PB8`; riêng `T1` và `T4` nối ở `PB9`.

## 6. Phần cứng BoxTurtle 5-Lane (WGB V3 — đang commissioning)

- **Ánh xạ 1-1:** `L0↔T0`, `L1↔T1`, `L2↔T2` trên `wgb1`; `L3↔T3`, `L4↔T4` trên `wgb2` (lưu ý trên `wgb2`, `STP1` và `STP2` bị chéo chân — đã ánh xạ đúng trong `[board_pins wgb2]`).
- **Feeders:** 5x `[manual_stepper bt0..bt4]` (TMC2209 `0.30 A`, `gear_ratio: 50:10`, `rotation_distance`: `23.175` cho `bt0/bt1/bt3` và `22.95` cho `bt2/bt4`).
- **Respooler N20:** 5x cặp `bt0..4_rwd` / `bt0..4_fwd` (`output_pin`) + `bt0..4_en` (`pwm_tool`, software PWM, `maximum_mcu_duration: 0.8`, `shutdown_value: 0`).
- **Cảm biến & Nút bấm:** Mỗi lane có 4 switch (`PREP`, `LOAD`, `ADV`, `TRL`, debounce 25 ms), 5 nút nhấn vật lý trên `wgb2` (`WGB_BTN_0..4`), chuỗi 5 LED `wgb_led` trên `wgb1:PB15`, quạt `wgb_fan` trên `wgb2:PE9`.
