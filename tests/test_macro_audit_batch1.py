"""Batch 1 macro audit unit tests (MA-01, MA-05, MA-06, MA-07, MA-08, MA-16)."""
import unittest
from pathlib import Path

import jinja2

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_ROOT = REPO_ROOT / "config"
ENV = jinja2.Environment(variable_start_string="{", variable_end_string="}")


def load_macro(rel_path: str, macro_name: str):
    text = (CONFIG_ROOT / rel_path).read_text(encoding="utf8")
    body = text.split(f"[gcode_macro {macro_name}]")[1].split("gcode:", 1)[1]
    return ENV.from_string(body.split("\n[", 1)[0])


def load_toolchanger_hook(hook_name: str):
    text = (CONFIG_ROOT / "toolchanger/toolchanger-config.cfg").read_text(encoding="utf8")
    section = text.split("\n[toolchanger]\n", 1)[1].split("\n[", 1)[0]
    after = section.split(f"\n{hook_name}:", 1)[1]
    lines = []
    for line in after.splitlines()[1:]:
        if line and not line[0].isspace() and not line.startswith("#"):
            break
        lines.append(line)
    return ENV.from_string("\n".join(lines))


def reject(message):
    raise ValueError(message)


def five_tool_printer():
    cfg = {}
    printer = {
        "toolchanger": {
            "status": "ready",
            "tool_number": 0,
            "detected_tool_number": 0,
            "tool_numbers": [0, 1, 2, 3, 4],
            "tool_names": [f"tool T{i}" for i in range(5)],
        },
        "toolhead": {
            "extruder": "extruder",
            "homed_axes": "xyz",
            "position": {"x": 100.0, "y": 150.0, "z": 15.0},
            "axis_maximum": {"x": 350.0, "y": 350.0, "z": 350.0},
        },
        "pause_resume": {"is_paused": False},
        "print_stats": {"state": "standby"},
        "gcode_macro _PRINT_STATE": {
            "state": "idle",
            "paused_tool": -1,
            "used_tool_count": 0,
            "finish_error": 0,
        },
        "gcode_macro _TOOL_RECOVERY": {"required": 0},
        "gcode_macro _CLIENT_VARIABLE": {
            "user_pause_macro": "_PRINT_PAUSED",
            "user_cancel_macro": "_CUSTOM_CANCEL_CLEANUP",
            "cancel_retract": 5.0,
            "idle_timeout": 0,
        },
        "gcode_macro RESUME": {"restore_idle_timeout": 0, "idle_state": False},
        "configfile": {
            "config": cfg,
            "settings": {
                "idle_timeout": {"timeout": 1800},
                "axiscope": {"samples": 3},
                "cartographer scan_model default": {},
            },
        },
    }
    for i in range(5):
        ext = "extruder" if i == 0 else f"extruder{i}"
        fan = f"T{i}_part_fan"
        printer[f"tool T{i}"] = {"extruder": ext, "fan": fan}
        printer[ext] = {"target": 210.0, "can_extrude": True}
        cfg[f"fan_generic {fan}"] = {}
    return printer


