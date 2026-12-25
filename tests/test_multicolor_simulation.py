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
        self.heat_to_deadband_min: bool = False  # Simulate M109 exiting at S - D/2

        self.printer: AttrDict = self._build_initial_printer_state()
        self._load_user_configs()

    def _build_initial_printer_state(self) -> AttrDict:
        tools = {}
        extruders = {}
        neopixels = {}
        sensors = {}
        config_map: dict[str, Any] = {
            "stepper_z": {"position_max": "335"},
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
            "printer": {"max_velocity": 450.0, "max_accel": 10000.0},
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
                "axis_maximum": CoordDict({"x": 350.0, "y": 350.0, "z": 335.0, "e": 0.0}),
                "estimated_print_time": 100.0,
                "max_velocity": 450.0,
                "max_accel": 10000.0,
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
            }
            for tn in range(5):
                p[f"AFC_stepper lane{tn}"] = {
                    "prep": True,
                    "load": True,
                    "tool_loaded": True,
                    "status": "Loaded",
                }
                ext = "extruder" if tn == 0 else f"extruder{tn}"
                p[f"AFC_extruder {ext}"] = {"lane_loaded": f"lane{tn}"}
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

    def run_line(self, line: str) -> None:
        self.log.append(line)
        parts = line.split(None, 1)
        cmd = parts[0].upper()
        arg_str = parts[1] if len(parts) > 1 else ""
        params = parse_gcode_params(arg_str)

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
        elif cmd == "SELECT_TOOL":
            self._simulate_select_tool(int(params["T"]))
        elif cmd == "UNSELECT_TOOL":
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

        # Pickup succeeded
        self.printer.toolchanger.tool_number = target_tn
        self.printer.toolchanger.detected_tool_number = target_tn
        self.printer.toolchanger.status = "ready"
        self.printer.toolhead.extruder = target_tool.extruder
        # Move back to safe_y after pickup
        self.printer.toolhead.position["y"] = float(target_tool.params_safe_y)
        self.printer.gcode_move.gcode_position["y"] = float(target_tool.params_safe_y)
        if "after_change_gcode" in self.tc_hooks:
            self._render_and_run(
                self.tc_hooks["after_change_gcode"], extra_ctx={"tool": target_tool}
            )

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
        self.printer.toolhead.extruder = ""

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

        # Case B: Switching back to T1 now detects empty sensor in after_change_gcode and pauses!
        sim.run_line("M104 T1 S250")
        sim.run_line("T1")
        self.assertTrue(sim.printer.pause_resume.is_paused)
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["state"], "paused")
        self.assertEqual(sim.printer["gcode_macro _PRINT_STATE"]["paused_tool"], 1)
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


if __name__ == "__main__":
    unittest.main()
