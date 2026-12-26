# Nhật ký Quyết định Kiến trúc (`docs/DECISIONS.md`)

Ghi nhận các quyết định thiết kế quan trọng đã xác minh từ cấu hình thực tế và quá trình tiếp nhận dự án.

---

### `ADR-001` — Giữ nguyên KTC-Easy (`klipper-toolchanger-easy`) cho môi trường sản xuất hiện tại
- **Date:** `2026-12-22` (ghi nhận tại thời điểm tiếp nhận)
- **Context:** Máy đang vận hành ổn định với 5 toolhead trên `klipper-toolchanger-easy` (`v0.0.0-258`). Trong `~/printer_data/` có dấu vết backup chuẩn bị thử nghiệm BTC (`backup-ktc-before-btc-prod`, `pre-btc-pf2-module-20261218-152323`) nhưng sản xuất hiện quay về KTC-Easy.
- **Problem:** Cần quyết định duy trì KTC hay chuyển sang BTC ngay khi tiếp nhận.
- **Options:** (1) Giữ KTC-Easy và lập tài liệu nghiên cứu BTC riêng; (2) Migration sang BTC ngay.
- **Selected Solution:** Option 1 — Giữ KTC-Easy làm production baseline; nghiên cứu BTC tại [`MIGRATION_KTC_BTC.md`](MIGRATION_KTC_BTC.md).
- **Reason:** Bảo toàn hệ thống đang hoạt động ổn định, không thay đổi kiến trúc lõi khi chưa kiểm thử đầy đủ.
- **Impact:** Giảm thiểu rủi ro downtime và va chạm phần cứng.
- **Risk:** Chịu các giới hạn hiện tại của KTC-Easy (ví dụ `gcode:command_error` làm reset `uninitialized`).
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-002` — Cartographer V3 CAN gắn cố định trên shuttle + `require_tool_present: False`
- **Date:** Trước `2026-12-22` (xác minh từ `calibration-probe.cfg` và `toolchanger-config.cfg`)
- **Context:** Cần Z homing, QGL và bed mesh nhanh, chính xác mà không phụ thuộc vào từng toolhead probe (Tap).
- **Selected Solution:** Gắn Cartographer V3 CAN cố định trên shuttle (`x_offset=0, y_offset=35`), đặt `require_tool_present: False`, luôn chạy full `G28` trước khi đổi về `T0` trong `PRINT_START`.
- **Reason:** Tránh việc dropoff tool `T1..T4` khi chưa có Z-hop hợp lệ; loại bỏ xung đột `tool_probe_endstop`.
- **Impact:** Toàn bộ macro `tool_probe` cũ bị vô hiệu hóa; `CLEAN_NOZZLE` và `CARTOGRAPHER_TOUCH_HOME` cố định dùng `T0`.
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-003` — Phân quyền hiệu chuẩn: Axiscope (XY) + PF2 Switch (Coarse Z) + First-Layer (Final Z)
- **Date:** Trước `2026-12-22` (xác minh từ `calibration-probe.cfg`)
- **Context:** Tự động ghi offset từ công tắc cơ dễ sai lệch nhiệt độ và làm hỏng Z-offset sản xuất.
- **Selected Solution:** Bỏ trống `config_file_path` trong `[axiscope]` và vô hiệu hóa `_SAVE_TOOL_OFFSET` / `_SAVE_Z_TOOL_OFFSET`. Kết quả chỉ in ra console để người vận hành duyệt thủ công; final Z xác nhận qua first-layer test.
- **Reason:** An toàn đầu phun và độ chính xác lớp 1.
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-004` — Xử lý `tool_crash` bằng Pause không di chuyển XYZ + Patch active-tool validation
- **Date:** Trước `2026-12-22` (xác minh từ `tool-crash.cfg` và `scripts/patches/tool_crash-active-tool-validation.patch`)
- **Context:** Mặc định `tool_crash` tắt máy (shutdown) hoặc kích hoạt nhầm từ pin của tool đang đậu trên dock.
- **Selected Solution:** Vá `tool_crash.py` gọi `self._sync_expected()`, đặt `crash_gcode: _TOOL_CRASH_SAFE_PAUSE` lưu trạng thái Mainsail/KTC và pause tại chỗ **không park XYZ** (`_TOOL_RECOVERY.required = 1`).
- **Reason:** Tránh làm rơi/gãy đầu in thêm khi di chuyển park trong trạng thái gắn không chắc chắn, đồng thời vẫn cho phép phục hồi (`RESUME`) nếu người vận hành xử lý được.
- **Risk:** Lệnh G-code đã nạp sẵn vào motion queue vẫn chạy hết trước khi handler thực thi (giới hạn upstream của `tool_crash`).
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-005` — Dùng Klipper Extra `touch_home_retry.py` và cơ chế Soft-Reject khi đang in
- **Date:** Trước `2026-12-22` (xác minh từ `touch_home_retry.py` và các file `Printer-Setup/*.cfg`)
- **Context:** Trong Klipper, mọi `CommandError` đều phát sự kiện `gcode:command_error` làm KTC-Easy reset `toolchanger` về `uninitialized`.
- **Selected Solution:**
  1. Bọc `CARTOGRAPHER_TOUCH_HOME` trong Python extra `touch_home_retry.py` để bắt `gcode.error`, tự lau lại `T0` tối đa 2 lần rồi thử lại.
  2. Mọi macro bảo trì dùng `RESPOND TYPE=error` (soft-reject) thay vì `action_raise_error` khi máy đang in/pause.
