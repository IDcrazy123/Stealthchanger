# Trạng thái dự án (`docs/PROJECT_STATE.md`)

> **Quy tắc bắt buộc:** Tệp này là **ảnh chụp trạng thái hiện tại (Current-State Snapshot)** — giữ gọn **≤ 120 dòng / ≤ 16 KB** (kiểm soát tự động bởi `tests/validate_repo.py`). Chỉ giữ tối đa 5–7 mốc gần nhất trong `Recent Highlights`; các mốc cũ hơn chuyển sang [`docs/archive/SESSION_LOG-2026-12.md`](archive/SESSION_LOG-2026-12.md).

- **Last Updated:** 2026-12-30 19:26 +07:00
- **Current Stable Version:** `origin/main` **`51b4edb`** (đã deploy `.cfg`-only lên `voron-local` Mode A, backup `config-install-20261230-060906-RdQskf`). Nhánh hiện tại: `refactor/print-start-cleanup` (dọn điều kiện trùng/cũ trong `PRINT_START`, chưa deploy).
- **Active Project Goal:** Vận hành ổn định 5-toolhead StealthChanger (Mode A) và hoàn thiện tích hợp **BoxTurtle 5-lane (2x WGB V3) + AFC + Spoolman** (Mode B — đang chờ đủ ống PTFE).
- **Deployed Stack (`voron-local`, `192.168.1.43`, `VERIFIED`):**
  - Klipper `v0.14.0-17` | Moonraker `v0.11.0-11` | KTC-Easy `v0.0.0-258` | Cartographer `1.11.0` (FW `6.1.0`) | Axiscope `v1.1-35` | ShakeTune `v6.0.0` | Spoolman `v0.27.1` (`127.0.0.1:7912`, `voron-spool.service` đã tắt) | AFC `v1.3.0-8` (`790e74d`, đã cài, **chưa nạp** trong Mode A).
  - Custom runtime trên Pi: `touch_home_retry.py`, `tool_crash.py` (đã vá active-tool validation + monotonic/multidetect). `klipper-pty-client-gate.patch` và các patch AFC/Moonraker chưa áp lên Pi.

## Hardware & Storage Status (`VERIFIED` 2026-12-25)

- **Máy in:** Voron 2.4 350 mm CoreXY 5-toolhead (`T0`–`T4`), `webhooks.state = ready`, `print_stats = standby`, 0 cảnh báo.
- **Mạng CAN (`can0` @ 1 Mbps, 9 MCU):** `1,293,150 RX / 355,109 TX`, **`0` errors/dropped/retries** qua 2 bản in 2 màu liên tiếp phủ đủ `T0`–`T4` (`EBB4`/`KI-001` ổn định).
- **Lưu trữ CM4 (`29 GB`):** `12 GB đã dùng / 16 GB trống (42%)` sau khi dọn 432 file `.gcode` cũ (>14 ngày), log cũ, `~/.cache` và backup thừa (`2026-12-25 22:10`).
- **Z Offset sản xuất (`SAVE_CONFIG`, cập nhật `2026-12-25 22:07`, backup `printer.cfg.pre-zoffset-20261225-2207`):** `T0=0.0`, `T1=-0.3586`, `T2=-0.2230`, `T3=-0.3467`, `T4=-0.1085` (xem bảng đầy đủ tại [`docs/TOOLCHANGER.md`](TOOLCHANGER.md)).

## Recent Highlights (7 ngày gần nhất — lịch sử cũ xem [`docs/archive/SESSION_LOG-2026-12.md`](archive/SESSION_LOG-2026-12.md))

