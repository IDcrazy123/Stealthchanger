"""Offline AFC and Moonraker integration tests. Pass a directory of pinned sources."""
from __future__ import annotations

import ast
import asyncio
import hashlib
import itertools
import logging
import subprocess
import sys
import tempfile
import unittest
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

HASHES = {
    "AFC_extruder": "ae5a8a8988504bcc31daa592c73f4d31e9aa52ae2b03eba46ff90858ae7afb6b",
    "AFC_functions": "d052bac20e262712e38c26e66146fca72d0086b5de3e5f148bc50abe7ae943f4",
    "AFC_spool": "bed2d8fcaf341d6eaa3c2675c4aa0041d94d7671b199f2ec6e5151e53879d2cf",
    "AFC_lane": "1bf7f7c262183d4517a5eee8300c78d76f52b14e1d321b5ceb3f70518238bc18",
    "spoolman": "eef6d6eb539cfe6fb14c21bc6588c000056e8d69916cbff0ced45ef782c1fa2f",
}
PATCH = Path(__file__).resolve().parents[1] / "config/scripts/patches/afc-spool-activation.patch"


def sources(folder):
    original = {}
    for name, digest in HASHES.items():
        data = (folder / (name + ".py")).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected source for {name}")
        original[name] = data
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "extras"
        root.mkdir()
        for name, data in original.items():
            (root / (name + ".py")).write_bytes(data)

        def apply(*args):
            subprocess.run(["git", "-c", "core.autocrlf=false", "apply", *args, "-"],
                           input=PATCH.read_text().encode(), cwd=tmp, check=True)

        apply("--check")
        apply()
        patched = {p.stem: p.read_bytes() for p in root.glob("*.py")}
        apply("--reverse")
        for name, data in original.items():
            if (root / (name + ".py")).read_bytes() != data:
                raise ValueError("Rollback mismatch")
        return original, patched


def isolate(src, name, *methods):
    # Never import plugins or initialize Klipper, HTTP, database or hardware.
    tree = ast.parse(src[name])
    compile(tree, name, "exec")
    nodes = [n for cls in tree.body if isinstance(cls, ast.ClassDef)
             for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
             and n.name in methods]
    if len(nodes) != len(methods):
        raise ValueError(name)
    scope = dict(logging=logging, DB_NAMESPACE="test", ACTIVE_SPOOL_KEY="id", Enum=Enum)
    if name == "AFC_lane":
        nodes.insert(0, next(n for n in tree.body if isinstance(n, ast.ClassDef)
                             and n.name == "AFCLaneState"))
    exec(compile(ast.Module(nodes, []), name, "exec"), scope)
    return type(name, (), {method: scope[method] for method in methods}), scope


def rig(src):
    moon = isolate(src, "spoolman", "set_active_spool", "_handle_status_update",
                   "_add_extrusion", "report_extrusion")[0]()
    moon.server, moon.database, moon.spool_history = Mock(), Mock(), Mock()
    moon.spool_id, moon.pending_reports = None, {}
    moon._current_extruder = "extruder"
    moon._last_epos = moon._highest_epos = 0
    spool = isolate(src, "AFC_spool", "set_active_spool")[0]()
    spool.afc = SimpleNamespace(spoolman="mock")
    spool.printer, spool.logger = Mock(command_error=RuntimeError), Mock()
    spool.SPOOLMAN_REMOTE_METHOD = "spoolman_set_active_spool"
    rpc = spool.printer.lookup_object.return_value.call_remote_method
    rpc.side_effect = lambda method, spool_id: moon.set_active_spool(spool_id)
    fn = isolate(src, "AFC_functions", "handle_activate_extruder")[0]()
    lanes = {}
    for i in range(5):
        lane = Mock(prep_state=True, load_state=True, tool_loaded=True, spool_id=str(i + 1))
        lane.name = f"lane{i}"
        lanes[lane.name] = lane
    fn.afc = SimpleNamespace(lanes=lanes, spool=spool)
    fn.logger = Mock()

    def select(i):
        fn.get_current_lane_obj = lambda: lanes.get(f"lane{i}")
        fn.handle_activate_extruder(0, None)

    def move(e, i=0):
        moon._handle_status_update({"toolhead": {"position": [0, 0, 0, e],
                                                "extruder": f"extruder{i or ''}"}}, 0)

    return SimpleNamespace(moon=moon, select=select, move=move, lanes=lanes, rpc=rpc)


