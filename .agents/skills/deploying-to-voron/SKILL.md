---
name: deploying-to-voron
description: Use when comparing local configs against voron-local, preparing deployment, running install.sh or update.sh, applying Klipper/AFC/Moonraker patches, restarting printer services, or rolling back configuration on Raspberry Pi.
---

# Deploying & Rolling Back on `voron-local`

## Core Principle

Repository files under `config/` contain sanitized `@VORON_CAN_*@` placeholders and omit `SAVE_CONFIG`. Copying repo files directly to `~/printer_data/config/` destroys real CAN UUIDs and local calibration. Every production write or restart requires verified printer idle state, dry-run validation, automatic backup, and explicit operator approval.

## Critical Disambiguation (`install.sh` vs `update.sh` vs Patches)

| Target / Mechanism | Exact Behavior & Rule |
|---|---|
| `bash ~/Stealthchanger/config/scripts/install.sh` | **Primary deploy script on Pi.** Deploys the checked-out commit in `~/Stealthchanger` on Pi: verifies idle via Moonraker, preserves `SAVE_CONFIG`, renders all 9 `@VORON_CAN_*@` UUIDs via `render-identities.py`, backs up to `~/printer_data/config_backups/`, syncs without `--delete`, and does **not** auto-restart. |
| `bash config/scripts/update.sh` | Downloads a tarball of GitHub `origin/main` into `/tmp` and runs `install.sh`. **Do NOT use `update.sh` to test unmerged branches or local Pi checkouts.** |
| `scp` / `rsync --delete` to `~/printer_data/config/` | **FORBIDDEN.** Overwrites real CAN UUIDs with `@VORON_CAN_*@`, wipes `SAVE_CONFIG`, or deletes `Generated-Data/`, `mainsail.cfg`, and `readonly-configs/`. |
| Excluded files (`moonraker.conf`, `mainsail.cfg`, `toolchanger/readonly-configs/*`) | Intentionally untouched by `install.sh`. Never edit KTC-Easy symlinks; `moonraker.conf` changes require separate manual backup & approval. |
| Mode B patches (`afc-stealthchanger-pause-resume.patch`, `afc-spool-activation.patch`, `KI-015`) | Stored in `config/scripts/patches/` only — **not** auto-applied by `install.sh`. Never switch `printer.cfg` to Mode B without completing [`docs/DEPLOYMENT.md#ki-012`](../../../docs/DEPLOYMENT.md). |

## 5-Step Safe Deployment Contract

1. **Offline Validation (Local Dev):**
   ```sh
   python tests/validate_repo.py
   python -m unittest discover -s tests -v
   ```
2. **Read-Only Production Recon (`voron@192.168.1.43`):**
   - Check `git -C ~/Stealthchanger status -sb` and `git -C ~/Stealthchanger rev-parse --short HEAD` against `origin/main`.
   - Query Moonraker read-only (`/printer/info` and `/printer/objects/query?print_stats&pause_resume&toolchanger&idle_timeout`) to confirm `ready`, `standby`, not paused, not drying/benchmarking.
3. **Mandatory Dry-Run on Pi (Zero Writes):**
   - After approved `git pull --ff-only` in `~/Stealthchanger` on Pi, run:
     ```sh
     ssh voron@192.168.1.43 "VORON_DEPLOY_DRY_RUN=1 bash ~/Stealthchanger/config/scripts/install.sh"
     ```
4. **Hard Operator Approval Gate:**
   - Present exact changed files, runtime patch impact, rollback backup path, and risk summary. **STOP and wait for explicit approval.**
5. **Approved Deploy & Supervised Verification:**
   - Run `bash ~/Stealthchanger/config/scripts/install.sh` (record the printed `config-install-YYYYMMDD-HHMMSS-XXXXXX` backup path).
   - Restart Klipper **only if explicitly approved** while idle:
     - For `.cfg`-only changes: `POST http://127.0.0.1:7125/printer/restart`.
     - When `tool_crash.py` or `touch_home_retry.py` changes: **full service restart** (`POST http://127.0.0.1:7125/machine/services/restart?service=klipper` or `sudo systemctl restart klipper`) — soft `/printer/restart` does **not** reload Python modules in `sys.modules`. Verify `monotonic+multidetect patch v2` in `klippy.log`.
   - Confirm `state == "ready"` and `warnings == []`.

## Rollback Procedure (Idle & Approved Only)

If Klipper reports startup errors or unexpected warnings, stop immediately, inspect `~/printer_data/logs/klippy.log`, and restore the recorded backup:
```sh
rsync -a --exclude "toolchanger/readonly-configs/" \
  ~/printer_data/config_backups/<backup-dir>/ ~/printer_data/config/
```

## Rationalization Counters & Red Flags

| Excuse | Reality |
|---|---|
| "It's just one `.cfg` file; `scp` is faster." | `T0..T4.cfg`, `hardware.cfg`, `calibration-probe.cfg`, and `wgb5.cfg` use `@VORON_CAN_*@` placeholders; `scp` breaks MCU boot and skips backups. |
| "Dry-run passed, so I'll deploy and restart right away." | Dry-run is read-only recon; writing to production and restarting Klipper require explicit operator approval. |
| "I'll run `update.sh` to deploy the branch on Pi." | `update.sh` fetches `main.tar.gz` from GitHub, ignoring unmerged branch commits. Use `install.sh`. |
