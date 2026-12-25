# Hệ thống Toolchanger (`docs/TOOLCHANGER.md`)

Tài liệu phân tích chi tiết cơ chế StealthChanger đang chạy trên **KTC-Easy (`klipper-toolchanger-easy` v0.0.0-258)** kết hợp **`tool_crash`** (`VERIFIED` 2026-12-22).

## 1. Bảng ánh xạ Toolhead, Dock và Offset sản xuất

> **Cảnh báo:** Tọa độ dock nằm trong `toolchanger/tools/T*.cfg`. Offset sản xuất nằm trong khối `SAVE_CONFIG` của `printer.cfg` trên máy in (cập nhật Z offset theo trung bình Đợt 3 PF2+Touch ngày `2026-12-25`). **Không tự ý sửa đổi bất kỳ tọa độ hay offset nào.**

| Tool | Extruder | Dock `park_x` | Dock `park_y` | Dock `park_z` | `gcode_x_offset` | `gcode_y_offset` | `gcode_z_offset` | Standby Temp | Trạng thái |
|---|---|---|---|---|---|---|---|---|---|
| `T0` | `extruder` | `30.70` | `0` | `333` | `0.000` (ref) | `0.000` (ref) | `0.0000` (ref) | `150 °C` | `VERIFIED` |
| `T1` | `extruder1` | `102` | `0` | `330` | `-0.149` | `+0.199` | `-0.3586` | `150 °C` | `VERIFIED` (2026-12-25) |
| `T2` | `extruder2` | `175` | `0` | `331` | `+1.075` | `-0.110` | `-0.2230` | `150 °C` | `VERIFIED` (2026-12-25) |
| `T3` | `extruder3` | `247` | `0.5` | `331` | `+0.063` | `+0.719` | `-0.3467` | `150 °C` | `VERIFIED` (2026-12-25) |
| `T4` | `extruder4` | `319.5` | `0.5` | `332` | `-0.137` | `+0.633` | `-0.1085` | `150 °C` | `VERIFIED` (2026-12-25) |

## 2. Tham số chuyển động & Đường chạy Dock (`toolchanger-config.cfg`)

- `t_command_restore_axis: Z`
- `params_safe_y: 120` mm (Y an toàn bắt buộc trước khi di chuyển X ngang qua dãy dock).
- `params_close_y: 30` mm (Y tuyệt đối trước khi áp sát dock lấy đầu in).
- `params_fast_speed: 15000` mm/min (~250 mm/s) | `params_path_speed: 900` mm/min (~15 mm/s).
- `require_tool_present: False` (cho phép shuttle trống di chuyển vì Cartographer gắn cố định trên shuttle).
- `[rounded_path]`: `resolution: 0.2`, `replace_g0: False` (không bật `replace_g0` vì không an toàn cho cấu hình này).

### Quỹ đạo trả đầu in (`params_dropoff_path`, tọa độ tương đối từ `params_park_x/y/z`)
1. Z+1 mm (tránh va chạm), `ROUNDED_G0` ra `Y=120`, sang `X=park_x`, lên `Z=park_z+3`, vào `Y=park_y+9.5`.
2. Gọi `STOP_CRASH_DETECTION`.
3. Chạy chuỗi điểm: `(y+9.5, z+3)` → `(y+9.5, z+1.5)` → `(y+5.5, z+0)` → `(y+0, z+0, f=0.5)` → `(y+0, z-12)` → `(y+16, z-12)`.
4. Đặt LED đầu vừa trả về `standby`. Nếu không lấy đầu mới (`pickup_tool is none`), lùi về `Y=120`.

### Quỹ đạo lấy đầu in (`params_pickup_path`, từ `readonly-configs/toolchanger.cfg`)
1. `ROUNDED_G0` đến `Y=30`, sang `X=park_x, Z=park_z-12`, vào `Y=park_y+16`.
2. Đợi nhiệt độ đầu cần lấy (khi nozzle đang tì trên silicone pad của dock) bằng `M109 T<n> S<target>` (sử dụng `SET_TEMPERATURE_WITH_DEADBAND` ±2 °C).
3. Chạy chuỗi điểm: `(z-12, y+16)` → `(z-12, y+0)` → `(z+0, y+0, f=0.5, verify=1)` (**gọi `VERIFY_TOOL_DETECTED T=<n>` tại đây**) → `(y+5.5, z+0)` → `(y+9.5, z+1.5)` → `(y+9.5, z+3)`.
4. Lùi mượt về `Y=120`, rồi khôi phục `Z`, `X`, `Y` theo `restore_position`.

