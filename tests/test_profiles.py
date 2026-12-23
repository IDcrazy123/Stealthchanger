"""Validate both profiles without switching the live or tracked printer.cfg."""
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import validate_repo


class ProfileTests(unittest.TestCase):
    def test_profile_combinations(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            common = "BoxTurtle/wgb5.cfg"
            legacy = ["BoxTurtle/wgb5-legacy.cfg", "BoxTurtle/legacy-tool-sensors.cfg"]
            afc = ["AFC/AFC.cfg", "AFC/AFC_Hardware.cfg"]
            controls = "BoxTurtle/bt-controls.cfg"
            for name in [common, controls, *legacy, *afc]:
                path = root / "Printer-Setup" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("[include bt-controls.cfg]" if name == legacy[0]
                                else "", encoding="utf8")
            for files, valid in [
                ([common, *legacy], True), ([common, *afc], True),
                ([common], False), (legacy, False), (afc, False),
                ([common, *legacy, *afc], False),
                ([common, *afc, controls], False),
                ([common, legacy[0]], False), ([common, afc[1]], False),
            ]:
                with self.subTest(files=files), patch.object(validate_repo, "CONFIG_ROOT", root):
                    (root / "printer.cfg").write_text(
                        "\n".join(f"[include Printer-Setup/{f}]" for f in files),
                        encoding="utf8",
                    )
                    errors = validate_repo.check_config_includes()
                    if valid:
                        self.assertEqual(errors, [])
                    else:
                        self.assertTrue(any("BoxTurtle" in err for err in errors))

    def test_repository_profiles(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            config = copytree(validate_repo.CONFIG_ROOT, root / "config")
            entry = config / "printer.cfg"
            original = entry.read_text(encoding="utf8").splitlines()
            with patch.object(validate_repo, "REPO_ROOT", root), \
                    patch.object(validate_repo, "CONFIG_ROOT", config):
                for mode in ("legacy", "AFC"):
                    lines = []
                    for line in original:
                        include = line.removeprefix("# ")
                        if include.startswith("[include Printer-Setup/AFC/"):
                            line = include if mode == "AFC" else "# " + include
                        elif include.startswith("[include Printer-Setup/BoxTurtle/") and "legacy" in include:
                            line = include if mode == "legacy" else "# " + include
                        lines.append(line)
                    entry.write_text("\n".join(lines), encoding="utf8")
                    with self.subTest(mode=mode):
                        self.assertEqual(validate_repo.check_config_includes(), [])
