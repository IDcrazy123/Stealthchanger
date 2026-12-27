"""KI-012: Klipper macro rendering without a printer or AFC installation."""
import unittest

from test_tool_sensors import template


def paused_printer(n=4):
    ext = f"extruder{n or ''}"
    return {
        "AFC": dict(current_state="Error"),
        "gcode_macro BT_AFC_STATUS": dict(resume_count=7),
        "toolchanger": dict(tool_number=n, detected_tool_number=n,
                            status="ready", tool_numbers=[n], tool_names=["tool"]),
        "tool": dict(extruder=ext),
        ext: dict(can_extrude=True, target=235, temperature=235),
        "toolhead": dict(extruder=ext, homed_axes="xyz"),
        "pause_resume": dict(is_paused=True),
        "print_stats": dict(state="paused"),
        "gcode_macro _PRINT_STATE": dict(paused_tool=n, state="paused"),
        "gcode_macro _TOOL_RECOVERY": dict(required=0),
        "gcode_macro _CLIENT_VARIABLE": {},
        "gcode_macro RESUME": dict(
            idle_state=True, restore_idle_timeout=0,
            last_extruder_temp=dict(restore=True, temp=235)),
        "configfile": dict(settings=dict(pause_resume=dict(recover_velocity=50))),
        f"filament_switch_sensor {ext}_tool_start": dict(
            enabled=True, filament_detected=True),
    }


def render(name, printer):
    return template(name).render(printer=printer, params=dict(VELOCITY=50),
                                 rawparams="VELOCITY=50")


class PauseResumeTests(unittest.TestCase):
    def test_normal_pause_saves_before_parking(self):
        p = paused_printer()
        p["pause_resume"]["is_paused"] = False
        p["print_stats"]["state"] = "printing"
        p["gcode_macro _PRINT_STATE"]["state"] = "printing"
        p["gcode_macro _CLIENT_VARIABLE"]["user_pause_macro"] = "_PRINT_PAUSED"
        result = render("PAUSE", p)
        self.assertEqual(result.count("PAUSE_BASE"), 1)
        self.assertLess(result.index("PAUSE_BASE"), result.index("_PRINT_PAUSED"))
        self.assertLess(result.index("_PRINT_PAUSED"), result.index("_TOOLHEAD_PARK"))

    def test_refuse_before_initialization(self):
        for key, field, value in [
            ("toolchanger", "detected_tool_number", 3),
            ("toolchanger", "tool_number", -1),
            ("toolchanger", "status", "changing"),
            ("toolhead", "homed_axes", "xy"),
            ("gcode_macro _TOOL_RECOVERY", "required", 1),
            ("gcode_macro _PRINT_STATE", "state", "idle"),
        ]:
            with self.subTest(field=field):
                p = paused_printer()
                p[key][field] = value
                result = render("RESUME", p)
                self.assertIn("RESPOND TYPE=error", result)
                self.assertNotIn("INITIALIZE_TOOLCHANGER", result)
                self.assertNotIn("_RESUME_AFTER_TOOL_CHECK", result)

    def test_pause_without_park(self):
        for key, field, value in [
            ("toolchanger", "detected_tool_number", -1),
            ("toolchanger", "status", "changing"),
            ("toolhead", "homed_axes", "xy"),
            ("gcode_macro _TOOL_RECOVERY", "required", 1),
        ]:
            with self.subTest(field=field):
                p = paused_printer()
                p["pause_resume"]["is_paused"] = False
                p["print_stats"]["state"] = "printing"
                p["gcode_macro _PRINT_STATE"]["state"] = "printing"
                p[key][field] = value
                result = render("PAUSE", p)
                self.assertIn("_TOOL_CRASH_SAFE_PAUSE", result)
                self.assertNotIn("_TOOLHEAD_PARK_PAUSE_CANCEL", result)

    def test_recheck_after_heatup(self):
        for key, field, value in [
            ("toolchanger", "detected_tool_number", 3),
            ("gcode_macro _TOOL_RECOVERY", "required", 1),
            ("gcode_macro _PRINT_STATE", "state", "idle"),
            ("AFC", "current_state", "Loading"),
            ("extruder4", "can_extrude", False),
            ("filament_switch_sensor extruder4_tool_start", "filament_detected", False),
        ]:
            with self.subTest(field=field):
                p = paused_printer()
                p["extruder4"].update(can_extrude=False, target=0, temperature=25)
                before = render("_RESUME_AFTER_TOOL_CHECK", p)
                self.assertIn("M109 S235", before)
                self.assertNotIn("VARIABLE=idle_state", before)
                p["extruder4"].update(can_extrude=True, target=235, temperature=235)
                p[key][field] = value
                final = render("_RESUME_FINALIZE", p)
                self.assertIn("RESPOND TYPE=error", final)
                for command in ("_CLIENT_EXTRUDE", "RESUME_BASE", "SET_GCODE_VARIABLE"):
                    self.assertNotIn(command, final)

    def test_legacy_still_refreshes_ktc(self):
        p = paused_printer()
        del p["AFC"]
        p["toolchanger"]["status"] = "uninitialized"
        self.assertIn("INITIALIZE_TOOLCHANGER", render("RESUME", p))
