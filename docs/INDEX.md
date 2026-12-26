# Mục lục tài liệu kỹ thuật (`docs/INDEX.md`)

Tài liệu chỉ dẫn trung tâm là [`../AGENTS.md`](../AGENTS.md). Dưới đây là danh sách toàn bộ tài liệu chuyên sâu trong `docs/`:

| Tài liệu | Mục đích | Khi nào cần đọc |
|---|---|---|
| [`PROJECT_STATE.md`](PROJECT_STATE.md) | Bộ nhớ trạng thái hiện tại của dự án, phiên bản đang chạy, việc đang làm và blocker | **Bắt buộc đọc đầu mỗi phiên** và cập nhật cuối phiên có thay đổi |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Kiến trúc phần mềm/phần cứng, mạng CAN bus, chuỗi include `printer.cfg`, quan hệ giữa các dịch vụ | Khi phân tích thiết kế hoặc thêm module mới |
| [`HARDWARE.md`](HARDWARE.md) | Thông số Host CM4, 9 MCU (Manta M8P V2, EBB0–EBB4, Cartographer, WGB1–WGB2), pinout, stepper, heater, sensor, quạt, LED | Khi kiểm tra phần cứng, pin MCU, giới hạn nhiệt/chuyển động |
| [`TOOLCHANGER.md`](TOOLCHANGER.md) | Hệ thống StealthChanger + KTC-Easy, ánh xạ T0–T4, tọa độ dock, pickup/dropoff path, state machine, `tool_crash` và recovery | Khi sửa lỗi hoặc nâng cấp cơ chế đổi đầu in |
| [`MACROS.md`](MACROS.md) | Chi tiết luồng `PRINT_START`, `PRINT_END`, `PAUSE`/`RESUME`/`CANCEL_PRINT`, `CLEAN_NOZZLE`, `PRIME_LINES`, LED state machine, BoxTurtle, extras | Khi chỉnh sửa macro G-code / Jinja2 |
| [`MACRO_AUDIT_2026-12-24.md`](MACRO_AUDIT_2026-12-24.md) | Báo cáo kiểm toán toàn diện 9 nhóm macro người dùng (23 phát hiện P1–P3, tổng hợp lỗi trước sửa sau) | Trước khi sửa lỗi hoặc tối ưu các macro `.cfg` |
| [`MULTICOLOR_MACRO_RISK_ASSESSMENT.md`](MULTICOLOR_MACRO_RISK_ASSESSMENT.md) | Báo cáo giả lập trạng thái in nhiều màu (5 tool) và đánh giá rủi ro 9 mục (`MC-01`–`MC-09`) chỉ trên macro người dùng viết | Trước khi sửa lỗi in nhiều màu hoặc tối ưu vòng đời `T0`–`T4` |
| [`CALIBRATION.md`](CALIBRATION.md) | Quy trình Cartographer scan/touch (`touch_home_retry`), Axiscope XY, PF2 coarse Z, first-layer Z, Input Shaper / ShakeTune, PID | Khi hiệu chuẩn offset, bed mesh hoặc resonance |
| [`DEPLOYMENT.md`](DEPLOYMENT.md) | Phân biệt dev/prod, ánh xạ đường dẫn repo ↔ Pi, `install.sh`, `render-identities.py`, backup & rollback | **Bắt buộc đọc trước khi triển khai** lên máy in |
| [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) | Chẩn đoán và xử lý các lỗi thường gặp (mất CAN EBB4, tool crash, touch home retry, false runout, log commands) | Khi máy báo lỗi hoặc phát sinh sự cố vận hành |
| [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) | Sổ đăng ký lỗi đã biết và nợ kỹ thuật kèm bằng chứng và trạng thái xác minh | Khi điều tra bug hoặc lên kế hoạch sửa lỗi |
| [`DECISIONS.md`](DECISIONS.md) | Nhật ký quyết định kiến trúc (ADR) — lý do chọn giải pháp và đánh đổi | Trước khi đề xuất thay đổi kiến trúc hoặc refactor |
| [`MIGRATION_KTC_BTC.md`](MIGRATION_KTC_BTC.md) | Phân tích so sánh KTC-Easy vs BTC Toolchanger và kế hoạch chuyển đổi nghiên cứu | Khi đánh giá hoặc lập kế hoạch chuyển sang BTC |
| [`BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md) | Thiết kế kiến trúc tích hợp BoxTurtle (2x WGB V3) + AFC + Spoolman 5-lane direct-to-toolhead | **Bắt buộc đọc khi triển khai BoxTurtle/AFC/Spoolman** |
| [`AI_AGENT_PROMPTS.md`](AI_AGENT_PROMPTS.md) | Sổ tay Prompt mẫu linh hoạt, kiến trúc Agent 3 lớp và ma trận chọn Model/Thinking Level của Gemini | Khi người vận hành mở phiên mới hoặc tối ưu quy trình làm việc với AI Agent |
| [`REFERENCES.md`](REFERENCES.md) | Tổng hợp toàn bộ nguồn tham khảo, upstream repos (WGB, AFC, Spoolman, Cartographer, KTC, Lineux...) | Khi tra cứu tài liệu gốc hoặc tích hợp module mới |

## Lưu trữ lạnh (`docs/archive/` — không cần nạp đầu phiên)

| Tài liệu | Mục đích |
|---|---|
| [`archive/SESSION_LOG-2026-12.md`](archive/SESSION_LOG-2026-12.md) | Nhật ký các hạng mục đã hoàn thành giai đoạn `2026-12-22`–`2026-12-24` (xoay vòng từ `PROJECT_STATE.md`) |
| [`archive/RESOLVED_ISSUES.md`](archive/RESOLVED_ISSUES.md) | Chi tiết bằng chứng & rollback của các lỗi `KI-*` đã đóng (xoay vòng từ `KNOWN_ISSUES.md`) |
| [`archive/CHANGELOG-2026-12-22-24.md`](archive/CHANGELOG-2026-12-22-24.md) | Lịch sử chi tiết `CHANGELOG` giai đoạn `2026-12-22`–`2026-12-24` |
