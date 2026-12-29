"""Offline tests for the inactive AFC profile and its Klipper templates."""
import configparser
import unittest
from pathlib import Path

import jinja2

ROOT = Path(__file__).resolve().parents[1] / "config"
AFC = ROOT / "Printer-Setup/AFC"
ENV = jinja2.Environment(variable_start_string="{", variable_end_string="}")


def render(section, printer, **params):
    body = CFG[section]["gcode"]
    return ENV.from_string(body).render(printer=printer, params=params).strip()


CFG = configparser.RawConfigParser(inline_comment_prefixes=("#",))
CFG.read([AFC / "AFC.cfg", AFC / "AFC_Hardware.cfg"], encoding="utf8")
BUTTON = "gcode_macro _AFC_BTN_PRESS"
BOOT = "gcode_macro _AFC_WELCOME_CHECK"


def idle():
    printer = {
        "gcode_macro BT_AFC_STATUS": dict(prep_returned=1),
        "gcode_macro _AFC_WELCOME_CHECK": dict(retries=0),
        "print_stats": dict(state="standby"),
        "pause_resume": dict(is_paused=False),
        "idle_timeout": dict(state="Ready"),
        "toolchanger": dict(tool_number=-1, status="uninitialized"),
        "gcode_macro _PRINT_STATE": dict(state="idle"),
        "gcode_macro _TOOL_RECOVERY": dict(required=0),
        "AFC": dict(current_state="Idle", error_state=False,
                    position_saved=False, current_load=None),
    }
    for n in range(5):
        ext = f"extruder{n or ''}"
        printer[f"AFC_stepper lane{n}"] = dict(
            extruder=ext, buffer=f"BT_BUF_L{n}", prep=True, load=True,
            tool_loaded=False, status="Loaded", spool_id=n + 1,
            buffer_status="Neutral")
        printer[f"AFC_extruder {ext}"] = dict(
            lane_loaded=None, tool_start_status=False)
        printer[f"filament_switch_sensor {ext}_tool_start"] = dict(
            enabled=1, filament_detected=0)
    return printer


