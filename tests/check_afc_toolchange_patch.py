"""Exercise real AFC 790e74d CHANGE_TOOL, TOOL_UNLOAD, and cmd_AFC_M109 handlers offline.

Verifies MCB-01 (no unsolicited save_pos/restore_pos/z_hop on physical toolchanger swaps)
and MCB-04 (unmapped T<n> heater-off fallback, empty-shuttle M109 guard, and min_extrude_temp
floor clamp) against pinned upstream extras/AFC.py.

Usage: python tests/check_afc_toolchange_patch.py path/to/extras/AFC.py [-v]
"""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "config/scripts/patches/afc-stealthchanger-toolchange.patch"
SHA256 = "35f938fce428d8a8f496a1831aafd2083653f04ea52fe29de634e7258807dd8f"


def load_afc_methods(source: bytes) -> SimpleNamespace:
    tree = ast.parse(source)
    cls, = [c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "afc"]
    names = {
        "CHANGE_TOOL",
        "TOOL_UNLOAD",
        "cmd_AFC_M104",
        "cmd_AFC_M109",
        "_wait_for_temp_within_tolerance",
    }
    methods = [f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name in names]
    if len(methods) != len(names):
        raise ValueError(f"Unexpected AFC method layout: found {[m.name for m in methods]}")
    scope = dict(
        State=SimpleNamespace(IDLE="Idle", UNLOADING="Unloading", LOADING="Loading", ERROR="Error"),
        AFCLaneState=SimpleNamespace(
            INFINITE_RUNOUT="Infinite Runout",
            LOADED="Loaded",
            TOOL_UNLOADING="Tool Unloading",
            TOOL_LOADED="Tool Loaded",
        ),
        Optional=object,
        Union=object,
        Tuple=tuple,
        Any=object,
        AFCLane=object,
        AFCExtruder=object,
        AFCGcmd=object,
        traceback=__import__("traceback"),
    )
    exec(compile(ast.Module(body=methods, type_ignores=[]), "AFC.py", "exec"), scope)
    return SimpleNamespace(**{key: scope[key] for key in names})


def prepare(source: bytes) -> tuple[SimpleNamespace, SimpleNamespace]:
    if hashlib.sha256(source).hexdigest() != SHA256:
        raise ValueError("Unexpected AFC.py SHA-256. Review upstream revision first.")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "extras/AFC.py"
        path.parent.mkdir()
        path.write_bytes(source)

        def apply_patch(*flags: str) -> None:
            subprocess.run(
                ["git", "-c", "core.autocrlf=false", "apply", *flags, "-"],
                cwd=folder,
                check=True,
                input=PATCH.read_text(encoding="utf-8").encode("utf-8"),
            )

        apply_patch("--check")
        apply_patch()
        patched = path.read_bytes()
        apply_patch("--reverse", "--check")
        apply_patch("--reverse")
        if path.read_bytes() != source:
            raise ValueError("Reverse patch did not restore upstream AFC.py bytes")
        return load_afc_methods(source), load_afc_methods(patched)