class Scenarios(unittest.TestCase):
    def test_duplicate_after_retract(self):
        for src, expected in [(original, 12), (patched, 10)]:
            r = rig(src)
            r.select(0)
            r.move(10)
            r.move(8)
            r.select(0)
            r.move(10)
            self.assertEqual(r.moon.pending_reports, {1: expected})

    def test_all_transitions(self):
        for a, b in itertools.product(range(5), repeat=2):
            with self.subTest(a=a, b=b):
                r = rig(patched)
                r.select(a)
                r.move(0, a)
                r.move(5, a)
                r.select(b)
                if b != a:
                    r.move(0, b)
                r.move(10 if a == b else 5, b)
                expected = {a + 1: 10} if a == b else {a + 1: 5, b + 1: 5}
                self.assertEqual(r.moon.pending_reports, expected)
                self.assertEqual(r.moon.spool_id, b + 1)
                self.assertEqual(r.rpc.call_count, 2)
                r.select(None)
                self.assertIsNone(r.moon.spool_id)

    def test_invalid_mapping(self):
        r = rig(original)
        r.lanes["lane1"].spool_id = "bad"
        with self.assertRaises(ValueError):
            r.select(1)
        for value in (None, "", 0, "0", -1, "bad", True, 2.5):
            r = rig(patched)
            r.select(0)
            r.lanes["lane1"].spool_id = value
            r.select(1)
            r.move(3)
            self.assertIsNone(r.moon.spool_id)
            self.assertEqual(r.moon.pending_reports, {})
            r.lanes["lane1"].sync_to_extruder.assert_called_once()

    def test_rpc_failure_leaves_stale_id(self):
        r = rig(patched)
        r.select(0)
        deliver = r.rpc.side_effect
        r.rpc.side_effect = RuntimeError
        r.select(1)
        self.assertEqual(r.moon.spool_id, 1)
        r.lanes["lane1"].sync_to_extruder.assert_called_once()

        r.rpc.side_effect = deliver
        r.select(1)
        self.assertEqual(r.moon.spool_id, 2)

    def test_reporting(self):
        for code in (200, 404, 503):
            for active in (0, 1):
                r = rig(patched)
                m = r.moon
                r.select(0)
                r.move(10)
                r.select(active)
                m.ws_connected, m.sync_rate_seconds = False, 5
                m.http_client = AsyncMock()
                asyncio.run(m.report_extrusion(0))
                m.http_client.request.assert_not_awaited()
                self.assertEqual(m.pending_reports, {1: 10})
                m.ws_connected, m._error_logged = True, False
                m.eventloop, m.spoolman_url = Mock(), "mock"
                m.eventloop.get_loop_time.return_value = 0
                m._get_response_error = Mock(return_value="offline")
                response = Mock(status_code=code)
                response.has_error.return_value = code != 200
                m.http_client.request.return_value = response
                asyncio.run(m.report_extrusion(1))
                self.assertEqual(m.pending_reports, {1: 10} if code == 503 else {})
                self.assertEqual(m.spool_id, None if code == 404 and not active else active + 1)
                if code == 503:
                    response.has_error.return_value = False
                    asyncio.run(m.report_extrusion(2))
                    self.assertEqual(m.pending_reports, {})
                    self.assertEqual(m.http_client.request.await_args.kwargs["body"],
                                     {"use_length": 10})

    def test_delayed_switch_events(self):
        # Characterize both orderings. No acknowledgement between the two streams.
        r = rig(patched)
        r.select(0)
        r.move(10)
        r.select(1)
        r.move(11)  # Last sample of T0 arrives after the new ID.
        self.assertEqual(r.moon.pending_reports, {1: 10, 2: 1})
        r = rig(patched)
        r.select(0)
        r.move(0, 1)
        r.move(1, 1)  # First extrusion of T1 arrives before its ID.
        r.select(1)
        self.assertEqual(r.moon.pending_reports, {1: 1})

    def test_bypass_sensor_matrix(self):
        cls, _ = isolate(patched, "AFC_extruder", "_handle_toolhead_sensor_runout")
        ext = cls()
        ext.enable_runout = ext.enable_runout_in_bypass = True
        ext.lane_loaded, ext.lanes = None, {}
        ext.afc, ext.on_shuttle = Mock(), Mock()
        for active, sensor in itertools.product(range(5), repeat=2):
            ext.on_shuttle.return_value = active == sensor
            for flags in itertools.product((False, True), repeat=4):
                present, printing, changing, error = flags
                with self.subTest(active=active, sensor=sensor, flags=flags):
                    ext.afc.error.AFC_error.reset_mock()
                    ext.afc.in_toolchange, ext.afc.error_state = changing, error
                    ext.afc.function.is_printing.return_value = printing
                    ext._handle_toolhead_sensor_runout(present, "tool_start", None)
                    expected = (active == sensor and printing and not present
                                and not changing and not error)
                    self.assertEqual(ext.afc.error.AFC_error.call_count, int(expected))

    def test_ebb_runout_matrix(self):
        cls, scope = isolate(patched, "AFC_lane", "_is_normal_printing_state",
                             "handle_toolhead_runout")
        for state, flags in itertools.product(scope["AFCLaneState"],
                                              itertools.product((False, True), repeat=5)):
            printing, changing, mounted, prep, load = flags
            with self.subTest(state=state, flags=flags):
                lane = cls()
                lane.afc = Mock(in_toolchange=changing)
                lane.afc.function.is_printing.return_value = printing
                lane.extruder_obj = Mock()
                lane.extruder_obj.on_shuttle.return_value = mounted
                lane.extruder_obj.is_standalone.return_value = False
                lane.extruder_obj.fila_tool_start.runout_helper.sensor_enabled = True
                lane.hub_obj = lane.runout_lane = None
                lane.status, lane.prep_state, lane.raw_load_state = state, prep, load
                lane._perform_pause_runout = Mock()
                lane.handle_toolhead_runout(None, "tool_start")
                eligible = printing and mounted and not changing and state in ("Tooled", "Loaded")
                jam = eligible and prep and load
                self.assertEqual(lane.afc.error.AFC_error.call_count, int(jam))
                self.assertEqual(lane.afc.error.pause_resume.send_pause_command.call_count, int(jam))
                self.assertEqual(lane._perform_pause_runout.call_count, int(eligible and not jam))


if __name__ == "__main__":
    original, patched = sources(Path(sys.argv.pop(1)))
    unittest.main()
