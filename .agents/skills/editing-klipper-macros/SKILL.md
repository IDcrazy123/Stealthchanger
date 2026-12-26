---
name: editing-klipper-macros
description: Use when creating, modifying, reviewing, or debugging Klipper G-code macros, Jinja2 templates, toolchanger hooks, BoxTurtle controls, or AFC configuration files (.cfg) in StealthChanger.
---

# Editing Klipper Macros & Toolchanger Configs

## Core Principle

In StealthChanger (`klipper-toolchanger-easy` + 5 CAN toolheads `T0`–`T4`), any `CommandError` fires `gcode:command_error` and resets `toolchanger` to `uninitialized`, and Klipper evaluates **all** Jinja2 in a macro before executing line 1 of G-code. Violating the letter of these guards breaks live multi-color prints.

## Mandatory Rules

1. **Every `[gcode_macro]` MUST include `description:`** and follow naming: `UPPER_SNAKE_CASE` (public) or `_UPPER_SNAKE_CASE` (internal helper).
2. **Soft-Reject When Busy (`RESPOND TYPE=error`, NEVER `action_raise_error` while printing/paused):**
   - Check busy state first using `_PRINT_STATE.state`, `print_stats.state`, and `pause_resume.is_paused`.
   - For preparation motion when idle, delegate to `_REQUIRE_MOTION_PREPARATION` (checks `_TOOL_RECOVERY.required` and `_TOOL_HEATUP_VARS.is_running`) and `_REQUIRE_TOOL_STATE` (verifies `toolchanger.status == "ready"`, `tool_number == detected_tool_number`, and `VERIFY_TOOL_DETECTED`).
   - If drying interacts with heaters/chambers, also check `printer["gcode_macro _DRYER_STATUS"].is_drying`.
3. **Split Post-Action Reads into a `_HELPER` Macro:**
   - Never read live `printer.*` state (`filament_detected`, `temperature`, `tool_number`, `homed_axes`) in the same macro after `T{n}`, `SELECT_TOOL`, `UNSELECT_TOOL`, `M109`, `TEMPERATURE_WAIT`, or `G28`.
   - Use `namespace(...)` whenever mutating variables inside a `{% for %}` loop.
4. **Dual-Profile Filament Sensor Resolution (Mode A + Mode B):**
   - Mode A registers `filament_switch_sensor filament_sensor_T{n}`.
   - Mode B (AFC) registers `filament_switch_sensor {extruder}_tool_start` (`extruder`, `extruder1`..`extruder4`).
   - Always resolve both keys dynamically; keep `printer.cfg` loading **exclusively** Mode A or Mode B alongside `BoxTurtle/wgb5.cfg`.
5. **Protected Boundaries:** Never modify MCU pins, dock `params_park_x/y/z`, `params_safe_y`/`params_close_y`, pickup/dropoff paths, tool/probe offsets, `max_temp`, `toolchanger/readonly-configs/*`, or `mainsail.cfg` without explicit operator authorization.

## Canonical Two-Macro Pattern

```ini
[gcode_macro CHECK_TOOL_FILAMENT_AT_TEMP]
description: Switch to target tool while idle, heat to target, and verify filament sensor
gcode:
    {% set phase = printer["gcode_macro _PRINT_STATE"].state|default("idle")|lower %}
    {% set job_state = printer.print_stats.state|lower %}
    {% set print_busy = phase in ["printing", "paused"] or printer.pause_resume.is_paused or job_state == "paused" or (phase != "starting" and job_state == "printing") %}
    {% set drying = printer["gcode_macro _DRYER_STATUS"].is_drying|int if printer["gcode_macro _DRYER_STATUS"] is defined else 0 %}
    {% if print_busy or drying %}
        RESPOND TYPE=error MSG="[CHECK_TOOL_FILAMENT_AT_TEMP] Ignored: printer is busy (phase={phase}, state={job_state}, drying={drying})."
    {% elif "xyz" not in printer.toolhead.homed_axes %}
        RESPOND TYPE=error MSG="[CHECK_TOOL_FILAMENT_AT_TEMP] Ignored: home XYZ first."
    {% else %}
        {% set tool = params.TOOL|default(0)|int %}
        {% set temp = params.TEMP|default(210)|int %}
        {% if tool not in printer.toolchanger.tool_numbers %}
            RESPOND TYPE=error MSG="[CHECK_TOOL_FILAMENT_AT_TEMP] Invalid TOOL={tool}."
        {% else %}
            _REQUIRE_MOTION_PREPARATION
            _REQUIRE_TOOL_STATE
            T{tool}
            M109 S{temp} T{tool}
            _CHECK_TOOL_FILAMENT_REPORT TOOL={tool}
        {% endif %}
    {% endif %}

[gcode_macro _CHECK_TOOL_FILAMENT_REPORT]
description: Internal helper reading live sensor state after toolchange and M109 finish
gcode:
    {% set tool = params.TOOL|int %}
    {% set t_obj = printer["tool T" ~ tool] if ("tool T" ~ tool) in printer else none %}
    {% set ext = t_obj.extruder if t_obj is not none and t_obj.extruder else ("extruder" if tool == 0 else "extruder" ~ tool) %}
    {% set legacy_key = "filament_switch_sensor filament_sensor_T" ~ tool %}
    {% set afc_key = "filament_switch_sensor " ~ ext ~ "_tool_start" %}
    {% set fs = printer[legacy_key] if legacy_key in printer else (printer[afc_key] if afc_key in printer else none) %}
    {% if fs is none %}
        RESPOND TYPE=error MSG="[T{tool}] No active filament sensor object found."
    {% elif fs.filament_detected %}
        RESPOND TYPE=echo MSG="[T{tool}] Filament detected."
    {% else %}
        RESPOND TYPE=error MSG="[T{tool}] Filament missing."
    {% endif %}
```

## Rationalization Counters & Red Flags

| Excuse | Reality |
|---|---|
| "User is in a hurry; keep it in one macro." | Single-macro post-`M109`/`T{n}` reads return stale pre-command state 100% of the time. Split `_HELPER`. |
| "`action_raise_error` is safer when busy." | While printing/paused, `action_raise_error` triggers `gcode:command_error` and uninitializes KTC-Easy mid-print. Use `RESPOND TYPE=error`. |
| "Mode A is active, so hardcoding `filament_sensor_T1` is fine." | Breaks as soon as Mode B (`AFC`) is enabled. Resolve `legacy_key` then `afc_key`. |

## Required Verification Before Claiming Done

```sh
python tests/validate_repo.py
python -m unittest discover -s tests -v
```
Add or update unit/simulation tests in `tests/` (e.g., `test_multicolor_simulation.py`) whenever changing lifecycle, pause/resume, or sensor logic.