class AfcToolchangePatchTests(unittest.TestCase):
    def _make_rig(self, stock: bool = False, stealthchanger: bool = True):
        handlers = ORIGINAL if stock else PATCHED
        afc = MagicMock()
        afc.stealthchanger = stealthchanger
        afc._check_bypass.return_value = False
        afc.function.check_homed.return_value = True
        afc.verify_macro_positions.return_value = ""
        afc.error_state = False
        afc.in_toolchange = False
        afc.position_saved = False
        afc.number_of_toolchanges = 0
        afc.current_toolchange = 0
        afc.z_hop = 5.0
        afc.temp_wait_tolerance = 2.0
        afc.snapmaker_printer = False
        afc.disable_ooze_check = True
        afc.gcode_move.last_position = [150.0, 150.0, 12.0, 0.0]

        lanes = {}
        tools = {}
        heaters = {}
        for i in range(5):
            ext_name = "extruder" if i == 0 else f"extruder{i}"
            heater = MagicMock()
            heater.min_extrude_temp = 170.0
            heater.cur_temp = 150.0
            heater.get_temp.side_effect = lambda _t, h=heater: (h.cur_temp, 250.0)
            heater.get_name.return_value = ext_name
            heaters[ext_name] = heater

            ext_obj = MagicMock()
            ext_obj.name = ext_name
            ext_obj.th_extruder_name = ext_name
            ext_obj.tc_unit_obj = object()  # Physical StealthChanger toolhead
            ext_obj.lane_loaded = f"lane{i}"
            ext_obj.lanes = {f"lane{i}": f"lane{i}"}
            ext_obj.is_standalone.return_value = False
            ext_obj.get_heater.return_value = heater
            tools[ext_name] = ext_obj

            lane = MagicMock()
            lane.name = f"lane{i}"
            lane.status = "Loaded"
            lane._afc_prep_done = True
            lane.extruder_obj = ext_obj
            lane.map = [f"T{i}"]
            lanes[lane.name] = lane

        afc.lanes = lanes
        afc.tools = tools
        afc.heaters_map = heaters
        afc.active_ext = "extruder1"
        afc.current = "lane1"
        afc.function.get_current_extruder.side_effect = lambda: afc.active_ext
        afc.function.get_current_extruder_obj.side_effect = (
            lambda: tools.get(afc.active_ext) if afc.active_ext else None
        )
        afc.function.get_current_lane_obj.side_effect = (
            lambda: lanes[tools[afc.active_ext].lane_loaded] if afc.active_ext else None
        )
        afc.function.get_lane_by_map.side_effect = (
            lambda m: lanes.get(f"lane{int(m[1:])}")
        )
        afc.toolhead.get_extruder.return_value = tools["extruder"]

        def do_swap(target_lane):
            afc.active_ext = target_lane.extruder_obj.th_extruder_name
            afc.current = target_lane.name

        for ln in lanes.values():
            ln.tool_swap.side_effect = lambda gcmd=None, target=ln: do_swap(target)

        pheaters = MagicMock()
        afc.printer.lookup_object.return_value = pheaters
        reactor = MagicMock()
        reactor.monotonic.return_value = 10.0
        afc.reactor = reactor
        afc.printer.get_reactor.return_value = reactor
        afc.printer.is_shutdown.return_value = False

        afc.TOOL_UNLOAD.side_effect = (
            lambda cur_lane, **kw: handlers.TOOL_UNLOAD(afc, cur_lane, **kw)
        )
        afc.TOOL_LOAD.return_value = True
        afc._wait_for_temp_within_tolerance.side_effect = (
            lambda h, t, tol=20: handlers._wait_for_temp_within_tolerance(afc, h, t, tol)
        )
        afc.cmd_AFC_M109.side_effect = (
            lambda gcmd, wait=True: handlers.cmd_AFC_M109(afc, gcmd, wait=wait)
        )
        return handlers, afc, pheaters

    def test_stock_reproduces_mcb01_restore_pos_and_zhop(self) -> None:
        handlers, afc, _ = self._make_rig(stock=True)
        handlers.CHANGE_TOOL(afc, afc.lanes["lane2"], gcmd=MagicMock())
        # Stock AFC saves position, forces a Z-hop in TOOL_UNLOAD, and restores XY+Z over the print!
        afc.save_pos.assert_called_once()
        afc.move_z_pos.assert_called_once()
        afc.restore_pos.assert_called_once()

    def test_patched_skips_save_restore_pos_and_zhop_for_physical_toolchanger(self) -> None:
        handlers, afc, _ = self._make_rig(stock=False, stealthchanger=True)
        handlers.CHANGE_TOOL(afc, afc.lanes["lane2"], gcmd=MagicMock())
        afc.save_pos.assert_not_called()
        afc.move_z_pos.assert_not_called()
        afc.restore_pos.assert_not_called()
        self.assertFalse(afc.in_toolchange)
        self.assertEqual(afc.active_ext, "extruder2")

    def test_patched_preserves_stock_behavior_when_opted_out_or_mmu_lane(self) -> None:
        # Opted out (stealthchanger=False)
        handlers, afc, _ = self._make_rig(stock=False, stealthchanger=False)
        handlers.CHANGE_TOOL(afc, afc.lanes["lane2"], gcmd=MagicMock())
        afc.save_pos.assert_called_once()
        afc.move_z_pos.assert_called_once()
        afc.restore_pos.assert_called_once()

        # Shared single-nozzle MMU lane (tc_unit_obj is None)
        handlers2, afc2, _ = self._make_rig(stock=False, stealthchanger=True)
        for ext in afc2.tools.values():
            ext.tc_unit_obj = None
        handlers2.CHANGE_TOOL(afc2, afc2.lanes["lane2"], gcmd=MagicMock())
        afc2.save_pos.assert_called_once()
        afc2.restore_pos.assert_called_once()

    def test_mcb04_unmapped_heater_off_and_empty_shuttle_m109_guard(self) -> None:
        handlers, afc, pheaters = self._make_rig(stock=False, stealthchanger=True)
        # Clear lane map (e.g. pre-PREP or remapped to NONE) -> M104 T3 S0 STILL shuts off extruder3!
        afc.function.get_lane_by_map.return_value = None
        gcmd_off = MagicMock()
        gcmd_off.get_int.side_effect = lambda k, default=None, **kw: 3 if k == "T" else default
        gcmd_off.get_float.side_effect = lambda k, default=None: 0.0 if k == "S" else default
        handlers.cmd_AFC_M104(afc, gcmd_off)
        pheaters.set_temperature.assert_any_call(afc.heaters_map["extruder3"], 0.0, False)

        # Empty shuttle (active_ext=None) + M109 S210 without T= MUST refuse instead of heating docked T0!
        pheaters.reset_mock()
        afc.active_ext = None
        gcmd_empty = MagicMock()
        gcmd_empty.get_int.return_value = None
        gcmd_empty.get_float.side_effect = lambda k, default=None: 210.0 if k == "S" else default
        handlers.cmd_AFC_M109(afc, gcmd_empty, wait=True)
        pheaters.set_temperature.assert_not_called()

    def test_mcb04_m109_clamps_wait_floor_to_min_extrude_temp(self) -> None:
        handlers, afc, _ = self._make_rig(stock=False, stealthchanger=True)
        h1 = afc.heaters_map["extruder1"]
        # Current temp is 169.0C (< 170C min_extrude_temp), target is 171.0C (within +-2.0C tolerance!).
        # Stock AFC skips waiting at 169.0C; patched AFC MUST wait until >= 170.0C!
        h1.cur_temp = 169.0

        def warm_on_pause(_t):
            h1.cur_temp = 170.2
            return 11.0

        afc.reactor.pause.side_effect = warm_on_pause
        gcmd = MagicMock()
        gcmd.get_int.side_effect = lambda k, default=None, **kw: 1 if k == "T" else default
        gcmd.get_float.side_effect = lambda k, default=None: 171.0 if k == "S" else default
        handlers.cmd_AFC_M109(afc, gcmd, wait=True)
        afc.reactor.pause.assert_called_once()
        self.assertGreaterEqual(h1.cur_temp, 170.0)


if __name__ == "__main__":
    ORIGINAL, PATCHED = prepare(Path(sys.argv.pop(1)).read_bytes())
    unittest.main()
