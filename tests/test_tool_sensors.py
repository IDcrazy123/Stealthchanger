"""Offline Klipper template tests. Requires Jinja2."""
import configparser
import unittest
from pathlib import Path

import jinja2

ROOT = Path(__file__).resolve().parents[1] / "config/Printer-Setup"
MACROS = (ROOT / "print-macros.cfg").read_text(encoding="utf8")
ENV = jinja2.Environment(variable_start_string="{", variable_end_string="}")


def template(name):
    body = MACROS.split(f"[gcode_macro {name}]")[1].split("gcode:", 1)[1]
    return ENV.from_string(body.split("\n[", 1)[0])


def reject(message):
    raise ValueError(message)


class SensorTests(unittest.TestCase):
    def test_mapping(self):
        cfg = configparser.RawConfigParser(inline_comment_prefixes=("#",))
        cfg.read([ROOT / "BoxTurtle/legacy-tool-sensors.cfg",
                  ROOT / "AFC/AFC_Hardware.cfg"], encoding="utf8")
        for i, pin in enumerate([8, 9, 8, 8, 9]):
            ext = f"extruder{i or ''}"
            legacy = cfg[f"filament_switch_sensor filament_sensor_T{i}"]
            afc = cfg[f"AFC_extruder {ext}"]
            self.assertEqual(legacy["switch_pin"], f"^EBB{i}:PB{pin}")
            self.assertEqual(legacy["switch_pin"], afc["pin_tool_start"])
            self.assertEqual(afc["tool"], f"tool T{i}")
            self.assertTrue(afc.getboolean("enable_tool_runout"))
            self.assertEqual(cfg[f"AFC_stepper lane{i}"]["extruder"], ext)

    def test_print_and_resume(self):
        start = MACROS[MACROS.index("{% set print_temps = dict()"):
                       MACROS.index("{% set first_prime_tool")]
        check = ENV.from_string(start + "{print_temps}")
        before = template("_RESUME_AFTER_TOOL_CHECK")
        after = template("_RESUME_FINALIZE")
        for i in range(5):
            ext = f"extruder{i or ''}"
            tc = dict(tool_number=i, detected_tool_number=i, status="ready",
                      tool_numbers=[i], tool_names=["tool"])
            for key in (f"filament_sensor_T{i}", f"{ext}_tool_start"):
                for state in (None, {}, dict(enabled=True),
                              dict(enabled=False, filament_detected=True),
                              dict(enabled=True, filament_detected=False),
                              dict(enabled=True, filament_detected=True)):
                    with self.subTest(sensor=key, state=state):
                        printer = {
                            "toolchanger": tc, "tool": dict(extruder=ext),
                            ext: dict(can_extrude=True, target=230.0, temperature=230.0),
                            "toolhead": dict(extruder=ext, homed_axes="xyz"),
                            "pause_resume": dict(is_paused=True),
                            "gcode_macro _PRINT_STATE": dict(paused_tool=i, state="paused"),
                            "gcode_macro _CLIENT_VARIABLE": {},
                            "gcode_macro RESUME": dict(
                                idle_state=True, restore_idle_timeout=0,
                                last_extruder_temp=dict(restore=True, temp=230)),
                            "configfile": dict(settings=dict(
                                pause_resume=dict(recover_velocity=50))),
                        }
                        if state is not None:
                            printer[f"filament_switch_sensor {key}"] = state
                        ctx = dict(printer=printer, params=dict(VELOCITY=50),
                                   toolchanger=tc, TOOL=i, START_TOOL_TEMP=230,
                                   settings={ext: dict(max_temp=300)},
                                   action_raise_error=reject)
                        pre_printer = dict(printer)
                        pre_printer[ext] = dict(can_extrude=False, target=0.0, temperature=25.0)
                        pre_ctx = dict(ctx, printer=pre_printer)
                        pre, post = before.render(pre_ctx), after.render(ctx)
                        if state and state.get("enabled") and state.get("filament_detected"):
                            self.assertIn(str({i: 230}), check.render(ctx))
                            self.assertIn("M109 S230", pre)
                            self.assertIn("RESUME_BASE", post)
                        else:
                            with self.assertRaisesRegex(ValueError, "PRINT_START"):
                                check.render(ctx)
                            self.assertNotIn("M109 S", pre)
                            self.assertNotIn("_RESUME_FINALIZE", pre)
                            self.assertNotIn("RESUME_BASE", post)
                            self.assertNotIn("_CLIENT_EXTRUDE", post)
                            for output in (pre, post):
                                self.assertIn("RESPOND TYPE=error", output)

    def test_optional_t0_purge(self):
        source = MACROS[MACROS.index("{% set t0_sensor ="):
                        MACROS.index("{% set SAFE_Z", MACROS.index("{% set t0_sensor ="))]
        purge = ENV.from_string(source + "{purge_t0}")
        for key in ("filament_sensor_T0", "extruder_tool_start"):
            for state, temp, expected in [
                (None, 230, False),
                (dict(enabled=False, filament_detected=True), 230, False),
                (dict(enabled=True, filament_detected=False), 230, False),
                (dict(enabled=True, filament_detected=True), 0, False),
                (dict(enabled=True, filament_detected=True), 230, True),
            ]:
                printer = {f"filament_switch_sensor {key}": state} if state else {}
                result = purge.render(printer=printer, T0_PURGE_TEMP=temp)
                self.assertEqual(result.strip().splitlines()[-1].strip(), str(expected))