class MacroAuditBatch1Tests(unittest.TestCase):
    # --- MA-01 ---
    def test_ma01_preserves_tool_recovery_when_paused(self):
        hook = load_toolchanger_hook("after_change_gcode")
        tool = {"name": "tool T0", "tool_number": 0}
        for state_phase, is_paused in [("paused", False), ("printing", True), ("paused", True)]:
            with self.subTest(phase=state_phase, is_paused=is_paused):
                p = five_tool_printer()
                p["gcode_macro _PRINT_STATE"]["state"] = state_phase
                p["pause_resume"]["is_paused"] = is_paused
                p["gcode_macro _TOOL_RECOVERY"]["required"] = 1
                out = hook.render(printer=p, tool=tool)
                self.assertIn("RESPOND TYPE=error", out)
                self.assertNotIn("MACRO=_TOOL_RECOVERY VARIABLE=required VALUE=0", out)

    def test_ma01_clears_tool_recovery_when_idle(self):
        hook = load_toolchanger_hook("after_change_gcode")
        tool = {"name": "tool T0", "tool_number": 0}
        p = five_tool_printer()
        p["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        out = hook.render(printer=p, tool=tool)
        self.assertIn("SET_GCODE_VARIABLE MACRO=_TOOL_RECOVERY VARIABLE=required VALUE=0", out)

    # --- MA-05 ---
    def test_ma05_finish_dock_and_park_soft_aborts_without_raising(self):
        dock = load_macro("Printer-Setup/print-macros.cfg", "_PRINT_FINISH_DOCK_AND_PARK")
        park = load_macro("Printer-Setup/print-macros.cfg", "_PRINT_FINISH_PARK")

        p = five_tool_printer()
        p["toolchanger"]["detected_tool_number"] = -1
        out_dock = dock.render(printer=p, params={"MIN_Z": 25}, action_raise_error=reject)
        self.assertIn("RESPOND TYPE=error", out_dock)
        self.assertIn("VARIABLE=finish_error VALUE=1", out_dock)
        self.assertNotIn("UNSELECT_TOOL", out_dock)

        p2 = five_tool_printer()
        p2["toolchanger"]["tool_number"] = 0
        p2["toolchanger"]["detected_tool_number"] = 0
        out_park = park.render(printer=p2, params={"MIN_Z": 25}, action_raise_error=reject)
        self.assertIn("RESPOND TYPE=error", out_park)
        self.assertIn("VARIABLE=finish_error VALUE=1", out_park)
        self.assertNotIn("G0 X", out_park)

    def test_ma05_finalize_macros_report_error_on_finish_error(self):
        end_fin = load_macro("Printer-Setup/print-macros.cfg", "_PRINT_END_FINALIZE")
        cancel_fin = load_macro("Printer-Setup/fans-leds.cfg", "_CANCEL_LED_FINALIZE")

        p = five_tool_printer()
        p["gcode_macro _PRINT_STATE"]["finish_error"] = 1

        out_end = end_fin.render(printer=p, params={"RECOVERY": 0})
        self.assertIn("_SET_LED_STATUS_ERROR", out_end)
        self.assertNotIn("_SET_LED_STATUS_COMPLETE", out_end)
        self.assertIn("VARIABLE=finish_error VALUE=0", out_end)

        out_cancel = cancel_fin.render(printer=p)
        self.assertIn("_ALL_TOOLHEADS_LED_SET STATE=error", out_cancel)
        self.assertIn("VARIABLE=finish_error VALUE=0", out_cancel)

        p["gcode_macro _PRINT_STATE"]["finish_error"] = 0
        out_ok = end_fin.render(printer=p, params={"RECOVERY": 0})
        self.assertIn("_SET_LED_STATUS_COMPLETE", out_ok)

    # --- MA-06 ---
    def test_ma06_reset_print_state_recovers_stale_phases(self):
        reset_macro = load_macro("Printer-Setup/print-macros.cfg", "RESET_PRINT_STATE")
        for job_state in ("standby", "cancelled", "complete", "error"):
            for stale_phase in ("starting", "calibrating"):
                with self.subTest(job_state=job_state, stale_phase=stale_phase):
                    p = five_tool_printer()
                    p["print_stats"]["state"] = job_state
                    p["gcode_macro _PRINT_STATE"]["state"] = stale_phase
                    out = reset_macro.render(printer=p)
                    self.assertIn("VARIABLE=state VALUE=\"'idle'\"", out)
                    self.assertIn("VARIABLE=finish_error VALUE=0", out)
                    self.assertNotIn("RESPOND TYPE=error", out)

    def test_ma06_reset_print_state_blocks_while_printing_or_paused(self):
        reset_macro = load_macro("Printer-Setup/print-macros.cfg", "RESET_PRINT_STATE")
        for job_state, paused in [("printing", False), ("paused", True), ("standby", True)]:
            with self.subTest(job_state=job_state, paused=paused):
                p = five_tool_printer()
                p["print_stats"]["state"] = job_state
                p["pause_resume"]["is_paused"] = paused
                out = reset_macro.render(printer=p)
                self.assertIn("RESPOND TYPE=error", out)
                self.assertNotIn("SET_GCODE_VARIABLE", out)

    def test_ma06_print_start_stale_starting_mentions_reset_macro(self):
        ps_macro = load_macro("Printer-Setup/print-macros.cfg", "PRINT_START")
        p = five_tool_printer()
        p["gcode_macro _PRINT_STATE"]["state"] = "starting"
        out = ps_macro.render(printer=p, params={}, action_raise_error=reject)
        self.assertIn("RESPOND TYPE=error", out)
        self.assertIn("RESET_PRINT_STATE", out)

    # --- MA-07 ---
    def test_ma07_mode_a_pause_uses_crash_safe_pause_on_unsafe_state(self):
        pause_macro = load_macro("Printer-Setup/print-macros.cfg", "PAUSE")
        for key, field, value in [
            ("toolhead", "homed_axes", "xy"),
            ("toolchanger", "tool_number", -1),
            ("toolchanger", "detected_tool_number", 2),
        ]:
            with self.subTest(field=field, value=value):
                p = five_tool_printer()
                self.assertNotIn("AFC", p)
                p["print_stats"]["state"] = "printing"
                p["gcode_macro _PRINT_STATE"]["state"] = "printing"
                p[key][field] = value
                out = pause_macro.render(printer=p, params={}, rawparams="")
                self.assertIn("_TOOL_CRASH_SAFE_PAUSE", out)
                self.assertNotIn("_TOOLHEAD_PARK_PAUSE_CANCEL", out)

    def test_ma07_mode_a_pause_parks_normally_when_safe(self):
        pause_macro = load_macro("Printer-Setup/print-macros.cfg", "PAUSE")
        p = five_tool_printer()
        p["print_stats"]["state"] = "printing"
        p["gcode_macro _PRINT_STATE"]["state"] = "printing"
        out = pause_macro.render(printer=p, params={}, rawparams="")
        self.assertIn("PAUSE_BASE", out)
        self.assertIn("_TOOLHEAD_PARK_PAUSE_CANCEL", out)
        self.assertNotIn("_TOOL_CRASH_SAFE_PAUSE", out)

    # --- MA-08 ---
    def test_ma08_finish_tool_shutdown_resets_pa_fans_and_steppers(self):
        shutdown = load_macro("Printer-Setup/print-macros.cfg", "_PRINT_FINISH_TOOL_SHUTDOWN")
        p = five_tool_printer()
        out = shutdown.render(printer=p)
        for i in range(5):
            ext = "extruder" if i == 0 else f"extruder{i}"
            self.assertIn(f"M104 S0 T{i}", out)
            self.assertIn(f"SET_FAN_SPEED FAN=T{i}_part_fan SPEED=0", out)
            self.assertIn(f"SET_PRESSURE_ADVANCE EXTRUDER={ext} ADVANCE=0", out)
            self.assertIn(f"SET_STEPPER_ENABLE STEPPER={ext} ENABLE=0", out)

    def test_ma08_cancel_print_turns_off_generic_part_fans_without_m106(self):
        cancel = load_macro("Printer-Setup/print-macros.cfg", "CANCEL_PRINT")
        p = five_tool_printer()
        out = cancel.render(printer=p, params={})
        self.assertNotIn("M106 S0", out)
        for i in range(5):
            self.assertIn(f"SET_FAN_SPEED FAN=T{i}_part_fan SPEED=0", out)

    # --- MA-16 ---
    def test_ma16_calibrate_z_offsets_recovers_stale_calibrating_when_idle(self):
        cal = load_macro("Printer-Setup/calibration-probe.cfg", "CALIBRATE_Z_OFFSETS")
        p = five_tool_printer()
        p["axiscope"] = {}
        p["gcode_macro _PRINT_STATE"]["state"] = "calibrating"
        p["print_stats"]["state"] = "standby"
        out = cal.render(printer=p, params={"TOOLS": "T1"}, action_raise_error=reject)
        self.assertIn("Recovering from stale 'calibrating' state", out)
        self.assertIn("AXISCOPE_START_GCODE", out)
        self.assertIn("PROBE_ZSWITCH SAMPLES=3", out)

    def test_ma16_calibrate_z_offsets_still_blocks_when_paused_or_changing(self):
        cal = load_macro("Printer-Setup/calibration-probe.cfg", "CALIBRATE_Z_OFFSETS")
        p = five_tool_printer()
        p["axiscope"] = {}
        p["gcode_macro _PRINT_STATE"]["state"] = "calibrating"
        p["pause_resume"]["is_paused"] = True
        out = cal.render(printer=p, params={"TOOLS": "T1"}, action_raise_error=reject)
        self.assertIn("RESPOND TYPE=error", out)
        self.assertNotIn("AXISCOPE_START_GCODE", out)

        p2 = five_tool_printer()
        p2["axiscope"] = {}
        p2["gcode_macro _PRINT_STATE"]["state"] = "calibrating"
        p2["toolchanger"]["status"] = "changing"
        with self.assertRaises(ValueError):
            cal.render(printer=p2, params={"TOOLS": "T1"}, action_raise_error=reject)


if __name__ == "__main__":
    unittest.main()
