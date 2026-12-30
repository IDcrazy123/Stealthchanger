# Quy trình Backup, Triển khai và Rollback (`docs/DEPLOYMENT.md`)

> **Nguyên tắc sống còn:** GitHub (`Stealthchanger`) là môi trường phát triển. Máy in `voron-local` (`192.168.1.43`) là môi trường **production**. Không bao giờ tự động triển khai, tự động restart dịch vụ hay flash firmware khi chưa có phê duyệt của người vận hành.

## KI-012

**Chưa triển khai.** Giữ Mode A. install.sh chỉ sao chép file patch vào cây cấu hình, không áp bản vá AFC. Không đổi include B khi chưa đáp ứng yêu cầu phần cứng và chưa được phê duyệt. Không chỉnh trực tiếp symlink trong klippy/extras.

### Kiểm tra ngoại tuyến

Dùng đúng AFC-Klipper-Add-On commit `790e74d4567e351c1716b7f1f723348e22287546`. Sau khi cài tests/requirements.txt, chạy từ repository Stealthchanger với file gốc từ checkout sạch hoặc bản sao cục bộ.

```sh
python tests/validate_repo.py
python -m unittest discover -s tests -v
python tests/check_afc_patch.py /path/to/AFC-Klipper-Add-On/extras/AFC_error.py -v
python tests/check_afc_toolchange_patch.py /path/to/AFC-Klipper-Add-On/extras/AFC.py -v
```

Hai script cuối kiểm SHA-256, `git apply --check`, áp thử rồi đảo patch trong thư mục tạm, so từng byte và chạy các handler cô lập trên mock (`afc-stealthchanger-pause-resume.patch` trên `extras/AFC_error.py` cho `KI-012` và `afc-stealthchanger-toolchange.patch` trên `extras/AFC.py` cho `MCB-01`/`MCB-04`). SHA khác thì dừng và đánh giá lại phiên bản. CI lấy riêng file upstream theo commit cố định `790e74d`. Không cần kết nối máy in.

### Triển khai sau phê duyệt riêng

1. Xác minh máy rảnh và an toàn, ngăn job mới, kiểm tra cả hai checkout, diff cấu hình và nguồn thực của AFC_error.py. Chạy dry-run theo mục 3. Backup đồng bộ config, AFC.var, bản gốc extras/AFC_error.py và mã commit trước khi ghi. Không dùng update_manager để cập nhật AFC khi đang phụ thuộc patch local.
2. Tại checkout nguồn AFC sạch, dùng git apply --check với đường dẫn tuyệt đối tới config/scripts/patches/afc-stealthchanger-pause-resume.patch. Chỉ sau phê duyệt áp đúng patch này bằng git apply và kiểm diff chỉ thay extras/AFC_error.py. Không ép áp nếu sai phiên bản. Patch làm checkout AFC có thay đổi cục bộ.
3. Ba file print-macros.cfg, AFC.cfg và AFC_Hardware.cfg phải cùng phiên bản với patch. Giữ tùy chọn stealthchanger_pause_resume=True trong [AFC]. AFC gốc chưa hỗ trợ tùy chọn, có thể bị Klipper từ chối cấu hình. Không xóa tùy chọn để khởi động tạm. Chỉ đổi Mode B, restart và thử phần cứng khi được phê duyệt riêng. Kiểm tra PREP, hai handler đã đổi tên, biến resume_count, trạng thái tool, lỗi và warnings trước nghiệm thu.
4. Rollback khi rảnh và được duyệt bằng bộ backup Mode A đồng bộ. Khi xác nhận chỉ có bản vá trên đúng nguồn, kiểm tra git apply --reverse --check trước khi đảo bằng git apply --reverse. Nếu có thay đổi khác, dừng và so sánh thủ công. Xác nhận hash file gốc, không làm mất dữ liệu AFC.var mới hoặc ghi đè thay đổi ngoài phạm vi. Sau restart được duyệt, xác minh ready, 5 sensor legacy, AFC không nạp, không cảnh báo.

## Nhật ký 2026-12-24 21:30 +07 — Triển khai `7b6c752` (`WGB1_MCU`/`WGB2_MCU` & chuẩn hóa tiếng Anh)

