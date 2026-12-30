# Voron 2.4 350 mm — 5-Tool StealthChanger

Centralized Klipper configuration, custom macros, Klippy extras, downstream patches, static validation tests, and engineering documentation for a **Voron 2.4 350 mm CoreXY 5-toolhead StealthChanger** running **Klipper** and **KTC-Easy (`klipper-toolchanger-easy`)**.

> **For AI Agents & Contributors:** Read [`AGENTS.md`](AGENTS.md) and [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) before proposing or applying any change.

## System Summary (`VERIFIED` 2026-12-30)

- **Host:** Raspberry Pi Compute Module 4 Rev 1.1 (`voron-local`), Debian 12 (MainsailOS 2.2.2), `aarch64`, 3.5 GiB RAM.
- **Mainboard:** BTT Manta M8P V2.0 (`stm32h723xx`, CAN bus bridge `can0` @ 1 Mbps).
- **Toolheads (5x):** `T0`–`T4`, each equipped with BTT EBB36 V1.2 (`stm32g0b1xx` CAN), WW BMG extruder (`gear_ratio: 50:10`), TZ V6 2.0 hotend, ADXL345, 3x WS2812 Neopixel, tool presence switch (`detection_pin`), and filament switch sensor.
- **Bed Probing:** Fixed shuttle-mounted Cartographer V3 CAN (`x_offset=0`, `y_offset=35`) for Z homing, QGL, adaptive bed mesh, and touch home (paired with custom Klipper extra `touch_home_retry.py`).
- **Calibration:** Axiscope (camera XY alignment + permanently mounted PF2 switch for preliminary relative Z — does not collide during normal `G28`/`QGL`); attended first-layer tests own final production Z offsets.
- **Toolchanger:** `klipper-toolchanger-easy` (`v0.0.0-258`) + `tool_crash.py` (with active-tool validation patch).
- **Filament Feeder (5-Lane BoxTurtle):** Two WGB V3 boards (`wgb1`, `wgb2` — `stm32f446xx` CAN with internal `temperature_mcu` monitoring) supporting dual-profile switching in `printer.cfg`:
  - **Mode A (Active Production):** Legacy toolhead sensors (`legacy-tool-sensors.cfg`) + BoxTurtle LED/button preview (`wgb5-legacy.cfg`, `bt-controls.cfg`).
  - **Mode B (Staged, Disabled):** 5-lane `AFC-Klipper-Add-On` + Spoolman integration (`Printer-Setup/AFC/`), awaiting full PTFE tubing commissioning.

## Repository Structure

```text
Stealthchanger/
├── AGENTS.md                 # Mandatory central instructions for AI Agents
├── README.md                 # Project overview (English)
├── ROADMAP.md                # Technical roadmap (P0–P4)
├── CHANGELOG.md              # Release and change history
├── config/                   # Sanitized Klipper config (CAN placeholders, no SAVE_CONFIG)
│   ├── printer.cfg
│   ├── moonraker.conf
│   ├── crowsnest.conf
│   ├── KlipperScreen.conf
│   ├── Printer-Setup/        # Hardware, print lifecycle, clean, prime, crash, BoxTurtle, AFC, extras
│   ├── toolchanger/          # User-owned toolchanger-config.cfg and tools/T0..T4.cfg
│   └── scripts/              # install.sh, update.sh, render-identities.py, klippy_extras/, patches/
├── docs/                     # In-depth architecture, calibration, deployment, audit & handoff docs
├── manifests/                # Dependency versions, MCU firmware manifest, and path mappings
└── tests/                    # Static validation and Jinja2/macro unit test suites
```

## Automated Testing

[GitHub Actions CI](https://github.com/IDcrazy123/Stealthchanger/actions/workflows/ci.yml) runs two independent jobs on Ubuntu 24.04 and Python 3.11 on every push and pull request. See [`.github/workflows/ci.yml`](.github/workflows/ci.yml) for details.

To run the full test suite locally, use a Python environment outside the repository (the validator scans the workspace tree):

```sh
python tests/validate_repo.py
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests -v
```

CI validates code, templates, and configuration offline and never deploys to the printer. Motion, heaters, and physical sensors always require attended hardware verification.

## Key Documentation

- [`AGENTS.md`](AGENTS.md) — Mandatory safety rules, development workflow, and session handoff protocol.
- [`docs/INDEX.md`](docs/INDEX.md) — Complete documentation index.
- [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) — Live project, hardware, software, and deployment state.
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — Backup, CAN UUID rendering, dry-run deployment, and rollback procedures.
- [`docs/MACRO_AUDIT_2026-12-24.md`](docs/MACRO_AUDIT_2026-12-24.md) — Full 9-group user macro audit report and fix history.
