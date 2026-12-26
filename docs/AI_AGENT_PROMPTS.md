# Sổ tay Prompt & Chiến lược Sử dụng Gemini AI Agent (`docs/AI_AGENT_PROMPTS.md`)

Tài liệu này cung cấp bộ **Prompt mở đầu thế hệ mới** và **chiến lược chọn Model / Thinking Level của Google Antigravity (Gemini 4)** được thiết kế riêng cho dự án **StealthChanger**.

---

## 1. Kiến trúc 3 Lớp: Vì sao không cần paste khung Prompt dài nữa?

Trước đây, mỗi phiên mới phải dán một đoạn prompt dài (*"Repository: ... Printer IP: ... Đọc AGENTS.md, PROJECT_STATE.md... Kiểm tra trạng thái Git... Cập nhật CHANGELOG..."*). Cách đó làm giảm hiệu quả suy luận của Gemini vì 3 lý do:
1. **Trùng lặp ngữ cảnh:** Antigravity đã **tự động nạp [`AGENTS.md`](../AGENTS.md) (`always_on`)** vào system prompt ở mọi lượt chat.
2. **Bó cứng quy trình một chiều:** Câu hỏi tra cứu 10 giây cũng bị ép chạy đủ quy trình kiểm tra Git, SSH máy in và sửa `CHANGELOG.md`.
3. **Thiếu sổ tay chuyên sâu đúng lúc:** Các bẫy kỹ thuật đặc thù (như KTC-Easy reset khi gặp `action_raise_error`, tra cứu cảm biến kép Mode A/B, phân biệt `install.sh` với `update.sh`) không nằm sẵn trong prompt.

### Hệ thống 3 lớp hiện tại hoạt động như thế nào?
- **Lớp 1 — [`AGENTS.md`](../AGENTS.md) (Tự nạp 100%, tự phân tầng `Tier 1` / `Tier 2` / `Tier 3`):** Tự nhận diện yêu cầu là *Tra cứu nhanh (`Tier 1`)*, *Code/Test offline (`Tier 2`)* hay *Can thiệp máy in/Deploy (`Tier 3`)* để chọn quy trình vừa khít, đồng thời gom lệnh đọc/sửa theo lô song song cho `Orchestrator`.
- **Lớp 2 — Workspace Skills (`.agents/skills/*/SKILL.md` — Nạp thông minh theo ngữ cảnh):**
  - `editing-klipper-macros`: Tự kích hoạt khi đụng `.cfg`, macro G-code/Jinja2, KTC, BoxTurtle, AFC.
  - `deploying-to-voron`: Tự kích hoạt khi đối chiếu Pi, chạy dry-run `install.sh`, áp patch hoặc rollback.
  - `closing-session-handoff`: Tự kích hoạt cuối phiên có thay đổi để kiểm soát ngân sách dòng (`ADR-008`) và xuất báo cáo bàn giao.
- **Lớp 3 — Prompt của Người vận hành (Gọn, hướng mục tiêu):** Bạn chỉ cần nêu **Mục tiêu / Triệu chứng + Phạm vi / Giới hạn riêng**, để dành không gian suy nghĩ (thinking budget) cho Gemini tự phân tích sâu.

---

## 2. Ma trận Chọn Model Gemini & Thinking Level Tối ưu