### Hooks trước và sau đổi đầu (`before_change_gcode` / `after_change_gcode`)
- **Before:** Đặt LED đầu hiện tại sang `toolchange` (màu hổ phách).
- **After:**
  1. Cập nhật LED theo `_PRINT_STATE` (`printing` / `pause` / `ready`) và gọi `_SYNC_INACTIVE_LEDS`.
  2. Nếu đang `printing`, bật lại `START_CRASH_DETECTION`.
  3. Nếu `_TOOL_RECOVERY.required == 1`, xóa cờ crash guard vì đổi đầu đã được xác minh.
  4. Nạp Input Shaper theo từng toolhead (chỉ gọi `SET_INPUT_SHAPER` khi giá trị thực sự thay đổi so với cache `_ACTIVE_INPUT_SHAPER` để giảm rác console).

## 3. State Machine của Toolchanger

```mermaid
stateDiagram-v2
    [*] --> uninitialized: Klipper Boot / gcode:command_error
    uninitialized --> ready: INITIALIZE_TOOLCHANGER (khớp detection_pin)
    uninitialized --> error: Mismatch / nhiều pin cùng kích hoạt
    ready --> changing: T0..T4 / SELECT_TOOL / UNSELECT_TOOL
    changing --> ready: Pickup/Dropoff & VERIFY_TOOL_DETECTED OK
    changing --> error: VERIFY_TOOL_DETECTED fail -> error_gcode (_TOOL_CRASH_SAFE_PAUSE)
    ready --> error: tool_crash watchdog (2 lần poll 0.5s liên tiếp)
    error --> ready: Người vận hành xử lý + INITIALIZE_TOOLCHANGER + VERIFY_TOOL_DETECTED
```

## 4. Cơ chế phát hiện rơi đầu in (`tool_crash`) & Phục hồi an toàn

- **Cấu hình (`Printer-Setup/tool-crash.cfg`):**
  - `watchdog_interval: 0.5` s, `watchdog_threshold: 2` (cần 2 chu kỳ thất bại liên tiếp = ~1.0 s).
  - `ignore_events: probing`, `home_timeblock: 1.0` s.
  - `crash_gcode: _TOOL_CRASH_SAFE_PAUSE`, `crash_mintime: 0.1` s.
- **Custom Patch bắt buộc (`tool_crash-active-tool-validation.patch`):**
  - Upstream `tool_crash.py` gắn chung callback cho mọi `detection_pin`, khiến nhiễu/cạnh tín hiệu từ đầu đang đậu trên dock cũng có thể kích hoạt crash.
  - Bản vá thay bằng `self._sync_expected()` để kiểm tra nhất quán của đúng đầu đang gắn và tuân theo `watchdog_threshold`.
- **Phản ứng khi xảy ra crash (`_TOOL_CRASH_SAFE_PAUSE`):**
  - Đặt `_TOOL_RECOVERY.required = 1`.
  - Nếu đang in: lưu nhiệt độ/idle_timeout theo chuẩn Mainsail, gọi `PAUSE_BASE`, gọi `_PRINT_PAUSED`, chỉ retract nhẹ (`_CLIENT_RETRACT`) — **tuyệt đối KHÔNG di chuyển X/Y/Z park** vì đầu in có thể đang lệch/rơi.
  - Nếu đang idle: chỉ cảnh báo, không shutdown, không khóa `_TOOL_RECOVERY`.
  - Khi người vận hành sửa xong và bấm `RESUME`: `RESUME` chạy `INITIALIZE_TOOLCHANGER`, kiểm tra `tool_number == detected_tool_number == paused_tool`, xác minh filament sensor và nhiệt độ, rồi mới xóa `_TOOL_RECOVERY` và tiếp tục in.
  - Nếu bấm `CANCEL_PRINT` khi `_TOOL_RECOVERY.required == 1`: tắt nhiệt ngay, **bỏ qua hoàn toàn động tác dock/park** để tránh va chạm.

## 5. Quản lý nhiệt độ & Lưu ý an toàn

- `M104` / `M109` được định tuyến qua KTC-Easy. `M109` dùng `SET_TEMPERATURE_WITH_DEADBAND` với `default_deadband: 4.0` (±2 °C) để tăng tốc đổi đầu in.
- Khi đậu trên dock, KTC tự đưa nhiệt độ tool về `params_standby_temp: 150` °C sau `0.1` s.
- **Quy tắc sống còn:** Không bao giờ chạy `T0..T4`, `UNSELECT_TOOL` hoặc park về bucket trước khi hoàn thành `G28` đầy đủ (tránh thiếu Z-hop khi dropoff).
