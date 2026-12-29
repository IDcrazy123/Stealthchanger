"""Stateful multi-color print simulator and risk assessment test suite for user-written macros.

Loads ONLY user-written Klipper configs from config/ (excluding cloned upstream repos
such as mainsail.cfg, toolchanger/readonly-configs/*, and AFC upstream macros), and
executes their Jinja2 templates against a stateful simulated 5-toolhead StealthChanger.

Each test either:
  - Verifies safe invariants across full multi-color print lifecycles (Mode A & Mode B), OR
  - Reproduces and proves a specific multi-color macro risk (MC-01 .. MC-09) with
    reproducible state traces.
"""

from __future__ import annotations

import ast
import configparser
import pathlib
import re
import shlex
import unittest
from typing import Any

import jinja2


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG_ROOT = REPO_ROOT / "config"

USER_CFG_FILES = [
    "toolchanger/toolchanger-config.cfg",
    "toolchanger/tools/T0.cfg",
    "toolchanger/tools/T1.cfg",
    "toolchanger/tools/T2.cfg",
    "toolchanger/tools/T3.cfg",
    "toolchanger/tools/T4.cfg",
    "Printer-Setup/fans-leds.cfg",
    "Printer-Setup/nozzle-clean.cfg",
    "Printer-Setup/prime-lines.cfg",
    "Printer-Setup/calibration-probe.cfg",
    "Printer-Setup/print-macros.cfg",
    "Printer-Setup/tool-crash.cfg",
    "Printer-Setup/BoxTurtle/wgb5.cfg",
    "Printer-Setup/BoxTurtle/bt-controls.cfg",
    "Printer-Setup/BoxTurtle/legacy-tool-sensors.cfg",
    "Printer-Setup/extras/filament-dryer.cfg",
    "Printer-Setup/extras/test-speed.cfg",
    "Printer-Setup/extras/tool-temp-bench.cfg",
]

MODE_B_EXTRA_CFGS = [
    "Printer-Setup/AFC/AFC.cfg",
    "Printer-Setup/AFC/AFC_Hardware.cfg",
]


class AttrDict(dict):
    """Dict that supports attribute-style lookup like Klipper's Jinja printer status."""

    def __getattr__(self, key: str) -> Any:
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc

    def __setattr__(self, key: str, value: Any) -> None:
        self[key] = value


class CoordDict(AttrDict):
    """Klipper Coord-compatible mapping supporting both .z and [2] indexing."""

    _IDX = ("x", "y", "z", "e")

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, int):
            return super().__getitem__(self._IDX[key])
        return super().__getitem__(key)


