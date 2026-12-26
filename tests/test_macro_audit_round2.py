"""Round 2 macro audit unit tests (MA-35, MA-32, MA-26..28, MA-44, MA-29, MA-37, MA-11, MA-36, MA-24, MA-25, MA-30, MA-31, MA-45, MA-46, MA-39)."""
import configparser
import unittest

from test_macro_audit_batch1 import CONFIG_ROOT, five_tool_printer, load_macro, reject


class MacroAuditRound2Tests(unittest.TestCase):
    # --- MA-35 & MA-36: _PRIME_LINES_TOOL aborts on empty sensor and verifies mounted tool ---
    def test_ma35_ma36_prime_lines_tool_verifies_mounted_tool_and_aborts_on_empty(self):
        prime_tool = load_macro("Printer-Setup/prime-lines.cfg", "_PRIME_LINES_TOOL")
        p = five_tool_printer()
        p["gcode_macro PRIME_LINES"] = {
            "line_passes": 2, "final_retract_amount": 0.6, "retract_amount": 5.0,
            "line_x_end_margin": 30.0, "line_gap": 6.0, "line_length": 52.0,
            "prime_amount": 13.33, "wipe_distance": 12.0, "line_y_start": 0.0,
            "line_y_spacing": 0.0, "pass_y_spacing": 3.0, "travel_z": 5.0,
            "prime_z": 0.28, "z_feedrate": 3000, "travel_feedrate": 9000,
            "prime_feedrate": 1200, "retract_feedrate": 3600,
        }
        p["toolhead"]["axis_minimum"] = {"x": 0.0, "y": 0.0, "z": 0.0}
        p["filament_switch_sensor filament_sensor_T1"] = {"enabled": True, "filament_detected": True}

        out = prime_tool.render(
            printer=p,
            params={"T": 1, "TEMP": 220, "SLOT": 0, "COUNT": 1, "FINAL": 1},
            action_raise_error=reject,
        )
        self.assertIn("T1", out)
        self.assertIn("VERIFY_TOOL_DETECTED T=1", out)
        self.assertLess(out.index("T1"), out.index("VERIFY_TOOL_DETECTED T=1"))

        p["filament_switch_sensor filament_sensor_T1"]["filament_detected"] = False
        out_empty = prime_tool.render(
            printer=p,
            params={"T": 1, "TEMP": 220, "SLOT": 0, "COUNT": 1, "FINAL": 1},
            action_raise_error=reject,
        )
        self.assertIn("M104 T1 S0", out_empty)
        self.assertIn("_PRIME_LINES_ABORT T=1", out_empty)
        abort_macro = load_macro("Printer-Setup/prime-lines.cfg", "_PRIME_LINES_ABORT")
        with self.assertRaises(ValueError):
            abort_macro.render(printer=p, params={"T": 1}, action_raise_error=reject)

    # --- MA-32 & MA-11: _TOOL_CRASH_SAFE_PAUSE turns off all tool hotends, keeps bed, sets idle_state=True ---
    def test_ma32_ma11_tool_crash_safe_pause_shuts_off_hotends_and_guards_starting(self):
        crash = load_macro("Printer-Setup/tool-crash.cfg", "_TOOL_CRASH_SAFE_PAUSE")
        p = five_tool_printer()
        p["print_stats"]["state"] = "printing"
        p["gcode_macro _PRINT_STATE"]["state"] = "printing"
        p["gcode_macro RESUME"] = {
            "last_extruder_temp": {"restore": False, "temp": 0.0},
            "restore_idle_timeout": 0,
            "idle_state": False,
        }
        p["gcode_macro _CLIENT_VARIABLE"] = {"idle_timeout": 0}
        p["gcode_macro _PRINT_PAUSED"] = {}
        p["gcode_macro _CLIENT_RETRACT"] = {}
        p["configfile"]["config"]["gcode_macro PAUSE"] = {"rename_existing": "PAUSE_BASE"}
        p["extruder"]["target"] = 250.0
        p["extruder"]["can_extrude"] = True

        out = crash.render(printer=p, action_raise_error=reject)
        self.assertIn("SET_GCODE_VARIABLE MACRO=RESUME VARIABLE=idle_state VALUE=True", out)
        self.assertIn("last_extruder_temp", out)
        self.assertIn("_CLIENT_RETRACT", out)
        for ext in ("extruder", "extruder1", "extruder2", "extruder3", "extruder4"):
            self.assertIn(f"SET_HEATER_TEMPERATURE HEATER={ext} TARGET=0", out)
        self.assertNotIn("heater_bed", out)
        self.assertNotIn("TURN_OFF_HEATERS", out)

        # MA-11: during PRINT_START (phase=starting), skip _CLIENT_RETRACT and advise CANCEL_PRINT
        p["gcode_macro _PRINT_STATE"]["state"] = "starting"
        out_start = crash.render(printer=p, action_raise_error=reject)
        self.assertNotIn("_CLIENT_RETRACT", out_start)
        self.assertIn("CANCEL_PRINT", out_start)
        self.assertIn("SET_HEATER_TEMPERATURE HEATER=extruder TARGET=0", out_start)

        # Already paused: still shuts off all tool hotends and sets idle_state=True
        p["pause_resume"]["is_paused"] = True
        out_paused = crash.render(printer=p, action_raise_error=reject)
        self.assertIn("SET_HEATER_TEMPERATURE HEATER=extruder TARGET=0", out_paused)
        self.assertIn("SET_GCODE_VARIABLE MACRO=RESUME VARIABLE=idle_state VALUE=True", out_paused)

    # --- MA-26: PRINT_END and _CUSTOM_CANCEL_CLEANUP do not emit bare SET_PRESSURE_ADVANCE ADVANCE=0 ---
    def test_ma26_print_end_and_cancel_avoid_bare_pressure_advance_reset(self):
        p = five_tool_printer()
        p["toolhead"]["extruder"] = ""
        p["toolchanger"].update(tool_number=-1, detected_tool_number=-1)
        p["gcode_macro STOP_CRASH_DETECTION"] = {}

        pe = load_macro("Printer-Setup/print-macros.cfg", "PRINT_END")
        out_end = pe.render(printer=p)
        self.assertNotIn("SET_PRESSURE_ADVANCE ADVANCE=0", out_end)
        self.assertIn("_PRINT_FINISH_TOOL_SHUTDOWN", out_end)

        cc = load_macro("Printer-Setup/print-macros.cfg", "_CUSTOM_CANCEL_CLEANUP")
        out_cancel = cc.render(printer=p)
        self.assertNotIn("SET_PRESSURE_ADVANCE ADVANCE=0", out_cancel)
        self.assertIn("_PRINT_FINISH_TOOL_SHUTDOWN", out_cancel)

    # --- MA-27: G32 initializes and verifies KTC state before G28 ---
    def test_ma27_g32_verifies_toolchanger_before_homing(self):
        g32 = load_macro("Printer-Setup/print-macros.cfg", "G32")
        p = five_tool_printer()
        out = g32.render(printer=p)
        self.assertIn("INITIALIZE_TOOLCHANGER", out)
        self.assertIn("_REQUIRE_TOOL_STATE", out)
        self.assertLess(out.index("_REQUIRE_TOOL_STATE"), out.index("G28"))

    # --- MA-28: CONFIRM_TOOL_RECOVERY reports clear CANCEL_PRINT message when paused_tool == -1 ---
    def test_ma28_confirm_tool_recovery_unknown_paused_tool_message(self):
        verify = load_macro("Printer-Setup/print-macros.cfg", "_CONFIRM_TOOL_RECOVERY_VERIFY")
        p = five_tool_printer()
        p["pause_resume"]["is_paused"] = True
        p["gcode_macro _PRINT_STATE"].update(state="paused", paused_tool=-1)
        out = verify.render(printer=p)
        self.assertIn("CANCEL_PRINT", out)
        self.assertNotIn("mount original paused tool T-1", out)

    # --- MA-29: _FILAMENT_RUNOUT_HANDLE ignores runout during PRINT_START (phase=starting) ---
    def test_ma29_runout_handle_does_not_pause_during_print_start(self):
        runout = load_macro("Printer-Setup/print-macros.cfg", "_FILAMENT_RUNOUT_HANDLE")
        p = five_tool_printer()
        p["print_stats"]["state"] = "printing"
        p["gcode_macro _PRINT_STATE"]["state"] = "starting"
        p["filament_switch_sensor filament_sensor_T0"] = {"enabled": True, "filament_detected": False}

        out_starting = runout.render(printer=p, params={"T": 0})
        self.assertNotIn("_FILAMENT_RUNOUT_PAUSE", out_starting)

        p["gcode_macro _PRINT_STATE"]["state"] = "printing"
        out_printing = runout.render(printer=p, params={"T": 0})
        self.assertIn("_FILAMENT_RUNOUT_PAUSE T=0", out_printing)

    # --- MA-30 / MA-09: PRINT_START soft-rejects when toolchanger is changing/initializing ---
    def test_ma30_print_start_soft_rejects_when_toolchanger_busy(self):
        ps = load_macro("Printer-Setup/print-macros.cfg", "PRINT_START")
        p = five_tool_printer()
        p["toolchanger"]["status"] = "changing"
        out = ps.render(printer=p, params={"TOOL": 0, "TOOL_TEMP": 220, "BED_TEMP": 60})
        self.assertIn("RESPOND TYPE=error", out)
        self.assertNotIn("G28", out)

    # --- MA-37: [axiscope] finish_gcode does not re-enable crash detection while idle ---
    def test_ma37_axiscope_finish_gcode_does_not_enable_crash_detection(self):
        cfg = configparser.RawConfigParser(inline_comment_prefixes=("#",))
        cfg.read(CONFIG_ROOT / "Printer-Setup/calibration-probe.cfg", encoding="utf8")
        finish_gcode = cfg["axiscope"]["finish_gcode"]
        self.assertNotIn("START_CRASH_DETECTION", finish_gcode)

    # --- MA-24 & MA-25: after_change_gcode keeps recovery when non-idle; TOOL_ALIGN blocks calibrating ---
    def test_ma24_ma25_toolchanger_recovery_and_calibrating_guards(self):
        cfg = configparser.RawConfigParser(inline_comment_prefixes=("#",))
        cfg.read(CONFIG_ROOT / "toolchanger/toolchanger-config.cfg", encoding="utf8")
        from jinja2 import Environment
        after_change = Environment().from_string(cfg["toolchanger"]["after_change_gcode"])

        p = five_tool_printer()
        p["gcode_macro _PRINT_STATE"]["state"] = "starting"
        p["gcode_macro _TOOL_RECOVERY"]["required"] = 1
        tool = {"tool_number": 1, "name": "T1"}
        out = after_change.render(printer=p, tool=tool)
        self.assertIn("RESPOND TYPE=error", out)
        self.assertNotIn("VARIABLE=required VALUE=0", out)

        align = load_macro("toolchanger/toolchanger-config.cfg", "TOOL_ALIGN_START")
        p["gcode_macro _PRINT_STATE"]["state"] = "calibrating"
        out_align = align.render(printer=p)
        self.assertIn("RESPOND TYPE=error", out_align)
        self.assertNotIn("ENTER_DOCKING_MODE", out_align)

    # --- MA-44: STOP_TOOL_HEATUP aborts in-flight prep without sticking is_running=1 ---
    def test_ma44_heatup_bench_abort_during_wait(self):
        stop = load_macro("Printer-Setup/extras/tool-temp-bench.cfg", "STOP_TOOL_HEATUP")
        start_timer = load_macro("Printer-Setup/extras/tool-temp-bench.cfg", "_TOOL_HEATUP_START_TIMER")
        p = five_tool_printer()
        p["gcode_macro _TOOL_HEATUP_VARS"] = {
            "is_running": 0, "abort_requested": 0, "extruder": "extruder", "tool": 0, "target_temp": 220.0
        }
        out_stop = stop.render(printer=p)
        self.assertIn("VARIABLE=abort_requested VALUE=1", out_stop)

        p["gcode_macro _TOOL_HEATUP_VARS"]["abort_requested"] = 1
        with self.assertRaises(ValueError):
            start_timer.render(printer=p, action_raise_error=reject)

    # --- MA-45: _SET_LED_STATUS_DRYING_COMPLETE restores active tool LED ---
    def test_ma45_dryer_complete_restores_active_tool_ready_led(self):
        done = load_macro("Printer-Setup/extras/filament-dryer.cfg", "_SET_LED_STATUS_DRYING_COMPLETE")
        p = five_tool_printer()
        p["gcode_macro _ALL_TOOLHEADS_LED_SET"] = {}
        p["gcode_macro _SET_ACTIVE_TOOL_READY"] = {}
        out = done.render(printer=p)
        self.assertIn("_ALL_TOOLHEADS_LED_SET STATE=standby", out)
        self.assertIn("_SET_ACTIVE_TOOL_READY", out)

    # --- MA-46: TEST_SPEED rejects mismatched toolchanger sensor and calls VERIFY_TOOL_DETECTED ---
    def test_ma46_test_speed_checks_toolchanger_consistency(self):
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
        p["toolchanger"]["detected_tool_number"] = -1

        with self.assertRaises(ValueError):
            ts.render(printer=p, params={"SPEED": 200, "ACCEL": 3000, "ITERATIONS": 1}, action_raise_error=reject)

        p["toolchanger"]["detected_tool_number"] = 0
        out = ts.render(
            printer=p,
            params={"SPEED": 200, "ACCEL": 3000, "ITERATIONS": 1},
            action_raise_error=reject,
            action_respond_info=lambda m: "",
        )
        self.assertIn("VERIFY_TOOL_DETECTED T=0", out)

    # --- MA-47: PAUSE soft-rejects during PRINT_START (phase=starting) ---
    def test_ma47_pause_soft_rejects_during_print_start(self):
        pause = load_macro("Printer-Setup/print-macros.cfg", "PAUSE")
        p = five_tool_printer()
        p["print_stats"]["state"] = "printing"
        p["gcode_macro _PRINT_STATE"]["state"] = "starting"
        out = pause.render(printer=p, params={}, rawparams="")
        self.assertIn("RESPOND TYPE=error", out)
        self.assertIn("CANCEL_PRINT", out)
        self.assertNotIn("PAUSE_BASE", out)
        self.assertNotIn("_TOOLHEAD_PARK_PAUSE_CANCEL", out)

    # --- MA-49: Mode A keeps RESUME.idle_state=True until _RESUME_FINALIZE succeeds ---
    def test_ma49_mode_a_clears_idle_state_only_in_resume_finalize(self):
        check = load_macro("Printer-Setup/print-macros.cfg", "_RESUME_AFTER_TOOL_CHECK")
        finalize = load_macro("Printer-Setup/print-macros.cfg", "_RESUME_FINALIZE")
        p = five_tool_printer()
        p["pause_resume"]["is_paused"] = True
        p["gcode_macro _PRINT_STATE"].update(state="paused", paused_tool=0)
        p["gcode_macro RESUME"] = {
            "last_extruder_temp": {"restore": True, "temp": 245.0},
            "restore_idle_timeout": 1800,
            "idle_state": True,
        }
        p["gcode_macro _CLIENT_VARIABLE"] = {"runout_sensor": "", "speed_move": 100.0, "user_resume_macro": "_LED_RESUME_WRAPPER"}
        p["configfile"]["settings"]["pause_resume"] = {"recover_velocity": 50.0}
        p["idle_timeout"] = {"state": "Ready"}
        p["filament_switch_sensor filament_sensor_T0"] = {"enabled": True, "filament_detected": True}
        p["extruder"]["can_extrude"] = False

        out_check = check.render(printer=p, params={})
        self.assertIn("M109 S245.0", out_check)
        self.assertNotIn("VARIABLE=idle_state VALUE=False", out_check)

        # If _RESUME_FINALIZE refuses (still cold), idle_state is NOT cleared.
        out_refuse = finalize.render(printer=p, params={"VELOCITY": 100.0})
        self.assertIn("RESUME refused", out_refuse)
        self.assertNotIn("VARIABLE=idle_state VALUE=False", out_refuse)

        # Once hot and ready, _RESUME_FINALIZE runs RESUME_BASE then clears idle_state.
        p["extruder"].update(can_extrude=True, target=245.0, temperature=245.0)
        out_ok = finalize.render(printer=p, params={"VELOCITY": 100.0})
        self.assertIn("RESUME_BASE VELOCITY=100.0", out_ok)
        self.assertIn("SET_GCODE_VARIABLE MACRO=RESUME VARIABLE=idle_state VALUE=False", out_ok)
        self.assertLess(out_ok.index("RESUME_BASE"), out_ok.index("VARIABLE=idle_state VALUE=False"))


if __name__ == "__main__":
    unittest.main()
