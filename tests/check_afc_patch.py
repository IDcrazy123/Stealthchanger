"""Exercise real AFC 790e74d handlers with mocked Klipper. No printer I/O.

Usage: python tests/check_afc_patch.py path/to/extras/AFC_error.py
"""
import ast
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

from test_afc_pause_resume import paused_printer, render

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "config/scripts/patches/afc-stealthchanger-pause-resume.patch"
SHA256 = "90031b45121735bf6b1a0dd1c52599a0287745670abcfd643c9339034a7669fb"


def load_handlers(source):
    # Do not import Klipper, start a reactor, or run upstream module setup.
    tree = ast.parse(source)
    cls, = [c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "afcError"]
    names = {"__init__", "cmd_AFC_PAUSE", "cmd_AFC_RESUME", "reset_failure"}
    methods = [f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name in names]
    if len(methods) != len(names):
        raise ValueError("Unexpected AFC handler layout")
    scope = dict(State=SimpleNamespace(IDLE="Idle", ERROR="Error"),
                 GCodeCommand=object, ConfigWrapper=object)
    exec(compile(ast.Module(body=methods, type_ignores=[]), "AFC_error.py", "exec"), scope)
    return SimpleNamespace(**{key: scope[key] for key in names})


def prepare(source):
    if hashlib.sha256(source).hexdigest() != SHA256:
        raise ValueError("Unexpected AFC_error.py. Review the upstream revision first.")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "extras/AFC_error.py"
        path.parent.mkdir()
        path.write_bytes(source)

        def apply_patch(*flags):
            subprocess.run(["git", "-c", "core.autocrlf=false", "apply", *flags, "-"],
                           cwd=folder, check=True,
                           input=PATCH.read_text(encoding="utf8").encode())

        apply_patch("--check")
        apply_patch()
        patched = path.read_bytes()
        apply_patch("--reverse", "--check")
        apply_patch("--reverse")
        if path.read_bytes() != source:
            raise ValueError("Reverse patch did not restore upstream bytes")
        return load_handlers(source), load_handlers(patched)