| Loại công việc trên StealthChanger | Model & Mức Thinking khuyên dùng | Slash Command kết hợp | Lý do tối ưu (Tốc độ / Suy luận / Quota) |
|---|---|---|---|
| **Phát triển tính năng, sửa bug macro/Python, viết test thường nhật (80% công việc)** | **`Orchestrator`** *(Planner: `Gemini Neon High` + Executor: `Gemini Helium High`)* | `/plan` (nếu đổi nhiều file) | `Neon` lập kế hoạch & soát lỗi kiến trúc, `Helium` sửa file và chạy 75+ unit test cực nhanh, tiết kiệm rất nhiều quota. |
| **Audit an toàn trước khi in thật, săn race condition đa màu, review patch AFC/Moonraker (`KI-012`, `KI-015`)** | **`Gemini Carbon (High)`** *(hoặc `Orchestrator` với Planner `Carbon High`)* | `/boost` | `Carbon` dành nhiều thinking token nhất mỗi lượt để tự phản biện giả thuyết, tìm góc khuất state machine (`PAUSE`/`RESUME`/`tool_crash`). |
| **Thiết kế kiến trúc mới, lập kế hoạch migration lớn (ví dụ KTC → BTC, Mode B toàn tuyến)** | **`Gemini Neon (High)`** hoặc **`Gemini Neon (Extra)`** | `/plan` hoặc `/grill-me` | Suy luận cấp frontier nhưng tốc độ phản hồi tương tác qua lại nhanh hơn `Carbon`. |
| **Hỏi đáp nhanh, sửa tài liệu, dọn log, chạy lệnh kiểm tra đã rõ bước** | **`Gemini Helium (Medium)`** hoặc **`Gemini Helium (High)`** | — | Phản hồi gần như tức thì, chi phí token thấp nhất, không lãng phí quota model lớn. |
| **Chạy bộ giả lập/kiểm toán dài hơi không muốn Agent dừng giữa chừng** | **`Orchestrator`** hoặc **`Gemini Neon (High)`** | `/goal` | Giữ Agent làm triệt để đến khi đạt toàn bộ tiêu chí PASS. |

> **Mẹo tiết kiệm Quota:** Khi một cuộc hội thoại kéo dài trên 15–20 lượt, gõ `/compact` để nén lịch sử hoặc mở hội thoại mới khi sang đầu việc khác (nhờ hệ thống tài liệu 3 tầng + `PROJECT_STATE.md`, Agent mới khôi phục ngữ cảnh chỉ trong 1 lượt đọc).

---

## 3. Bộ Khung Prompt Mẫu Linh Hoạt (Copy-Paste Dùng Ngay)

### Mẫu 1 — Khung Đa Năng Thế Hệ Mới *(Thay thế trực tiếp mẫu prompt dài cũ của bạn)*
Dùng khi bạn muốn một khung chuẩn cho mọi nhiệm vụ phát triển mà không làm cứng nhắc Agent:

```text
Nhiệm vụ: [MÔ TẢ MỤC TIÊU HOẶC VẤN ĐỀ CẦN GIẢI QUYẾT]

Phạm vi / Ràng buộc thêm (nếu có): [Ví dụ: chỉ làm offline trên nhánh mới, chưa đụng Mode B / chỉ sửa trong print-macros.cfg]
```
*(Chỉ cần 2–4 dòng này: `AGENTS.md` sẽ tự định tuyến Tier 1/2/3, tự đọc `PROJECT_STATE.md`, tự nạp đúng Skill trong `.agents/skills/`, tự chạy `validate_repo.py` + `unittest` và tự bàn giao cuối phiên nếu có sửa file).*

---

### Mẫu 2 — Tra cứu / Chẩn đoán Máy in Nhanh (`Tier 1 — Read-Only Fast Path`)
Dùng với `Gemini Helium` hoặc `Neon` khi cần kiểm tra nhanh mà **không** muốn Agent chạy kiểm thử repo hay sửa tài liệu:

```text
[Chỉ đọc - Tier 1] Kiểm tra trên voron-local (hoặc trong repo): [CÂU HỎI / TRIỆU CHỨNG, ví dụ: xem log 50 dòng cuối klippy.log và thống kê lỗi can0 hiện tại]. Trả lời ngắn gọn, không sửa file.
```

---

### Mẫu 3 — Phát triển / Sửa Macro G-code, AFC hoặc Python (`Tier 2 — Offline Dev`)
Dùng tốt nhất với **`Orchestrator`** (tự kích hoạt `editing-klipper-macros` và `closing-session-handoff`):

```text
Phát triển offline trên nhánh mới:
- Mục tiêu: [Ví dụ: Thêm kiểm tra nhiệt độ tối thiểu vào macro X / Sửa lỗi Y khi đổi đầu T0..T4]
- Yêu cầu: Giữ tương thích cả Mode A và Mode B, bổ sung test giả lập cho ca lỗi này, chạy PASS toàn bộ validate + unittest và báo cáo trước khi đụng tới Pi.
```

---

### Mẫu 4 — Kiểm toán An toàn / Săn Lỗi Ngầm (`Gemini Carbon High` hoặc `/boost`)
Dùng khi muốn Gemini suy nghĩ phản biện sâu nhất trước khi đưa code lên máy in thật:

