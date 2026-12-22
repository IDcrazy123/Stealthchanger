#!/usr/bin/env python3
"""Render public CAN placeholders from machine-local configuration.

The public checkout never contains a real CAN UUID. The installer uses the
currently working printer configuration, or an explicitly supplied private
JSON file, and writes the rendered values only into a temporary payload.

Supports both single-MCU files (hardware.cfg, calibration-probe.cfg, T0..T4.cfg)
and multi-MCU files (Printer-Setup/BoxTurtle/wgb5.cfg with [mcu wgb1] / [mcu wgb2]).
"""

import argparse
import json
from pathlib import Path
import re


SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]\s*$")
UUID_LINE_RE = re.compile(r"(?i)^\s*canbus_uuid:\s*([0-9a-f]{12})\b")
UUID_VALUE_RE = re.compile(r"(?i)^[0-9a-f]{12}$")
PLACEHOLDER_RE = re.compile(r"@VORON_CAN_([A-Z0-9]+)@")

# Mapping: relative config path -> expected placeholder keys in file order
FILES: dict[str, tuple[str, ...]] = {
    "Printer-Setup/hardware.cfg": ("MAIN",),
    "toolchanger/tools/T0.cfg": ("T0",),
    "toolchanger/tools/T1.cfg": ("T1",),
    "toolchanger/tools/T2.cfg": ("T2",),
    "toolchanger/tools/T3.cfg": ("T3",),
    "toolchanger/tools/T4.cfg": ("T4",),
    "Printer-Setup/calibration-probe.cfg": ("CARTOGRAPHER",),
    "Printer-Setup/BoxTurtle/wgb5.cfg": ("WGB1", "WGB2"),
}

# Mapping: identity key -> (relative config path, Klipper [mcu ...] section header)
LIVE_SOURCES: dict[str, tuple[str, str]] = {
    "MAIN": ("Printer-Setup/hardware.cfg", "mcu"),
    "CARTOGRAPHER": ("Printer-Setup/calibration-probe.cfg", "mcu cartographer"),
    **{f"T{n}": (f"toolchanger/tools/T{n}.cfg", f"mcu EBB{n}") for n in range(5)},
    "WGB1": ("Printer-Setup/BoxTurtle/wgb5.cfg", "mcu wgb1"),
    "WGB2": ("Printer-Setup/BoxTurtle/wgb5.cfg", "mcu wgb2"),
}


def extract_section_uuids(path: Path) -> dict[str, str]:
    """Parse a Klipper config file and map lowercase section headers to CAN UUIDs."""
    uuids: dict[str, str] = {}
    current_section: str | None = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        sec_match = SECTION_RE.match(line)
        if sec_match:
            current_section = sec_match.group(1).strip().lower()
            continue
        uuid_match = UUID_LINE_RE.match(line)
        if uuid_match and current_section:
            if current_section in uuids:
                raise ValueError(
                    f"Duplicate canbus_uuid in section [{current_section}] of {path}"
                )
            uuids[current_section] = uuid_match.group(1).lower()
    return uuids


def from_live(live: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    cache: dict[str, dict[str, str]] = {}
    for key, (relative, section) in LIVE_SOURCES.items():
        if relative not in cache:
            path = live / relative
            if not path.is_file():
                raise ValueError(
                    f"Missing machine-local {relative}; provide VORON_IDENTITIES_FILE "
                    "for a first installation"
                )
            cache[relative] = extract_section_uuids(path)
        sec_key = section.lower()
        if sec_key not in cache[relative]:
            raise ValueError(
                f"Expected canbus_uuid in [{section}] of machine-local {relative}"
            )
        result[key] = cache[relative][sec_key]
    return result


def from_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise ValueError("VORON_IDENTITIES_FILE does not exist")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("VORON_IDENTITIES_FILE must be a JSON object")
    return data


def validate(values: dict[str, str]) -> None:
    if set(values) != set(LIVE_SOURCES):
        expected = ", ".join(sorted(LIVE_SOURCES))
        raise ValueError(f"Machine identities require exact keys: {expected}")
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
