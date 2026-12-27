"""Offline tests for tool_crash-monotonic-and-multidetect.patch (A1, A3, A5)."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock


REPO_ROOT = Path(__file__).resolve().parents[1]
PATCH_PATH = REPO_ROOT / "config/scripts/patches/tool_crash-monotonic-and-multidetect.patch"
TEMP_PI_COPY = Path.home() / "AppData/Local/Temp/voron_tc_patch/tool_crash.py"


def load_tool_crash_class(source: bytes):
    tree = ast.parse(source)
    cls, = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ToolCrash"]
    # Replace relative import constants directly in module scope
    mod = ast.Module(body=[cls], type_ignores=[])
    scope = {
        "STATUS_CHANGING": "changing",
        "STATUS_INITIALIZING": "initializing",
        "STATE_PROBING": "probing",
        "STATE_TOOLCHANGE": "toolchange",
        "STATE_IDLE": "idle",
        "IGN_PROBING": "probing",
        "IGN_ALL": "all",
        "_ALLOWED_IGNORES": {"probing", "all"},
        "logging": __import__("logging"),
    }
    exec(compile(mod, "tool_crash.py", "exec"), scope)
    return scope["ToolCrash"]


def make_instance(cls):
    obj = cls.__new__(cls)
    obj.enabled = True
    obj.expected_tool = None
    obj.crash_mintime = 0.1
    obj._watchdog_interval = 0.5
    obj._watchdog_error_count = 0
    obj._last_error_monotonic = None
    obj._watchdog_error_threshold = 2
    obj._home_timestamp = 0.0
    obj._home_timeblock = 1.0
    obj._state = "idle"
    obj._watchdog_timer = None
    obj.ignore = {"probing"}

    obj.reactor = MagicMock()
    obj.mono = 100.0
    obj.reactor.monotonic.side_effect = lambda: obj.mono
    obj.toolhead = MagicMock()
    obj.toolhead.mcu.estimated_print_time.side_effect = lambda _m: obj.mono + 50.0

    obj.gcode = MagicMock()
    obj.crash_gcode = MagicMock()
    obj.virtual_sdcard = MagicMock()
    obj.virtual_sdcard.is_active.return_value = True
    obj.pause_resume = MagicMock()
    obj.pause_resume.is_paused = False
    obj.printer = MagicMock()
    obj.printer.lookup_object.side_effect = lambda name, default=None: (
        obj.pause_resume if name == "pause_resume"
        else (obj.virtual_sdcard if name == "virtual_sdcard" else default)
    )

    tools = {
        0: SimpleNamespace(tool_number=0, name="tool T0", detect_state=False),
        1: SimpleNamespace(tool_number=1, name="tool T1", detect_state=True),
        2: SimpleNamespace(tool_number=2, name="tool T2", detect_state=False),
    }
    obj.toolchanger = SimpleNamespace(
        status="ready",
        active_tool=tools[1],
        tool_numbers=[0, 1, 2],
        tools=tools,
    )
    return obj


class ToolCrashPatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not TEMP_PI_COPY.is_file():
            raise unittest.SkipTest("Pi baseline copy not present in TEMP")
        cls.orig_bytes = TEMP_PI_COPY.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "tool_crash.py"
            path.write_bytes(cls.orig_bytes)

            def apply(*flags: str) -> None:
                subprocess.run(
                    ["git", "-c", "core.autocrlf=false", "apply", *flags, "-"],
                    cwd=tmp,
                    check=True,
                    input=PATCH_PATH.read_text(encoding="utf-8").encode("utf-8"),
                )

            apply("--check")
            apply()
            cls.patched_bytes = path.read_bytes()
            apply("--reverse", "--check")
            apply("--reverse")
            assert path.read_bytes() == cls.orig_bytes, "Reverse patch mismatch"

        cls.PatchedCls = load_tool_crash_class(cls.patched_bytes)

    def test_a1_uses_host_monotonic_clock_and_sends_pause_immediately(self) -> None:
        tc = make_instance(self.PatchedCls)
        tc.toolchanger.tools[1].detect_state = False
        tc._sync_expected()
        self.assertEqual(tc._watchdog_error_count, 1)
        tc.mono += 0.5
        tc._sync_expected()
        # Callback scheduled at host monotonic + crash_mintime (100.5 + 0.1 = 100.6), NOT MCU print_time (150.6)!
        tc.reactor.register_callback.assert_called_once()
        scheduled_at = tc.reactor.register_callback.call_args.args[1]
        self.assertAlmostEqual(scheduled_at, 100.6, places=4)
        # virtual_sdcard paused immediately when active
        tc.pause_resume.send_pause_command.assert_called_once()

    def test_n1_idle_crash_does_not_call_send_pause_command(self) -> None:
        tc = make_instance(self.PatchedCls)
        tc.virtual_sdcard.is_active.return_value = False
        tc.toolchanger.tools[1].detect_state = False
        tc._sync_expected()
        tc.mono += 0.5
        tc._sync_expected()
        tc.reactor.register_callback.assert_called_once()
        tc.pause_resume.send_pause_command.assert_not_called()

    def test_a3_multiple_tools_detected_triggers_crash(self) -> None:
        tc = make_instance(self.PatchedCls)
        tc.toolchanger.tools[0].detect_state = True
        tc.toolchanger.tools[1].detect_state = True
        tc._sync_expected()
        self.assertEqual(tc._watchdog_error_count, 1)
        tc.mono += 0.5
        tc._sync_expected()
        tc.reactor.register_callback.assert_called_once()
        msg = tc.gcode.respond_info.call_args.args[0]
        self.assertIn("multiple tools detected", msg)
        self.assertIn("tool T0", msg)
        self.assertIn("tool T1", msg)

    def test_a5_closely_spaced_callbacks_count_as_single_sample(self) -> None:
        tc = make_instance(self.PatchedCls)
        tc.toolchanger.tools[1].detect_state = False
        tc._sync_expected()
        self.assertEqual(tc._watchdog_error_count, 1)
        # Only 1 ms later (edge + watchdog tick race) -> must NOT double-count to threshold 2
        tc.mono += 0.001
        tc._sync_expected()
        self.assertEqual(tc._watchdog_error_count, 1)
        tc.reactor.register_callback.assert_not_called()
        # After >= half watchdog interval (0.25 s) -> independent sample counts and triggers crash
        tc.mono += 0.30
        tc._sync_expected()
        tc.reactor.register_callback.assert_called_once()


    def test_d2_patch_contains_unique_v2_log_marker(self) -> None:
        self.assertIn(b"monotonic+multidetect patch v2", self.patched_bytes)


if __name__ == "__main__":
    unittest.main()