- **Reason:** Ngăn thao tác nhầm trên UI hoặc lỗi touch tạm thời làm hỏng trạng thái KTC giữa bản in.
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-006` — Không công khai CAN UUID và `SAVE_CONFIG` trên GitHub công khai
- **Date:** `2026-12-22`
- **Context:** Repository `https://github.com/IDcrazy123/Stealthchanger` ở chế độ `Public`.
- **Selected Solution:** Thay toàn bộ CAN UUID trong `config/` bằng placeholder `@VORON_CAN_*@`, tách `SAVE_CONFIG` khỏi `config/printer.cfg`, lưu bản gốc nguyên vẹn vào `backups/baseline-20261222/` (đã thêm vào `.gitignore`).
- **Reason:** Bảo vệ định danh phần cứng và ngăn ghi đè nhầm dữ liệu hiệu chuẩn máy cục bộ.
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-007` — Chuyển hẳn sang repository `Stealthchanger` và định hướng tích hợp BoxTurtle + AFC + Spoolman
- **Date:** `2026-12-22`
- **Context:** Trước đây máy in đồng bộ từ `All-Config-Voron`. Hệ thống hiện đã lắp đặt 2 mạch WGB V3 cho BoxTurtle 5-lane và cấu hình sẵn Spoolman.
- **Selected Solution:**
  1. Chuyển hẳn sang `https://github.com/IDcrazy123/Stealthchanger` làm repository nguồn chân lý duy nhất.
  2. Tập trung mục tiêu phát triển hiện tại vào tích hợp **BoxTurtle (WGB V3) + AFC + Spoolman** cho 5 toolhead `T0`–`T4`.
- **Impact:** Cần cập nhật `moonraker.conf` trên Pi (thay `[update_manager All-Config-Voron]`), `config/scripts/update.sh`, và `config/scripts/render-identities.py` (hỗ trợ `WGB1`/`WGB2`) trước khi triển khai tự động.
- **Status:** `ACCEPTED (VERIFIED)`

## 2026-12-23 — Giữ PREP, bỏ bước thử chuyển động trên profile B

PROPOSED, đã triển khai local. AFC cần PREP để đồng bộ trạng thái. Dùng AFC_prep enable=False theo mã 790e74d, bật bảo vệ EBB khi bypass, không ghi đè callback AFC. Kiểm tra lại khi đổi phiên bản AFC. Cờ prep_returned chỉ đánh dấu thứ tự thực thi, không xác nhận kết quả từng lane.

## 2026-12-23 — KI-012, Klipper sở hữu PAUSE_STATE trong Mode B

**PROPOSED, VERIFIED offline, chưa triển khai.** Trên AFC 790e74d, chọn bản vá có tùy chọn thay vì đổi handler lúc runtime hoặc bỏ qua kiểm tra KTC. PAUSE_BASE lưu vị trí trước khi park. Chỉ RESUME_BASE được khôi phục PAUSE_STATE khi tiếp tục in. AFC không nâng Z, đặt lại hệ tọa độ, kéo dài timeout hoặc restore_pos riêng trong hai handler đã vá. Timeout do macro máy và Klipper quản lý. Các lệnh AFC ngoài hai handler không nằm trong phạm vi này.

Giữ trạng thái AFC khi bị từ chối. Sau khi gọi macro đồng bộ, chỉ reset_failure nếu Klipper hết pause, AFC không đổi tool và BT_AFC_STATUS.resume_count tăng đúng một. Bộ đếm chỉ tăng sau RESUME_BASE. Không dùng riêng is_paused=False làm bằng chứng vì CLEAR_PAUSE cũng có thể xóa cờ. Không tự xóa in_toolchange để thử lại. Trường hợp đổi tool dang dở hay crash chưa xác minh phải dừng để kiểm tra, không ép cờ.

