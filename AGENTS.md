# AGENTS.md — Tài liệu Chỉ dẫn Trung tâm Dự án StealthChanger

> **LƯU Ý HỆ THỐNG:** Tệp này được Antigravity nạp tự động (`always_on`) vào mọi lượt hội thoại — **không cần gọi `read_file` đọc lại `AGENTS.md`**. Hãy phân loại yêu cầu theo **Mục 2 (Adaptive Triage)** trước khi hành động để vừa linh hoạt, nhanh gọn, vừa tuyệt đối an toàn.

---

## 1. Tổng quan & Nguồn chân lý (Overview & Source of Truth)

- **Hệ thống:** Máy in 3D **Voron 2.4 350 mm CoreXY 5-toolhead StealthChanger** (`T0`–`T4`), vận hành thực tế trên Raspberry Pi CM4 (`voron-local`, `voron@192.168.1.43`, SSH key auth).
- **Stack sản xuất:** Klipper `v0.14.0-17` | Moonraker `v0.11.0-11` | KTC-Easy `v0.0.0-258` | Cartographer V3 CAN | Axiscope | ShakeTune | Spoolman `v0.27.1` | BoxTurtle 5-lane (2x WGB V3 — **Mode A** đang chạy sản xuất; **Mode B** AFC + Spoolman đang chờ đủ ống PTFE).
- **Hai nguồn chân lý (KHÔNG bao giờ mặc định giống nhau):**
  - **Máy in (`voron-local`, `~/printer_data/config/`):** Chân lý cho trạng thái runtime, hiệu chuẩn `SAVE_CONFIG`, CAN UUID thật và phiên bản đang chạy.
  - **Repository (`https://github.com/IDcrazy123/Stealthchanger`):** Chân lý cho mã nguồn phát triển (đã thay CAN UUID bằng `@VORON_CAN_*@`, tách `SAVE_CONFIG`), tài liệu, unit test và lịch sử thay đổi.

## 2. Phân tầng Tác vụ Thông minh & Tối ưu Suy luận Gemini (Adaptive Triage)

Trước mỗi yêu cầu, tự phân loại vào đúng **1 trong 3 tầng** và chỉ chạy quy trình tương ứng (tránh máy móc):

- **Tier 1 — Tra cứu / Giải thích / Chẩn đoán nhanh (`Read-Only Fast Path`):**
  - *Khi nào:* Hỏi thông số, giải thích code/macro, xem trạng thái máy hoặc đọc log mà không yêu cầu sửa đổi.
  - *Hành động:* Chỉ đọc đúng file liên quan (hoặc đọc [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) / truy vấn Moonraker & SSH **chỉ đọc** nếu hỏi giá trị live/`SAVE_CONFIG`). **Bỏ qua** `git status`, `validate_repo.py`, lập kế hoạch dài và **không** sửa `PROJECT_STATE.md`/`CHANGELOG.md`.
- **Tier 2 — Phát triển Offline / Kiểm thử / Tài liệu (`Offline Dev`):**
  - *Khi nào:* Viết/sửa `.cfg`, Python (`klippy_extras`, `scripts`, `tests`), patch hoặc tài liệu trong repo mà chưa chạm máy in thật.
  - *Hành động:* Gom đọc [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) + tài liệu miền + **Workspace Skill** tương ứng (Mục 4) + `git status -sb` trong **1 lượt tool song song**. Làm việc trên nhánh `feature/*`, `fix/*`, `docs/*` (không bao giờ ghi đè thay đổi chưa commit ngoài phạm vi của người dùng). Bắt buộc chạy PASS cả `validate_repo.py` và `unittest` trước khi báo cáo; kích hoạt skill `closing-session-handoff` khi chốt thay đổi.
- **Tier 3 — Can thiệp Rủi ro cao / Triển khai Pi / Phần cứng (`Production Gate`):**
  - *Khi nào:* Đụng logic chuyển động/nhiệt/cảm biến phức tạp, deploy lên `voron-local`, áp patch runtime, restart dịch vụ, hoặc gửi G-code phần cứng.
  - *Hành động:* Bắt buộc đọc skill `deploying-to-voron` (và `editing-klipper-macros` nếu sửa `.cfg`), đối chiếu SSH read-only giữa repo với `~/Stealthchanger` và `~/printer_data/config/`, lập kế hoạch + phương án rollback, chạy `VORON_DEPLOY_DRY_RUN=1` với `install.sh` trước, và **dừng chờ người vận hành phê duyệt tường minh** trước mọi thao tác ghi/restart/chuyển động.

### Nguyên tắc suy luận & thực thi hiệu quả (Tối ưu cho Gemini & `Orchestrator`)
1. **Tách pha đọc & pha ghi (Batching):** Mỗi lượt hội thoại gửi lại toàn bộ lịch sử — hãy gom mọi lệnh `read_file`/tra cứu độc lập vào **1 lượt song song** (Pha Recon cho Planner), rồi gom các chỉnh sửa và chạy chuỗi kiểm thử trong **1 lượt thực thi** (Pha Act & Verify cho Executor).
2. **Đủ dữ kiện thì làm luôn, thiếu dữ kiện trọng yếu thì hỏi 1 câu sắc bén:** Không đoán mò ý định khi có rủi ro kiến trúc/an toàn, nhưng không hỏi vặt những gì codebase và `docs/` đã trả lời.

