#!/usr/bin/env python3
"""Render public CAN placeholders from machine-local configuration.

The public checkout never contains a real CAN UUID. The installer uses the
currently working printer configuration, or an explicitly supplied private
JSON file, and writes the rendered values only into a temporary payload.
"""

import argparse
import json
from pathlib import Path
import re


UUID_RE = re.compile(r"(?im)^\s*canbus_uuid:\s*([0-9a-f]{12})\b")
UUID_VALUE_RE = re.compile(r"(?i)^[0-9a-f]{12}$")
PLACEHOLDER_RE = re.compile(r"@VORON_CAN_([A-Z0-9]+)@")
FILES = {
    "Printer-Setup/hardware.cfg": ("MAIN",),
    "toolchanger/tools/T0.cfg": ("T0",),
    "toolchanger/tools/T1.cfg": ("T1",),
    "toolchanger/tools/T2.cfg": ("T2",),
    "toolchanger/tools/T3.cfg": ("T3",),
    "toolchanger/tools/T4.cfg": ("T4",),
    "Printer-Setup/calibration-probe.cfg": ("CARTOGRAPHER",),
}
LIVE_FILES = {
    "MAIN": "Printer-Setup/hardware.cfg",
    "CARTOGRAPHER": "Printer-Setup/calibration-probe.cfg",
    **{f"T{n}": f"toolchanger/tools/T{n}.cfg" for n in range(5)},
}


def from_live(live: Path) -> dict[str, str]:
    result = {}
    for key, relative in LIVE_FILES.items():
        path = live / relative
        if not path.is_file():
            raise ValueError(
                f"Missing machine-local {relative}; provide VORON_IDENTITIES_FILE "
                "for a first installation"
            )
        found = UUID_RE.findall(path.read_text(encoding="utf-8-sig"))
        if len(found) != 1:
            raise ValueError(
                f"Expected one configured CAN UUID in machine-local {relative}"
            )
        result[key] = found[0].lower()
    return result


def from_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise ValueError("VORON_IDENTITIES_FILE does not exist")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("VORON_IDENTITIES_FILE must be a JSON object")
    return data


def validate(values: dict[str, str]) -> None:
    if set(values) != set(LIVE_FILES):
        raise ValueError("Machine identities require MAIN, CARTOGRAPHER, and T0 through T4")
    if any(not isinstance(v, str) or not UUID_VALUE_RE.fullmatch(v) for v in values.values()):
        raise ValueError("Each CAN UUID must contain exactly 12 hexadecimal characters")
    if len({v.lower() for v in values.values()}) != len(values):
        raise ValueError("Duplicate CAN UUIDs in machine-local configuration")


def render(payload: Path, values: dict[str, str]) -> None:
    for relative, expected in FILES.items():
        path = payload / relative
        source = path.read_text(encoding="utf-8-sig")
        found = tuple(PLACEHOLDER_RE.findall(source))
        if found != expected:
            raise ValueError(f"Public template has unexpected CAN placeholders: {relative}")
        result = PLACEHOLDER_RE.sub(lambda match: values[match.group(1)].lower(), source)
        if PLACEHOLDER_RE.search(result):
            raise ValueError(f"Unrendered CAN placeholder: {relative}")
        path.write_text(result, encoding="utf-8", newline="\n")
        print(f"Rendered machine-local identities in {relative}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--live", type=Path, required=True)
    parser.add_argument("--identities", type=Path)
    args = parser.parse_args()
    values = from_file(args.identities) if args.identities else from_live(args.live)
    validate(values)
    render(args.payload, values)


if __name__ == "__main__":
    main()