def to_attr(obj: Any) -> Any:
    if isinstance(obj, dict) and not isinstance(obj, AttrDict):
        return AttrDict({k: to_attr(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return [to_attr(v) for v in obj]
    return obj


class KlipperCommandError(RuntimeError):
    """Simulated Klipper gcode.CommandError (also resets KTC status to uninitialized)."""


def parse_gcode_params(arg_str: str) -> dict[str, str]:
    """Parse Klipper-style KEY=VALUE or M/G-code single-letter parameters."""
    params: dict[str, str] = {}
    if not arg_str.strip():
        return params
    try:
        tokens = shlex.split(arg_str)
    except ValueError:
        tokens = arg_str.split()
    for tok in tokens:
        if "=" in tok:
            k, v = tok.split("=", 1)
            params[k.upper()] = v
        elif len(tok) >= 2 and tok[0].isalpha() and (tok[1].isdigit() or tok[1] in "-."):
            params[tok[0].upper()] = tok[1:]
    return params


class MultiColorSim:
    """Stateful Klipper/KTC-Easy G-code + Jinja2 simulator for user-written macros."""

    def __init__(self, mode: str = "A") -> None:
        assert mode in ("A", "B")
        self.mode = mode
        self.env = jinja2.Environment("{%", "%}", "{", "}")
        self.macros: dict[str, jinja2.Template] = {}
        self.delayed_gcodes: dict[str, jinja2.Template] = {}
        self.idle_timeout_tpl: jinja2.Template | None = None
        self.tc_hooks: dict[str, jinja2.Template] = {}
        self.macro_vars: dict[str, dict[str, Any]] = {}
        self.log: list[str] = []
        self.responses: list[tuple[str, str]] = []
        self.dwell_ms: float = 0.0
        self.led_commands: int = 0
        self.toolchanges: int = 0
        self.extrude_while_empty_events: list[tuple[int, float]] = []
        self.delayed_timers: dict[str, float] = {}
        self.crash_detection_active: bool = False
        self.saved_pause_pos: dict[str, float] | None = None
        self.saved_gcode_states: dict[str, dict[str, Any]] = {}
        self.relative_pos: bool = False
        self.relative_extrude: bool = False
        self.shaper_calls: list[str] = []
        self.fail_next_unselect: bool = False
        self.fail_next_verify_tool: int | None = None
        self.fail_next_afc_swap: int | None = None
        self.fail_afc_after_physical_swap: bool = False
        self.heat_to_deadband_min: bool = False  # Simulate M109 exiting at S - D/2
        self.afc_in_toolchange: bool = False
        self.afc_temp_wait_tolerance: float = 5.0
        self.afc_tool_map: dict[str, str] = {f"T{i}": f"lane{i}" for i in range(5)}
        self.active_spool_id: int | None = None

        self.printer: AttrDict = self._build_initial_printer_state()
        self._load_user_configs()

    def _build_initial_printer_state(self) -> AttrDict:
        tools = {}
        extruders = {}
        neopixels = {}
        sensors = {}
        config_map: dict[str, Any] = {
            "stepper_z": {"position_max": "347"},
            "input_shaper": {
                "shaper_freq_x": "57.2",
                "shaper_type_x": "mzv",
                "damping_ratio_x": "0.1",
                "shaper_freq_y": "87.8",
                "shaper_type_y": "3hump_ei",
                "damping_ratio_y": "0.1",
            },
            "tool_crash": {},
            "gcode_macro PAUSE": {"rename_existing": "PAUSE_BASE"},
        }
        settings_map: dict[str, Any] = {
            "printer": {"max_velocity": 350.0, "max_accel": 7000.0},
            "heater_bed": {"max_temp": 120.0},
            "idle_timeout": {"timeout": 1800.0},
            "pause_resume": {"recover_velocity": 100.0},
            "cartographer scan_model default": {},
            "cartographer touch_model default": {},
            "axiscope": {"samples": 3},
        }
        park_coords = [
            (30.7, 0.0, 333.0),
            (102.0, 0.0, 330.0),
            (175.0, 0.0, 331.0),
            (247.0, 0.5, 331.0),
            (319.5, 0.5, 332.0),
        ]
        shaper_x = [57.2, 57.2, 55.0, 57.2, 57.2]
        for tn in range(5):
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            tname = f"tool T{tn}"
            px, py, pz = park_coords[tn]
            tools[tname] = {
                "name": f"T{tn}",
                "tool_number": tn,
                "extruder": ext,
                "fan": f"T{tn}_part_fan",
                "params_park_x": px,
                "params_park_y": py,
                "params_park_z": pz,
                "params_safe_y": 120.0,
                "params_close_y": 30.0,
                "params_fast_speed": 15000.0,
                "params_path_speed": 900.0,
                "params_standby_temp": 150,
                "params_dropoff_path": [
                    {"y": 9.5, "z": 3},
                    {"y": 9.5, "z": 1.5},
                    {"y": 5.5, "z": 0},
                    {"z": 0, "y": 0, "f": 0.5},
                    {"z": -12, "y": 0},
                    {"z": -12, "y": 16},
                ],
                "params_input_shaper_freq_x": shaper_x[tn],
                "params_input_shaper_type_x": "mzv",
                "params_input_shaper_damping_ratio_x": 0.1,
                "params_input_shaper_freq_y": 87.8,
                "params_input_shaper_type_y": "3hump_ei",
                "params_input_shaper_damping_ratio_y": 0.1,
            }
            extruders[ext] = {
                "temperature": 25.0,
                "target": 0.0,
                "can_extrude": False,
                "pressure_advance": 0.0,
                "enabled": True,
            }
            settings_map[ext] = {"min_extrude_temp": 170.0, "max_temp": 290.0}
            config_map[f"fan_generic T{tn}_part_fan"] = {}
            neopixels[f"neopixel T{tn}_LED"] = {"color_data": [[0, 0, 0, 0]] * 3}
            if self.mode == "A":
                sensors[f"filament_switch_sensor filament_sensor_T{tn}"] = {
                    "enabled": True,
                    "filament_detected": True,
                }
            else:
                sensors[f"filament_switch_sensor {ext}_tool_start"] = {
                    "enabled": True,
                    "filament_detected": True,
                }

        p: dict[str, Any] = {
            "toolchanger": {
                "status": "ready",
                "tool_number": 0,
                "detected_tool_number": 0,
                "tool_numbers": [0, 1, 2, 3, 4],
                "tool_names": [f"tool T{i}" for i in range(5)],
                "params_safe_y": 120.0,
                "params_fast_speed": 15000.0,
            },
            "toolhead": {
                "homed_axes": "xyz",
                "extruder": "extruder",
                "position": CoordDict({"x": 175.0, "y": 175.0, "z": 10.0, "e": 0.0}),
                "axis_minimum": CoordDict({"x": 0.0, "y": -10.0, "z": -5.0, "e": 0.0}),
                "axis_maximum": CoordDict({"x": 348.0, "y": 336.0, "z": 347.0, "e": 0.0}),
                "estimated_print_time": 100.0,
                "max_velocity": 350.0,
                "max_accel": 7000.0,
                "minimum_cruise_ratio": 0.5,
            },
            "gcode_move": {
                "homing_origin": CoordDict({"x": 0.0, "y": 0.0, "z": 0.0, "e": 0.0}),
                "gcode_position": CoordDict({"x": 175.0, "y": 175.0, "z": 10.0, "e": 0.0}),
            },
            "heater_bed": {"temperature": 25.0, "target": 0.0},
            "bed_mesh": {"mesh_matrix": [[]]},
            "quad_gantry_level": {"applied": False},
            "exclude_object": {"objects": [{"name": "part_a"}]},
            "print_stats": {"state": "standby"},
            "pause_resume": {"is_paused": False},
            "idle_timeout": {"state": "Ready", "timeout": 1800.0},
            "touch_home_retry": {},
            "axiscope": {"probe_results": {}},
            "configfile": {"config": config_map, "settings": settings_map},
            "fan_generic bed_fan": {"speed": 0.0},
            "neopixel wgb_led": {"color_data": [[0, 0, 0, 0]] * 5},
        }
        for tn in range(5):
            p[f"fan_generic T{tn}_part_fan"] = {"speed": 0.0}
            for suffix in ("ADV", "TRL", "PREP", "LOAD"):
                p[f"gcode_button WGB_L{tn}_{suffix}"] = {"state": "RELEASED"}
            p[f"gcode_button WGB_BTN_{tn}"] = {"state": "RELEASED"}
        p.update(tools)
        p.update(extruders)
        p.update(neopixels)
        p.update(sensors)
        if self.mode == "B":
            p["AFC"] = {
                "current_state": "Idle",
                "error_state": False,
                "position_saved": False,
                "bypass_state": False,
                "current_load": "lane0",
            }
            for tn in range(5):
                ext = "extruder" if tn == 0 else f"extruder{tn}"
                p[f"AFC_stepper lane{tn}"] = {
                    "extruder": ext,
                    "buffer": f"BT_BUF_L{tn}",
                    "prep": True,
                    "load": True,
                    "tool_loaded": True,
                    "status": "Loaded",
                    "spool_id": 100 + tn,
                    "buffer_status": "Neutral",
                    "stepper_enabled": tn == 0,
                    "buffer_enabled": tn == 0,
                    "synced_to_extruder": tn == 0,
                }
                p[f"AFC_extruder {ext}"] = {
                    "lane_loaded": f"lane{tn}",
                    "tool_start_status": True,
                    "custom_unselect": None,
                }
            self.active_spool_id = 100
        return to_attr(p)

    def _load_user_configs(self) -> None:
        files = list(USER_CFG_FILES)
        if self.mode == "B":
            files.extend(MODE_B_EXTRA_CFGS)
        for rel in files:
            path = CONFIG_ROOT / rel
            cfg = configparser.RawConfigParser(inline_comment_prefixes=("#",))
            cfg.optionxform = str
            cfg.read(path, encoding="utf-8")
            for sec in cfg.sections():
                if sec.startswith("gcode_macro "):
                    name = sec.split(" ", 1)[1].strip()
                    key = f"gcode_macro {name}"
                    if key not in self.printer:
                        self.printer[key] = AttrDict()
                    for opt, val in cfg.items(sec):
                        if opt.startswith("variable_"):
                            vname = opt[len("variable_") :]
                            try:
                                parsed = ast.literal_eval(val)
                            except Exception:
                                parsed = val
                            self.printer[key][vname] = to_attr(parsed)
                        elif opt == "gcode":
                            self.macros[name.upper()] = self.env.from_string(val)
                elif sec.startswith("delayed_gcode "):
                    name = sec.split(" ", 1)[1].strip()
                    if cfg.has_option(sec, "gcode"):
                        self.delayed_gcodes[name.upper()] = self.env.from_string(
                            cfg.get(sec, "gcode")
                        )
                elif sec == "idle_timeout":
                    if cfg.has_option(sec, "gcode"):
                        self.idle_timeout_tpl = self.env.from_string(cfg.get(sec, "gcode"))
                elif sec == "toolchanger":
                    for hook in (
                        "before_change_gcode",
                        "dropoff_gcode",
                        "after_change_gcode",
                        "error_gcode",
                    ):
                        if cfg.has_option(sec, hook):
                            self.tc_hooks[hook] = self.env.from_string(cfg.get(sec, hook))
                elif sec == "AFC" and self.mode == "B":
                    if cfg.has_option(sec, "temp_wait_tolerance"):
                        self.afc_temp_wait_tolerance = cfg.getfloat(sec, "temp_wait_tolerance")
                elif sec.startswith("AFC_extruder ") and self.mode == "B":
                    if sec in self.printer and cfg.has_option(sec, "custom_unselect"):
                        self.printer[sec]["custom_unselect"] = cfg.get(sec, "custom_unselect").strip()

        # Ensure Mainsail RESUME variables exist as they do in live Klipper
        resume_vars = self.printer.setdefault("gcode_macro RESUME", AttrDict())
        resume_vars.setdefault(
            "last_extruder_temp", AttrDict({"restore": False, "temp": 0.0})
        )
        resume_vars.setdefault("restore_idle_timeout", 0)
        resume_vars.setdefault("idle_state", False)
        if self.mode == "B":
            self.printer.setdefault("gcode_macro BT_AFC_STATUS", AttrDict())
            self.printer["gcode_macro BT_AFC_STATUS"]["prep_returned"] = 1
            self.printer["gcode_macro BT_AFC_STATUS"]["resume_count"] = 0

    # --- Helpers for state access ---
    def _set_extruder_temp(self, ext: str, target: float, reach_now: bool = False) -> None:
        self.printer[ext]["target"] = float(target)
        if reach_now:
            self.printer[ext]["temperature"] = float(target)
            self.printer[ext]["can_extrude"] = float(target) >= 170.0

    def _update_can_extrude(self, ext: str) -> None:
        self.printer[ext]["can_extrude"] = float(self.printer[ext]["temperature"]) >= 170.0

    def _tool_pos_tuple(self) -> tuple[float, float, float]:
        pos = self.printer.toolhead.position
        return (float(pos["x"]), float(pos["y"]), float(pos["z"]))

    def _active_sensor(self, tn: int) -> AttrDict | None:
        if self.mode == "A":
            return self.printer.get(f"filament_switch_sensor filament_sensor_T{tn}")
        ext = "extruder" if tn == 0 else f"extruder{tn}"
        return self.printer.get(f"filament_switch_sensor {ext}_tool_start")

    def set_filament(self, tn: int, detected: bool) -> None:
        sensor = self._active_sensor(tn)
        if sensor is not None:
            sensor["filament_detected"] = detected
        if self.mode == "B":
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            if f"AFC_extruder {ext}" in self.printer:
                self.printer[f"AFC_extruder {ext}"]["tool_start_status"] = detected

    def _afc_activate_extruder(self, active_tn: int) -> None:
        if self.mode != "B":
            return
        self.active_spool_id = None
        self.printer.AFC.current_load = None
        for tn in range(5):
            st = self.printer[f"AFC_stepper lane{tn}"]
            if tn != active_tn:
                st["stepper_enabled"] = False
                st["buffer_enabled"] = False
                st["synced_to_extruder"] = False
        if 0 <= active_tn < 5:
            ext = "extruder" if active_tn == 0 else f"extruder{active_tn}"
            lane_name = self.printer[f"AFC_extruder {ext}"].get("lane_loaded")
            if lane_name and f"AFC_stepper {lane_name}" in self.printer:
                st = self.printer[f"AFC_stepper {lane_name}"]
                st["stepper_enabled"] = True
                st["buffer_enabled"] = True
                st["synced_to_extruder"] = True
                self.active_spool_id = st["spool_id"]
                self.printer.AFC.current_load = lane_name

    def _afc_reset_failure(self) -> None:
        if self.mode != "B":
            return
        self.printer.AFC.error_state = False
        self.printer.AFC.position_saved = False
        self.printer.AFC.current_state = "Idle"
        self.afc_in_toolchange = False

    # --- Core G-code / Template Execution ---
    def _raise_error(self, msg: str) -> None:
        # Real KTC-Easy resets toolchanger.status -> uninitialized on gcode:command_error
        self.printer.toolchanger.status = "uninitialized"
        raise KlipperCommandError(msg)

    def _render_and_run(
        self,
        tpl: jinja2.Template,
        params: dict[str, Any] | None = None,
        rawparams: str = "",
        extra_ctx: dict[str, Any] | None = None,
    ) -> None:
        ctx: dict[str, Any] = {
            "printer": self.printer,
            "params": params or {},
            "rawparams": rawparams,
            "action_raise_error": self._raise_error,
            "action_respond_info": lambda msg: self.responses.append(("info", str(msg))),
        }
        if extra_ctx:
            ctx.update(extra_ctx)
        rendered = tpl.render(**ctx)
        for raw_line in rendered.splitlines():
            line = raw_line.split(";", 1)[0].strip()
            if not line or line.startswith("#"):
                continue
            self.run_line(line)

    def run_line(self, line: str, _bypass_afc_wrap: bool = False) -> None:
        self.log.append(line)
        parts = line.split(None, 1)
        cmd = parts[0].upper()
        arg_str = parts[1] if len(parts) > 1 else ""
        params = parse_gcode_params(arg_str)

        # Mode B: simulate AFC runtime command wrappers (T0..T4, PAUSE, RESUME, M104, M109, AFC_*)
        if self.mode == "B" and not _bypass_afc_wrap:
            if cmd in ("T0", "T1", "T2", "T3", "T4") and self.afc_tool_map.get(cmd):
                target_tn = int(cmd[1:])
                self.afc_in_toolchange = True
                self.printer.AFC.current_state = "Tool Swap"
                if self.fail_next_afc_swap == target_tn:
                    self.fail_next_afc_swap = None
                    if self.fail_afc_after_physical_swap:
                        self.run_line(f"SELECT_TOOL T={target_tn}", _bypass_afc_wrap=True)
                        self.afc_in_toolchange = False
                    self.printer.AFC.error_state = True
                    self.printer.AFC.current_state = "Error"
                    self.printer.AFC.position_saved = True
                    st = self.printer[f"AFC_stepper lane{target_tn}"]
                    st["status"] = "Error"
                    st["stepper_enabled"] = False
                    st["buffer_enabled"] = False
                    self.run_line("PAUSE")
                    return
                self.run_line(f"SELECT_TOOL T={target_tn}", _bypass_afc_wrap=True)
                if self.printer.toolchanger.status == "ready" and self.printer.toolchanger.tool_number == target_tn:
                    self._afc_activate_extruder(target_tn)
                self.afc_in_toolchange = False
                if not self.printer.AFC.error_state:
                    self.printer.AFC.current_state = "Idle"
                    if "_AFC_DEFERRED_RUNOUT" in self.macros:
                        self.run_line("_AFC_DEFERRED_RUNOUT", _bypass_afc_wrap=True)
                return
            if cmd == "PAUSE":
                if not self.printer.pause_resume.is_paused:
                    if self.afc_in_toolchange:
                        self.run_line("_TOOL_CRASH_SAFE_PAUSE", _bypass_afc_wrap=True)
                        return
                    self.run_line(line, _bypass_afc_wrap=True)
                return
            if cmd == "RESUME":
                if not self.printer.pause_resume.is_paused:
                    return
                if self.afc_in_toolchange or self.printer.AFC.current_state not in ("Idle", "Error"):
                    self.responses.append(("info", "RESUME refused: inspect AFC operation first."))
                    return
                before_cnt = int(self.printer["gcode_macro BT_AFC_STATUS"].get("resume_count", 0))
                self.run_line(line, _bypass_afc_wrap=True)
                after_cnt = int(self.printer["gcode_macro BT_AFC_STATUS"].get("resume_count", 0))
                if (
                    not self.printer.pause_resume.is_paused
                    and not self.afc_in_toolchange
                    and after_cnt == before_cnt + 1
                ):
                    self._afc_reset_failure()
                return
            if cmd in ("M104", "M109"):
                wait = cmd == "M109"
                s = float(params.get("S", 0.0))
                if "T" in params:
                    tmap = f"T{int(params['T'])}"
                    lane_name = self.afc_tool_map.get(tmap)
                    if not lane_name:
                        # Stock AFC drops M104/M109 T<n> when map lookup returns None
                        self.responses.append(("error", f"extruder not configured for {tmap}"))
                        return
                    ext = self.printer[f"AFC_stepper {lane_name}"]["extruder"]
                else:
                    ext = self.printer.toolhead.extruder or "extruder"
                self._set_extruder_temp(ext, s, reach_now=False)
                if wait and s > 0:
                    cur_t = float(self.printer[ext]["temperature"])
                    if abs(cur_t - s) > self.afc_temp_wait_tolerance:
                        if self.heat_to_deadband_min:
                            self.printer[ext]["temperature"] = s - self.afc_temp_wait_tolerance
                        else:
                            self.printer[ext]["temperature"] = s
                        self._update_can_extrude(ext)
                return
            if cmd == "AFC_UNSELECT_TOOL":
                cur_tn = int(self.printer.toolchanger.tool_number)
                self.printer.AFC.current_state = "Tool Dock"
                if cur_tn >= 0:
                    ext = "extruder" if cur_tn == 0 else f"extruder{cur_tn}"
                    custom_unsel = self.printer[f"AFC_extruder {ext}"].get("custom_unselect")
                    if custom_unsel:
                        self.run_line(custom_unsel, _bypass_afc_wrap=True)
                    else:
                        self.run_line("UNSELECT_TOOL", _bypass_afc_wrap=True)
                self._afc_activate_extruder(-1)
                self.printer.AFC.current_state = "Idle"
                return
            if cmd == "RESET_FAILURE":
                self._afc_reset_failure()
                return

        # User-defined macros first (except builtins we intercept explicitly)
        if cmd in self.macros and cmd not in (
            "PAUSE_BASE",
            "RESUME_BASE",
            "CANCEL_PRINT_BASE",
            "_EXCLUDE_OBJECT_BASE",
            "_QUAD_GANTRY_LEVEL",
            "_SET_INPUT_SHAPER_BASE",
        ):
            macro_vars = self.printer.get(f"gcode_macro {cmd}", {})
            extra_ctx = dict(macro_vars) if isinstance(macro_vars, dict) else {}
            self._render_and_run(
                self.macros[cmd], params=params, rawparams=arg_str, extra_ctx=extra_ctx
            )
            return

        # Built-in / Klipper / KTC-Easy simulated primitives
        if cmd == "SET_GCODE_VARIABLE":
            macro = params["MACRO"]
            var = params["VARIABLE"]
            raw_val = params["VALUE"]
            val = ast.literal_eval(raw_val)
            self.printer.setdefault(f"gcode_macro {macro}", AttrDict())[var] = to_attr(val)
        elif cmd == "RESPOND":
            rtype = params.get("TYPE", "echo")
            msg_match = re.search(r'MSG="([^"]*)"', arg_str)
            msg = msg_match.group(1) if msg_match else params.get("MSG", arg_str)
            self.responses.append((rtype, msg))
        elif cmd == "SET_HEATER_TEMPERATURE":
            heater = params["HEATER"]
            target = float(params.get("TARGET", 0))
            if heater == "heater_bed":
                self.printer.heater_bed.target = target
            elif heater in self.printer:
                self._set_extruder_temp(heater, target, reach_now=False)
        elif cmd == "M104":
            s = float(params.get("S", 0))
            tn = int(params["T"]) if "T" in params else int(self.printer.toolchanger.tool_number)
            if tn >= 0:
                ext = "extruder" if tn == 0 else f"extruder{tn}"
                self._set_extruder_temp(ext, s, reach_now=False)
        elif cmd == "M140":
            self.printer.heater_bed.target = float(params.get("S", 0))
        elif cmd == "TURN_OFF_HEATERS":
            self.printer.heater_bed.target = 0.0
            for tn in range(5):
                ext = "extruder" if tn == 0 else f"extruder{tn}"
                self._set_extruder_temp(ext, 0.0, reach_now=False)
        elif cmd == "TEMPERATURE_WAIT":
            sensor = params["SENSOR"]
            minimum = float(params["MINIMUM"]) if "MINIMUM" in params else None
            maximum = float(params["MAXIMUM"]) if "MAXIMUM" in params else None
            if sensor == "heater_bed":
                if minimum is not None and self.printer.heater_bed.temperature < minimum:
                    self.printer.heater_bed.temperature = max(
                        minimum, self.printer.heater_bed.target
                    )
            elif sensor in self.printer:
                if minimum is not None:
                    if self.heat_to_deadband_min:
                        self.printer[sensor]["temperature"] = minimum
                    else:
                        self.printer[sensor]["temperature"] = max(
                            minimum, self.printer[sensor]["target"]
                        )
                elif maximum is not None and self.printer[sensor]["temperature"] > maximum:
                    self.printer[sensor]["temperature"] = maximum
                self._update_can_extrude(sensor)
        elif cmd == "INITIALIZE_TOOLCHANGER":
            if self.printer.toolchanger.status != "error":
                self.printer.toolchanger.status = "ready"
        elif cmd == "VERIFY_TOOL_DETECTED":
            req = int(params.get("T", self.printer.toolchanger.tool_number))
            if (
                self.fail_next_verify_tool == req
                or self.printer.toolchanger.detected_tool_number != req
            ):
                self.fail_next_verify_tool = None
                self.printer.toolchanger.status = "error"
                self._raise_error(f"VERIFY_TOOL_DETECTED failed for T{req}")
        elif cmd in ("SELECT_TOOL", "_SELECT_TOOL_BASE"):
            if "T" in params:
                tn = int(params["T"])
            else:
                tname = str(params["TOOL"])
                tn = self.printer.toolchanger.tool_numbers[self.printer.toolchanger.tool_names.index(tname)]
            self._simulate_select_tool(tn)
        elif cmd in ("UNSELECT_TOOL", "_UNSELECT_TOOL_BASE"):
            self._simulate_unselect_tool()
        elif cmd == "G28":
            self.printer.toolhead.homed_axes = "xyz"
            self.printer.toolhead.position.update(x=175.0, y=175.0, z=5.0)
            self.printer.gcode_move.gcode_position.update(x=175.0, y=175.0, z=5.0)
        elif cmd in ("_QUAD_GANTRY_LEVEL",):
            self.printer.quad_gantry_level.applied = True
        elif cmd in ("CARTOGRAPHER_TOUCH_HOME", "CARTOGRAPHER_TOUCH_HOME_RETRY"):
            self.printer.toolhead.position["z"] = 0.0
            self.printer.gcode_move.gcode_position["z"] = 0.0
        elif cmd == "BED_MESH_CALIBRATE":
            self.printer.bed_mesh.mesh_matrix = [[0.0, 0.0], [0.0, 0.0]]
        elif cmd == "BED_MESH_CLEAR":
            self.printer.bed_mesh.mesh_matrix = [[]]
        elif cmd == "SET_GCODE_OFFSET":
            for ax in ("X", "Y", "Z"):
                if ax in params:
                    self.printer.gcode_move.homing_origin[ax.lower()] = float(params[ax])
        elif cmd == "G90":
            self.relative_pos = False
        elif cmd == "G91":
            self.relative_pos = True
        elif cmd == "M82":
            self.relative_extrude = False
        elif cmd == "M83":
            self.relative_extrude = True
        elif cmd == "G92":
            if "E" in params:
                self.printer.toolhead.position["e"] = float(params["E"])
        elif cmd in ("G0", "G1", "ROUNDED_G0"):
            for ax in ("X", "Y", "Z"):
                if ax in params:
                    val = float(params[ax])
                    cur = float(self.printer.toolhead.position[ax.lower()])
                    new_v = cur + val if self.relative_pos else val
                    self.printer.toolhead.position[ax.lower()] = new_v
                    self.printer.gcode_move.gcode_position[ax.lower()] = new_v
            if "E" in params:
                e_val = float(params["E"])
                ext = self.printer.toolhead.extruder
                if e_val > 0 and ext:
                    if not self.printer[ext]["can_extrude"]:
                        self._raise_error(
                            f"Extrude below minimum temp on {ext} "
                            f"({self.printer[ext]['temperature']}C < 170C)"
                        )
                    tn = int(self.printer.toolchanger.tool_number)
                    sensor = self._active_sensor(tn)
                    if sensor is not None and not sensor.filament_detected:
                        self.extrude_while_empty_events.append((tn, e_val))
        elif cmd == "G4":
            self.dwell_ms += float(params.get("P", 0))
        elif cmd == "SET_LED":
            self.led_commands += 1
        elif cmd == "SET_FAN_SPEED":
            fan = params["FAN"]
            self.printer.setdefault(f"fan_generic {fan}", AttrDict())["speed"] = float(
                params.get("SPEED", 0)
            )
        elif cmd == "SET_PRESSURE_ADVANCE":
            ext = params.get("EXTRUDER", self.printer.toolhead.extruder)
            if ext and ext in self.printer:
                self.printer[ext]["pressure_advance"] = float(params.get("ADVANCE", 0))
        elif cmd == "SET_STEPPER_ENABLE":
            st = params.get("STEPPER", "")
            if st in self.printer:
                self.printer[st]["enabled"] = int(params.get("ENABLE", 1)) != 0
        elif cmd == "_SET_INPUT_SHAPER_BASE":
            self.shaper_calls.append(arg_str)
        elif cmd == "UPDATE_DELAYED_GCODE":
            gid = params["ID"].upper()
            dur = float(params.get("DURATION", 0))
            if dur <= 0:
                self.delayed_timers.pop(gid, None)
            else:
                self.delayed_timers[gid] = dur
        elif cmd == "START_TOOL_CRASH_DETECTION":
            self.crash_detection_active = True
        elif cmd == "STOP_TOOL_CRASH_DETECTION":
            self.crash_detection_active = False
        elif cmd == "PAUSE_BASE":
            self.printer.pause_resume.is_paused = True
            self.printer.print_stats.state = "paused"
            self.saved_pause_pos = dict(self.printer.toolhead.position)
        elif cmd == "RESUME_BASE":
            self.printer.pause_resume.is_paused = False
            self.printer.print_stats.state = "printing"
            if self.saved_pause_pos is not None:
                self.printer.toolhead.position.update(self.saved_pause_pos)
                self.printer.gcode_move.gcode_position.update(self.saved_pause_pos)
        elif cmd == "CANCEL_PRINT_BASE":
            self.printer.pause_resume.is_paused = False
            self.printer.print_stats.state = "cancelled"
            self.saved_pause_pos = None
        elif cmd == "CLEAR_PAUSE":
            self.printer.pause_resume.is_paused = False
            self.saved_pause_pos = None
        elif cmd == "SAVE_GCODE_STATE":
            name = params.get("NAME", "default")
            self.saved_gcode_states[name] = {
                "relative_pos": self.relative_pos,
                "relative_extrude": self.relative_extrude,
            }
        elif cmd == "RESTORE_GCODE_STATE":
            name = params.get("NAME", "default")
            if name in self.saved_gcode_states:
                st = self.saved_gcode_states[name]
                self.relative_pos = st["relative_pos"]
                self.relative_extrude = st["relative_extrude"]
        elif cmd == "_TOOLHEAD_PARK_PAUSE_CANCEL":
            self.printer.toolhead.position.update(x=180.0, y=120.0, z=30.0)
            self.printer.gcode_move.gcode_position.update(x=180.0, y=120.0, z=30.0)
        elif cmd in (
            "M117",
            "M400",
            "M220",
            "M221",
            "M106",
            "M84",
            "SET_IDLE_TIMEOUT",
            "SET_PAUSE_NEXT_LAYER",
            "SET_PAUSE_AT_LAYER",
            "_CLIENT_RETRACT",
            "_CLIENT_EXTRUDE",
            "_EXCLUDE_OBJECT_BASE",
            "M109.9999",
        ):
            pass

    def _simulate_select_tool(self, target_tn: int) -> None:
        cur_tn = int(self.printer.toolchanger.tool_number)
        if cur_tn == target_tn:
            return
        self.toolchanges += 1
        self.printer.toolchanger.status = "changing"
        target_tool = self.printer[f"tool T{target_tn}"]
        if cur_tn >= 0:
            cur_tool = self.printer[f"tool T{cur_tn}"]
            if "before_change_gcode" in self.tc_hooks:
                self._render_and_run(
                    self.tc_hooks["before_change_gcode"],
                    extra_ctx={"tool": cur_tool, "pickup_tool": target_tool},
                )
            if "dropoff_gcode" in self.tc_hooks:
                self._render_and_run(
                    self.tc_hooks["dropoff_gcode"],
                    extra_ctx={"tool": cur_tool, "pickup_tool": target_tool},
                )
            # KTC puts dropped-off tool at standby temp if it was heated
            cur_ext = cur_tool.extruder
            if float(self.printer[cur_ext]["target"]) > 0:
                self._set_extruder_temp(
                    cur_ext, float(cur_tool.params_standby_temp), reach_now=True
                )

        # Simulate pickup at dock coordinates
        self.printer.toolhead.position.update(
            x=float(target_tool.params_park_x),
            y=float(target_tool.params_park_y),
            z=float(target_tool.params_park_z),
        )
        self.printer.gcode_move.gcode_position.update(self.printer.toolhead.position)

        # Simulate pickup verification failure -> KTC error_gcode
        if self.fail_next_verify_tool == target_tn:
            self.fail_next_verify_tool = None
            self.printer.toolchanger.status = "error"
            self.printer.toolchanger.tool_number = target_tn
            self.printer.toolchanger.detected_tool_number = -1
            self.printer.toolhead.extruder = target_tool.extruder
            if "error_gcode" in self.tc_hooks:
                self._render_and_run(self.tc_hooks["error_gcode"])
            return

        # Pickup succeeded: real KTC-Easy runs after_change_gcode while status is STILL "changing"
        self.printer.toolchanger.tool_number = target_tn
        self.printer.toolchanger.detected_tool_number = target_tn
        self.printer.toolhead.extruder = target_tool.extruder
        # Move back to safe_y after pickup
        self.printer.toolhead.position["y"] = float(target_tool.params_safe_y)
        self.printer.gcode_move.gcode_position["y"] = float(target_tool.params_safe_y)
        if "after_change_gcode" in self.tc_hooks:
            self._render_and_run(
                self.tc_hooks["after_change_gcode"], extra_ctx={"tool": target_tool}
            )
        if self.printer.toolchanger.status == "changing":
            self.printer.toolchanger.status = "ready"

    def _simulate_unselect_tool(self) -> None:
        cur_tn = int(self.printer.toolchanger.tool_number)
        if cur_tn < 0:
            return
        cur_tool = self.printer[f"tool T{cur_tn}"]
        if self.fail_next_unselect:
            self.fail_next_unselect = False
            self.printer.toolchanger.status = "error"
            return
        if "dropoff_gcode" in self.tc_hooks:
            self._render_and_run(
                self.tc_hooks["dropoff_gcode"],
                extra_ctx={"tool": cur_tool, "pickup_tool": None},
            )
        self.printer.toolchanger.tool_number = -1
        self.printer.toolchanger.detected_tool_number = -1
        self.printer.toolchanger.status = "ready"
        # Real Klipper kinematics/extruder.py retains last active extruder name on unselect

    def trigger_delayed_gcode(self, name: str) -> None:
        key = name.upper()
        self.delayed_timers.pop(key, None)
        self._render_and_run(self.delayed_gcodes[key])

    def trigger_idle_timeout(self) -> None:
        self.printer.idle_timeout.state = "Idle"
        assert self.idle_timeout_tpl is not None
        self._render_and_run(self.idle_timeout_tpl)

    def trigger_runout_edge(self, tn: int) -> None:
        """Simulate legacy-tool-sensors.cfg runout_gcode (schedules _FILTER_RUNOUT_Tn)."""
        self.set_filament(tn, False)
        self.delayed_timers[f"_FILTER_RUNOUT_T{tn}"] = 0.5

    def start_5color_print(
        self,
        initial_tool: int = 2,
        temp: int = 250,
        bed_temp: int = 100,
        used_tools: tuple[int, ...] = (0, 1, 2, 3, 4),
    ) -> None:
        self.printer.print_stats.state = "printing"
        t_args = " ".join(f"T{tn}_TEMP={temp}" for tn in used_tools)
        self.run_line(
            f"PRINT_START TOOL={initial_tool} TOOL_TEMP={temp} BED_TEMP={bed_temp} "
            f"MATERIAL=ABS SOAK=0 {t_args}"
        )


class MultiColorLifecycleAndRiskTests(unittest.TestCase):
    """End-to-end multi-color simulations and risk proofs."""

    def test_full_5color_lifecycle_mode_a_invariants(self) -> None:
        """Full 5-color print (TOOL=2, T0..T4 used) completes cleanly with all safety invariants."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100)

        # After PRINT_START: initial tool T2 mounted, printing state active, crash detection ON
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "printing")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["used_tool_count"], 5)
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertTrue(sim.crash_detection_active)
        self.assertEqual(sim.printer.extruder2.target, 250.0)
        # Non-initial tools returned to standby 150 C after priming
        for ext in ("extruder", "extruder1", "extruder3", "extruder4"):
            self.assertEqual(sim.printer[ext]["target"], 150.0)

        # Simulate multi-color layer swaps: T2 -> T0 -> T4 -> T1 -> T3 -> T2
        for tn in (0, 4, 1, 3, 2):
            sim.run_line(f"M104 T{tn} S250")
            sim.run_line(f"T{tn}")
            sim.run_line(f"M109 T{tn} S250")
            sim.run_line("G1 X120 Y120 E2.5 F3000")
            self.assertTrue(sim.crash_detection_active)
            self.assertEqual(sim.printer.toolchanger.tool_number, tn)

        # End print
        sim.run_line("PRINT_END")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "idle")
        self.assertEqual(sim.printer.toolchanger.tool_number, -1)
        self.assertFalse(sim.crash_detection_active)
        self.assertEqual(sim.printer.heater_bed.target, 0.0)
        for tn in range(5):
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            self.assertEqual(sim.printer[ext]["target"], 0.0)
            self.assertEqual(sim.printer[ext]["pressure_advance"], 0.0)
            self.assertFalse(sim.printer[ext]["enabled"])
            self.assertEqual(sim.printer[f"fan_generic T{tn}_part_fan"]["speed"], 0.0)
        self.assertEqual(sim.delayed_timers.get("BED_FAN_OFF_DELAY"), 180.0)

    def test_mc01_fix_after_change_pauses_on_empty_filament_sensor(self) -> None:
        """MC-01 (P1 FIXED): Mounting a tool with empty filament sensor during printing pauses immediately."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1, 2))

        # Case A: T1 runs out, debounce races with toolchange to T2
        sim.trigger_runout_edge(1)
        sim.run_line("M104 T2 S250")
        sim.run_line("T2")
        sim.run_line("M109 T2 S250")
        sim.trigger_delayed_gcode("_FILTER_RUNOUT_T1")
        self.assertFalse(sim.printer.pause_resume.is_paused)

        # Case B: Switching back to T1 defers runout until KTC finishes swap (B1 / MC-01)
        sim.run_line("M104 T1 S250")
        sim.run_line("T1")
        if "_AFC_POST_SWAP_RUNOUT_CHECK" in sim.delayed_timers:
            sim.trigger_delayed_gcode("_AFC_POST_SWAP_RUNOUT_CHECK")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "paused")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["paused_tool"], 1)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)
        self.assertEqual(sim._tool_pos_tuple(), (180.0, 120.0, 30.0))
        self.assertEqual(sim.extrude_while_empty_events, [])

    def test_mc02_fix_mid_toolchange_pickup_error_blocks_resume_from_dock(self) -> None:
        """MC-02 (P1 FIXED): Pickup failure inside dock sets paused_tool=-1 and blocks RESUME."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(1, 2))
        sim.run_line("G1 X150 Y150 Z12.4 E1.0 F3000")

        # Simulate pickup failure on T2 inside dock (Y=0, Z=331)
        sim.run_line("M104 T2 S250")
        sim.fail_next_verify_tool = 2
        sim.run_line("T2")

        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["paused_tool"], -1)
        # Even if operator reseats T2, CONFIRM_TOOL_RECOVERY and RESUME must refuse and advise CANCEL_PRINT
        sim.printer.toolchanger.status = "ready"
        sim.printer.toolchanger.detected_tool_number = 2
        sim.responses.clear()
        sim.run_line("CONFIRM_TOOL_RECOVERY")
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        sim.run_line("RESUME")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertTrue(any("CANCEL_PRINT" in msg for _, msg in sim.responses))

    def test_mc03_fix_m109_deadband_clamps_wait_min_to_min_extrude_temp(self) -> None:
        """MC-03 (P1 FIXED): M109 at 170C clamps MINIMUM to min_extrude_temp (170C) -> no cold extrude abort."""
        sim = MultiColorSim(mode="A")
        sim.heat_to_deadband_min = True
        sim.printer.print_stats.state = "printing"
        sim.run_line("PRINT_START TOOL=0 TOOL_TEMP=170 BED_TEMP=60 MATERIAL=PLA SOAK=0 T0_TEMP=170")
        self.assertEqual(sim.printer.toolchanger.status, "ready")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "printing")
        self.assertGreaterEqual(sim.printer.extruder.temperature, 170.0)
        self.assertTrue(sim.printer.extruder.can_extrude)

    def test_mc04_fix_resume_restores_temp_when_dropped_during_non_idle_pause(self) -> None:
        """MC-04 (P2 FIXED): Manual temp drop to 185C during PAUSE -> RESUME restores saved 250C."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("PAUSE")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertFalse(sim.printer["gcode_macro RESUME"]["idle_state"])

        # Operator lowers T2 to 185C (above 170C min_extrude_temp) to clear clog, forgets to restore 250C
        sim._set_extruder_temp("extruder2", 185.0, reach_now=True)
        sim.run_line("RESUME")

        # RESUME automatically restored 250C before resuming!
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer.extruder2.target, 250.0)
        self.assertEqual(sim.printer.extruder2.temperature, 250.0)

    def test_mc05_fix_resume_after_idle_timeout_rewarms_parked_used_tools_to_standby(self) -> None:
        """MC-05 (P2 FIXED): PAUSE -> idle_timeout -> RESUME restores active tool to 250C and parked used tools to 150C."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2, 4))
        sim.run_line("PAUSE")
        sim.trigger_idle_timeout()

        for ext in ("extruder", "extruder1", "extruder2", "extruder3", "extruder4"):
            self.assertEqual(sim.printer[ext]["target"], 0.0)
        self.assertEqual(sim.printer.heater_bed.target, 100.0)

        sim.run_line("RESUME")
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer.extruder2.target, 250.0)
        # Used parked tools (T0, T4) re-warmed to standby 150C; unused tools (T1, T3) stay at 0C!
        self.assertEqual(sim.printer.extruder.target, 150.0)
        self.assertEqual(sim.printer.extruder4.target, 150.0)
        self.assertEqual(sim.printer.extruder1.target, 0.0)
        self.assertEqual(sim.printer.extruder3.target, 0.0)

    def test_mc06_fix_mid_prime_lines_abort_shuts_off_hotends_and_resets_starting(self) -> None:
        """MC-06 (P2 FIXED): Filament empty on T1 mid-PRIME_LINES shuts off all tool hotends and resets _PRINT_STATE."""
        sim2 = MultiColorSim(mode="A")
        sim2.printer.print_stats.state = "printing"
        sim2.printer["gcode_macro _PRINT_STATE"]["state"] = "starting"
        sim2.printer.heater_bed.target = 100.0
        sim2.printer.heater_bed.temperature = 100.0
        sim2.set_filament(1, False)
        with self.assertRaises(KlipperCommandError):
            sim2.run_line("PRIME_LINES INITIAL_TOOL=2 T0_TEMP=250 T1_TEMP=250 T2_TEMP=250")
        # All tool hotends were turned off and _PRINT_STATE was reset to idle before aborting!
        for ext in ("extruder", "extruder1", "extruder2", "extruder3", "extruder4"):
            self.assertEqual(sim2.printer[ext]["target"], 0.0)
        self.assertEqual(sim2.printer["gcode_macro _PRINT_STATE"]["state"], "idle")

    def test_mc07_fix_pause_warns_on_standby_target_and_resume_refuses_early(self) -> None:
        """MC-07 (P2 FIXED): PAUSE warns when target < min_extrude_temp; RESUME refuses early without waiting on M109."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim._set_extruder_temp("extruder2", 150.0, reach_now=True)
        sim.responses.clear()
        sim.run_line("PAUSE")
        self.assertTrue(
            any("below min_extrude_temp" in msg for rtype, msg in sim.responses if rtype == "error")
        )
        sim.trigger_idle_timeout()
        sim.responses.clear()
        log_before = len(sim.log)
        sim.run_line("RESUME")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertTrue(
            any("below min_extrude_temp" in msg for rtype, msg in sim.responses if rtype == "error")
        )
        # Did NOT waste time calling M109 S150
        self.assertFalse(any(cmd.startswith("M109") for cmd in sim.log[log_before:]))

    def test_mc08_fix_zero_led_sync_dwell_overhead_on_toolchange(self) -> None:
        """MC-08 (P3 FIXED): after_change_gcode omits redundant _SYNC_INACTIVE_LEDS -> 0 ms dwell across 100 swaps."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=0, temp=250, bed_temp=100, used_tools=(0, 1, 2, 3, 4))
        dwell_before = sim.dwell_ms
        leds_before = sim.led_commands
        for i in range(100):
            tn = (i + 1) % 5
            sim.run_line(f"T{tn}")
        dwell_added = sim.dwell_ms - dwell_before
        leds_added = sim.led_commands - leds_before
        # 0ms dwell added (was 4000ms); 9 SET_LED commands per swap (before+dropoff+after, was 21)
        self.assertEqual(dwell_added, 0.0)
        self.assertEqual(leds_added, 900)

    def test_obs01_m109_skips_redundant_wait_when_already_in_deadband(self) -> None:
        """OBS-01 (FIXED): M109 updates target but skips redundant TEMPERATURE_WAIT when already in deadband."""
        sim = MultiColorSim(mode="A")
        sim._set_extruder_temp("extruder1", 260.0, reach_now=True)
        sim.printer.toolchanger.tool_number = 1
        sim.printer.toolhead.extruder = "extruder1"
        log_before = len(sim.log)
        sim.run_line("M109 S260 T1")
        emitted = sim.log[log_before:]
        self.assertTrue(any(line.startswith("SET_HEATER_TEMPERATURE HEATER=extruder1 TARGET=260") for line in emitted))
        self.assertFalse(any(line.startswith("TEMPERATURE_WAIT") for line in emitted))

        # When outside deadband (e.g. 240C vs target 260C), TEMPERATURE_WAIT MUST still execute
        sim._set_extruder_temp("extruder1", 240.0, reach_now=True)
        log_before2 = len(sim.log)
        sim.run_line("M109 S260 T1")
        emitted2 = sim.log[log_before2:]
        self.assertTrue(any(line.startswith("TEMPERATURE_WAIT SENSOR=extruder1") for line in emitted2))

    def test_obs02_after_change_arms_crash_detection_after_input_shaper(self) -> None:
        """OBS-02 (FIXED): after_change_gcode applies SET_INPUT_SHAPER before arming START_CRASH_DETECTION."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=0, temp=250, bed_temp=100, used_tools=(0, 2))
        log_before = len(sim.log)
        sim.run_line("T2")
        emitted = sim.log[log_before:]
        shaper_idx = next(i for i, line in enumerate(emitted) if line.startswith("_SET_INPUT_SHAPER_BASE"))
        crash_idx = next(i for i, line in enumerate(emitted) if line == "START_TOOL_CRASH_DETECTION")
        self.assertLess(shaper_idx, crash_idx)

    def test_accidental_ui_macro_clicks_soft_reject_during_multicolor_print(self) -> None:
        """All user maintenance/calibration macros soft-reject without KTC uninitialization while printing/paused."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 1, 2, 3, 4))

        dangerous_ui_commands = [
            "G32",
            "QUAD_GANTRY_LEVEL",
            "PRINT_START TOOL=0 TOOL_TEMP=220 BED_TEMP=60",
            "CLEAN_NOZZLE MODE=DEEP TEMP=150",
            "PRIME_LINES INITIAL_TOOL=0 T0_TEMP=220",
            "TOOL_ALIGN_START",
            "TOOL_ALIGN_TEST",
            "TOOL_ALIGN_DONE",
            "TOOL_BED_MESH_CALIBRATE",
            "CALIBRATE_Z_OFFSETS TOOLS=T1",
            "CALIBRATE_MOVE_OVER_PROBE",
            "CALIBRATE_ALL_OFFSETS",
            "EXCLUDE_OBJECT NAME=part_a",
            "RESET_PRINT_STATE",
            "START_DRYER MATERIAL=ABS",
            "TEST_SPEED",
            "MEASURE_TOOL_HEATUP TOOL=0",
            "_BT_KEY LANE=0 EDGE=DOWN",
        ]
        for cmd in dangerous_ui_commands:
            sim.responses.clear()
            sim.run_line(cmd)
            self.assertEqual(
                sim.printer.toolchanger.status,
                "ready",
                f"{cmd} must not uninitialize KTC during multi-color print",
            )
            self.assertTrue(
                any(rtype == "error" for rtype, _ in sim.responses),
                f"{cmd} should soft-reject with RESPOND TYPE=error",
            )

    def test_print_end_dock_failure_still_shuts_down_all_5_tools(self) -> None:
        """Even if UNSELECT_TOOL fails in PRINT_END, all 5 heaters/fans/PA/steppers shut down and LEDs go error."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=3, temp=250, bed_temp=100, used_tools=(0, 1, 2, 3, 4))
        for tn in range(5):
            sim.printer[f"fan_generic T{tn}_part_fan"]["speed"] = 0.8
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            sim.printer[ext]["pressure_advance"] = 0.04

        sim.fail_next_unselect = True
        sim.run_line("PRINT_END")

        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "idle")
        for tn in range(5):
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            self.assertEqual(sim.printer[ext]["target"], 0.0)
            self.assertEqual(sim.printer[ext]["pressure_advance"], 0.0)
            self.assertFalse(sim.printer[ext]["enabled"])
            self.assertEqual(sim.printer[f"fan_generic T{tn}_part_fan"]["speed"], 0.0)
        self.assertIn("_SET_LED_STATUS_ERROR", sim.log)

    def test_mode_b_tool_crash_confirm_recovery_and_resume(self) -> None:
        """Mode B: tool_crash -> hotends off -> CONFIRM_TOOL_RECOVERY -> RESUME restores heat and resumes."""
        sim = MultiColorSim(mode="B")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2, 4))

        # Trigger mid-print tool crash on T2
        sim.printer.toolchanger.status = "error"
        sim.printer.toolchanger.detected_tool_number = -1
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertTrue(sim.printer["gcode_macro RESUME"]["idle_state"])
        for tn in range(5):
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            self.assertEqual(sim.printer[ext]["target"], 0.0)
        self.assertEqual(sim.printer.heater_bed.target, 100.0)

        # Direct RESUME is refused in Mode B while _TOOL_RECOVERY == 1
        sim.run_line("RESUME")
        self.assertTrue(sim.printer.pause_resume.is_paused)

        # Operator reseats T2 and confirms recovery
        sim.printer.toolchanger.status = "ready"
        sim.printer.toolchanger.detected_tool_number = 2
        sim.run_line("CONFIRM_TOOL_RECOVERY")
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

        # Now RESUME restores T2 to 250C and resumes print
        sim.run_line("RESUME")
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer.extruder2.target, 250.0)
        self.assertFalse(sim.printer["gcode_macro RESUME"]["idle_state"])
        self.assertEqual(sim.printer["gcode_macro BT_AFC_STATUS"]["resume_count"], 1)

    def test_mc09_fix_mode_b_button_down_ignored_during_print(self) -> None:
        """MC-09 (P3 FIXED): Mode B _WGB_BTN_DISPATCH ignores DOWN while printing (timestamp stays 0.0)."""
        sim = MultiColorSim(mode="B")
        sim.start_5color_print(initial_tool=0, temp=250, bed_temp=100, used_tools=(0, 1))
        sim.printer.toolhead.estimated_print_time = 200.0
        sim.run_line("_WGB_BTN_DISPATCH LANE=1 EDGE=DOWN")
        self.assertEqual(sim.printer["gcode_macro _WGB_BTN_DISPATCH"]["afc_down"][1], 0.0)

    # --- Mode B + BoxTurtle AFC Multi-Color Predictive Risk Suite (MCB-02 .. MCB-07) ---

    def test_mcb02_afc_fault_during_prime_lines_aborts_startup_and_shuts_off_heaters(self) -> None:
        """MCB-02 (P0): AFC fault during PRIME_LINES T1 swap must abort startup, turn off heaters, and reset state."""
        for after_physical in (False, True):
            with self.subTest(after_physical_swap=after_physical):
                sim = MultiColorSim(mode="B")
                sim.fail_next_afc_swap = 1
                sim.fail_afc_after_physical_swap = after_physical
                with self.assertRaises(KlipperCommandError):
                    sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 1, 2))
                self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "idle")
                self.assertFalse(sim.printer.pause_resume.is_paused)
                # A1: _TOOL_RECOVERY stays latched when crash guard fired; never auto-cleared during abort
                expected_recovery = 0 if after_physical else 1
                self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], expected_recovery)
                for tn in range(5):
                    ext = "extruder" if tn == 0 else f"extruder{tn}"
                    self.assertEqual(sim.printer[ext]["target"], 0.0)
                self.assertEqual(sim.printer.heater_bed.target, 0.0)
                self.assertFalse(sim.printer.AFC.error_state)

    def test_mcb03_print_start_rejects_desynced_or_unloaded_afc_lane_before_homing(self) -> None:
        """MCB-03 (P1): PRINT_START in Mode B must reject when EBB sensor is True but AFC lane binding is missing."""
        sim = MultiColorSim(mode="B")
        # EBB2 switch has a broken tail (True), but AFC_extruder extruder2 has lane_loaded=None
        sim.printer["AFC_extruder extruder2"]["lane_loaded"] = None
        sim.printer["AFC_stepper lane2"]["tool_loaded"] = False
        with self.assertRaises(KlipperCommandError):
            sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "idle")

        # When AFC.bypass_state is explicitly True, manual bypass print is still allowed
        sim_bypass = MultiColorSim(mode="B")
        sim_bypass.printer.AFC.bypass_state = True
        sim_bypass.printer["AFC_extruder extruder2"]["lane_loaded"] = None
        sim_bypass.printer["AFC_stepper lane2"]["tool_loaded"] = False
        sim_bypass.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        self.assertEqual(sim_bypass.printer["gcode_macro _PRINT_STATE"]["state"], "printing")

    def test_mcb04_mode_b_heater_shutdown_and_low_temp_prime_resist_afc_m104_m109_hijack(self) -> None:
        """MCB-04 (P1): Mode B shuts off heaters even if AFC map is cleared and clamps 172C prime >= 170C."""
        # Part A: Low-temp 172C print starting from 168C must NOT cold-extrude in PRIME_LINES
        sim = MultiColorSim(mode="B")
        sim._set_extruder_temp("extruder", 168.0, reach_now=True)
        sim.printer.extruder.can_extrude = False
        sim.heat_to_deadband_min = True
        sim.start_5color_print(initial_tool=0, temp=172, bed_temp=60, used_tools=(0,))
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "printing")
        self.assertGreaterEqual(sim.printer.extruder.temperature, 170.0)

        # Part B: Even if AFC map for T0..T4 was cleared/unmapped, PRINT_END still turns off all 5 hotends
        sim.afc_tool_map.clear()
        sim.run_line("PRINT_END")
        for tn in range(5):
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            self.assertEqual(sim.printer[ext]["target"], 0.0)

    def test_mcb05_mode_b_print_end_and_cancel_deactivate_lanes_spool_and_afc_error(self) -> None:
        """MCB-05 (P1): PRINT_END deactivates AFC steppers/buffers/Spoolman; CANCEL_PRINT clears AFC error state."""
        sim = MultiColorSim(mode="B")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2, 4))
        self.assertTrue(sim.printer["AFC_stepper lane2"]["stepper_enabled"])
        self.assertTrue(sim.printer["AFC_stepper lane2"]["buffer_enabled"])
        self.assertEqual(sim.active_spool_id, 102)

        sim.run_line("PRINT_END")
        self.assertEqual(sim.printer.toolchanger.tool_number, -1)
        self.assertIsNone(sim.active_spool_id)
        for tn in range(5):
            st = sim.printer[f"AFC_stepper lane{tn}"]
            self.assertFalse(st["stepper_enabled"], f"lane{tn} stepper stayed energized after PRINT_END")
            self.assertFalse(st["buffer_enabled"], f"lane{tn} buffer stayed armed after PRINT_END")
            self.assertFalse(st["synced_to_extruder"], f"lane{tn} stayed synced after PRINT_END")
            # Filament remains marked loaded in toolhead for the next print
            self.assertTrue(st["tool_loaded"])

        # Part B: CANCEL_PRINT after an AFC error pause clears AFC.error_state / position_saved / in_toolchange
        sim2 = MultiColorSim(mode="B")
        sim2.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim2.printer.AFC.error_state = True
        sim2.printer.AFC.position_saved = True
        sim2.printer.AFC.current_state = "Error"
        sim2.run_line("PAUSE")
        sim2.run_line("CANCEL_PRINT")
        self.assertFalse(sim2.printer.AFC.error_state)
        self.assertFalse(sim2.printer.AFC.position_saved)
        self.assertEqual(sim2.printer.AFC.current_state, "Idle")

    def test_mcb06_resume_restores_low_temp_print_when_cooled_just_below_min_extrude(self) -> None:
        """MCB-06 (P2): Print at 173C cooled to 169C (<170C min_extrude, delta 4C < 5C) still reheats on RESUME."""
        for mode in ("A", "B"):
            with self.subTest(mode=mode):
                sim = MultiColorSim(mode=mode)
                sim.start_5color_print(initial_tool=1, temp=173, bed_temp=60, used_tools=(0, 1))
                sim.run_line("PAUSE")
                # Temperature drifts/drops 4C to 169C (below 170C min_extrude_temp!)
                sim._set_extruder_temp("extruder1", 169.0, reach_now=True)
                self.assertFalse(sim.printer.extruder1.can_extrude)
                sim.run_line("RESUME")
                self.assertFalse(sim.printer.pause_resume.is_paused)
                self.assertEqual(sim.printer.extruder1.target, 173.0)
                self.assertGreaterEqual(sim.printer.extruder1.temperature, 170.0)
                self.assertTrue(sim.printer.extruder1.can_extrude)

    def test_mcb07_mode_b_empty_tool_on_swap_pauses_cleanly_without_false_tool_crash(self) -> None:
        """MCB-07 (P1): Swapping to an empty tool in Mode B pauses as normal runout, NOT _TOOL_CRASH_SAFE_PAUSE."""
        sim = MultiColorSim(mode="B")
        sim.start_5color_print(initial_tool=0, temp=250, bed_temp=100, used_tools=(0, 2))

        # T2 runs out / slips out while docked
        sim.set_filament(2, False)
        sim.run_line("M104 T2 S250")
        sim.run_line("T2")
        # Either via post-swap delayed_gcode or the immediately following M109, print pauses cleanly
        if "_AFC_POST_SWAP_RUNOUT_CHECK" in sim.delayed_timers:
            sim.trigger_delayed_gcode("_AFC_POST_SWAP_RUNOUT_CHECK")
        else:
            sim.run_line("M109 T2 S250")

        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "paused")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["paused_tool"], 2)
        # Must NOT have triggered _TOOL_CRASH_SAFE_PAUSE (_TOOL_RECOVERY must stay 0, hotend kept hot & parked!)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)
        self.assertEqual(sim.printer.extruder2.target, 250.0)
        self.assertEqual(sim._tool_pos_tuple(), (180.0, 120.0, 30.0))

    def test_full_5color_lifecycle_mode_b_afc_invariants(self) -> None:
        """End-to-end 5-color Mode B + BoxTurtle AFC lifecycle: swaps, buffer/spool sync, runout recovery, teardown."""
        sim = MultiColorSim(mode="B")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 1, 2, 3, 4))

        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "printing")
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertEqual(sim.active_spool_id, 102)
        self.assertTrue(sim.printer["AFC_stepper lane2"]["stepper_enabled"])
        self.assertTrue(sim.printer["AFC_stepper lane2"]["buffer_enabled"])

        # Cycle across all 5 tools/lanes: verify exclusive lane/buffer/spoolman activation and Y=120 dock exit
        for tn in (0, 4, 1, 3, 2):
            sim.run_line(f"M104 T{tn} S250")
            sim.run_line(f"T{tn}")
            # MCB-01 invariant: after T{tn}, shuttle sits safely at params_safe_y (Y=120), NOT dragged back over part
            self.assertEqual(sim.printer.toolhead.position["y"], 120.0)
            sim.run_line(f"M109 T{tn} S250")
            sim.run_line("G1 X160 Y160 E3.0 F3000")
            self.assertEqual(sim.active_spool_id, 100 + tn)
            for other in range(5):
                st = sim.printer[f"AFC_stepper lane{other}"]
                self.assertEqual(st["stepper_enabled"], other == tn)
                self.assertEqual(st["buffer_enabled"], other == tn)

        # Simulate AFC runout pause on T2 -> operator reloads T2 -> RESUME clears AFC error & increments resume_count
        sim.printer.AFC.error_state = True
        sim.printer.AFC.position_saved = True
        sim.printer.AFC.current_state = "Error"
        sim.set_filament(2, False)
        sim.run_line("PAUSE")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        # RESUME while T2 still empty is refused and keeps AFC error_state latched
        sim.run_line("RESUME")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertTrue(sim.printer.AFC.error_state)

        # Reload T2 and RESUME -> succeeds, clears AFC.error_state, increments BT_AFC_STATUS.resume_count
        sim.set_filament(2, True)
        sim.run_line("RESUME")
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertFalse(sim.printer.AFC.error_state)
        self.assertEqual(sim.printer["gcode_macro BT_AFC_STATUS"]["resume_count"], 1)

        # Accidental BoxTurtle eject button press during active Mode B print soft-rejects
        sim.responses.clear()
        sim.run_line("_AFC_BTN_PRESS LANE=0")
        self.assertTrue(any(rt == "error" for rt, _ in sim.responses))
        self.assertEqual(sim.printer.toolchanger.status, "ready")

        # Complete print -> all 5 heaters, part fans, extruder steppers, AFC steppers/buffers, and Spoolman cleared
        sim.run_line("PRINT_END")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "idle")
        self.assertEqual(sim.printer.toolchanger.tool_number, -1)
        self.assertIsNone(sim.active_spool_id)
        for tn in range(5):
            ext = "extruder" if tn == 0 else f"extruder{tn}"
            self.assertEqual(sim.printer[ext]["target"], 0.0)
            self.assertFalse(sim.printer[ext]["enabled"])
            self.assertFalse(sim.printer[f"AFC_stepper lane{tn}"]["stepper_enabled"])
            self.assertFalse(sim.printer[f"AFC_stepper lane{tn}"]["buffer_enabled"])

    # --- Voron-Audit-000576 Regression Suite (A2, A4, B2..B8, C3, C4) ---

    def test_a2_tool_macros_refuse_swap_while_tool_recovery_active(self) -> None:
        """A2: T0..T4 soft-reject when _TOOL_RECOVERY.required == 1 so no dock motion occurs."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 1, 2))
        sim.printer["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        sim.run_line("PAUSE")
        for tn in range(5):
            sim.responses.clear()
            log_before = len(sim.log)
            sim.run_line(f"T{tn}")
            self.assertEqual(sim.printer.toolchanger.tool_number, 2)
            self.assertFalse(any(cmd.startswith("SELECT_TOOL") for cmd in sim.log[log_before:]))
            self.assertTrue(any(rt == "error" for rt, _ in sim.responses))

    def test_a4_crash_pause_shuts_off_hotends_before_print_paused_and_retract(self) -> None:
        """A4: _TOOL_CRASH_SAFE_PAUSE turns off all hotends immediately after PAUSE_BASE before LED/retract."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        log_before = len(sim.log)
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        emitted = sim.log[log_before:]
        pause_idx = emitted.index("PAUSE_BASE")
        heat_off_idx = next(
            i for i, line in enumerate(emitted) if line == "SET_HEATER_TEMPERATURE HEATER=extruder2 TARGET=0"
        )
        paused_hook_idx = next(i for i, line in enumerate(emitted) if line.startswith("_PRINT_PAUSED"))
        self.assertLess(heat_off_idx, pause_idx)
        self.assertLess(heat_off_idx, paused_hook_idx)

    def test_b2_prime_lines_extrude_rechecks_sensor_after_m109(self) -> None:
        """B2: _PRIME_LINES_EXTRUDE aborts and turns off hotends if sensor goes empty during M109 wait."""
        sim = MultiColorSim(mode="A")
        sim.printer.print_stats.state = "printing"
        sim.printer["gcode_macro _PRINT_STATE"]["state"] = "starting"
        sim._set_extruder_temp("extruder1", 250.0, reach_now=True)
        sim.printer.toolchanger.tool_number = 1
        sim.printer.toolchanger.detected_tool_number = 1
        sim.printer.toolhead.extruder = "extruder1"
        sim.set_filament(1, False)
        with self.assertRaises(KlipperCommandError):
            sim.run_line("_PRIME_LINES_EXTRUDE T=1 SLOT=0 COUNT=2 FINAL=0")
        self.assertEqual(sim.printer.extruder1.target, 0.0)
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "idle")
        self.assertEqual(sim.extrude_while_empty_events, [])

    def test_b3_m109_without_t_refuses_positive_heat_when_shuttle_empty(self) -> None:
        """B3: M109 S210 without T= when toolchanger.tool_number == -1 refuses to heat docked extruder."""
        sim = MultiColorSim(mode="A")
        sim.printer.toolchanger.tool_number = -1
        sim.printer.toolchanger.detected_tool_number = -1
        sim.printer.toolhead.extruder = "extruder2"
        sim.responses.clear()
        log_before = len(sim.log)
        sim.run_line("M109 S210")
        self.assertFalse(any(cmd.startswith("M109.9999") for cmd in sim.log[log_before:]))
        self.assertTrue(any(rt == "error" for rt, _ in sim.responses))
        self.assertEqual(sim.printer.extruder2.target, 0.0)

    def test_b4_print_end_marks_finish_error_when_motion_skipped(self) -> None:
        """B4: PRINT_END with mismatched tool sensor sets finish_error=1 and shows error LED, not Complete."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim.printer.toolchanger.detected_tool_number = -1
        sim.run_line("PRINT_END")
        self.assertIn("_SET_LED_STATUS_ERROR", sim.log)
        self.assertNotIn("_SET_LED_STATUS_COMPLETE", sim.log)

    def test_b5_print_start_quotes_material_with_space_and_blocks_stale_sd_start(self) -> None:
        """B5: MATERIAL with spaces ('ABS GF') parses cleanly; stale starting during SD print raises error."""
        sim = MultiColorSim(mode="A")
        sim.printer.print_stats.state = "printing"
        sim.run_line('PRINT_START TOOL=0 TOOL_TEMP=250 BED_TEMP=100 MATERIAL="ABS GF" SOAK=0 T0_TEMP=250')
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "printing")
        self.assertTrue(any('MATERIAL="ABS GF"' in line for line in sim.log))

        sim2 = MultiColorSim(mode="A")
        sim2.printer.print_stats.state = "printing"
        sim2.printer["gcode_macro _PRINT_STATE"]["state"] = "starting"
        with self.assertRaises(KlipperCommandError):
            sim2.run_line("PRINT_START TOOL=0 TOOL_TEMP=250 BED_TEMP=100 T0_TEMP=250")

    def test_b6_resume_allows_manual_hot_temp_after_150c_standby_capture(self) -> None:
        """B6: PAUSE captures 150C standby -> idle_timeout -> operator manually heats to 250C -> RESUME succeeds."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim._set_extruder_temp("extruder2", 150.0, reach_now=True)
        sim.run_line("PAUSE")
        sim.trigger_idle_timeout()
        sim._set_extruder_temp("extruder2", 250.0, reach_now=True)
        sim.run_line("RESUME")
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer.extruder2.target, 250.0)

    def test_b7_resume_finalize_rejects_non_positive_velocity_before_state_changes(self) -> None:
        """B7: _RESUME_FINALIZE with VELOCITY=0 refuses before clearing _TOOL_RECOVERY or extruding."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("PAUSE")
        sim.printer["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        sim.responses.clear()
        log_before = len(sim.log)
        sim.run_line("_RESUME_FINALIZE VELOCITY=0")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertFalse(any(cmd.startswith("_CLIENT_EXTRUDE") for cmd in sim.log[log_before:]))
        self.assertTrue(any(rt == "error" for rt, _ in sim.responses))

    def test_b8_resume_clears_stale_tool_crash_m117_banner(self) -> None:
        """B8: _LED_RESUME_WRAPPER emits M117 Printing to clear stale crash message."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim.run_line("PAUSE")
        log_before = len(sim.log)
        sim.run_line("RESUME")
        self.assertIn("M117 Printing", sim.log[log_before:])

    def test_c4_test_speed_rejects_manual_y_min_below_safe_y_and_lifts_z_first(self) -> None:
        """C4: TEST_SPEED rejects Y_MIN=30 on StealthChanger and lifts Z before initial XY travel."""
        sim = MultiColorSim(mode="A")
        sim.printer.quad_gantry_level.applied = True
        with self.assertRaises(KlipperCommandError):
            sim.run_line("TEST_SPEED Y_MIN=30")
        sim2 = MultiColorSim(mode="A")
        sim2.printer.quad_gantry_level.applied = True
        log_before = len(sim2.log)
        sim2.run_line("TEST_SPEED ITERATIONS=1")
        emitted = sim2.log[log_before:]
        z_idx = next(i for i, line in enumerate(emitted) if line.startswith("G0 Z"))
        xy_idx = next(i for i, line in enumerate(emitted) if line.startswith("G1 X"))
        self.assertLess(z_idx, xy_idx)

    def test_n1_crash_macro_handles_sd_paused_before_pause_base_and_cools_even_on_error(self) -> None:
        """N1: If SD stops before crash macro (print_stats=paused, is_paused=False), hotends cool and PAUSE_BASE runs."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim.printer.print_stats.state = "paused"
        sim.printer.pause_resume.is_paused = False
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "paused")
        for i in range(5):
            ext = "extruder" if i == 0 else f"extruder{i}"
            self.assertEqual(sim.printer[ext]["target"], 0.0)

        # Even if PAUSE_BASE fails, hotends must already be set to 0C
        sim2 = MultiColorSim(mode="A")
        sim2.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim2.printer.print_stats.state = "paused"
        sim2.printer.pause_resume.is_paused = False
        sim2.printer.configfile.config["gcode_macro PAUSE"]["rename_existing"] = "MISSING"
        with self.assertRaises(KlipperCommandError):
            sim2.run_line("_TOOL_CRASH_SAFE_PAUSE")
        self.assertEqual(sim2.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertEqual(sim2.printer.extruder2.target, 0.0)

    def test_n2_resume_waits_for_manual_target_when_only_above_min_extrude(self) -> None:
        """N2: Saved 150C, manual target 250C, temp 171C -> waits with M109 S250 before RESUME_BASE."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim._set_extruder_temp("extruder2", 150.0, reach_now=True)
        sim.run_line("PAUSE")
        sim.trigger_idle_timeout()
        sim._set_extruder_temp("extruder2", 250.0, reach_now=False)
        sim.printer.extruder2.temperature = 171.0
        sim._update_can_extrude("extruder2")
        log_before = len(sim.log)
        sim.run_line("RESUME")
        emitted = sim.log[log_before:]
        self.assertTrue(any("M109" in line and "250" in line for line in emitted))
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertGreaterEqual(sim.printer.extruder2.temperature, 245.0)

        # Cooling-down case: temp 270C on target 250C also waits with M109 S250
        sim2 = MultiColorSim(mode="A")
        sim2.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim2._set_extruder_temp("extruder2", 150.0, reach_now=True)
        sim2.run_line("PAUSE")
        sim2.trigger_idle_timeout()
        sim2._set_extruder_temp("extruder2", 250.0, reach_now=False)
        sim2.printer.extruder2.temperature = 270.0
        sim2._update_can_extrude("extruder2")
        log_before2 = len(sim2.log)
        sim2.run_line("RESUME")
        self.assertTrue(any("M109" in line and "250" in line for line in sim2.log[log_before2:]))

    def test_n3_select_tool_runs_deferred_runout_synchronously_before_extrude(self) -> None:
        """N3: Empty sensor after T1 swap pauses synchronously inside SELECT_TOOL before next G1 E."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim._set_extruder_temp("extruder1", 250.0, reach_now=True)
        sim.printer["filament_switch_sensor filament_sensor_T1"]["filament_detected"] = False
        sim.run_line("T1")
        # Even WITHOUT ticking delayed_gcode or calling M109, print must already be paused cleanly
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_n4_prime_lines_extrude_refuses_when_paused_or_recovery_active(self) -> None:
        """N4: Direct _PRIME_LINES_EXTRUDE while paused + recovery=1 emits zero motion and keeps lock."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        sim._set_extruder_temp("extruder2", 250.0, reach_now=True)
        log_before = len(sim.log)
        sim.run_line("_PRIME_LINES_EXTRUDE T=2 SLOT=0 COUNT=1 FINAL=1")
        emitted = sim.log[log_before:]
        self.assertFalse(any(line.startswith(("G0 ", "G1 ")) for line in emitted))
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)

    def test_n5_prime_lines_abort_reports_heater_reason_not_empty_filament(self) -> None:
        """N5: Cold nozzle after M109 with filament present reports heater error, not empty filament."""
        sim = MultiColorSim(mode="A")
        sim.printer.print_stats.state = "printing"
        sim.printer["gcode_macro _PRINT_STATE"]["state"] = "starting"
        sim.printer.toolhead.homed_axes = "xyz"
        sim.printer["filament_switch_sensor filament_sensor_T2"]["filament_detected"] = True
        sim.run_line("SELECT_TOOL T=2")
        sim._set_extruder_temp("extruder2", 130.0, reach_now=True)
        with self.assertRaises(KlipperCommandError) as ctx:
            sim.run_line("_PRIME_LINES_EXTRUDE T=2 SLOT=0 COUNT=1 FINAL=1")
        msg = str(ctx.exception).lower()
        self.assertIn("not hot enough", msg)
        self.assertNotIn("filament sensor reports empty", msg)
        self.assertEqual(sim.printer.extruder2.target, 0.0)

    def test_n6_b7_resume_velocity_zero_no_heat_and_base_error_preserves_lock(self) -> None:
        """N6/B7: VELOCITY=0 rejects before heating; RESUME_BASE error keeps recovery=1 and paused UI."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        self.assertEqual(sim.printer.extruder2.target, 0.0)
        sim.run_line("RESUME VELOCITY=0")
        self.assertEqual(sim.printer.extruder2.target, 0.0)
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)

        # Simulate RESUME_BASE failing after explicit CONFIRM_TOOL_RECOVERY (A2)
        sim2 = MultiColorSim(mode="A")
        sim2.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim2.run_line("_TOOL_CRASH_SAFE_PAUSE")
        sim2.run_line("CONFIRM_TOOL_RECOVERY")
        sim2.printer["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        sim2.responses.clear()
        sim2.run_line("RESUME")
        self.assertTrue(sim2.printer.pause_resume.is_paused)
        self.assertTrue(any("prompt_show" in msg for _, msg in sim2.responses))
        sim2.run_line("CONFIRM_TOOL_RECOVERY")
        orig_run = sim2.run_line
        def fail_resume_base(line, **kwargs):
            if line.strip().startswith("RESUME_BASE"):
                sim2._raise_error("injected RESUME_BASE failure")
            return orig_run(line, **kwargs)
        sim2.run_line = fail_resume_base
        log_before = len(sim2.log)
        with self.assertRaises(KlipperCommandError):
            sim2.run_line("RESUME")
        self.assertEqual(sim2.printer["gcode_macro _PRINT_STATE"]["state"], "paused")
        self.assertNotIn("M117 Printing", sim2.log[log_before:])

    def test_a2_direct_select_and_unselect_blocked_during_recovery(self) -> None:
        """A2: Direct SELECT_TOOL T=1 and UNSELECT_TOOL are refused while _TOOL_RECOVERY=1."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim.printer["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        sim.run_line("SELECT_TOOL T=1")
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        sim.run_line("UNSELECT_TOOL")
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)

    def test_b3_m109_without_t_refused_when_detected_mismatch(self) -> None:
        """B3: M109 S230 without T is soft-rejected while idle when active=T2 but detected=-1."""
        sim = MultiColorSim(mode="A")
        sim.printer.toolchanger.tool_number = 2
        sim.printer.toolchanger.detected_tool_number = -1
        sim.printer.toolchanger.status = "ready"
        sim.printer.toolhead.extruder = "extruder2"
        sim._set_extruder_temp("extruder2", 200.0, reach_now=True)
        sim.responses.clear()
        sim.run_line("M109 S230")
        self.assertEqual(sim.printer.extruder2.target, 200.0)
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertTrue(any(rt == "error" for rt, _ in sim.responses))

    def test_b5_stale_paused_phase_on_new_sd_start_raises_error(self) -> None:
        """B5: Stale _PRINT_STATE=paused when new SD job starts (is_paused=False) raises error."""
        sim = MultiColorSim(mode="A")
        sim.printer.print_stats.state = "printing"
        sim.printer.pause_resume.is_paused = False
        sim.printer["gcode_macro _PRINT_STATE"]["state"] = "paused"
        with self.assertRaises(KlipperCommandError):
            sim.run_line("PRINT_START TOOL=0 TOOL_TEMP=250 BED_TEMP=100 T0_TEMP=250")

    def test_c4_test_speed_does_not_lower_z_before_xy_travel(self) -> None:
        """C4: TEST_SPEED BOUND=20 from Z=200 keeps Z >= 200 before XY travel."""
        sim = MultiColorSim(mode="A")
        sim.printer.quad_gantry_level.applied = True
        sim.printer.toolhead.position["z"] = 200.0
        log_before = len(sim.log)
        sim.run_line("TEST_SPEED ITERATIONS=1 BOUND=20")
        emitted = sim.log[log_before:]
        z_line = next(line for line in emitted if line.startswith("G0 Z"))
        self.assertIn("Z200.0", z_line)

    def test_r1_m109_no_t_during_print_triggers_safe_pause(self) -> None:
        """R1: M109 S250 without T during active print when detected=-1 triggers _TOOL_CRASH_SAFE_PAUSE."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim.printer.toolchanger.detected_tool_number = -1
        sim._set_extruder_temp("extruder1", 190.0, reach_now=True)
        sim.run_line("M109 S250")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertEqual(sim.printer.extruder1.target, 0.0)

        # While idle, M109 S250 without T keeps pure soft-reject (no pause)
        sim2 = MultiColorSim(mode="A")
        sim2.printer.toolchanger.tool_number = 1
        sim2.printer.toolchanger.detected_tool_number = -1
        sim2.printer.toolchanger.status = "ready"
        sim2.run_line("M109 S250")
        self.assertFalse(sim2.printer.pause_resume.is_paused)
        self.assertEqual(sim2.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_r2_resume_restores_saved_target_when_lowered_before_idle(self) -> None:
        """R2: PAUSE at 250C -> lower target to 180C while still 250C (not idle) -> RESUME restores 250C."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("PAUSE")
        sim._set_extruder_temp("extruder2", 180.0, reach_now=False)
        sim.printer.extruder2.temperature = 250.0
        sim._update_can_extrude("extruder2")
        log_before = len(sim.log)
        sim.run_line("RESUME")
        emitted = sim.log[log_before:]
        self.assertTrue(any("M109" in line and "250" in line for line in emitted))
        self.assertFalse(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer.extruder2.target, 250.0)

    def test_r3_resume_arms_watchdog_before_resume_base_even_if_led_fails(self) -> None:
        """R3: Error in _SYNC_INACTIVE_LEDS leaves START_CRASH_DETECTION armed and state='printing'."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        sim.run_line("CONFIRM_TOOL_RECOVERY")
        orig_run = sim.run_line
        def fail_led(line, **kwargs):
            if line.strip().startswith("_SYNC_INACTIVE_LEDS"):
                sim._raise_error("injected LED error")
            return orig_run(line, **kwargs)
        sim.run_line = fail_led
        log_before = len(sim.log)
        with self.assertRaises(KlipperCommandError):
            sim.run_line("RESUME")
        emitted = sim.log[log_before:]
        self.assertIn("START_CRASH_DETECTION", emitted)
        self.assertIn("RESUME_BASE VELOCITY=100.0", emitted)
        self.assertLess(emitted.index("START_CRASH_DETECTION"), emitted.index("RESUME_BASE VELOCITY=100.0"))
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "printing")
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_e2_resume_retry_does_not_double_extrude(self) -> None:
        """E2: Failing RESUME_BASE once then retrying RESUME calls _CLIENT_EXTRUDE exactly once."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("PAUSE")
        orig_run = sim.run_line
        fail_once = [True]
        def flaky_resume_base(line, **kwargs):
            if line.strip().startswith("RESUME_BASE") and fail_once[0]:
                fail_once[0] = False
                sim._raise_error("injected RESUME_BASE failure")
            return orig_run(line, **kwargs)
        sim.run_line = flaky_resume_base
        log_before = len(sim.log)
        with self.assertRaises(KlipperCommandError):
            sim.run_line("RESUME")
        self.assertEqual(sim.printer["gcode_macro RESUME"]["extrude_done"], 1)
        sim.run_line("RESUME")
        emitted = sim.log[log_before:]
        self.assertEqual(sum(1 for l in emitted if l.strip() == "_CLIENT_EXTRUDE"), 1)
        self.assertEqual(sim.printer["gcode_macro RESUME"]["extrude_done"], 0)

    def test_r4_prime_lines_extrude_during_normal_print_keeps_hotend_target(self) -> None:
        """R4: Direct _PRIME_LINES_EXTRUDE during normal active print (recovery=0) does not turn off heaters."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        log_before = len(sim.log)
        sim.run_line("_PRIME_LINES_EXTRUDE T=2 SLOT=0 COUNT=1 FINAL=1")
        emitted = sim.log[log_before:]
        self.assertFalse(any(line.startswith(("G0 ", "G1 ")) for line in emitted))
        self.assertEqual(sim.printer.extruder2.target, 250.0)

    def test_r5_late_crash_after_complete_or_cancelled_ignored(self) -> None:
        """R5: Stale _PRINT_STATE=printing with print_stats=complete/cancelled does not pause or lock."""
        for end_state in ("complete", "cancelled"):
            with self.subTest(end_state=end_state):
                sim = MultiColorSim(mode="A")
                sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
                sim.printer.print_stats.state = end_state
                sim.printer.pause_resume.is_paused = False
                sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
                self.assertFalse(sim.printer.pause_resume.is_paused)
                self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_cm4_01_pause_restore_zero_does_not_auto_heat_on_resume(self) -> None:
        """CM4-01: PAUSE RESTORE=0 -> idle timeout (0C, 28C) -> RESUME must NOT heat, extrude, or resume."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=4, temp=240, bed_temp=80, used_tools=(0, 4))
        sim.run_line("PAUSE RESTORE=0")
        self.assertFalse(sim.printer["gcode_macro RESUME"]["last_extruder_temp"]["restore"])
        sim.trigger_idle_timeout()
        sim.printer.extruder4.temperature = 28.0
        sim._update_can_extrude("extruder4")
        log_before = len(sim.log)
        sim.run_line("RESUME")
        emitted = sim.log[log_before:]
        self.assertFalse(any("M109" in l for l in emitted))
        self.assertFalse(any(l.strip() == "_CLIENT_EXTRUDE" for l in emitted))
        self.assertFalse(any(l.strip().startswith("RESUME_BASE") for l in emitted))
        self.assertTrue(sim.printer.pause_resume.is_paused)

        # Control: RESTORE=1 restores 240C and resumes
        sim2 = MultiColorSim(mode="A")
        sim2.start_5color_print(initial_tool=4, temp=240, bed_temp=80, used_tools=(0, 4))
        sim2.run_line("PAUSE RESTORE=1")
        sim2.trigger_idle_timeout()
        sim2.printer.extruder4.temperature = 28.0
        sim2._update_can_extrude("extruder4")
        log_before2 = len(sim2.log)
        sim2.run_line("RESUME")
        self.assertTrue(any("M109" in l and "240" in l for l in sim2.log[log_before2:]))
        self.assertFalse(sim2.printer.pause_resume.is_paused)

    def test_cm4_02_interrupted_m109_preserves_pending_target_on_resume(self) -> None:
        """CM4-02: M109 S250 with lost detection captures 250C even if prior target was 0, 150, or 190C."""
        for prior_temp in (0.0, 150.0, 190.0):
            with self.subTest(prior_temp=prior_temp):
                sim = MultiColorSim(mode="A")
                sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
                sim._set_extruder_temp("extruder1", prior_temp, reach_now=True)
                sim.printer.toolchanger.detected_tool_number = -1
                sim.run_line("M109 S250")
                self.assertTrue(sim.printer.pause_resume.is_paused)
                self.assertEqual(sim.printer["gcode_macro RESUME"]["last_extruder_temp"]["temp"], 250.0)
                sim.printer.toolchanger.detected_tool_number = 1
                sim.run_line("CONFIRM_TOOL_RECOVERY")
                sim.run_line("RESUME")
                self.assertFalse(sim.printer.pause_resume.is_paused)
                self.assertEqual(sim.printer.extruder1.target, 250.0)

    def test_cm4_04_resume_finalize_enforces_upper_temp_and_target_bound(self) -> None:
        """CM4-04: _RESUME_FINALIZE rejects target=270 or temp=255 when TARGET=240 (> +5C)."""
        for label, tgt, tmp in (("target_high", 270.0, 240.0), ("temp_high", 240.0, 255.0)):
            with self.subTest(case=label):
                sim = MultiColorSim(mode="A")
                sim.start_5color_print(initial_tool=4, temp=240, bed_temp=80, used_tools=(0, 4))
                sim.run_line("PAUSE")
                sim._set_extruder_temp("extruder4", tgt, reach_now=False)
                sim.printer.extruder4.temperature = tmp
                sim._update_can_extrude("extruder4")
                log_before = len(sim.log)
                sim.run_line("_RESUME_FINALIZE VELOCITY=50 TARGET=240")
                emitted = sim.log[log_before:]
                self.assertTrue(sim.printer.pause_resume.is_paused)
                self.assertFalse(any(l.strip() == "_CLIENT_EXTRUDE" for l in emitted))
                self.assertFalse(any(l.strip().startswith("RESUME_BASE") for l in emitted))

    def test_cm4_05_print_tool_guard_catches_uninitialized_ktc_after_resume(self) -> None:
        """CM4-05: _PRINT_TOOL_GUARD pauses safely if KTC becomes uninitialized; ignores changing."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        # Normal changing state must NOT false-trigger pause
        sim.printer.toolchanger.status = "changing"
        sim.trigger_delayed_gcode("_PRINT_TOOL_GUARD")
        self.assertFalse(sim.printer.pause_resume.is_paused)
        # Simulated gcode:command_error reset -> uninitialized, active=-1
        sim.printer.toolchanger.status = "uninitialized"
        sim.printer.toolchanger.tool_number = -1
        sim.printer.toolchanger.detected_tool_number = -1
        sim.trigger_delayed_gcode("_PRINT_TOOL_GUARD")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertEqual(sim.printer.extruder2.target, 0.0)

    def test_cm4_06_verify_post_select_tool_four_cases(self) -> None:
        """CM4-06: Only active=req, detected=req, matching extruder passes _VERIFY_POST_SELECT_TOOL."""
        # Case (a) no signal, (b) wrong tool, (c) multi-tool (detected=-1 with active=1)
        for label, active_t, detected_t in (("none", 1, -1), ("wrong", 1, 0), ("multi_none", 1, -1)):
            with self.subTest(case=label):
                sim = MultiColorSim(mode="A")
                sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
                sim.printer.toolchanger.tool_number = active_t
                sim.printer.toolchanger.detected_tool_number = detected_t
                sim.printer.toolhead.extruder = "extruder1"
                sim.run_line("_VERIFY_POST_SELECT_TOOL T=1")
                self.assertTrue(sim.printer.pause_resume.is_paused)
                self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        # Case (d) valid single tool
        sim_ok = MultiColorSim(mode="A")
        sim_ok.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim_ok.printer.toolchanger.tool_number = 1
        sim_ok.printer.toolchanger.detected_tool_number = 1
        sim_ok.printer.toolhead.extruder = "extruder1"
        sim_ok.run_line("_VERIFY_POST_SELECT_TOOL T=1")
        self.assertFalse(sim_ok.printer.pause_resume.is_paused)
        self.assertEqual(sim_ok.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_c2_mode_b_select_tool_locked_keeps_lane_and_runs_deferred_runout(self) -> None:
        """C2: Mode B locked T1 keeps lane2 active; empty T1 pauses synchronously via _AFC_DEFERRED_RUNOUT."""
        sim = MultiColorSim(mode="B")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim.printer["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        sim.run_line("T1")
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertEqual(sim.printer.AFC.current_load, "lane2")

        sim2 = MultiColorSim(mode="B")
        sim2.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim2._set_extruder_temp("extruder1", 250.0, reach_now=True)
        sim2.printer["filament_switch_sensor extruder1_tool_start"]["filament_detected"] = False
        sim2.run_line("T1")
        self.assertTrue(sim2.printer.pause_resume.is_paused)
        self.assertEqual(sim2.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_w1_select_tool_by_name_normalizes_and_rejects_bad_or_conflicting(self) -> None:
        """W1: SELECT_TOOL TOOL='tool T1' runs post-swap check; unknown/conflicting names are refused."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim.responses.clear()
        sim.run_line('SELECT_TOOL TOOL="tool T99"')
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertTrue(any(rt == "error" and "unknown TOOL" in msg for rt, msg in sim.responses))

        sim.responses.clear()
        sim.run_line('SELECT_TOOL T=1 TOOL="tool T2"')
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertTrue(any(rt == "error" and "conflicting params" in msg for rt, msg in sim.responses))

        # Inject post-swap lost detection on valid TOOL="tool T1"
        sim2 = MultiColorSim(mode="A")
        sim2.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        orig_sel = sim2._simulate_select_tool
        def drop_detect(target_tn):
            orig_sel(target_tn)
            sim2.printer.toolchanger.detected_tool_number = -1
        sim2._simulate_select_tool = drop_detect
        sim2.run_line('SELECT_TOOL TOOL="tool T1"')
        self.assertTrue(sim2.printer.pause_resume.is_paused)
        self.assertEqual(sim2.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)

    def test_w2_interrupted_m109_classifies_below_min_and_above_max_temp(self) -> None:
        """W2: Interrupted M109 S150 does NOT restore old 250C; S310 (> max_temp) stores restore=False, temp=0."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim.printer.toolchanger.detected_tool_number = -1
        sim.run_line("M109 S150")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        saved = sim.printer["gcode_macro RESUME"]["last_extruder_temp"]
        self.assertFalse(saved["restore"])
        self.assertEqual(saved["temp"], 150.0)

        sim2 = MultiColorSim(mode="A")
        sim2.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(0, 1))
        sim2.printer.toolchanger.detected_tool_number = -1
        sim2.run_line("M109 S310")
        self.assertTrue(sim2.printer.pause_resume.is_paused)
        saved2 = sim2.printer["gcode_macro RESUME"]["last_extruder_temp"]
        self.assertFalse(saved2["restore"])
        self.assertEqual(saved2["temp"], 0.0)

    def test_w3_print_tool_guard_check_catches_extruder_mismatch(self) -> None:
        """W3: _PRINT_TOOL_GUARD catches active=1, detected=1 with mismatched toolhead.extruder='extruder2'."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=1, temp=250, bed_temp=100, used_tools=(1, 2))
        sim.printer.toolhead.extruder = "extruder2"
        sim.trigger_delayed_gcode("_PRINT_TOOL_GUARD")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        self.assertEqual(sim.printer.extruder1.target, 0.0)

    def test_a1_cancel_print_preserves_tool_recovery_lock(self) -> None:
        """A1: CANCEL_PRINT after tool crash keeps _TOOL_RECOVERY=1 until CONFIRM_TOOL_RECOVERY."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        sim.run_line("CANCEL_PRINT")
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)
        sim.run_line("CONFIRM_TOOL_RECOVERY")
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 0)

    def test_a3_crash_during_print_start_outside_dock_sets_unknown_paused_tool(self) -> None:
        """A3: Crash while phase='starting' outside dock sets paused_tool=-1 so RESUME stays blocked."""
        sim = MultiColorSim(mode="A")
        sim.printer.print_stats.state = "printing"
        sim.printer["gcode_macro _PRINT_STATE"]["state"] = "starting"
        sim.printer.toolchanger.status = "ready"
        sim.printer.toolchanger.tool_number = 0
        sim.printer.toolchanger.detected_tool_number = 0
        sim.printer.toolhead.extruder = "extruder"
        sim.run_line("_TOOL_CRASH_SAFE_PAUSE")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["paused_tool"], -1)
        self.assertEqual(sim.printer["gcode_macro _TOOL_RECOVERY"]["required"], 1)

    def test_a4_select_tool_invalid_t_and_missing_args_soft_reject(self) -> None:
        """A4: SELECT_TOOL without args or with invalid T=99 soft-rejects without calling base."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(1, 2))
        sim.responses.clear()
        sim.run_line("SELECT_TOOL")
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertTrue(any(rt == "error" for rt, _ in sim.responses))
        sim.responses.clear()
        sim.run_line("SELECT_TOOL T=99")
        self.assertEqual(sim.printer.toolchanger.tool_number, 2)
        self.assertTrue(any(rt == "error" for rt, _ in sim.responses))

    def test_a6_sync_inactive_leds_uses_sync0_and_no_g4_p10(self) -> None:
        """A6: _SYNC_INACTIVE_LEDS must use SYNC=0 and never inject G4 P10 pauses mid-print."""
        sim = MultiColorSim(mode="A")
        sim.printer.toolchanger.tool_number = 1
        log_before = len(sim.log)
        sim.run_line("_SYNC_INACTIVE_LEDS ACTIVE=1")
        emitted = sim.log[log_before:]
        self.assertFalse(any(l.strip().startswith("G4") for l in emitted))
        led_lines = [l for l in emitted if l.strip().startswith("SET_LED")]
        self.assertTrue(led_lines)
        self.assertTrue(all("SYNC=0" in l for l in led_lines))

    def test_a10_cancel_print_skips_retract_when_shuttle_empty(self) -> None:
        """A10: CANCEL_PRINT does not call _CLIENT_RETRACT when shuttle is empty (tool_number=-1)."""
        sim = MultiColorSim(mode="A")
        sim.start_5color_print(initial_tool=2, temp=250, bed_temp=100, used_tools=(0, 2))
        sim.printer.toolchanger.tool_number = -1
        sim.printer.toolchanger.detected_tool_number = -1
        log_before = len(sim.log)
        sim.run_line("CANCEL_PRINT")
        emitted = sim.log[log_before:]
        self.assertFalse(any(l.strip().startswith("_CLIENT_RETRACT") for l in emitted))


if __name__ == "__main__":
    unittest.main()