```text
[Audit an toàn - Chỉ đọc & Phân tích] Đóng vai kỹ sư kiểm định độc lập, rà soát [TÊN FILE / LUỒNG MACRO, ví dụ: luồng PAUSE -> idle_timeout -> RESUME trong print-macros.cfg và tool-crash.cfg].
Tìm các kịch bản cạnh (edge cases) có thể gây va chạm cơ khí, kẹt trạng thái KTC uninitialized, hoặc sai nhiệt độ giữa T0..T4. Xếp hạng mức độ rủi ro (P0-P3) kèm bằng chứng dòng code cụ thể; chưa sửa code khi tôi chưa chốt phương án.
```

---

### Mẫu 5 — Đối chiếu Dry-Run & Triển khai lên `voron-local` (`Tier 3 — Production Gate`)
Dùng khi code đã PASS test offline và bạn muốn chuẩn bị đưa lên máy in an toàn (tự kích hoạt `deploying-to-voron`):

```text
Chuẩn bị triển khai nhánh/commit [TÊN NHÁNH HOẶC main] lên voron-local:
1. Kiểm tra chỉ đọc trạng thái máy rảnh, đối chiếu diff giữa repo với ~/Stealthchanger và ~/printer_data/config/ trên Pi.
2. Chạy dry-run bằng install.sh (VORON_DEPLOY_DRY_RUN=1) và báo cáo chi tiết file đổi + phương án rollback.
Dừng lại chờ tôi phê duyệt rồi mới ghi thật hoặc restart Klipper.
```

---

### Mẫu 6 — Nghiệm thu Phần cứng Có Giám sát (`Attended Hardware Verification`)
Dùng khi bạn đang đứng cạnh máy in để đóng các mục chờ nghiệm thu như `KI-009` (`PAUSE`/`RESUME`), Z offset mới, hoặc commissioning Mode B (`KI-007`):

```text
Tôi đang trực tiếp giám sát trước máy in (máy đang rảnh và an toàn).
Hãy lập checklist từng bước ngắn gọn để nghiệm thu thực tế [HẠNG MỤC, ví dụ: KI-009 PAUSE/RESUME trên Mode A], nêu rõ ở mỗi bước: lệnh tôi cần bấm trên Mainsail, dấu hiệu PASS/FAIL cần quan sát, và lệnh dừng khẩn cấp/phục hồi nếu lệch kỳ vọng. Không tự gửi lệnh G-code chuyển động hay gia nhiệt qua SSH.
```

---

## 4. Ba Nguyên tắc Viết Yêu cầu Để Gemini Suy nghĩ Tốt Nhất

1. **Giao "Bài toán & Ranh giới", đừng giao "Từng bước gõ lệnh":**
   - *Kém hiệu quả:* "Mở file `print-macros.cfg`, tìm dòng 400, thêm biến X, rồi chạy `validate_repo.py`." (Làm Planner tắt tư duy tổng thể, dễ sót tương tác với `tool-crash.cfg` hoặc `AFC`).
   - *Hiệu quả cao:* "Khi đang `PAUSE` quá 30 phút làm `idle_timeout` tắt hotend, tôi muốn lúc bấm `RESUME` máy tự hâm lại đúng các đầu in đang dùng rồi mới nhả pause. Kiểm tra xem luồng hiện tại đã phủ hết mọi nhánh chưa."
2. **Nêu rõ chế độ bạn muốn ngay từ đầu nếu chỉ muốn bàn phương án:**
   - Thêm cụm **"Phân tích & đề xuất phương án trước, chưa sửa file"** (hoặc gõ `/plan`) khi bài toán có nhiều hướng thiết kế.
   - Ngược lại, khi yêu cầu đã rõ, cứ nói **"Triển khai luôn trên nhánh mới"** — Agent sẽ tự chạy trọn vòng từ sửa code → viết test → kiểm thử → bàn giao.
3. **Tận dụng bằng chứng thực tế (Log / Giả lập):**
   - Khi gặp lỗi trên máy in, chỉ cần nhắn *"Đọc 100 dòng cuối `klippy.log` trên `voron-local` quanh thời điểm vừa rồi và tìm nguyên nhân gốc"* — Gemini đọc trực tiếp log gốc qua SSH read-only sẽ chuẩn xác hơn nhiều so với mô tả lại bằng lời.