Bản vá thuộc repository này, không chỉnh symlink. Mỗi lần đổi AFC phải rà lại mã và chạy bộ kiểm thử tương thích. Xem [quy trình](DEPLOYMENT.md#ki-012) và [tiêu chí nghiệm thu](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md).

## 2026-12-24 — KI-015, lưu trạng thái trước PUT

**PROPOSED, VERIFIED offline**. Một Moonraker sở hữu một file SQLite riêng, tùy chọn, gắn với URL Spoolman. Một worker ghi tuần tự ngoài event loop. Commit phần đang gửi trước PUT cộng dồn. Sau restart chỉ tự gửi hàng đợi chưa gửi. Phần bị gián đoạn chuyển sang đối soát vì server có thể đã ghi. Chấp nhận cần kiểm tra thủ công nếu dừng ngay trước PUT. Không suy diễn lượng tiêu hao từ chênh lệch E qua restart. [Giới hạn và lab](BOXTURTLE_AFC_SPOOLMAN_DESIGN.md#phục-hồi-ki-015).

---

### `ADR-008` — Kiến trúc Lưu trữ Tài liệu 3 Tầng & Khóa Ngân sách Tự động (`validate_repo.py`)
- **Date:** `2026-12-25`
- **Context:** Các file `.md` được nạp đầu mỗi phiên (`PROJECT_STATE.md`, `KNOWN_ISSUES.md`, `CHANGELOG.md`) phình nhanh (lên ~28 KB chỉ sau 4 ngày) do thói quen append liên tục, gây tốn context window và làm chậm AI Agent dài hạn.
- **Selected Solution:**
  1. Tách tài liệu thành 3 tầng: **Hot** (giới hạn cứng), **Warm** (cập nhật tại chỗ), và **Cold Archive** (`docs/archive/` xoay vòng theo tháng / trạng thái đóng).
  2. Bổ sung kiểm tra `check_doc_budgets()` vào `tests/validate_repo.py` (chạy cả local và GitHub Actions CI) với ngưỡng cứng: `AGENTS.md` ≤ 180 dòng / 20 KB, `PROJECT_STATE.md` ≤ 120 dòng / 16 KB, `KNOWN_ISSUES.md` ≤ 120 dòng / 16 KB, `CHANGELOG.md` ≤ 160 dòng / 20 KB.
- **Reason:** Bảo toàn 100% lịch sử kỹ thuật trong Git/`docs/archive/` mà vẫn giữ ngữ cảnh khởi động của mọi AI Agent cố định, nhẹ và ổn định sau hàng trăm phiên làm việc.
- **Status:** `ACCEPTED (VERIFIED)`

---

### `ADR-009` — Kiến trúc AI Agent 3 Lớp Tối ưu cho Gemini & Progressive Disclosure (`.agents/skills/`)
- **Date:** `2026-12-26`
- **Context:** `AGENTS.md` đã được Antigravity nạp tự động (`always_on`) vào mỗi lượt suy luận, nên việc dán mẫu prompt dài đầu phiên vừa trùng lặp token, vừa áp quy trình 9 bước cứng nhắc cho cả câu hỏi tra cứu nhỏ, trong khi thiếu sổ tay kỹ thuật nạp theo ngữ cảnh (như tra cứu cảm biến kép Mode A/B hay phân biệt `install.sh` với `update.sh`).
- **Selected Solution:**
  1. **Lớp 1 (`AGENTS.md`):** Bổ sung cơ chế **Adaptive Triage 3 tầng** (`Tier 1` Read-Only Fast Path, `Tier 2` Offline Dev, `Tier 3` Production Gate) và quy tắc gom lô tool song song tách pha Recon / Act tối ưu cho `Orchestrator` (`Neon`/`Carbon` Planner + `Helium` Executor).
  2. **Lớp 2 (`.agents/skills/`):** Triển khai 3 Workspace Skills nạp theo ngữ cảnh (`editing-klipper-macros`, `deploying-to-voron`, `closing-session-handoff`) kèm kiểm tra tự động `check_agent_skills()` trong `tests/validate_repo.py`.
  3. **Lớp 3 (`docs/AI_AGENT_PROMPTS.md`):** Bộ khung prompt ngắn hướng mục tiêu và ma trận chọn Model/Thinking Level cho người vận hành.
- **Reason:** Giữ context nền tối thiểu, cho phép người vận hành ra lệnh tự nhiên 1–3 dòng nhưng vẫn siết chặt kỷ luật an toàn phần cứng khi chạm vào `.cfg` hoặc `voron-local`.
- **Status:** `ACCEPTED (VERIFIED)`