- **Dry-run & Triển khai:** Pull `7b6c752` trên `voron-local`, `VORON_DEPLOY_DRY_RUN=1` xác nhận chỉ đổi `Printer-Setup/BoxTurtle/wgb5.cfg` và `Printer-Setup/extras/tool-temp-bench.cfg`, giữ nguyên `SAVE_CONFIG` và 0 diff runtime. Triển khai qua `install.sh`, backup tại `/home/voron/printer_data/config_backups/config-install-20261224-212954-W9IM3F`.
- **Restart & Xác minh:** `POST /printer/restart` → `ok`; xác minh runtime: `state: ready`, `warnings: []`, `WGB1_MCU = 38.83 °C`, `WGB2_MCU = 35.08 °C`.

## Nhật ký 2026-12-24 20:56 +07 — Triển khai `614eb88` (`MA-47`, `MA-49`) lên Mode A

- **Dry-run & Triển khai:** Pull `614eb88` trên `voron-local`, `VORON_DEPLOY_DRY_RUN=1` xác nhận chỉ thay đổi nội dung `Printer-Setup/print-macros.cfg`, giữ nguyên `SAVE_CONFIG` và 0 diff runtime. Triển khai bằng `install.sh`, backup tại `/home/voron/printer_data/config_backups/config-install-20261224-205544-Qc6O9c`.
- **Restart & Xác minh:** `POST /printer/restart` → `ok`; xác minh runtime: `state: ready`, `warnings: []`, `print_stats: standby`, `AFC_LOADED: False`, `MA47_LOADED: True`, `MA49_LOADED: True`.

## Nhật ký 2026-12-24 20:46 +07 — Merge `main` (`1d76333`) & Triển khai Mode A (Macro Audit Đợt 1–4)

- **CI xác minh trước merge:** GitHub Actions run `51597038856` (`1d76333`) PASS cả 2 job (`Validate repository` + `Unit tests`).
- **Đồng bộ & Dry-run:** Fast-forward `main` đến `1d76333`, push `origin/main`, `git pull --ff-only` trên `voron-local`. `VORON_DEPLOY_DRY_RUN=1 bash ~/Stealthchanger/config/scripts/install.sh` PASS: render đủ 9 MCU (`hardware.cfg`, `T0..T4.cfg`, `calibration-probe.cfg`, `BoxTurtle/wgb5.cfg`), giữ nguyên `SAVE_CONFIG`, 0 diff runtime (`tool_crash.py`/`touch_home_retry.py`), giữ nguyên symlink KTC-Easy và `moonraker.conf`.
- **Triển khai & Backup:** Chạy `bash ~/Stealthchanger/config/scripts/install.sh` thành công. Backup toàn phần lưu tại `/home/voron/printer_data/config_backups/config-install-20261224-204609-Ilcd3P`.
- **Restart & Xác minh runtime:** `POST /printer/restart` trả `ok`. Xác minh qua Moonraker: `state: ready`, `warnings: []`, `print_stats: standby`, `AFC_LOADED: False`, 5 sensor legacy Mode A bật (`T0..T4`), các macro mới (`CONFIRM_TOOL_RECOVERY`, `RESET_PRINT_STATE`, `_TOOL_CRASH_SAFE_PAUSE` tắt hotend + `idle_state=True`, `_PRIME_LINES_TOOL` abort khi sensor rỗng + `VERIFY_TOOL_DETECTED`) đã nạp đúng. Các file patch AFC/Moonraker chỉ lưu sẵn trong `scripts/patches/`, chưa áp dụng.

## Nhật ký 2026-12-23 20:10 +07 — Đồng bộ Git

Đã đồng bộ main qua c53b3e6 bằng fast-forward, không chạy install.sh khi máy đang in. So sánh cmp và rsync -naci --no-times trên ba file bên dưới đều khớp. Bản sửa đã nạp lúc 19:43. Không cần restart. Bridge KTC đã dừng và tắt tự khởi động, xem KI-010.

## Nhật ký 2026-12-23 17:21 +07 — Mode A

Backup trước ghi tại `/home/voron/printer_data/config_backups/config-install-20261223-172115-BVkBvH`. Payload staging từ Git 749c1f1, bao gồm 7f3a8af. Đã kiểm tra từng blob LF và SHA256 archive. Chạy install.sh với VORON_DEPLOY_DRY_RUN=1 trước khi triển khai. Riêng rsync cuối dùng thêm --checksum --no-times --files-from và --no-implied-dirs để giới hạn đúng ba đường dẫn dưới config/ và tránh ghi lại file chỉ lệch mtime.