- [x] **2026-12-30 — Nghiệm thu thực tế `PAUSE`/`RESUME` (`KI-009`, `U3`, `A6`), `PRINT_END` & guard rảnh (`A1`/`A2`/`A4`/`U2`/`U8`) trên `voron-local` (`51b4edb`):** PASS trọn vòng đời `Boxturtle_ABS_1h17m.gcode` (`T1`, `5028.3 s`, `SD 100%`, `finish_error=0`): `PAUSE` đỗ `X180 Y120 Z5.4`, `RESUME` in tiếp mượt (`stalls=1`), `PRINT_END` dock `T1` + park `X174 Y316 Z20` + tắt hết nhiệt/PA/steppers, `0` lỗi log/CAN (`>22.9M` gói). Đóng `KI-009`.
- [x] **2026-12-30 — Dọn điều kiện trùng & thông báo cũ trong `PRINT_START` (nhánh `refactor/print-start-cleanup`):** Gộp kiểm tra `phase` trùng, cập nhật thông báo `_TOOL_RECOVERY` sang `CONFIRM_TOOL_RECOVERY`, thêm chú thích trần `170..280 °C` cho `T0_PURGE_TEMP`, gỡ lặp `M140`/`TEMPERATURE_WAIT` sau mesh.
- [x] **2026-12-26 — Xác minh & sửa 13 lỗi từ báo cáo `Voron-Audit-000576` (`KI-016`):** Sửa `A2`/`A4`/`B1`–`B8`/`C1`/`C3`/`C4` trong `.cfg` + bộ giả lập thực tế; tạo patch [`tool_crash-monotonic-and-multidetect.patch`](../config/scripts/patches/tool_crash-monotonic-and-multidetect.patch) (`A1`/`A3`/`A5`, `3/3 PASS`); ghi nhận `A6` (bed mesh `fade_end=0` tại dock) chờ duyệt cơ khí.
- [x] **2026-12-26 — Giả lập & sửa dự phán 7 lỗi đa màu 5 đầu in × BoxTurtle AFC Mode B (`MCB-01`–`MCB-07`, `a43f9c6`):** Mở rộng `tests/test_multicolor_simulation.py` (`22/22 PASS`) và tạo [`afc-stealthchanger-toolchange.patch`](../config/scripts/patches/afc-stealthchanger-toolchange.patch) + `tests/check_afc_toolchange_patch.py` (`5/5 PASS`, CI `51955656951` PASS).
- [x] **2026-12-26 — Tối ưu kiến trúc AI Agent 3 lớp cho Gemini (`ADR-009`, `f2b0ba4`):** Tái cấu trúc [`AGENTS.md`](../AGENTS.md) với phân tầng `Tier 1–3` & batching cho `Orchestrator`, tạo 3 Workspace Skills trong `.agents/skills/`, bổ sung [`docs/AI_AGENT_PROMPTS.md`](AI_AGENT_PROMPTS.md) (CI `51925971002` PASS).
- [x] **2026-12-25 — Giả lập & đóng toàn bộ rủi ro in nhiều màu (`MC-01`–`MC-09`, `OBS-01`/`OBS-02`):** Xây dựng bộ giả lập stateful `tests/test_multicolor_simulation.py` (`15/15 PASS`, tổng `75/75 PASS`) và báo cáo [`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`](MULTICOLOR_MACRO_RISK_ASSESSMENT.md); triển khai Mode A qua `57bb876` và `45201e5` (CI `51789559079` PASS, backup `config-install-20261225-200650-XNfsRQ`, Klipper `ready`, `0 warnings`).
- [x] **2026-12-25 — Nghiệm thu 2 bản in test 2 màu liên tiếp phủ đủ `T0`–`T4`:** `Dia_ABS_2m37s.gcode` (`T1`+`T2`) và `Dia_PETG_2m31s.gcode` (`T3`+`T4`) hoàn tất `0` lỗi Klipper/CAN trên `57bb876`.
- [x] **2026-12-25 — Đo lặp 13 lần PF2 Z offset (3 đợt) & cập nhật `SAVE_CONFIG`:** Đợt 3 (5 lần có `CARTOGRAPHER_TOUCH_HOME` trước mỗi lần) giảm spread gần 2 lần xuống `0.0158–0.0198 mm`; đã backup và lưu trung bình Đợt 3 vào `SAVE_CONFIG` trên `voron-local` (`ready`, `0 warnings`), đồng bộ `docs/TOOLCHANGER.md` (`d8334b1`).
- [x] **2026-12-25 — Dọn rác CM4:** Giải phóng `~7.0 GB` (trống `16 GB / 29 GB`), giữ toàn bộ `.gcode` trong 14 ngày gần nhất và 5 bản backup cài đặt mới nhất.
- [x] **2026-12-25 — Chuẩn hóa vòng đời tài liệu 3 tầng & khóa ngân sách tự động (`ADR-008`):** Tách `docs/archive/`, thu gọn hot docs (`PROJECT_STATE`, `KNOWN_ISSUES`, `CHANGELOG`) và thêm kiểm tra kích thước tự động trong `tests/validate_repo.py`.

## Active Tasks & Blockers

- [ ] **BLOCKED Mode B (`KI-007`, `KI-012`):** Chờ lắp đủ 5 ống PTFE để đo `dist_hub`/`tool_stn`, áp patch `KI-012` (`afc-stealthchanger-pause-resume.patch`), xác minh `KI-013`/`KI-014`/`KI-015` và nghiệm thu từng lane theo [`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md). Giữ `voron-spool.service` tắt.
- [ ] **Nghiệm thu phần cứng có giám sát (chờ phê duyệt riêng):** First-layer test cho Z offset mới (`T1`–`T4`, đặc biệt `T4`), `tool_crash` thật (`MA-32` + `MC-02`), `PURGE_AND_CLEAN` (`U6`), và `START_DRYER` (`U1` khi nạp).
- [ ] **Theo dõi dài hạn:** `EBB4` (`KI-001`), nhiệt độ `cartographer_coil` / `EBB1..2_MCU` trên bản in ABS dài giờ, và kế hoạch đồng bộ firmware 8 MCU CAN (`KI-004`).

## Known Issues & Verification Status

- **Lỗi đang mở:** Xem [`docs/KNOWN_ISSUES.md`](KNOWN_ISSUES.md) (`KI-001`, `KI-004`, `KI-006`, `KI-007`, `KI-008`, `KI-012`–`KI-016`). Lỗi đã đóng lưu tại [`docs/archive/RESOLVED_ISSUES.md`](archive/RESOLVED_ISSUES.md).
- **Deployment Status:** `VERIFIED` Mode A (`51b4edb`, backup `config-install-20261230-060906-RdQskf`), Klipper `ready`, `0 warnings`, `AFC_LOADED: False`.
- **Verification Status (`2026-12-30`):** `validate_repo.py` **7/7 PASS**, `unittest` **130/130 PASS**, live `KI-009`/`U3`/`A6` & guard rảnh **PASS**.