class HandlerTests(unittest.TestCase):
    def setup_handler(self, n=4, stock=False):
        self.p = p = paused_printer(n)
        self.calls = []
        self.handler = ORIGINAL if stock else PATCHED
        self.gcmd = MagicMock()
        self.gcmd.get_raw_command_parameters.return_value = "VELOCITY=50"
        self.owner = obj = MagicMock()
        config = MagicMock()
        config.getsection.return_value.getboolean.return_value = True
        self.handler.__init__(obj, config)
        obj.printer.lookup_object.return_value.get_status.side_effect = (
            lambda _: p["gcode_macro BT_AFC_STATUS"])
        if not stock:
            config.getsection.assert_called_once_with("AFC")
            config.getsection.return_value.getboolean.assert_called_once_with(
                "stealthchanger_pause_resume", False)
        obj.pause = True
        obj.AFC_RENAME_RESUME_NAME = "_AFC_RENAMED_RESUME_"
        obj.AFC_RENAME_PAUSE_NAME = "_AFC_RENAMED_PAUSE_"
        obj.reset_failure.side_effect = lambda: PATCHED.reset_failure(obj)
        obj.set_error_state.side_effect = lambda v: setattr(obj.afc, "error_state", v)
        self.afc = a = obj.afc
        a.function.is_paused.side_effect = lambda: p["pause_resume"]["is_paused"]
        a.function.is_homed.return_value = True
        a.in_toolchange = False
        a.current_state = "Error"
        a.error_state = a.position_saved = True
        a.last_gcode_position = a.gcode_move.last_position = [0, 0, 10, 0]
        a.z_hop = 5
        a.run_script.side_effect = self.dispatch

    def dispatch(self, script, gcmd):
        self.calls.append(script)
        if script.startswith("_AFC_RENAMED_RESUME_"):
            if "_RESUME_AFTER_TOOL_CHECK" not in render("RESUME", self.p):
                return
            if "_RESUME_FINALIZE" not in render("_RESUME_AFTER_TOOL_CHECK", self.p):
                return
            final = render("_RESUME_FINALIZE", self.p)
            if "RESUME_BASE VELOCITY=50" in final:
                self.calls.append("RESUME_BASE")
                self.p["pause_resume"]["is_paused"] = False
                ack = "SET_GCODE_VARIABLE MACRO=BT_AFC_STATUS VARIABLE=resume_count VALUE=8"
                self.assertLess(final.index("RESUME_BASE"), final.index(ack))
                self.p["gcode_macro BT_AFC_STATUS"]["resume_count"] = 8

    def check_no_motion(self):
        self.afc.move_z_pos.assert_not_called()
        self.afc.restore_pos.assert_not_called()
        self.afc.function.check_absolute_mode.assert_not_called()

    def test_original_reproduces_ki012(self):
        self.setup_handler(stock=True)
        self.p["toolchanger"]["detected_tool_number"] = 3
        self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
        self.assertTrue(self.p["pause_resume"]["is_paused"])
        self.afc.move_z_pos.assert_called_once()
        self.afc.restore_pos.assert_called_once_with(False)
        self.owner.set_error_state.assert_called_once_with(False)

    def test_refusal_preserves_error_and_saved_position(self):
        for key, field, value in [
            ("toolchanger", "detected_tool_number", 3),
            ("filament_switch_sensor extruder4_tool_start", "filament_detected", False),
            ("extruder4", "can_extrude", False),
            ("gcode_macro _TOOL_RECOVERY", "required", 1),
        ]:
            with self.subTest(field=field):
                self.setup_handler()
                self.p[key][field] = value
                self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
                self.check_no_motion()
                self.assertNotIn("RESUME_BASE", self.calls)
                self.owner.reset_failure.assert_not_called()
                self.assertTrue(self.afc.position_saved and self.afc.error_state)
                self.assertTrue(self.owner.pause and self.p["pause_resume"]["is_paused"])

    def test_success_once_per_tool(self):
        for n in range(5):
            with self.subTest(tool=n):
                self.setup_handler(n)
                self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
                self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
                self.assertEqual(self.calls, ["_AFC_RENAMED_RESUME_ VELOCITY=50", "RESUME_BASE"])
                self.check_no_motion()
                self.owner.reset_failure.assert_called_once()
                self.assertFalse(self.afc.position_saved or self.afc.error_state or self.owner.pause)

    def test_refused_then_retried(self):
        self.setup_handler()
        sensor = self.p["filament_switch_sensor extruder4_tool_start"]
        sensor["filament_detected"] = False
        self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
        self.assertTrue(self.afc.position_saved and self.afc.error_state)
        sensor["filament_detected"] = True
        self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
        self.assertEqual(self.calls.count("RESUME_BASE"), 1)
        self.owner.reset_failure.assert_called_once()
        self.check_no_motion()

    def test_stock_behavior_when_opted_out(self):
        self.setup_handler()
        self.owner.stealthchanger = False
        self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
        self.afc.move_z_pos.assert_called_once()
        self.afc.restore_pos.assert_called_once_with(False)

    def test_busy_and_toolchange(self):
        for changing, state in [(True, "Error"), (False, "Loading")]:
            self.setup_handler()
            self.afc.in_toolchange = changing
            self.afc.current_state = state
            self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
            self.afc.run_script.assert_not_called()
            self.owner.reset_failure.assert_not_called()
            self.assertEqual(self.afc.in_toolchange, changing)
            self.check_no_motion()

    def test_exception_keeps_recovery_data(self):
        self.setup_handler()
        self.afc.run_script.side_effect = RuntimeError("restore failed")
        with self.assertRaises(RuntimeError):
            self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
        self.owner.reset_failure.assert_not_called()
        self.assertTrue(self.afc.position_saved and self.afc.error_state)
        self.check_no_motion()

    def test_both_ack_and_unpaused_required(self):
        for paused, count in [(False, 7), (True, 8), (False, 9)]:
            with self.subTest(paused=paused, count=count):
                self.setup_handler()

                def partial_resume(*args, **kwargs):
                    self.p["pause_resume"]["is_paused"] = paused
                    self.p["gcode_macro BT_AFC_STATUS"]["resume_count"] = count

                self.afc.run_script.side_effect = partial_resume
                self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
                self.owner.reset_failure.assert_not_called()
                self.check_no_motion()

    def test_missing_counter_blocks_before_delegation(self):
        self.setup_handler()
        self.p["gcode_macro BT_AFC_STATUS"].clear()
        self.handler.cmd_AFC_RESUME(self.owner, self.gcmd)
        self.afc.run_script.assert_not_called()
        self.owner.reset_failure.assert_not_called()
        self.check_no_motion()

    def test_pause_delegates_without_motion(self):
        for changing in (False, True):
            self.setup_handler()
            self.afc.in_toolchange = changing
            self.handler.cmd_AFC_PAUSE(self.owner, self.gcmd)
            self.assertEqual(self.calls, [])
            self.p["pause_resume"]["is_paused"] = False
            self.handler.cmd_AFC_PAUSE(self.owner, self.gcmd)
            expected = "_TOOL_CRASH_SAFE_PAUSE" if changing else "_AFC_RENAMED_PAUSE_ VELOCITY=50"
            self.assertEqual(self.calls, [expected])
            self.check_no_motion()


if __name__ == "__main__":
    ORIGINAL, PATCHED = prepare(Path(sys.argv.pop(1)).read_bytes())
    unittest.main()
