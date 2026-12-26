"""Batch 2 & 3 macro audit unit tests (MA-04, MA-19, MA-02, MA-15, MA-17, MA-20, MA-21, MA-22, MA-23)."""
import configparser
import unittest
from pathlib import Path

from test_macro_audit_batch1 import CONFIG_ROOT, five_tool_printer, load_macro, reject


class MacroAuditBatch2And3Tests(unittest.TestCase):
    # --- MA-04: Mode B recovery workflow ---
    def test_ma04_confirm_tool_recovery_flow(self):
        confirm = load_macro("Printer-Setup/print-macros.cfg", "CONFIRM_TOOL_RECOVERY")
        verify = load_macro("Printer-Setup/print-macros.cfg", "_CONFIRM_TOOL_RECOVERY_VERIFY")
        resume = load_macro("Printer-Setup/print-macros.cfg", "RESUME")

        p = five_tool_printer()
        p["AFC"] = {"current_state": "Error"}
        p["pause_resume"]["is_paused"] = True
        p["gcode_macro _PRINT_STATE"].update(state="paused", paused_tool=2)
        p["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        p["toolchanger"].update(status="uninitialized", tool_number=-1, detected_tool_number=2)

        # RESUME in Mode B still refuses before init and points to CONFIRM_TOOL_RECOVERY.
        res_out = resume.render(printer=p, params={}, rawparams="")
        self.assertIn("CONFIRM_TOOL_RECOVERY", res_out)
        self.assertNotIn("INITIALIZE_TOOLCHANGER", res_out)

        # CONFIRM_TOOL_RECOVERY runs INITIALIZE_TOOLCHANGER then _CONFIRM_TOOL_RECOVERY_VERIFY.
        conf_out = confirm.render(printer=p)
        self.assertIn("INITIALIZE_TOOLCHANGER", conf_out)
        self.assertIn("_CONFIRM_TOOL_RECOVERY_VERIFY", conf_out)

        # If wrong tool is mounted after init, verify refuses and keeps _TOOL_RECOVERY=1.
        p["toolchanger"].update(status="ready", tool_number=0, detected_tool_number=0)
        bad_verify = verify.render(printer=p)
        self.assertIn("RESPOND TYPE=error", bad_verify)
        self.assertNotIn("VALUE=0", bad_verify)

        # Once original paused tool T2 is verified, _TOOL_RECOVERY clears to 0.
        p["toolchanger"].update(status="ready", tool_number=2, detected_tool_number=2)
        ok_verify = verify.render(printer=p)
        self.assertIn("SET_GCODE_VARIABLE MACRO=_TOOL_RECOVERY VARIABLE=required VALUE=0", ok_verify)

    # --- MA-19: Mode B DIP button hold-time ---
    def test_ma19_wgb_btn_dispatch_requires_hold_in_mode_b(self):
        dispatch = load_macro("Printer-Setup/BoxTurtle/wgb5.cfg", "_WGB_BTN_DISPATCH")

        def make_p(now, down_list):
            return {
                "gcode_macro _AFC_BTN_PRESS": {},
                "gcode_macro _WGB_BTN_DISPATCH": {"afc_down": list(down_list)},
                "toolhead": {"estimated_print_time": now},
            }

        # DOWN only records timestamp; never ejects.
        out_down = dispatch.render(printer=make_p(10.0, [0., 0., 0., 0., 0.]), params={"LANE": 1, "EDGE": "DOWN"})
        self.assertIn("VARIABLE=afc_down", out_down)
        self.assertNotIn("_AFC_BTN_PRESS", out_down)

        # Short tap (0.3s) does NOT eject.
        out_short = dispatch.render(printer=make_p(10.3, [0., 10.0, 0., 0., 0.]), params={"LANE": 1, "EDGE": "UP"})
        self.assertIn("hold 1.2-6.0s", out_short)
        self.assertNotIn("_AFC_BTN_PRESS", out_short)

        # Stale release (7.5s) does NOT eject.
        out_stale = dispatch.render(printer=make_p(17.5, [0., 10.0, 0., 0., 0.]), params={"LANE": 1, "EDGE": "UP"})
        self.assertIn("RESPOND TYPE=error", out_stale)
        self.assertNotIn("_AFC_BTN_PRESS", out_stale)

        # Confirmed hold (2.0s) triggers _AFC_BTN_PRESS LANE=1.
        out_hold = dispatch.render(printer=make_p(12.0, [0., 10.0, 0., 0., 0.]), params={"LANE": 1, "EDGE": "UP"})
        self.assertIn("_AFC_BTN_PRESS LANE=1", out_hold)

    # --- MA-02: M109 without T on empty shuttle ---
    def test_ma02_m109_empty_shuttle_guards_missing_extruder_and_deadband(self):
        m109 = load_macro("toolchanger/toolchanger-config.cfg", "M109")
        p = five_tool_printer()
        p["toolchanger"]["tool_number"] = -1
        p["toolhead"]["extruder"] = ""
        out_no_ext = m109.render(printer=p, params={"S": 210, "D": 4}, rawparams="S210 D4")
        self.assertIn("RESPOND TYPE=error", out_no_ext)
        self.assertNotIn("M109.9999", out_no_ext)

        p["toolhead"]["extruder"] = "extruder"
        # B3: positive M109 without T= on an empty shuttle must soft-reject (never heat docked tool).
        out_with_ext = m109.render(printer=p, params={"S": 210, "D": 4}, rawparams="S210 D4")
        self.assertIn("RESPOND TYPE=error", out_with_ext)
        self.assertNotIn("M109.9999", out_with_ext)
        # Turning off (S=0) remains allowed.
        out_off = m109.render(printer=p, params={"S": 0}, rawparams="S0")
        self.assertIn("M109.9999 S0", out_off)

    # --- MA-15 / MA-35: Prime lines filament sensor guard aborts safely ---
    def test_ma15_prime_lines_tool_aborts_when_filament_sensor_empty(self):
        prime_tool = load_macro("Printer-Setup/prime-lines.cfg", "_PRIME_LINES_TOOL")
        p = five_tool_printer()
        p["gcode_macro PRIME_LINES"] = {
            "line_passes": 2, "final_retract_amount": 0.4, "retract_amount": 0.8,
            "line_x_end_margin": 10.0, "line_gap": 10.0, "line_length": 40.0,
            "prime_amount": 15.0, "wipe_distance": 5.0, "line_y_start": 5.0,
            "line_y_spacing": 2.0, "pass_y_spacing": 0.8, "travel_z": 5.0,
            "prime_z": 0.3, "z_feedrate": 1500, "travel_feedrate": 9000,
            "prime_feedrate": 1200, "retract_feedrate": 1800,
        }
        p["toolhead"]["axis_minimum"] = {"x": 0.0, "y": 0.0, "z": 0.0}
        p["filament_switch_sensor filament_sensor_T2"] = {"enabled": True, "filament_detected": False}
        out_empty = prime_tool.render(
            printer=p,
            params={"T": 2, "TEMP": 220, "SLOT": 1, "COUNT": 2, "FINAL": 1},
            action_raise_error=reject,
        )
        self.assertIn("M104 T2 S0", out_empty)
        self.assertIn("_PRIME_LINES_ABORT T=2", out_empty)
        abort_macro = load_macro("Printer-Setup/prime-lines.cfg", "_PRIME_LINES_ABORT")
        with self.assertRaises(ValueError) as ctx:
            abort_macro.render(
                printer=p,
                params={"T": 2, "REASON": "filament sensor reports empty"},
                action_raise_error=reject,
            )
        self.assertIn("T2 filament sensor reports empty", str(ctx.exception))

    # --- MA-17: BED_FAN_OFF / ON warnings during dryer or active print ---
    def test_ma17_bed_fan_warns_when_dryer_or_print_active(self):
        off_macro = load_macro("Printer-Setup/fans-leds.cfg", "BED_FAN_OFF")
        on_macro = load_macro("Printer-Setup/fans-leds.cfg", "BED_FAN_ON")

        p = five_tool_printer()
        p["gcode_macro _DRYER_STATUS"] = {"is_drying": 1}
        out_off = off_macro.render(printer=p)
        self.assertIn("SET_FAN_SPEED FAN=bed_fan SPEED=0", out_off)
        self.assertIn("DRYER_TIMER", out_off)

        out_on = on_macro.render(printer=p, params={"SPEED": 0.4})
        self.assertIn("filament dryer is active", out_on)

        p["gcode_macro _DRYER_STATUS"] = {"is_drying": 0}
        p["gcode_macro _PRINT_STATE"]["state"] = "printing"
        out_print = off_macro.render(printer=p)
        self.assertIn("active/paused print", out_print)

    # --- MA-20: _BT_KEY description + bounce filter, BT_AFC_STATUS AFC guard ---
    def test_ma20_bt_key_metadata_debounce_and_afc_status_guard(self):
        cfg = configparser.RawConfigParser(inline_comment_prefixes=("#",))
        cfg.read(CONFIG_ROOT / "Printer-Setup/BoxTurtle/bt-controls.cfg", encoding="utf8")
        self.assertTrue(cfg["gcode_macro _BT_KEY"].get("description", "").strip())

        bt_key = load_macro("Printer-Setup/BoxTurtle/bt-controls.cfg", "_BT_KEY")
        p = five_tool_printer()
        p["idle_timeout"] = {"state": "Ready"}
        p["toolhead"]["estimated_print_time"] = 10.02  # 20ms bounce
        p["filament_switch_sensor filament_sensor_T0"] = {"filament_detected": False}
        p["gcode_button WGB_L0_ADV"] = {"state": "RELEASED"}
        p["gcode_button WGB_L0_TRL"] = {"state": "RELEASED"}
        out_bounce = bt_key.render(printer=p, down=[10.0, 0., 0., 0., 0.], params={"LANE": "0", "EDGE": "UP"})
        self.assertNotIn("BT preview", out_bounce)

        afc_status = load_macro("Printer-Setup/AFC/AFC_Hardware.cfg", "BT_AFC_STATUS")
        out_no_afc = afc_status.render(printer=five_tool_printer())
        self.assertIn("RESPOND TYPE=error", out_no_afc)
        self.assertIn("AFC is not loaded", out_no_afc)

    # --- MA-21 / MA-44: MEASURE_TOOL_HEATUP defers is_running=1 to _TOOL_HEATUP_START_TIMER ---
    def test_ma21_heatup_bench_claims_is_running_after_park_and_wait(self):
        bench = load_macro("Printer-Setup/extras/tool-temp-bench.cfg", "MEASURE_TOOL_HEATUP")
        start_timer = load_macro("Printer-Setup/extras/tool-temp-bench.cfg", "_TOOL_HEATUP_START_TIMER")
        p = five_tool_printer()
        p["extruder"]["temperature"] = 150.0
        p["toolhead"]["position"] = [100.0, 150.0, 15.0]
        p["toolhead"]["axis_minimum"] = {"x": 0.0, "y": 0.0, "z": 0.0}
        p["gcode_move"] = {"homing_origin": {"x": 0.0, "y": 0.0, "z": 0.0}}
        p["gcode_macro _TOOL_HEATUP_VARS"] = {
            "is_running": 0, "abort_requested": 0, "extruder": "extruder", "target_temp": 220.0
        }
        p["gcode_macro CLEAN_NOZZLE"] = {"purge_x": 50.0, "purge_y": 0.0, "safe_z": 15.0}
        p["configfile"]["settings"]["extruder"] = {"max_temp": 300.0}
        out = bench.render(
            printer=p,
            params={"TOOL": 0, "START_TEMP": 150, "TARGET_TEMP": 220, "PARK_BUCKET": 1},
            action_raise_error=reject,
        )
        self.assertLess(out.index("RESTORE_GCODE_STATE NAME=heatup_bench_park_state"),
                        out.index("VARIABLE=abort_requested VALUE=0"))
        self.assertNotIn("VARIABLE=is_running VALUE=1", out)
        out_timer = start_timer.render(printer=p, action_raise_error=reject)
        self.assertIn("VARIABLE=is_running VALUE=1", out_timer)
        self.assertIn("UPDATE_DELAYED_GCODE ID=_TOOL_HEATUP_TIMER DURATION=0.5", out_timer)

    # --- MA-22: TEST_SPEED defaults Y_MIN >= 120 on StealthChanger ---
    def test_ma22_test_speed_defaults_y_min_to_safe_y_and_prints_restore_hint(self):
        ts = load_macro("Printer-Setup/extras/test-speed.cfg", "TEST_SPEED")
        p = five_tool_printer()
        p["toolhead"].update(
            axis_minimum={"x": 0.0, "y": 0.0, "z": 0.0},
            max_velocity=500.0,
            max_accel=7000.0,
            minimum_cruise_ratio=0.5,
        )
        p["gcode_move"] = {"homing_origin": {"x": 0.0, "y": 0.0, "z": 0.0}}
        p["configfile"]["settings"]["printer"] = {"max_velocity": 500.0, "max_accel": 10000.0}
        infos = []
        out = ts.render(
            printer=p,
            params={"SPEED": 200, "ACCEL": 3000, "ITERATIONS": 1},
            action_raise_error=reject,
            action_respond_info=lambda m: infos.append(m) or "",
        )
        self.assertIn("G0 X20.0 Y120.0 Z30", out)
        self.assertTrue(any("SET_VELOCITY_LIMIT VELOCITY=500.0 ACCEL=7000.0" in m for m in infos))

    # --- MA-23: START_DRYER sets LED after M140 and SET_FAN_SPEED ---
    def test_ma23_start_dryer_sets_led_after_heater_and_fan(self):
        dryer = load_macro("Printer-Setup/extras/filament-dryer.cfg", "START_DRYER")
        p = five_tool_printer()
        p["gcode_macro _DRYER_STATUS"] = {"is_drying": 0}
        p["gcode_macro _SET_LED_STATUS_DRYING"] = {}
        p["fan_generic bed_fan"] = {}
        p["temperature_sensor chamber"] = {"temperature": 25.0}
        p["configfile"]["settings"]["heater_bed"] = {"max_temp": 120.0}
        out = dryer.render(
            printer=p,
            params={"MATERIAL": "PLA", "PARK": 0},
            action_raise_error=reject,
        )
        self.assertLess(out.index("M140 S50.0"), out.index("_SET_LED_STATUS_DRYING"))
        self.assertLess(out.index("SET_FAN_SPEED FAN=bed_fan"), out.index("_SET_LED_STATUS_DRYING"))


if __name__ == "__main__":
    unittest.main()
