#!/usr/bin/env python3
"""Unit tests for config/scripts/render-identities.py (9-MCU including WGB1/WGB2)."""

from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import shutil
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "config" / "scripts" / "render-identities.py"

SPEC = spec_from_file_location("render_identities", SCRIPT_PATH)
assert SPEC and SPEC.loader
render_identities = module_from_spec(SPEC)
SPEC.loader.exec_module(render_identities)


SAMPLE_IDS = {
    "MAIN": "111111111111",
    "CARTOGRAPHER": "222222222222",
    "T0": "333333333330",
    "T1": "333333333331",
    "T2": "333333333332",
    "T3": "333333333333",
    "T4": "333333333334",
    "WGB1": "444444444441",
    "WGB2": "444444444442",
}


class TestRenderIdentities(unittest.TestCase):
    def test_validate_accepts_all_nine_keys(self) -> None:
        render_identities.validate(SAMPLE_IDS)

    def test_validate_rejects_missing_wgb_keys(self) -> None:
        incomplete = {k: v for k, v in SAMPLE_IDS.items() if k != "WGB2"}
        with self.assertRaises(ValueError):
            render_identities.validate(incomplete)

    def test_validate_rejects_duplicate_uuids(self) -> None:
        dup = dict(SAMPLE_IDS)
        dup["WGB2"] = dup["WGB1"]
        with self.assertRaises(ValueError):
            render_identities.validate(dup)

    def test_validate_rejects_invalid_hex(self) -> None:
        bad = dict(SAMPLE_IDS)
        bad["WGB1"] = "zzzzzzzzzzzz"
        with self.assertRaises(ValueError):
            render_identities.validate(bad)

    def test_render_and_roundtrip_from_live_on_real_repo_templates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / "staged"
            shutil.copytree(REPO_ROOT / "config", staged)

            # Render placeholders in staged payload using synthetic UUIDs
            render_identities.render(staged, SAMPLE_IDS)

            # Verify no placeholders remain in any managed file
            for rel in render_identities.FILES:
                content = (staged / rel).read_text(encoding="utf-8")
                self.assertNotRegex(content, r"@VORON_CAN_[A-Z0-9]+@")

            # Verify multi-MCU wgb5.cfg got both WGB1 and WGB2 in the right sections
            wgb_uuids = render_identities.extract_section_uuids(
                staged / "Printer-Setup" / "BoxTurtle" / "wgb5.cfg"
            )
            self.assertEqual(wgb_uuids["mcu wgb1"], SAMPLE_IDS["WGB1"])
            self.assertEqual(wgb_uuids["mcu wgb2"], SAMPLE_IDS["WGB2"])

            # Verify from_live() extracts all 9 UUIDs accurately from the rendered tree
            extracted = render_identities.from_live(staged)
            self.assertEqual(extracted, SAMPLE_IDS)

    def test_from_file_loads_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            id_file = Path(tmp) / "ids.json"
            id_file.write_text(json.dumps(SAMPLE_IDS), encoding="utf-8")
            loaded = render_identities.from_file(id_file)
            self.assertEqual(loaded, SAMPLE_IDS)


if __name__ == "__main__":
    unittest.main()