class AfcTests(unittest.TestCase):
    def test_profile(self):
        self.assertTrue(CFG.getboolean("AFC", "stealthchanger_pause_resume"))
        self.assertEqual(CFG.getint("gcode_macro BT_AFC_STATUS", "variable_resume_count"), 0)
        self.assertFalse(CFG.getboolean("AFC_prep", "enable"))
        self.assertTrue(CFG.getboolean("AFC", "enable_runout_in_bypass"))
        self.assertFalse(CFG.getboolean("AFC", "unload_on_runout"))
        self.assertTrue(CFG.getboolean("AFC", "force_assign_map"))
        pins = []
        for n in range(5):
            lane = CFG[f"AFC_stepper lane{n}"]
            tool = CFG[f"AFC_extruder extruder{n or ''}"]
            self.assertEqual(lane["map"], f"T{n}")
            self.assertEqual(lane["hub"], "direct")
            self.assertEqual(lane["buffer"], f"BT_BUF_L{n}")
            self.assertEqual(tool["buffer"], lane["buffer"])
            self.assertIn(f"AFC_buffer {lane['buffer']}", CFG)
            self.assertEqual(tool["toolchanger_unit"], "StealthChanger")
            pins.extend(lane[key].lstrip("^!") for key in ("prep", "load"))
        self.assertEqual(len(set(pins)), 10)

    def test_startup_and_buttons(self):
        printer = idle()
        self.assertEqual(render(BOOT, printer).split(), [
            "SET_GCODE_VARIABLE", "MACRO=_AFC_WELCOME_CHECK", "VARIABLE=retries", "VALUE=0",
            "PREP", "SET_GCODE_VARIABLE", "MACRO=BT_AFC_STATUS",
            "VARIABLE=prep_returned", "VALUE=1"])
        for n in range(5):
            self.assertEqual(render(BUTTON, printer, LANE=str(n)),
                             f"LANE_UNLOAD LANE=lane{n}")
        for value in ("", "-1", "5", "abc", "1.5"):
            self.assertIn("TYPE=error", render(BUTTON, printer, LANE=value))

    def test_busy(self):
        for key, changes in [
            ("print_stats", dict(state="printing")),
            ("print_stats", dict(state="paused")),
            ("pause_resume", dict(is_paused=True)),
            ("gcode_macro _PRINT_STATE", dict(state="starting")),
            ("gcode_macro _TOOL_RECOVERY", dict(required=1)),
            ("idle_timeout", dict(state="Printing")),
            ("idle_timeout", dict(state="unknown")),
            ("toolchanger", dict(status="changing")),
            ("toolchanger", dict(status="initializing")),
            ("toolchanger", dict(status="error")),
            ("gcode_macro _DRYER_STATUS", dict(is_drying=1)),
            ("gcode_macro _TOOL_HEATUP_VARS", dict(is_running=1)),
        ]:
            printer = idle()
            printer.setdefault(key, {}).update(changes)
            for section in (BOOT, BUTTON):
                with self.subTest(key=key, changes=changes, section=section):
                    result = render(section, printer, LANE="0")
                    if section == BOOT and key in ("idle_timeout", "toolchanger") and changes.get("state") != "unknown" and changes.get("status") != "error":
                        self.assertIn("UPDATE_DELAYED_GCODE ID=afc_welcome DURATION=2", result)
                    else:
                        self.assertIn("RESPOND TYPE=error", result)

    def test_missing_motion_or_ktc_status(self):
        for key in ("idle_timeout", "toolchanger"):
            printer = idle()
            del printer[key]
            for section in (BOOT, BUTTON):
                with self.subTest(key=key, section=section):
                    result = render(section, printer, LANE="4")
                    self.assertTrue(result.startswith("RESPOND TYPE=error"))
                    self.assertEqual(len(result.splitlines()), 1)

    def test_all_lane_buttons_during_print(self):
        printer = idle()
        printer["toolchanger"].update(tool_number=4, status="ready")
        printer["print_stats"]["state"] = "printing"
        printer["gcode_macro _PRINT_STATE"]["state"] = "printing"
        printer["idle_timeout"]["state"] = "Printing"
        for n in range(5):
            with self.subTest(lane=n):
                result = render(BUTTON, printer, LANE=str(n))
                self.assertTrue(result.startswith("RESPOND TYPE=error"))
                self.assertNotIn("LANE_UNLOAD", result)
        self.assertNotIn("SET_GCODE_VARIABLE", render(BOOT, printer))

    def test_eject_interlocks(self):
        lane = "AFC_stepper lane4"
        tool = "AFC_extruder extruder4"
        sensor = "filament_switch_sensor extruder4_tool_start"
        for key, changes in [
            ("gcode_macro BT_AFC_STATUS", dict(prep_returned=0)),
            ("AFC", dict(current_state="Loading")),
            ("AFC", dict(error_state=True)),
            ("AFC", dict(position_saved=True)),
            ("AFC", dict(current_load="lane4")),
            (lane, dict(status="Ejecting")), (lane, dict(prep=False)),
            (lane, dict(load=False)), (lane, dict(tool_loaded=True)),
            (lane, dict(extruder="extruder1")), (lane, dict(buffer="BT_BUF_L0")),
            (sensor, dict(enabled=False)), (sensor, dict(filament_detected=True)),
            (tool, dict(lane_loaded="lane4")), (tool, dict(tool_start_status=True)),
            (tool, None), (sensor, None), (lane, None), ("AFC", None),
        ]:
            with self.subTest(key=key, changes=changes):
                printer = idle()
                if changes is None:
                    del printer[key]
                else:
                    printer[key].update(changes)
                result = render(BUTTON, printer, LANE="4")
                self.assertTrue(result.startswith("RESPOND TYPE=error"))
                self.assertNotIn("LANE_UNLOAD", result)
        printer = idle()
        printer[lane].update(prep=False, load=False)
        self.assertIn("lane4 empty", render(BUTTON, printer, LANE="4"))

    def test_report_only(self):
        lines = render("gcode_macro BT_AFC_STATUS", idle()).splitlines()
        commands = [line.strip() for line in lines if line.strip()]
        self.assertEqual(len(commands), 6)
        self.assertTrue(all(cmd.startswith("RESPOND MSG=") for cmd in commands))
        for n in range(5):
            self.assertIn(f"T{n} lane{n}", commands[n + 1])
            self.assertIn(f"spool={n + 1}", commands[n + 1])

    def test_print_start_guard(self):
        source = (ROOT / "Printer-Setup/print-macros.cfg").read_text(encoding="utf8")
        start = source.index('{% elif "AFC" in printer')
        stop = source.index('{% elif settings["cartographer', start)
        guard = ENV.from_string("{% if false %}" + source[start:stop] + "{% endif %}")
        for printer, expected in [({}, False), (idle(), False),
                                  (dict(AFC={}), True)]:
            result = guard.render(printer=printer, action_raise_error=str)
            self.assertEqual("PRINT_START" in result, expected)
        for key, changes in [
            ("AFC", dict(current_state="Loading")),
            ("AFC", dict(error_state=True)),
            ("gcode_macro BT_AFC_STATUS", dict(prep_returned=0)),
        ]:
            printer = idle()
            printer[key].update(changes)
            result = guard.render(printer=printer, action_raise_error=str)
            self.assertIn("PRINT_START", result)
