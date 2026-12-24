# Thiết kế Tích hợp BoxTurtle (2x WGB V3) + AFC + Spoolman (`docs/BOXTURTLE_AFC_SPOOLMAN_DESIGN.md`)

## 23/12/2026 — KI-012 sau sửa local

**VERIFIED offline. BLOCKED phần cứng.** Đọc [quy trình KI-012](DEPLOYMENT.md#ki-012) trước mọi thay đổi Mode B. Mốc 20:26 bên dưới là hành vi upstream chưa vá, không phải kết quả sau sửa.

- PAUSE bình thường lưu PAUSE_STATE qua PAUSE_BASE trước park. Mất nhận diện, chưa home, recovery hoặc KTC chưa ready đi qua _TOOL_CRASH_SAFE_PAUSE. AFC đang đổi tool cũng chuyển yêu cầu pause sang nhánh xử lý crash. Không dùng AFC z-hop riêng.
- RESUME và AFC_RESUME cùng qua handler. Chặn AFC bận hoặc đổi tool, kiểm tra tool gốc, homing và recovery trước INITIALIZE_TOOLCHANGER. Kiểm tra lại sau khởi tạo và sau khi chờ nhiệt. Từ chối mềm không dẫn đến AFC restore hay reset_failure. Đợi thành công mới bỏ idle_state của Mode B. Khi không rõ trạng thái, giữ pause và kiểm tra cơ khí, không cưỡng bức tiếp tục.
- Thử nghiệm gốc và sau vá dùng cùng mã nguồn AFC đã kiểm SHA-256. Các API chuyển động là mock. Mô phỏng RESUME_BASE bằng thay đổi trạng thái pause, không thực thi Klippy/MCU. Chưa chứng minh vị trí XYZ, thời gian thực, sức căng sợi hay hành vi tự động của các callback khác.
- Nghiệm thu sau khi được duyệt phải kiểm tra thứ tự lưu → park → xác minh → phục hồi một lần. Bao gồm pause thường, lặp pause/resume, runout, sai tool, EBB trống, nhiệt độ không đủ, mất sợi khi chờ nhiệt, crash và thao tác đổi tool dở dang. Không cố tạo va chạm. Khi từ chối phải không có restore hoặc extrude, cờ lỗi và bộ đếm không đổi. Nếu kết quả khác dự kiến, dừng và quay về Mode A theo quy trình rollback.

## 23/12/2026, 20:26–20:29 +07 — Đánh giá khi in

**Mode A, VERIFIED chỉ đọc.** 31 mẫu từ 20:26:33 đến 20:28:11, tiến độ virtual_sdcard 39,29% → 47,73%, print_stats.filament_used tăng 179,51 mm. Cả 31 mẫu đều printing, KTC ready, tool_number và detected_tool_number bằng 4, extruder4, không pause hay recovery. Cả năm sensor enabled, T0/T2/T4 có sợi, T1/T3 trống. Không có object AFC. 0 cảnh báo cấu hình. can0 không lỗi/drop ở hai đầu khảo sát. Bộ đếm 404 spool_id vẫn 31.276. Không suy rộng thành nghiệm thu đổi tool, runout, kẹt sợi hoặc độ ổn định toàn job.

**KI-012, BLOCKED Mode B ngay cả khi đã lắp đủ PTFE.** Thí nghiệm offline dùng riêng thân hàm cmd_AFC_RESUME từ AFC_error.py tại 790e74d. Thay đối tượng máy bằng mock, is_paused=True xuyên suốt, homed=True, position_saved=True, error_state=True, Z hiện tại và Z lưu bằng 10, z_hop=5. Thay run_script bằng render _RESUME_FINALIZE với T4 và sensor extruder4_tool_start. Không thực thi G-code. Mô phỏng bước cuối riêng, không mô phỏng toàn bộ Klippy hay M109.

| Điều kiện giả lập | Kết quả Jinja | Thứ tự yêu cầu của AFC trên mock |
|---|---|---|
| T4 nhưng nhận diện T3 | Từ chối | Nâng Z → từ chối → xóa lỗi → khôi phục |
| EBB4 báo trống | Từ chối | Nâng Z → từ chối → xóa lỗi → khôi phục |
| can_extrude=False | Từ chối | Nâng Z → từ chối → xóa lỗi → khôi phục |

Các ca trên là thí nghiệm riêng, không tính trong 19 unittest. Cần giải quyết cả hai phía trước khi nghiệm thu B. Trước chuyển động kiểm tra tool thực, trạng thái crash/recovery và điều kiện an toàn. Sau khi macro con trả về phải xác nhận đã thoát pause thành công trước khi xóa lỗi hoặc khôi phục vị trí. Khi từ chối phải giữ pause và dữ liệu phục hồi. Kiểm tra riêng đường PAUSE khi mất tool, trường hợp mất sợi trong lúc chờ nhiệt và resume hợp lệ không khôi phục hai lần. Không tự sửa symlink hoặc cập nhật dependency trên Pi.

**KI-013, local.** Xem tests/test_afc.py. Khi thử B có giám sát cần kiểm tra idle_timeout và KTC tại thời điểm afc_welcome sau 3 giây. Nếu PREP bị chặn thì không bắt đầu in. Không đánh đồng prep_returned với toàn bộ lane đạt.

## Tổng duyệt 23/12 lúc 20:03 +07

Mode A đang chạy. Hai file B từ 749c1f1 đã có trên đĩa và chưa được Klipper nạp. PTFE chưa đủ theo xác nhận của người vận hành. Các kết quả commissioning trước đây chỉ áp dụng phần đã thử. Chưa xác nhận lại đường sợi nào từ đầu đến cuối.

**Cập nhật 20:10 +07** — [KI-010 và KI-011](KNOWN_ISSUES.md) đã xử lý. Giữ voron-spool.service inactive/disabled, spoolman.service active/enabled. Khi được duyệt chuyển B, xác nhận AFC là nguồn chọn cuộn duy nhất. Đối chiếu /server/spoolman/spool_id với spool_id của lane và lượng tiêu hao thực tế.

## 2026-12-23 — Profile B trên nhánh local

**VERIFIED bằng đọc mã AFC 790e74d và render offline. UNVERIFIED trên phần cứng.** Pi 4e74ba9 dùng A, standby. GitHub HEAD trùng Pi. Các file AFC trên Pi khớp checkout Pi. wgb5.cfg chỉ khác hai giá trị nhận dạng đã render. Không có thay đổi Pi. Nội dung sau thay thế các mô tả cũ về cấu hình B trên nhánh local.

- AFC_prep.py truyền enable vào AFC_BoxTurtle.system_Test. Giá trị False bỏ cặp dịch chuyển +5/-5 mm trong _move_lane và vẫn đọc trạng thái. PREP sau 3 giây chỉ chạy khi rảnh, không pause/recovery. **Không coi PREP là chế độ không chuyển động.** AFC_lane.prep_callback có thể gọi prep_load khi cắm sợi sau PREP dù load_to_hub=False. Không cắm thử trước khi được duyệt.
- BT_AFC_STATUS báo PREP_returned, trạng thái AFC, active lane, tool KTC, prep/load, EBB, liên kết lane, spool ID và buffer. PREP_returned=1 chỉ báo lệnh khởi động đã trả về. AFC có thể trả về sớm hoặc báo lỗi từng lane. Phải đọc log PREP, kiểm tra cả năm lane và đối chiếu thực tế. Nếu startup bị bỏ qua, giữ máy dừng, tìm nguyên nhân. PREP thủ công không đặt cờ này. Không ép cờ.
- PRINT_START Mode B bị chặn khi chưa qua bước gọi PREP hoặc AFC lỗi/bận. Nút vật lý chỉ yêu cầu LANE_UNLOAD nếu máy rảnh, không recovery, AFC Idle, lane Loaded có prep/load, đúng extruder/buffer, tool trống ở cả EBB và AFC, không liên kết lane đã nạp. Không bảo vệ lệnh AFC nhập trực tiếp hay callback cắm sợi. Không dùng nút để rút sợi từ hotend.
- enable_runout_in_bypass=True áp dụng nhánh không có lane loaded khi AFC nhận diện tool trên shuttle, đang in, không toolchange/error. Giữ unload_on_runout=False. Cần kiểm chứng AFC nhận đúng tool và pause đúng một lần. Không dùng hai handler EBB song song.
- tests/test_afc.py dùng trạng thái giả lập. Jinja2 2.11.3 thử trong thư mục tạm Windows với MarkupSafe 2.0.1, Pi dùng 1.1.1. Không coi là chạy Klippy thật.

### Phiếu nghiệm thu cần phê duyệt

Ghi kết quả từng hàng sau khi kiểm tra, không sao chép log hoặc ID cuộn thật lên Git. Mọi ô chưa đo đều UNKNOWN. Dừng ở sai lệch đầu tiên. Tách bước thử feeder khỏi bước gia nhiệt và chuyển tool.

| Cặp | PTFE / dist_hub đo | prep/load và EBB | Buffer / cấp / thu | Runout active / dock / bypass | Spool và tiêu hao |
|---|---|---|---|---|---|
| L0/T0 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| L1/T1 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| L2/T2 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| L3/T3 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| L4/T4 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Dùng trình tự nghiệm thu và rollback bên dưới. Trước deploy phải đối chiếu lại Pi, backup và dry-run theo DEPLOYMENT.md. Nếu rollback riêng thay đổi 23/12 ở local, revert commit AFC để giữ bản sửa KI-009.

## Đánh giá 2026-12-22 20:56 +07 (ưu tiên hơn thiết kế cũ)

**VERIFIED** qua SSH và Moonraker chỉ đọc. Pi và GitHub cùng 4e74ba9. Các file AFC cfg, legacy và print-macros trên Pi khớp checkout Pi bằng cmp, include Mode A khớp. Klipper 9ef7a5b01, KTC e881fe4, Moonraker 73e8d79, AFC 790e74d. Khi in bằng extruder4, cả năm sensor enabled, T0/T2/T4 báo có sợi, T1/T3 báo trống. Đây là ảnh chụp trạng thái, chưa kiểm chứng cực tính hay vị trí cơ khí.

- Mỗi EBB chỉ dùng một chủ xử lý sự kiện. T0/T2/T3 PB8, T1/T4 PB9, cùng pull-up ở hai mode. A dùng filament_sensor_Tn độc lập WGB. B dùng pin_tool_start tạo extruder_tool_start hoặc extruder1..4_tool_start (AFC_extruder.py và AFC_utils.add_filament_switch). Giữ đúng laneN → extruderN → tool TN, T0 dùng extruder. Không nạp đồng thời hai bộ. WGB prep/load và buffer không chứng minh sợi đã tới tool. Công tắc EBB cũng không đo chuyển động sợi.
- AFC_lane.handle_toolhead_runout kiểm tra trạng thái in và on_shuttle(). Nếu upstream còn sợi, có thể báo đứt/kẹt và pause AFC. Không mặc định có debounce và park giống legacy. AFC_extruder._handle_toolhead_sensor_runout khi không có lane đã nạp cần enable_runout_in_bypass, mặc định False. Vì vậy không dựa vào Mode B để in cấp tay. Kiểm tra vị trí switch trước bánh răng theo giả định tool_start.
- AFC.cfg tự PREP sau 3 giây. Nút Mode B có thể gọi LANE_UNLOAD khi prep hoặc load bật. Không chuyển mode để xem thử khi đường sợi chưa hoàn thiện. dist_hub 900 mm là giá trị cần đo lại.
- Spoolman API 0.27.1 hoạt động, Moonraker comment [spoolman]. Không có ghi tiêu hao qua kết nối này trong Mode A. AFC_functions.handle_activate_extruder xóa cuộn active trước khi chọn theo lane đã nạp. Moonraker components/spoolman.py dùng một active ID. UNKNOWN nếu đổi tool qua KTC có luôn cập nhật đúng lúc. Có nguy cơ bỏ sót hoặc ghi sai cuộn. AFC mặc định ignore_spoolman_material_temps=False, cần đối chiếu nhiệt độ vật liệu trước khi dùng dữ liệu cuộn.

### Nghiệm thu còn thiếu (UNVERIFIED, cần phê duyệt riêng)

1. Sau job, ưu tiên sửa KI-009 riêng ở A. Theo DEPLOYMENT.md, dry-run, backup, đối chiếu diff trước ghi. Kiểm tra pause/resume hợp lệ, mất sợi trong khi chờ nhiệt và sai tool. Không bypass kiểm tra.
2. Trước B, xác nhận PTFE, vị trí switch, chiều và khoảng cách từng lane. Thử có giám sát một lane trước. Đối chiếu prep/load, buffer và EBB khi nạp/rút. Kiểm tra tool đậu không pause, tool active hết sợi pause đúng một lần, đường sợi đứt sau WGB và trường hợp không có lane. Dừng nếu trạng thái không khớp.
3. Khi được duyệt bật tích hợp, dùng hai ID khác nhau, đối chiếu /server/spoolman/status với tool và lane khi đổi T0 → T1 → T0, tháo tool, pause/resume, mất kết nối. So lượng trừ từng cuộn trước/sau với chiều dài đùn đã biết. Mở rộng đủ năm lane sau khi đạt.
4. Rollback theo DEPLOYMENT.md từ backup đồng bộ printer.cfg, macro, moonraker.conf và trạng thái AFC.var tương ứng. Xác nhận Mode A duy nhất, không tự restart.

Kiểm thử offline bằng python -m unittest discover -s tests (cần Jinja2). Test render đoạn kiểm tra nhiệt độ/sợi PRINT_START và hai helper RESUME, không mô phỏng sự kiện AFC hay cơ khí.

## Thiết kế lịch sử (các bước cài đặt và TODO bên dưới có thể đã lỗi thời)

---

## 1. Mục tiêu & Hiện trạng đã xác minh (`VERIFIED` 2026-12-22)

- **Mục tiêu:** Biến hệ thống **BoxTurtle 5-lane trên 2 bo WGB V3 (`wgb1`, `wgb2`)** thành hệ thống cấp/thu sợi tự động hoàn chỉnh thông qua **AFC (`AFCProject/AFC-Klipper-Add-On`)** và đồng bộ kho cuộn sợi **Spoolman** cho cả 5 toolhead `T0`–`T4` của **StealthChanger (KTC-Easy)**.
- **Hiện trạng phần cứng & phần mềm đã sẵn sàng (`VERIFIED`):**
  - 2 bo CAN `wgb1` & `wgb2` (`stm32f446xx`, FW `v0.14.0-17-g9ef7a5b01`) đã kết nối ổn định trên `can0` (`1 Mbps`).
  - 5 bộ feeder BMG (`bt0..bt4`, TMC2209 `0.30 A`, đã hiệu chuẩn `rotation_distance`: `23.175` / `22.95`), 5 motor N20 respooler (`RWD/FWD/DCEN`), 20 công tắc (`PREP`, `LOAD`, `ADV`, `TRL`), 5 nút bấm (`WGB_BTN_0..4`), chuỗi 5 LED (`wgb_led`), quạt `wgb_fan`.
  - 5 cảm biến đầu vào toolhead trên EBB36 (`EBB0/2/3:PB8`, `EBB1/4:PB9`).
  - **Spoolman `v0.27.1` (`ff8efd5`)** đang chạy thực tế tại `http://127.0.0.1:7912` (SQLite tại `/home/voron/.local/share/spoolman`) và đang comment `[spoolman]` trong `moonraker.conf`.
  - Hiện tại `Printer-Setup/BoxTurtle/bt-controls.cfg` chỉ đọc trạng thái, hiển thị LED và preview nút bấm (`no motion`).

---

## 2. Kiến trúc tổng thể: Direct-to-Toolhead (1-to-1, Không dùng Hub chung)

Khác với máy in 1 đầu phun dùng MMU (4 lane chập vào 1 hub/splitter), StealthChanger 5 đầu phun vận hành theo mô hình **5 lane độc lập đi thẳng tới 5 extruder (`hub: direct`)**:

```mermaid
flowchart LR
    subgraph BT["BoxTurtle (2x WGB V3 CAN)"]
        L0["Lane L0 (wgb1)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L1["Lane L1 (wgb1)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L2["Lane L2 (wgb1)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L3["Lane L3 (wgb2)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
        L4["Lane L4 (wgb2)\nPREP/LOAD + BMG + N20 + Buffer ADV/TRL"]
    end

    subgraph TH["StealthChanger (KTC-Easy)"]
        T0["T0 / extruder (EBB0:PB8)"]
        T1["T1 / extruder1 (EBB1:PB9)"]
        T2["T2 / extruder2 (EBB2:PB8)"]
        T3["T3 / extruder3 (EBB3:PB8)"]
        T4["T4 / extruder4 (EBB4:PB9)"]
    end

    L0 -->|"hub: direct"| T0
    L1 -->|"hub: direct"| T1
    L2 -->|"hub: direct"| T2
    L3 -->|"hub: direct"| T3
    L4 -->|"hub: direct"| T4

    AFC["AFC-Klipper-Add-On\n(Load/Unload/Buffer Sync/Respooler/LED)"] <--> BT
    AFC <-->|"Active Tool & Extruder Sync"| TH
    AFC <-->|"Moonraker [spoolman]\nhttp://127.0.0.1:7912"| SP["Spoolman v0.27.1"]
```

### Phân định quyền sở hữu (Ownership Boundary)
| Thành phần | Sở hữu | Tuyệt đối KHÔNG làm |
|---|---|---|
| **KTC-Easy (`klipper-toolchanger-easy`)** | Vật lý `T0..T4`, tọa độ dock, pickup/dropoff, `gcode_x/y/z_offset`, `tool_crash` | Không điều khiển feeder/respooler trên `wgb1`/`wgb2` |
| **AFC (`AFC-Klipper-Add-On`)** | 5 feeder `AFC_stepper`, 5 buffer `AFC_buffer`, 5 N20 respooler, `PREP/LOAD` switch, `wgb_led`, load/unload/eject, đồng bộ buffer khi in, đồng bộ Spoolman | **Không ghi đè macro `T0..T4` của KTC-Easy**; không di chuyển XYZ; không đẩy/kéo sợi khi KTC đang dock/undock |
| **Spoolman (`v0.27.1`)** | Kho cuộn sợi (ID, loại nhựa, màu, nhiệt độ, khối lượng còn lại) | Không điều khiển phần cứng trực tiếp |

---

## 3. Bảng ánh xạ phần cứng 5 Lane → AFC (`VERIFIED` từ `wgb5.cfg` & `T0..T4.cfg`)

| Lane | Tool / Extruder | Board | `AFC_stepper` (STEP/DIR/EN/UART) | `rot_dist` | N20 (`rwd/fwd/enb`) | `prep` / `load` | `AFC_buffer` (`adv` / `trl`) | `pin_tool_start` (EBB) | Nút nhấn (`wgb2`) | LED (`wgb_led`) |
|---|---|---|---|---|---|---|---|---|---|---|
| `L0` | `T0` / `extruder` | `wgb1` | `L0_STEP/DIR/!EN/UART` | `23.175` | `L0_RWD/FWD/DCEN` | `^wgb1:PA1` / `^wgb1:PA4` | `^wgb1:PA7` / `^wgb1:PC4` | `^EBB0:PB8` | `^!wgb2:PC5` | Pixel 1 |
| `L1` | `T1` / `extruder1` | `wgb1` | `L1_STEP/DIR/!EN/UART` | `23.175` | `L1_RWD/FWD/DCEN` | `^wgb1:PA2` / `^wgb1:PA5` | `^wgb1:PC5` / `^wgb1:PB0` | `^EBB1:PB9` ⚠️ | `^!wgb2:PB0` | Pixel 2 |
| `L2` | `T2` / `extruder2` | `wgb1` | `L2_STEP/DIR/!EN/UART` | `22.95` | `L2_RWD/FWD/DCEN` | `^wgb1:PA3` / `^wgb1:PA6` | `^wgb1:PB1` / `^wgb1:PE7` | `^EBB2:PB8` | `^!wgb2:PB1` | Pixel 3 |
| `L3` | `T3` / `extruder3` | `wgb2` | `L3_STEP/DIR/!EN/UART` *(STP2)* | `23.175` | `L3_RWD/FWD/DCEN` | `^wgb2:PA1` / `^wgb2:PA3` | `^wgb2:PA5` / `^wgb2:PA6` | `^EBB3:PB8` | `^!wgb2:PE7` | Pixel 4 |
| `L4` | `T4` / `extruder4` | `wgb2` | `L4_STEP/DIR/!EN/UART` *(STP1)* | `22.95` | `L4_RWD/FWD/DCEN` | `^wgb2:PA2` / `^wgb2:PA4` | `^wgb2:PA7` / `^wgb2:PC4` | `^EBB4:PB9` ⚠️ | `^!wgb2:PB4` | Pixel 5 |

> **Lưu ý phần cứng (`VERIFIED`):**
> - Trên `wgb2`, `STP1` và `STP2` bị chéo chân — phải giữ nguyên `[board_pins wgb2]` từ `wgb5.cfg`.
> - `T1` và `T4` nối filament switch ở `PB9` (khác `PB8` của `T0/T2/T3`).
> - Tất cả switch `PREP/LOAD/ADV/TRL` đều dùng pull-up `^`; cần kiểm tra cực tính thực tế (`PRESSED` vs `RELEASED`) khi chuyển sang AFC (`TODO` kiểm chứng trong Phase B).

---

## 4. Phân tích 5 điểm xung đột kỹ thuật & Giải pháp thiết kế

### Xung đột 1 — Trùng lặp quyền sở hữu Pin trong Klipper (`CRITICAL`)
- **Vấn đề:** Klipper báo lỗi khởi động nếu 2 section khai báo cùng một pin MCU. Hiện tại:
  - `wgb5.cfg` & `bt-controls.cfg` đang giữ toàn bộ pin `PREP/LOAD/ADV/TRL`, `manual_stepper bt0..bt4`, `output_pin bt*_rwd/fwd`, `pwm_tool bt*_en`.
  - `T0..T4.cfg` đang giữ `[filament_switch_sensor filament_sensor_T0..T4]` trên `EBB0..4:PB8/PB9`, và `print-macros.cfg` (`PRINT_START`, `RESUME`, `_FILAMENT_RUNOUT_HANDLE`) đọc trực tiếp `printer["filament_switch_sensor filament_sensor_T" ~ tn].filament_detected`.
- **Giải pháp:**
  1. Khi chuyển sang AFC, **thay thế** `bt-controls.cfg` bằng cấu hình AFC riêng (giữ `wgb5.cfg` làm nơi khai báo `[mcu wgb1]`, `[mcu wgb2]`, `[board_pins]`, `wgb_fan`, `WGB_BTN_0..4`).
  2. Chuyển quyền đọc `EBB0..4:PB8/PB9` sang `[AFC_extruder extruder..extruder4]` (`pin_tool_start: ^EBBx:PB8/PB9`) — AFC tự đăng ký filament sensor tương ứng (`TODO`: xác minh tên object Klipper mà AFC tạo ra để giữ tương thích hoặc cập nhật helper kiểm tra sợi trong `print-macros.cfg`).
  3. Giữ nguyên luật lọc nhiễu và **chỉ pause khi active tool đang in hết sợi** (không bao giờ pause vì tool đang đậu trên dock).

### Xung đột 2 — Va chạm lệnh `T0`..`T4` giữa AFC và KTC-Easy (`CRITICAL`)
- **Vấn đề:** Mặc định AFC có thể tạo macro `T0..T4` (dành cho MMU 1 đầu in) làm ghi đè `T0..T4 -> SELECT_TOOL` của KTC-Easy.
- **Giải pháp (`VERIFIED` từ upstream `AFC_Toolchanger.py` & `AFC_extruder.py`):**
  - `AFC-Klipper-Add-On` đã có module native **`[AFC_Toolchanger StealthChanger]`** (`extras/AFC_Toolchanger.py`) gọi trực tiếp `SELECT_TOOL T=<n>` và `UNSELECT_TOOL` của KTC-Easy, đồng thời tự gọi `self.afc.spool.set_active_spool('')` khi unselect!
  - Tắt toàn bộ macro MMU 1 đầu phun trong `AFC.cfg` (`tool_cut: False`, `park: False`, `poop: False`, `kick: False`, `wipe: False`, `form_tip: False`) để giữ nguyên quy trình `CLEAN_NOZZLE` và `PRIME_LINES` của dự án.
  - `[AFC_extruder extruder..extruder4]` liên kết qua `toolchanger_unit: StealthChanger`, `tool: T0..T4`, và tự tạo `filament_switch_sensor extruder_tool_start` từ `pin_tool_start: ^EBBx:PB8/PB9`.
  - Xem bộ cấu hình mẫu Phase B đã soạn sẵn tại [`../examples/afc-phase-b-l0/`](../examples/afc-phase-b-l0/README.md).

### Xung đột 3 — Đồng bộ `SYNC_EXTRUDER_MOTION` khi đổi đầu in (`HIGH`)
- **Vấn đề:** Nếu `AFC_stepper` vẫn đang sync với `extruder` trong lúc KTC-Easy chạy `dropoff_gcode` / `pickup_gcode`, mọi chuyển động hoặc retract có thể kéo/đẩy sợi bất ngờ gây kẹt ống PTFE hoặc rơi đầu in.
- **Giải pháp:**
  - Trước khi đổi đầu (`before_change_gcode`): tạm ngắt buffer sync của tool cũ (nếu đang chạy) và đảm bảo không có lệnh feed/respool nào đang chờ.
  - Sau khi đổi đầu (`after_change_gcode`): kích hoạt buffer sync cho đúng lane của tool mới (`Tn ↔ Ln`) và chỉ bật khi `_PRINT_STATE.state == "printing"` (hoặc khi người vận hành yêu cầu load/extrude).

### Xung đột 4 — `gcode:command_error` làm KTC-Easy reset `uninitialized` (`HIGH`)
- **Vấn đề:** Như đã ghi nhận tại `ADR-005`, bất kỳ `CommandError` nào trong lúc đang in sẽ làm KTC-Easy đặt `toolchanger.status = "uninitialized"`.
- **Giải pháp:**
  - Nút bấm vật lý `WGB_BTN_0..4` tiếp tục giữ nguyên hàng rào bảo vệ trạng thái (`_PRINT_STATE == "idle"`, không `_TOOL_RECOVERY`, không dryer/benchmark) và **soft-reject** (`RESPOND TYPE=error`) khi máy đang bận.
  - Tách biệt rõ lỗi buffer/runout khỏi lỗi `tool_crash`: khi runout thật xảy ra ở active tool, gọi `_FILAMENT_RUNOUT_PAUSE` (park `Y120`), không kích hoạt `_TOOL_RECOVERY`.

### Xung đột 5 — N20 Respooler Software PWM trên WGB V3 (`MEDIUM`)
- **Vấn đề:** Bo WGB V3 dùng software PWM (`hardware_pwm: False`, `cycle_time: 0.005`, `maximum_mcu_duration: 0.8`) trên chân `DCEN` (`bt*_en`), và tuyệt đối không được kích cả `RWD` và `FWD` cùng lúc.
- **Giải pháp (`VERIFIED` từ `kashine6/WGB-Board-For-BoxTurtle-MMU/README.md` mục 5.1):**
  - Tài liệu chính thức WGB V3 xác nhận chân `EN` của N20 **không hỗ trợ Hardware PWM** — bắt buộc đặt **`hardware_pwm: False`** trong mọi section `[AFC_stepper lane0..lane4]`.
  - Bắt buộc test 1 lane (`L0`) với tốc độ thấp (`rwd_speed_multiplier: 0.5`, `fwd_speed_multiplier: 0.5`) trước khi mở sang 5 lane.

---

## 5. Thiết kế tích hợp Spoolman (`v0.27.1`)

- **VERIFIED 24/12 Mode A** — Spoolman 0.27.1 chạy độc lập. Moonraker comment `[spoolman]`, bridge voron-spool.service inactive/disabled, AFC chưa nạp.
- **Mục tiêu Mode B** — Gán từng lane một ID hợp lệ. AFC là nguồn duy nhất chọn cuộn qua spoolman_set_active_spool. Không thêm hook KTC ghi song song. Khi không có lane hoặc thiếu ID, yêu cầu xóa cuộn active. Kiểm tra nhận diện lane trước khi dùng màu hoặc nhiệt độ vật liệu.

### KI-014

Chạy lại bằng cách tải 5 file theo bước Simulate trong `.github/workflows/ci.yml` vào cùng thư mục rồi chạy `python tests/check_print_scenarios.py <thư-mục> -v`. Script kiểm SHA-256, áp và đảo patch trong thư mục tạm, chạy các phương thức upstream trích bằng AST. Mock KTC, I/O, trạng thái đang in, callback pause, database và HTTP. Không cần Pi.

| Phạm vi | Kết quả mô phỏng |
|---|---|
| 11 trạng thái lane × 32 tổ hợp đang in, đổi tool, trên shuttle, prep, load | Với direct và tool_start bật, chỉ Loaded/Tooled trên shuttle khi in ngoài toolchange đi vào xử lý. Prep và load còn sợi dẫn tới báo nghi kẹt hoặc đứt, còn lại gọi nhánh pause runout. |
| Bypass 5 tool × 5 cảm biến × 16 tổ hợp | Khi bật runout, chỉ mất sợi ở tool đang gắn lúc in ngoài toolchange và chưa lỗi mới gọi AFC_error. |
| 25 cặp tool, bỏ chọn, ID lỗi, retract | Kiểm ID và chiều dài theo từng cuộn khi sự kiện đúng thứ tự. Xem KI-014 và KI-015. |
| Mất WebSocket, nối lại, 200, 503, 404 | Moonraker giữ hàng đợi trong RAM khi offline, thử lại sau 503, bỏ báo cáo 404 và chỉ xóa active nếu trùng ID. 404 ở đây là endpoint use của cuộn, khác KI-010. |

**Giới hạn** — Không tái tạo toàn bộ Klipper reactor, cảm biến rung, ma sát PTFE, thứ tự callback thật, mất điện hay tác động vật lý của PAUSE/RESUME. Hai test về lỗi RPC và thứ tự sự kiện đạt khi tái hiện được sai lệch KI-015. Không dùng kết quả này để duyệt Mode B.

**Triển khai và rollback** — Patch `config/scripts/patches/afc-spool-activation.patch` độc lập KI-012, không tự cài. Chỉ sau phê duyệt và preflight theo [DEPLOYMENT](DEPLOYMENT.md), backup extras/AFC_functions.py và extras/AFC_spool.py trên AFC 790e74d, kiểm tra git apply --check trước khi áp. Nếu rollback, kiểm git apply -R --check rồi đảo riêng patch hoặc phục hồi đúng hai file đã backup. Không ghi đè patch AFC_error.py. Restart cần phê duyệt riêng.

---

### KI-015

**Quyết định local a71fc25** — Đối chiếu tại Moonraker vì đây là nơi nhận cả mẫu E và ID active. Patch `config/scripts/patches/moonraker-afc-guard.patch` cho Moonraker 73e8d79, mặc định tắt. Chỉ dùng cho cấu trúc lane0–4 cố định với extruder, extruder1–4. Lấy trạng thái AFC_stepper và toolhead trong cùng subscription, gộp cập nhật từng phần. Chỉ cộng phần E tăng vượt mốc khi lane đúng extruder, tool_loaded true, ID nguyên dương trùng active trước và sau cập nhật lane. Đổi ID không đặt lại mốc E. Đổi extruder hoặc kết nối lại dùng mẫu vị trí đầu làm mốc. Không phát lệnh cơ khí.

**Đối soát** — Khi guard bật, đọc GET `/server/spoolman/status`. Lưu số đầu và cuối theo phiên Moonraker, kiểm tra chênh lệch cùng số đo độc lập.

- `pending_reports` là lượng còn chờ gửi khi WebSocket mất kết nối. Nối lại sẽ gửi theo ID ban đầu.
- `afc_unassigned_mm` cộng dồn theo extruder khi không xác nhận được cuộn. Sau khi có lại lane và RPC chọn đúng cuộn, chỉ mẫu hợp lệ tiếp theo được tính. Không tự gán ngược.
- `afc_uncertain_mm` cộng dồn theo ID khi cuộn bị xóa hoặc PUT báo lỗi, kể cả 503. Có thể server đã ghi. Đối chiếu dữ liệu Spoolman trước và sau sự cố, không cộng thẳng số này vào tiêu hao hay gửi lại tự động. Khi không cấu hình SQLite, các bộ đếm chỉ nằm trong RAM. Không có tự sửa ID khi RPC mất.

**VERIFIED offline** — Chạy như KI-014, cùng script kiểm áp và đảo cả hai patch. 20 cặp đổi tool khác nhau × 4 thời điểm RPC (đúng, sớm, muộn, mất rồi chọn lại). Mỗi ca 11 mm tool cũ và 5 mm tool mới. Đúng thứ tự ghi đủ 16 mm. Ba nhóm lỗi ghi 15 mm đúng cuộn và giữ riêng 1 mm. Với PUT 599 giả lập server đã ghi 5 mm, không gửi lần hai. Với 503 giả lập chưa ghi, 5 mm vẫn cần đối soát. GET 404 cho ID cũ không xóa ID mới. Không suy ra sai số tối đa thực tế từ các số thử này.

**BLOCKED nghiệm thu** — Chưa mô phỏng hết khoảng trống giữa các mẫu, mất điện, đổi tool trọn vẹn giữa hai lần lấy mẫu, nối lại khi đang retract hoặc sai mapping vật lý. Cần thử staging với Moonraker thật và dữ liệu cuộn thử trước khi xem xét production. Kiểm subscription đủ 5 lane, theo dõi thời điểm E, ID, lượng chờ, lượng chưa xác định và số trừ thực. Nếu sai cuộn hoặc số liệu không giải thích được, dừng nghiệm thu.

**Rollback** — Không cài tự động. Sau phê duyệt riêng theo [DEPLOYMENT](DEPLOYMENT.md), kiểm nguồn, dry-run và backup moonraker.conf cùng moonraker/components/spoolman.py. Kiểm git apply --check trước khi áp tại checkout Moonraker. Chỉ khi đã có AFC Mode B và patch mới xét `stealthchanger_guard: True` trong [spoolman]. Trước rollback lưu số liệu RAM, phục hồi cấu hình gốc, kiểm git apply -R --check rồi đảo patch hoặc khôi phục file đã backup. Restart phải được duyệt riêng.

### Phục hồi KI-015

**Lab độc lập** — Từ thư mục repo, dùng Python 3.11+ và Git, chuẩn bị 5 file upstream theo bước Simulate trong CI như mục KI-014. Sau khi có các file, chạy offline lệnh sau với thư mục nguồn tương ứng.

```powershell
python tests/check_usage_recovery.py "$env:TEMP/sc-sim" -v
```

Script kiểm SHA-256 và thử áp, đảo patch trong thư mục tạm. Lab chạy các phương thức AFC và Moonraker trích bằng AST, dùng SQLite thật, các tiến trình Python riêng và HTTP PUT thật tới Spoolman giả lập trên 127.0.0.1 cổng ngẫu nhiên. Mock đăng ký trạng thái, RPC, timer và WebSocket. Không khởi động toàn bộ daemon hoặc truy cập Pi. Mỗi ca dùng DB riêng. CI chạy cùng script.

**VERIFIED 9/9** — T0 đùn 7 mm, T1 đùn 1 mm chưa xác định và 3 mm đã xác định. Trong 5 ca đầu mỗi lần thử đều mở lại hai lần. T1 giữ riêng 1 mm và gửi đúng một lần 3 mm, hoặc 5 mm khi có thêm 2 mm trước shutdown sạch.

| Điểm dừng hoặc sự cố | Kết quả |
|---|---|
| Đóng sạch, offline sau checkpoint | T0 gửi 7 mm một lần sau phục hồi |
| Thoát sau ghi trạng thái đang gửi, trước PUT | T0 chưa gửi, giữ 7 mm đối soát |
| Thoát sau server ghi, trước lưu kết quả | T0 đã ghi 7 mm, giữ 7 mm đối soát, không gửi lại |
| Thoát sau commit kết quả | T0 đã ghi 7 mm, không gửi lại, không giữ nhầm |
| Hủy PUT giữa chừng | 7 mm đối soát, 2 mm mới cùng cuộn được gửi sau restart |
| PUT 404 | Xóa active tương ứng, giữ số mm qua restart |
| Lỗi ghi SQLite rồi phục hồi | Chặn PUT, giữ pending trong RAM và gửi một lần khi ghi lại được |
| Đổi URL hoặc payload hỏng | Từ chối phục hồi, không gửi |

**Vận hành dự kiến** — Ngoài patch guard phải có module `config/scripts/moonraker/afc_usage.py` đặt cạnh `moonraker/components/spoolman.py`. Chỉ khi được duyệt cho Mode B, cấu hình thêm `stealthchanger_usage_db` trong [spoolman] với đường dẫn tuyệt đối tới file riêng ngoài Git trên ổ bền vững, thư mục tồn tại và ghi được. Không dùng chung giữa nhiều tiến trình. Không cấu hình đường dẫn thì vẫn chạy guard trong RAM. Xem `afc_storage_ok`, `afc_inflight_mm` cùng các số liệu ở trên. Khi lỗi lưu, không xóa DB hay thay bằng bản cũ vì có thể gửi trùng. Trước rollback chờ hết PUT, ghi nhận các bộ đếm, backup nhất quán SQLite cùng module, config và source theo quy trình đã duyệt. Giữ DB để đối soát sau rollback.

**Giới hạn** — SQLite synchronous FULL, lưu trước PUT, sau phản hồi, khi đóng sạch và định kỳ khoảng 5 giây kể cả offline nếu dữ liệu thay đổi. Mất điện có thể mất số liệu sau commit cuối. Độ trễ I/O hoặc lỗi đĩa có thể kéo dài khoảng này. Lab dùng os._exit trong tiến trình con, chưa thử cắt nguồn, hỏng thẻ nhớ, ghi đồng thời nhiều instance hoặc chạy toàn bộ dịch vụ. Chưa đo tải ghi trên Pi. Không cộng số mm chưa rõ kết quả vào tồn kho tự động. Cần thử staging, đối chiếu dữ liệu server và lượng đùn độc lập trước nghiệm thu.

## 6. Kế hoạch triển khai từng giai đoạn & Kiểm thử phần cứng (Phased Plan)

> **Quy tắc bắt buộc:** Không cài đặt AFC trực tiếp lên máy in trước khi người vận hành phê duyệt từng phase và tạo backup mới trên Pi.

### Phase A — Chuẩn bị & Xác minh tương thích phần mềm (Trên máy phát triển / Read-only)
1. Triển khai xong hạ tầng `Stealthchanger` (`render-identities.py` hỗ trợ `WGB1/WGB2`, `update.sh`, `moonraker.conf`).
2. Kiểm tra chính xác phiên bản/commit mới nhất của `AFCProject/AFC-Klipper-Add-On` và xác nhận:
   - Tương thích với Klipper `v0.14.0-17` và `klipper-toolchanger-easy v0.0.0-258`.
   - Hỗ trợ `hub: direct` + 5x `[AFC_extruder]` + 5x `[AFC_buffer]` + WGB V3 `afc_motor_enb` software PWM.
   - Cơ chế không ghi đè `T0..T4` của KTC-Easy.
3. Soạn cấu hình AFC tách gọn trong `config/Printer-Setup/BoxTurtle/AFC/` (giữ khả năng rollback về `bt-controls.cfg` chỉ bằng 1 dòng `[include]`).

### Phase B — Bench Test 1 Lane (`L0 ↔ T0`, có người giám sát)
- **Điều kiện ban đầu:** Máy rảnh, không in, đầu `T0` gắn trên shuttle, hotend nguội (chưa gia nhiệt) cho test công tắc/LED/stepper khô; có backup mới trong `~/printer_data/config_backups/`.
- **Các bước kiểm tra:**
  1. Xác minh Klipper boot `ready`, 0 `configfile.warnings`, KTC `INITIALIZE_TOOLCHANGER` hoạt động bình thường.
  2. Test tay 4 công tắc `L0` (`PREP`, `LOAD`, `ADV`, `TRL`), nút `WGB_BTN_0` và sensor `EBB0:PB8`.
  3. Test nạp/rút sợi `L0` tới trước `EBB0:PB8` (kiểm tra chiều quay BMG và chiều quay N20 `FWD/RWD` — dừng ngay nếu ngược chiều).
  4. Test `AFC_buffer` sync khi đùn thử `T0` (gia nhiệt `T0` theo loại sợi, đùn chậm 50 mm, quan sát buffer `ADV`/`TRL` điều tốc mượt).
- **Điều kiện dừng:** Ngược chiều motor, kẹt cơ khí, xung đột `ADV+TRL`, hoặc bất kỳ lỗi CAN nào trên `wgb1`/`EBB0`.

### Phase C — Mở rộng 5 Lane (`L0..L4`) + Tích hợp KTC-Easy & Spoolman
1. Bật đủ 5 lane `L0..L4` (`wgb1` + `wgb2`), xác minh chiều quay và cảm biến từng lane (chú ý `wgb2` STP1/STP2 và `EBB1/4:PB9`).
2. Gán `spool_id` thử nghiệm cho `L0..L4`, chạy chuyển đầu `T0` → `T1` → `T2` → `T3` → `T4` → `T0`:
   - Xác minh AFC **không đẩy/kéo sợi** trong quá trình dock/undock.
   - Xác minh Moonraker `[spoolman]` cập nhật đúng `active_spool_id` sau mỗi lần đổi đầu.
3. Test an toàn: giả lập hết sợi trên tool đang in (phải pause `Y120`), giả lập rút sợi trên tool đang đậu (tuyệt đối không pause), test `CANCEL_PRINT` và `tool_crash`.

### Phase D — Nghiệm thu sản xuất
- Chạy 1 bản in mẫu đa đầu nhỏ (2–5 toolhead) có người giám sát.
- Kiểm tra Spoolman trừ khối lượng chính xác cho từng cuộn và không có lỗi trong `klippy.log` / `moonraker.log`.

### Phương án Rollback nhanh (1 bước)
Nếu phát sinh lỗi bất kỳ ở Phase B/C:
1. Dừng kiểm thử, đổi lại dòng `[include]` trong `wgb5.cfg` về `bt-controls.cfg` và khôi phục `T0..T4.cfg` + `print-macros.cfg` từ `~/printer_data/config_backups/<backup-dir>/`.
2. Restart Klipper khi máy rảnh; xác minh máy trở về trạng thái baseline sản xuất.