- Printer-Setup/print-macros.cfg
- Printer-Setup/AFC/AFC.cfg
- Printer-Setup/AFC/AFC_Hardware.cfg

Đối chiếu byte trên Pi khớp cả ba file. So backup với live chỉ ba file này khác. printer.cfg gồm SAVE_CONFIG, moonraker.conf, AFC.var và symlink giữ nguyên. Rollback khi được duyệt chỉ phục hồi ba file trên từ backup sau khi xác minh máy rảnh. Bản backup này có lỗi KI-009.

## 1. Ánh xạ đường dẫn (Repository ↔ Máy in)

| Đường dẫn trong Repository | Đường dẫn thực tế trên Pi (`voron@192.168.1.43`) | Quản lý / Ghi chú |
|---|---|---|
| `config/printer.cfg` | `/home/voron/printer_data/config/printer.cfg` | Public body; `install.sh` giữ nguyên khối `SAVE_CONFIG` trên máy |
| `config/Printer-Setup/*` | `/home/voron/printer_data/config/Printer-Setup/*` | CAN UUID render cục bộ từ placeholder `@VORON_CAN_*@` |
| `config/toolchanger/toolchanger-config.cfg` | `/home/voron/printer_data/config/toolchanger/toolchanger-config.cfg` | User-owned KTC hooks |
| `config/toolchanger/tools/T0..T4.cfg` | `/home/voron/printer_data/config/toolchanger/tools/T0..T4.cfg` | CAN UUID render cục bộ |
| `config/scripts/klippy_extras/touch_home_retry.py` | `/home/voron/klipper/klippy/extras/touch_home_retry.py` | Được `install.sh` sao chép khi có thay đổi |
| `config/scripts/patches/*.patch` | *(Chỉ lưu trong repo)* | **Không tự động áp** lên tệp `.py` gốc upstream (`AGENTS.md` Rule #7 — `.cfg`-only deploy) |
| `config/moonraker.conf` | `/home/voron/printer_data/config/moonraker.conf` | **Bị exclude** khỏi `install.sh` để bảo vệ thiết lập mạng cục bộ |
| *(Không lưu trong repo)* | `/home/voron/printer_data/config/toolchanger/readonly-configs/*` | Symlink do `~/klipper-toolchanger-easy` sở hữu |
| *(Không lưu trong repo)* | `/home/voron/printer_data/config/mainsail.cfg` | Do `~/mainsail-config` sở hữu |

## 2. Cơ chế `install.sh` và `render-identities.py`

Script `config/scripts/install.sh` trên máy in thực hiện quy trình triển khai bảo vệ nhiều lớp:
1. **Kiểm tra máy rảnh (`check_printer_idle`):** Truy vấn Moonraker cục bộ (`127.0.0.1:7125`); từ chối nếu đang in, pause, đổi đầu, `_TOOL_RECOVERY=1`, AFC đang hoạt động, sấy sợi, benchmark hoặc không xác định được trạng thái.
2. **Bảo vệ `SAVE_CONFIG` (`prepare_saved_config`):** Giữ nguyên byte-for-byte khối `SAVE_CONFIG` hiện tại (từ chối ghi đè trừ khi đặt `VORON_ALLOW_CALIBRATION_REPLACE=1`).
3. **Kiểm tra symlink KTC-Easy:** Đảm bảo 6 symlink trong `toolchanger/readonly-configs/` tồn tại và hợp lệ.
4. **Preflight runtime (chỉ đọc):** Kiểm tra sự tồn tại của `tool_crash.py` (tuyệt đối không sửa/vá tệp `.py` gốc upstream — `AGENTS.md` Rule #7) và `touch_home_retry.py`.
5. **Render CAN UUID trong staging tạm:** `render-identities.py` đọc CAN UUID theo từng section `[mcu ...]` từ cấu hình đang chạy trên máy (hoặc `VORON_IDENTITIES_FILE`) và thay thế đủ **9 placeholder** (`MAIN`, `CARTOGRAPHER`, `T0..T4`, `WGB1`, `WGB2`) trong `/tmp/voron-public-payload.*` (đã xác minh bằng unit test `tests/test_render_identities.py`).
6. **Backup trước khi ghi:** Sao lưu toàn bộ `~/printer_data/config/` vào `~/printer_data/config_backups/config-install-YYYYMMDD-HHMMSS-XXXXXX/` (kèm `runtime/` nếu có cập nhật `touch_home_retry.py`).
7. **Rsync không dùng `--delete`:** Loại trừ `scripts/`, `__pycache__/`, `*.pyc`; bảo toàn file cục bộ, `Generated-Data/`, `moonraker.conf` và `readonly-configs/`.
8. **Không tự restart:** Yêu cầu người vận hành review diff rồi mới restart Klipper/Moonraker khi máy rảnh.

## 3. Quy trình chuẩn trước khi triển khai (Pre-Deployment Checklist)

1. Chạy kiểm thử tĩnh và unit test trên máy phát triển — phải PASS 100%:
   ```bash
   python tests/validate_repo.py
   python -m unittest discover -s tests -v
   ```
2. Kiểm tra trạng thái máy in qua Moonraker (`/printer/info`, `/printer/objects/query?print_stats&toolchanger&pause_resume`): máy phải `ready`, không in, không pause, không sấy.
3. Chạy thử dry-run trên Pi:
   ```bash
   VORON_DEPLOY_DRY_RUN=1 bash <source>/config/scripts/install.sh
   ```
4. Báo cáo danh sách file thay đổi, phân tích rủi ro và **xin phê duyệt của người vận hành**.
5. Chỉ chạy triển khai thật và restart dịch vụ sau khi được phê duyệt.

### Chuyển đổi `[update_manager]` trên Pi từ `All-Config-Voron` sang `Stealthchanger` (`ADR-007`)
Do `install.sh` cố ý exclude `moonraker.conf` để bảo vệ thiết lập mạng cục bộ, việc chuyển nguồn cập nhật trên Pi cần thực hiện **có phê duyệt riêng** khi máy rảnh:
1. Sao lưu `~/printer_data/config/moonraker.conf` thành `moonraker.conf.pre-stealthchanger`.
2. Clone `https://github.com/IDcrazy123/Stealthchanger.git` về `~/Stealthchanger` trên Pi.
3. Thay khối `[update_manager All-Config-Voron]` trong `~/printer_data/config/moonraker.conf` bằng khối `[update_manager Stealthchanger]` (xem mẫu trong `config/moonraker.conf`).
4. Chạy `VORON_DEPLOY_DRY_RUN=1 bash ~/Stealthchanger/config/scripts/install.sh` để kiểm tra dry-run.
5. Restart `moonraker` khi máy rảnh và xác minh `/machine/update/status` nhận diện `Stealthchanger` hợp lệ.

## 4. Quy trình Backup & Rollback

### Vị trí backup hiện có
- **Trên máy phát triển (cục bộ, gitignored):** `backups/baseline-20261222/` (40 file raw kèm `CHECKSUMS.sha256`).
- **Trên máy in:** `~/printer_data/config_backups/config-install-*` (giữ 5 bản gần nhất qua `scripts/cleanup-voron.sh`).

### Quy trình Rollback khi triển khai lỗi
1. **Dừng ngay** mọi thao tác tiếp theo; thu thập lỗi từ `~/printer_data/logs/klippy.log` và `moonraker.log`.
2. Xác định thư mục backup gần nhất trong `~/printer_data/config_backups/config-install-*`.
3. Khôi phục cấu hình (chỉ khi máy rảnh và có phê duyệt):
   ```bash
   rsync -a --exclude "toolchanger/readonly-configs/" \
     ~/printer_data/config_backups/<backup-dir>/ ~/printer_data/config/
   ```
4. Nếu có backup runtime trong `<backup-dir>/runtime/`:
   ```bash
   cp -a ~/printer_data/config_backups/<backup-dir>/runtime/tool_crash.py ~/klipper/klippy/extras/tool_crash.py
   cp -a ~/printer_data/config_backups/<backup-dir>/runtime/touch_home_retry.py ~/klipper/klippy/extras/touch_home_retry.py
   ```
5. Khởi động lại Klipper (`sudo systemctl restart klipper`), xác minh `/printer/info` trả về `state: ready` và kiểm tra `configfile.warnings == []`.
6. Ghi nhận sự cố vào `docs/KNOWN_ISSUES.md` và `docs/PROJECT_STATE.md`.