## 3. Bản đồ Repository & Tài liệu theo Miền (Context Routing)

```text
Stealthchanger/
├── .agents/skills/           # Workspace Skills nạp theo ngữ cảnh (Progressive Disclosure)
├── config/                   # Cấu hình Klipper đã làm sạch (@VORON_CAN_*@, không SAVE_CONFIG)
│   ├── printer.cfg           # Entry point (thứ tự include nghiêm ngặt: mainsail → KTC → Printer-Setup → tool-crash → BoxTurtle/AFC)
│   ├── Printer-Setup/        # hardware, calibration-probe, fans-leds, input-shaper, nozzle-clean, prime-lines, print-macros, tool-crash, BoxTurtle/, AFC/, extras/
│   ├── toolchanger/          # toolchanger-config.cfg và tools/T0..T4.cfg
│   └── scripts/              # install.sh, update.sh, cleanup-voron.sh, render-identities.py, klippy_extras/, patches/
├── docs/                     # Bộ nhớ dự án 3 tầng (Hot / Warm / docs/archive/ — xem docs/INDEX.md)
├── manifests/                # dependencies.json (versions, 9 MCUs, path mapping)
├── tests/                    # validate_repo.py + bộ unittest / multicolor simulation (75+ tests)
└── backups/                  # [GITIGNORED] Sao lưu cục bộ nguyên bản có CAN UUID & SAVE_CONFIG
```

