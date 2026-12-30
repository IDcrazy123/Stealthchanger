# Xử lý sự cố (`docs/TROUBLESHOOTING.md`)

Tài liệu hướng dẫn chẩn đoán nhanh dựa trên cấu hình thực tế và log của `voron-local` (`VERIFIED` 2026-12-30).

## 1. Lệnh chẩn đoán chỉ đọc (Read-only Diagnostics)

```bash
# Kiểm tra trạng thái dịch vụ
systemctl status klipper moonraker KlipperScreen crowsnest --no-pager

# Kiểm tra thống kê CAN bus (tìm error-warn / error-pass / bus-off / dropped)
ip -details -statistics link show can0

# Kiểm tra lỗi gần nhất trong klippy.log và moonraker.log
grep -iE "shutdown|CommandError|Lost communication|Timer too close|tool_crash|Traceback" ~/printer_data/logs/klippy.log | tail -n 30
grep -iE "ERROR|WARNING|Traceback" ~/printer_data/logs/moonraker.log | tail -n 20
```

## 2. Các sự cố thực tế & Cách xử lý

### A. `Lost communication with MCU 'EBB4'` (hoặc EBB bất kỳ)
- **Bằng chứng thực tế:** Đã xảy ra vào `2026-12-21` trong `klippy.log.2026-12-21`, gây shutdown toàn máy.
- **Nguyên nhân khả dĩ:** Đứt ngầm/lỏng cáp CAN hoặc nguồn 24V trên umbilical `EBB4`, đầu nối XT30/MicroFit lỏng khi di chuyển gần dock `X319.5`, nhiễu bus CAN hoặc điện trở 120 Ohm.
- **Chẩn đoán:**
  1. Kiểm tra `ip -details -statistics link show can0` xem có tăng `bus-errors` / `error-warn` / `dropped` không.
  2. Kiểm tra `canbus_stats EBB4` qua Moonraker (`rx_error`, `tx_error`, `tx_retries`).
  3. Kiểm tra vật lý cáp umbilical và nhiệt độ `EBB4_MCU`.

### B. `Tool crash detected; print paused without XYZ parking`
- **Cơ chế:** `[tool_crash]` phát hiện mất tín hiệu `detection_pin` 2 lần liên tiếp (0.5 s × 2) hoặc `VERIFY_TOOL_DETECTED` thất bại khi đổi đầu. Hệ thống đặt `_TOOL_RECOVERY.required = 1` và pause tại chỗ **không di chuyển XYZ**.
- **Khôi phục:**
  1. Kiểm tra vật lý xem đầu in có bị lệch/rơi khỏi shuttle hay kẹt dock không; gắn lại chắc chắn đúng đầu ban đầu (`_PRINT_STATE.paused_tool`).
  2. Nếu muốn tiếp tục in: chạy **`CONFIRM_TOOL_RECOVERY`** để tái khởi tạo và xác minh `active == detected == paused_tool`, sau đó bấm `RESUME` (macro kiểm tra lại cảm biến/nhiệt và bật lại `START_CRASH_DETECTION` trước `RESUME_BASE`).
  3. Nếu muốn hủy in: bấm `CANCEL_PRINT` (tắt nhiệt ngay, bỏ qua dock/park để tránh va chạm; khóa `_TOOL_RECOVERY` **vẫn được giữ** — phải kiểm tra đầu in và chạy **`CONFIRM_TOOL_RECOVERY`** trước bản in mới).

### C. `CARTOGRAPHER_TOUCH_HOME` thất bại trong `PRINT_START`
- **Cơ chế:** `touch_home_retry.py` tự động bắt `CommandError`, chạy `_PRINT_START_TOUCH_RETRY_CLEAN` (`CLEAN_NOZZLE MODE=TOUCH WIPES=2`) tối đa 2 lần rồi thử chạm lại.
- **Nếu vẫn lỗi sau 2 lần retry:**
  1. Kiểm tra đầu phun `T0` có cặn nhựa cứng hoặc bị rỉ không.
  2. Kiểm tra nhiệt độ `T0 <= 150 °C` và nhiệt độ bàn ổn định.
  3. Kiểm tra `cartographer touch_model default` (`threshold=720`, `sample_range=0.01`).

### D. KTC `toolchanger` bị reset về `uninitialized` giữa chừng
- **Nguyên nhân:** Có lệnh nào đó gây ra Klipper `CommandError` (`gcode:command_error` event làm KTC reset trạng thái).
- **Phòng ngừa:** Toàn bộ macro bảo trì đã dùng soft-reject (`RESPOND TYPE=error`) khi đang in/pause. Khi viết macro mới, **không dùng `action_raise_error` nếu có khả năng bị bấm nhầm lúc đang in**. Ngoài ra `[delayed_gcode _PRINT_TOOL_GUARD]` (`_PRINT_TOOL_GUARD_CHECK`) kiểm tra định kỳ mỗi `2 s` trạng thái `toolchanger`, cảm biến phát hiện và ánh xạ `toolhead.extruder` khi đang in.
- **Khôi phục khi máy rảnh:** Chạy `INITIALIZE_TOOLCHANGER` rồi kiểm tra `toolchanger.status == "ready"`.

### E. Cảm biến hết sợi báo giả hoặc báo trên đầu đang đậu
- **Cơ chế bảo vệ:** Đã có lọc 3 lớp (0.5 s hardware debounce + 0.5 s `delayed_gcode` + kiểm tra `active_tool == T` và `state == "printing"`).
- **Kiểm tra nhanh:** Xem `filament_switch_sensor filament_sensor_T<n>`. Lưu ý chân phần cứng: `T0/T2/T3` dùng `PB8`, còn `T1/T4` dùng `PB9`.

### F. Lỗi `machine.device_power.off: Method not found` trong `moonraker.log`
- **Nguyên nhân:** Client (Mainsail/KlipperScreen hoặc macro ngoài) gọi API tắt nguồn thiết bị trong khi `moonraker.conf` chưa khai báo section `[power]`. Không ảnh hưởng đến việc in.
