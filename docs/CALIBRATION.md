# Quy trình hiệu chuẩn (`docs/CALIBRATION.md`)

Tài liệu mô tả quyền sở hữu và quy trình hiệu chuẩn thực tế của máy (`VERIFIED` 2026-12-22).

## 1. Phân quyền hiệu chuẩn (Calibration Ownership)

| Hạng mục | Công cụ / Backend | Quyền ghi `SAVE_CONFIG` |
|---|---|---|
| Z Homing, QGL, Adaptive Bed Mesh, Nozzle Touch | **Cartographer V3 CAN** (gắn cố định trên shuttle, `x_offset=0`, `y_offset=35`) | Cartographer scan/touch model |
| Tool XY Offset (`T1`–`T4` so với `T0`) | **Axiscope** (camera) | **Thủ công có duyệt** (`config_file_path` bị bỏ trống cố ý) |
| Tool Z Offset sơ bộ (Coarse relative Z) | **Axiscope + Công tắc PF2 tháo rời** (`X81.0, Y-7.0`) | Không tự động lưu — chỉ báo cáo console |
| Tool Z Offset sản xuất (Final Z) | **First-layer test** có người vận hành | Thủ công vào `SAVE_CONFIG` |
| Input Shaper & Resonance | **Klippain ShakeTune v6.0.0** + ADXL345 trên từng EBB36 | Cấu hình per-tool trong `T0..T4.cfg` + global trong `input-shaper.cfg` |

> **Cảnh báo:** Không thêm `[tools_calibrate]` vì xung đột `probe_multi_axis` với `[axiscope]`. Các macro legacy KTC (`CALIBRATE_ALL_OFFSETS`, `CALIBRATE_NOZZLE_PROBE_OFFSET`, `_SAVE_TOOL_OFFSET`, `_SAVE_Z_TOOL_OFFSET`) đã bị vô hiệu hóa cố ý trong `calibration-probe.cfg`.

## 2. Cartographer V3 CAN & `touch_home_retry`

- **Scan model (`default`):** `reference_temperature=41.76`, `z_offset=0`, `z_backlash=0.00935`.
- **Touch model (`default`):** `threshold=720`, `speed=2.0`, `z_offset=-0.05`, `samples=3`, `sample_range=0.01`.
- **Bed mesh:** `zero_reference_position: 174, 168`, `mesh_min: 20, 45`, `mesh_max: 320, 325`, `probe_count: 21, 21`, `adaptive_margin: 10`, `algo: bicubic`.
- **Axis Twist Compensation:** Đã hiệu chuẩn cả X (`20..320`) và Y (`45..290`) trong `SAVE_CONFIG`.
- **Cơ chế thử lại (`touch_home_retry.py`):**
  - Khi `CARTOGRAPHER_TOUCH_HOME` ném `CommandError` (ví dụ đầu in còn nhựa rỉ), module Python bắt ngoại lệ trước khi nó lan tới `gcode:command_error` (tránh làm KTC reset về `uninitialized`).
  - Tự động gọi `_PRINT_START_TOUCH_RETRY_CLEAN` (`CLEAN_NOZZLE MODE=TOUCH WIPES=2`) tối đa `max_retries=2` lần rồi thử chạm lại.

## 3. Công tắc PF2 tháo rời & Axiscope

- **Vị trí:** `X81.0, Y-7.0`, `zswitch_z_pos=3.0`, `lift_z=1.0` (bắt đầu probe ở `Z4.0`), `samples=5`, transit an toàn `Z15.0`.
- **Quy tắc an toàn:** Người vận hành đã xác nhận (`2026-12-25`) hành trình `G28` và `QGL` thông thường **không va chạm** công tắc PF2 tại `X81.0, Y-7.0` (có thể giữ nguyên giá đỡ PF2 trong phiên đo Z kết hợp `G28`/`QGL`); vẫn cần tháo giá đỡ PF2 trước khi in hoặc thao tác vùng mép trước `Y < 0`.
- **Lệnh sử dụng:**
  - `CALIBRATION_STATUS`: Xem tóm tắt cấu hình hiệu chuẩn.
  - `CHECK_OFFSETS`: In bảng XYZ offset hiện tại của mọi tool.
  - `CALIBRATE_ALL_Z_OFFSETS` hoặc `CALIBRATE_Z_OFFSETS TOOLS=T4,T2`: Đo Z sơ bộ so với `T0`, chỉ in kết quả ra console.

## 4. Input Shaper (`input-shaper.cfg` & `T0..T4.cfg`)

- **Global shuttle profile (`input-shaper.cfg`):** `X: mzv @ 43.6 Hz (damping 0.124)`, `Y: mzv @ 33.4 Hz (damping 0.080)`.
- **Per-tool profile đang hoạt động** (áp dụng tự động trong `after_change_gcode` vì tần số > 0):

| Tool | Shaper X | Freq X (Hz) | Shaper Y | Freq Y (Hz) | Damping X / Y |
|---|---|---|---|---|---|
| `T0` | `mzv` | `57.2` | `3hump_ei` | `87.8` | `0.1 / 0.1` |
| `T1` | `2hump_ei` | `87.0` | `mzv` | `38.4` | `0.1 / 0.1` |
| `T2` | `ei` | `60.2` | `mzv` | `39.8` | `0.1 / 0.1` |
| `T3` | `mzv` | `55.4` | `mzv` | `39.0` | `0.1 / 0.1` |
| `T4` | `3hump_ei` | `100.4` | `mzv` | `40.2` | `0.1 / 0.1` |

## 5. PID đã hiệu chuẩn (`SAVE_CONFIG` tham chiếu — không sửa thủ công)

- `heater_bed`: `Kp=64.710, Ki=2.713, Kd=385.835`
- `extruder` (T0): `Kp=23.911, Ki=7.971, Kd=17.933`
- `extruder1` (T1): `Kp=28.787, Ki=9.596, Kd=21.590`
- `extruder2` (T2): `Kp=23.404, Ki=11.145, Kd=12.287`
- `extruder3` (T3): `Kp=25.925, Ki=11.522, Kd=14.583`
- `extruder4` (T4): `Kp=25.294, Ki=8.030, Kd=19.919`
