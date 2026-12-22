# Nghiên cứu & Kế hoạch Migration: KTC-Easy → BTC Toolchanger (`docs/MIGRATION_KTC_BTC.md`)

> **Trạng thái:** Tài liệu nghiên cứu & lập kế hoạch (`RESEARCH ONLY`). **KHÔNG thực hiện migration trong giai đoạn tiếp nhận dự án.**

## 1. Bối cảnh hiện tại (`VERIFIED`)

- Hệ thống sản xuất đang chạy ổn định trên **KTC-Easy (`jwellman80/klipper-toolchanger-easy` `v0.0.0-258`)** kết hợp `tool_crash.py` (đã vá), Cartographer V3 CAN, Axiscope và bộ macro tùy chỉnh rất hoàn chỉnh (`print-macros.cfg`, `nozzle-clean.cfg`, `prime-lines.cfg`, `tool-crash.cfg`).
- Trên máy in đã có dấu vết các bản backup trước đó (`~/printer_data/backup-ktc-before-btc-prod`, `pre-btc-pf2-module-20261218-152323`), cho thấy người vận hành đã từng cân nhắc/thử nghiệm hướng **BTC (Better Tool Changer)** nhưng giữ KTC-Easy cho sản xuất.
- **Thông tin cần xác minh (`UNKNOWN`):** Repository URL và phiên bản mục tiêu chính xác của BTC mà người vận hành dự định sử dụng (ví dụ `DraftShift/klipper-toolchanger`, `viesturz/klipper-toolchanger`, hay một bản BTC cụ thể khác — cần người vận hành xác nhận trước khi thiết kế chi tiết).

## 2. So sánh kiến trúc: KTC-Easy hiện tại vs BTC (mức khái niệm)

| Tiêu chí | KTC-Easy hiện tại (`VERIFIED`) | BTC Toolchanger (`UNKNOWN` — cần xác minh repo đích) |
|---|---|---|
| **Cốt lõi điều khiển** | Python extras (`toolchanger.py`, `tool.py`, `rounded_path.py`) + 6 file `readonly-configs/` | Thường thiên về cấu trúc macro/module thuần hoặc framework toolchanger riêng |
| **Quản lý trạng thái tool** | `printer.toolchanger.{status, tool_number, detected_tool_number}`; **nhược điểm:** bị reset về `uninitialized` mỗi khi có `gcode:command_error` | Cần đánh giá khả năng giữ trạng thái khi có lỗi G-code và cơ chế `INITIALIZE` |
| **Dock & Đường chạy** | `params_park_x/y/z` trên từng `T*.cfg` + `params_dropoff_path`/`params_pickup_path` tương đối + `ROUNDED_G0` | Cần ánh xạ chính xác các điểm dock `T0..T4` và xác nhận có hỗ trợ `rounded_path` hay không |
| **Tool Detection & Crash** | `detection_pin` + `tool_crash.py` (đã vá active-tool) + `_TOOL_CRASH_SAFE_PAUSE` (no-XYZ park) | Cần kiểm tra tương thích với `tool_crash.py` hoặc cơ chế phát hiện rơi đầu tích hợp sẵn |
| **Offset & Calibration** | `gcode_x/y/z_offset` trong `SAVE_CONFIG` + Axiscope XY + PF2 coarse Z + first-layer Z | Cần xác minh cách BTC áp dụng tool offset và tương thích với `[axiscope]` & Cartographer cố định |
| **Tích hợp hệ sinh thái hiện có** | `print-macros.cfg`, `nozzle-clean.cfg`, `prime-lines.cfg`, `fans-leds.cfg`, `bt-controls.cfg`, `touch_home_retry.py` đều đọc trực tiếp `printer.toolchanger.*` | Mọi file trong `Printer-Setup/` đang phụ thuộc chặt vào API `printer.toolchanger.*` sẽ phải có lớp tương thích hoặc viết lại |

## 3. Đánh giá rủi ro khi Migration

1. **Rủi ro va chạm cơ khí (Cao):** Khác biệt nhỏ về hệ tọa độ dock, `safe_y` (120 mm), `close_y` (30 mm) hoặc thứ tự Z-hop có thể gây đâm dock.
2. **Đứt gãy tích hợp macro (Cao):** Hơn 7 file trong `Printer-Setup/` đọc trực tiếp `printer.toolchanger.tool_number`, `detected_tool_number`, `tool_numbers`, `tool_names`, `status`.
3. **Mất cơ chế an toàn đã kiểm chứng (Cao):** Cần đảm bảo giữ nguyên toàn bộ cơ chế: no-XYZ crash pause, soft-reject khi đang in, `touch_home_retry`, và khóa an toàn BoxTurtle/Dryer.

## 4. Kế hoạch Migration đề xuất (Chỉ thực hiện khi được phê duyệt)

- **Giai đoạn M0 — Xác định mục tiêu:** Người vận hành xác nhận chính xác repo BTC, commit mục tiêu và lý do kỹ thuật cần rời KTC-Easy (vấn đề cụ thể nào KTC-Easy không giải quyết được).
- **Giai đoạn M1 — Thiết kế trên branch `migration/ktc-to-btc`:** Lập bảng ánh xạ 1-1 giữa API KTC-Easy và BTC cho toàn bộ `Printer-Setup/*.cfg`; viết kiểm thử tĩnh đầy đủ.
- **Giai đoạn M2 — Backup toàn phần trên Pi:** Tạo bản backup mới cho toàn bộ `~/printer_data/config/` và `~/klipper/klippy/extras/`, xác minh quy trình rollback 1 lệnh.
- **Giai đoạn M3 — Kiểm thử phần cứng từng bước có giám sát:**
  1. Test boot + sensor detection (không chuyển động, không gia nhiệt).
  2. Test `G28` + `QGL` với Cartographer (không toolchange).
  3. Test dock/undock từng tool `T0` → `T4` ở tốc độ chậm (`params_path_speed` thấp), tay sẵn sàng nút E-Stop.
  4. Test giả lập `tool_crash` và `PAUSE`/`RESUME`/`CANCEL_PRINT`.
  5. Test in đa đầu nhỏ có giám sát trước khi đưa vào sản xuất.