- **Đọc theo miền (chỉ nạp khi nhiệm vụ liên quan):**
  - Trạng thái & lỗi đang mở: [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md), [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md), [`ROADMAP.md`](ROADMAP.md).
  - Kiến trúc, phần cứng 9 MCU & ADR: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/HARDWARE.md`](docs/HARDWARE.md), [`docs/DECISIONS.md`](docs/DECISIONS.md).
  - Toolchanger & Macro vòng đời in: [`docs/TOOLCHANGER.md`](docs/TOOLCHANGER.md), [`docs/MACROS.md`](docs/MACROS.md), [`docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md`](docs/MULTICOLOR_MACRO_RISK_ASSESSMENT.md).
  - Hiệu chuẩn / Chẩn đoán / Triển khai: [`docs/CALIBRATION.md`](docs/CALIBRATION.md), [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md), [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).
  - BoxTurtle + AFC + Spoolman & KTC→BTC: [`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`](docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md), [`docs/MIGRATION_KTC_BTC.md`](docs/MIGRATION_KTC_BTC.md).
  - Mẫu Prompt & chọn Model Gemini tối ưu: [`docs/AI_AGENT_PROMPTS.md`](docs/AI_AGENT_PROMPTS.md).

## 4. Workspace Skills Chuyên biệt (`.agents/skills/` — Bắt buộc kích hoạt đúng việc)

| Skill (`.agents/skills/<name>/SKILL.md`) | Khi nào BẮT BUỘC đọc trước khi thực hiện |
|---|---|
| `editing-klipper-macros` | Tạo, sửa, review hoặc debug bất kỳ file `.cfg`, macro G-code/Jinja2, KTC hook, BoxTurtle hay AFC nào. |
| `deploying-to-voron` | Đối chiếu Pi vs Repo, chạy dry-run / `install.sh` / `update.sh`, áp patch runtime, restart dịch vụ hoặc rollback. |
| `closing-session-handoff` | Kết thúc phiên Tier 2 / Tier 3 có thay đổi file hoặc trạng thái máy, xoay vòng hot docs và viết báo cáo bàn giao. |

## 5. Quy tắc An toàn Cứng (Hard Safety Boundaries — Tuyệt đối không tự ý vi phạm)

AI Agent **TUYỆT ĐỐI KHÔNG ĐƯỢC TỰ Ý**:
1. Thay đổi pin MCU, `dir_pin`, `rotation_distance`, `gear_ratio`, dòng TMC, giới hạn hành trình (`position_min/max`), hoặc giới hạn `[printer]`.
2. Thay đổi tọa độ dock (`params_park_x/y/z`), `params_safe_y` (`120`), `params_close_y` (`30`), quỹ đạo `params_dropoff_path` / `params_pickup_path`, tool offset (`gcode_x/y/z_offset`), probe offset (`Cartographer x=0, y=35`), hoặc tọa độ `CLEAN_NOZZLE` / PF2 switch (`X81, Y-7`).
3. Thay đổi giới hạn nhiệt (`max_temp`, `verify_heater`), tắt cảm biến (`detection_pin`, `filament_switch_sensor`, `tool_crash`), hoặc bỏ qua cơ chế chống va chạm.
4. Sửa trực tiếp symlink trong `toolchanger/readonly-configs/` (thuộc `klipper-toolchanger-easy`), `mainsail.cfg`, hoặc dùng `scp`/`rsync --delete` ghi đè thẳng lên `~/printer_data/config/` (làm mất CAN UUID thật và `SAVE_CONFIG`).
5. Gửi lệnh di chuyển trục, gia nhiệt, đổi đầu, restart `klipper`/`moonraker`, flash firmware hoặc cập nhật dependency khi chưa có phê duyệt rõ ràng từ người vận hành.
6. Lưu mật khẩu, SSH key, API token, CAN UUID thật, khối `SAVE_CONFIG`, log hay database lên GitHub công khai.
7. Chỉnh sửa hoặc vá trực tiếp các tệp `.py` gốc tải từ dự án bên ngoài (`tool_crash.py`, `toolchanger.py`, `heaters.py`, `AFC*.py`, v.v.); chỉ chỉnh sửa mã macro `.cfg` thuộc repository (`install.sh` giữ nguyên tệp `.py` upstream).

> Nếu không xác định chắc chắn trạng thái an toàn của máy in, **DỪNG LẠI NGAY** và báo cáo người vận hành.

## 6. Quy ước Lập trình, Kiểm thử & Git

- **Ngôn ngữ & Nhãn độ tin cậy:** Tài liệu viết bằng tiếng Việt; tên biến/macro/file/commit và comment trong code/config ưu tiên tiếng Anh. Gắn rõ nhãn `VERIFIED`, `UNVERIFIED`, `ASSUMPTION`, `UNKNOWN`, `TODO`, `BLOCKED` (không ghi suy đoán như sự thật).
- **Chuẩn Macro Klipper cốt lõi (chi tiết xem skill `editing-klipper-macros`):**
  - Tên công khai `UPPER_SNAKE_CASE`, nội bộ `_UPPER_SNAKE_CASE`, **mọi `[gcode_macro]` phải có `description:`**.
  - **Soft-Reject:** Macro bảo trì/UI phải chặn trạng thái bận bằng `RESPOND TYPE=error` (không dùng `action_raise_error` khi đang in/pause vì sự kiện `gcode:command_error` làm KTC-Easy reset `toolchanger` về `uninitialized`).
  - **Jinja2 Render-Time:** Klipper render toàn bộ Jinja2 trước khi chạy dòng G-code đầu tiên — bắt buộc tách `_HELPER_MACRO` khi cần đọc trạng thái thực sau `T{n}`, `M109`, `G28`, `UNSELECT_TOOL`; dùng `namespace(...)` khi biến đổi giá trị qua vòng lặp; hỗ trợ tra cứu cảm biến sợi cho cả Mode A và Mode B.
- **Python (`klippy_extras`, `scripts`, `tests`):** PEP 8, tương thích Python 3.11+ (`klippy-env`), không để exception chưa bắt làm crash reactor Klipper.
- **Kiểm thử bắt buộc cho mọi thay đổi mã/cấu hình/tài liệu:**
  ```sh
  python tests/validate_repo.py
  python -m unittest discover -s tests -v
  ```
  *(Kiểm thử tĩnh/giả lập không thay thế nghiệm thu cơ khí, nhiệt và cảm biến trên máy thật).*
- **Git Rules:** Làm việc trên nhánh con (`feature/*`, `fix/*`, `docs/*`, `migration/*`); commit theo **Conventional Commits** (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `safety:`); chỉ stage đúng file thuộc phạm vi nhiệm vụ; **cấm** `git push --force`, xóa lịch sử Git hoặc merge code chưa PASS test vào `main`.

## 7. Kỷ luật Tài liệu 3 Tầng (`ADR-008`) & Bàn giao Phiên

Ngân sách kích thước kiểm soát tự động bởi `tests/validate_repo.py` nhằm giữ context khởi động nhẹ lâu dài:
- **Tầng Nóng (Hot — giới hạn cứng):** `AGENTS.md` (`≤ 180 dòng / 20 KB`), `docs/PROJECT_STATE.md` (`≤ 120 dòng / 16 KB`), `docs/KNOWN_ISSUES.md` (`≤ 120 dòng / 16 KB`), `CHANGELOG.md` (`≤ 160 dòng / 20 KB`).
- **Tầng Ấm (Warm — `docs/*.md`):** Cập nhật tại chỗ (in-place), không append nhật ký dài.
- **Tầng Lạnh (Cold — `docs/archive/`):** Xoay vòng mốc cũ sang `SESSION_LOG-YYYY-MM.md`, lỗi đã đóng sang `RESOLVED_ISSUES.md`, lịch sử cũ sang `CHANGELOG-YYYY-MM.md`.
- Khi hoàn tất phiên **có thay đổi** (Tier 2/3), kích hoạt skill `closing-session-handoff` để đồng bộ tài liệu và xuất báo cáo bàn giao chuẩn.
