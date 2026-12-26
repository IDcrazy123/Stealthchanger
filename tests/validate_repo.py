#!/usr/bin/env python3
"""Static validation suite for the StealthChanger repository.

Checks:
1. Python syntax check (py_compile) for all .py files in config/ and tests/.
2. JSON syntax check for manifests/.
3. Klipper config [include ...] resolution and exclusive BoxTurtle profile selection.
4. Secret / sensitive data scan (real CAN UUIDs, SAVE_CONFIG block, private keys, tokens).
5. Duplicate section detection within single config files.

Note: Static checks cannot simulate Klipper MCU timing, Jinja2 runtime state,
or physical hardware clearance. Hardware tests must be executed separately
under operator supervision.
"""

from pathlib import Path
import json
import py_compile
import re
import sys


REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_ROOT = REPO_ROOT / "config"

# External files managed on the Pi (not stored in this repository)
EXTERNAL_INCLUDES = {
    "mainsail.cfg",
    "toolchanger/readonly-configs/toolchanger-include.cfg",
}

SECRET_PATTERNS = [
    ("Real 12-hex CAN UUID", re.compile(r"(?im)^\s*canbus_uuid:\s*[0-9a-f]{12}\b")),
    ("SAVE_CONFIG block in public config", re.compile(r"#\*#\s*<---------------------- SAVE_CONFIG ---------------------->")),
    ("Private Key header", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
]

SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]\s*$")
INCLUDE_RE = re.compile(r"^\s*\[include\s+([^\]]+)\]\s*$")


def check_python_syntax() -> list[str]:
    errors = []
    for py_file in sorted(REPO_ROOT.rglob("*.py")):
        if "backups" in py_file.parts:
            continue
        try:
            py_compile.compile(str(py_file), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"Python syntax error in {py_file.relative_to(REPO_ROOT)}: {exc}")
    return errors


def check_manifests() -> list[str]:
    errors = []
    manifests_dir = REPO_ROOT / "manifests"
    for jf in sorted(manifests_dir.glob("*.json")):
        try:
            json.loads(jf.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {jf.relative_to(REPO_ROOT)}: {exc}")
    return errors


def check_config_includes() -> list[str]:
    errors = []
    visited = set()

    def walk(cfg_path: Path) -> None:
        if cfg_path in visited:
            return
        visited.add(cfg_path)
        for line in cfg_path.read_text(encoding="utf-8-sig").splitlines():
            m = INCLUDE_RE.match(line)
            if not m:
                continue
            target = m.group(1).strip()
            if target in EXTERNAL_INCLUDES:
                continue
            resolved = (cfg_path.parent / target).resolve()
            if "*" in target:
                matches = list(cfg_path.parent.glob(target))
                if not matches:
                    errors.append(f"Include glob matched nothing: {target} in {cfg_path.relative_to(REPO_ROOT)}")
                for match in matches:
                    walk(match)
            else:
                if not resolved.is_file():
                    errors.append(f"Missing include target: {target} in {cfg_path.relative_to(REPO_ROOT)}")
                else:
                    walk(resolved)

    printer_cfg = CONFIG_ROOT / "printer.cfg"
    if not printer_cfg.is_file():
        errors.append("Missing config/printer.cfg")
    else:
        walk(printer_cfg)
        setup = CONFIG_ROOT / "Printer-Setup"
        common = setup / "BoxTurtle/wgb5.cfg"
        legacy = {setup / "BoxTurtle" / name for name in (
            "wgb5-legacy.cfg", "legacy-tool-sensors.cfg", "bt-controls.cfg"
        )}
        afc = {setup / "AFC" / name for name in ("AFC.cfg", "AFC_Hardware.cfg")}
        active = visited & (legacy | afc)
        if common not in visited or active not in (legacy, afc):
            errors.append(
                "BoxTurtle requires wgb5.cfg and exactly one complete profile "
                "(legacy or AFC). Active profile files: "
                + ", ".join(sorted(path.name for path in active))
            )
    return errors


def check_duplicate_sections_in_same_file() -> list[str]:
    errors = []
    for cfg in sorted(CONFIG_ROOT.rglob("*.cfg")):
        seen = set()
        for lineno, line in enumerate(cfg.read_text(encoding="utf-8-sig").splitlines(), 1):
            m = SECTION_RE.match(line)
            if not m:
                continue
            sec = m.group(1).strip()
            if sec.startswith("include "):
                continue
            if sec in seen:
                errors.append(f"Duplicate section [{sec}] in {cfg.relative_to(REPO_ROOT)}:{lineno}")
            seen.add(sec)
    return errors


def check_secrets() -> list[str]:
    errors = []
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in (".git", "backups", "__pycache__") for part in path.parts):
            continue
        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".zip", ".bin", ".stdata"):
            continue
        if path == Path(__file__).resolve():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            continue
        for label, pattern in SECRET_PATTERNS:
            if label.startswith("SAVE_CONFIG") and path.suffix.lower() != ".cfg":
                continue
            if pattern.search(text):
                errors.append(f"Secret/sensitive match ({label}) in {path.relative_to(REPO_ROOT)}")
    return errors


# Hot / growing Markdown documentation budgets (max_lines, max_kb, archive_hint)
# Keeps AI Agent startup context bounded long-term; rotate older history into docs/archive/.
DOC_BUDGETS = {
    "AGENTS.md": (180, 20, "Keep rules concise; move deep specs into docs/ or .agents/skills/"),
    "docs/PROJECT_STATE.md": (120, 16, "Move older completed tasks into docs/archive/SESSION_LOG-YYYY-MM.md"),
    "docs/KNOWN_ISSUES.md": (120, 16, "Move RESOLVED issues into docs/archive/RESOLVED_ISSUES.md"),
    "CHANGELOG.md": (160, 20, "Rotate older changelog sections into docs/archive/CHANGELOG-YYYY-MM.md"),
}

SKILL_MAX_LINES = 160
SKILL_MAX_KB = 12
SKILL_NAME_RE = re.compile(r"^[a-z0-9-]+$")


def check_doc_budgets() -> list[str]:
    errors = []
    for rel_path, (max_lines, max_kb, hint) in DOC_BUDGETS.items():
        path = REPO_ROOT / rel_path
        if not path.is_file():
            errors.append(f"Missing required doc: {rel_path}")
            continue
        raw = path.read_bytes()
        lines = raw.decode("utf-8-sig").splitlines()
        size_kb = len(raw) / 1024.0
        if len(lines) > max_lines or size_kb > max_kb:
            errors.append(
                f"Doc budget exceeded for {rel_path}: {len(lines)} lines / {size_kb:.1f} KB "
                f"(limit: {max_lines} lines / {max_kb} KB). {hint}."
            )
    return errors


def check_agent_skills() -> list[str]:
    errors = []
    skills_root = REPO_ROOT / ".agents" / "skills"
    if not skills_root.is_dir():
        errors.append("Missing workspace skills directory: .agents/skills")
        return errors
    skill_dirs = [p for p in sorted(skills_root.iterdir()) if p.is_dir()]
    if not skill_dirs:
        errors.append("No workspace skills found in .agents/skills")
        return errors
    for skill_dir in skill_dirs:
        skill_md = skill_dir / "SKILL.md"
        rel = skill_md.relative_to(REPO_ROOT)
        if not skill_md.is_file():
            errors.append(f"Missing SKILL.md in {skill_dir.relative_to(REPO_ROOT)}")
            continue
        raw = skill_md.read_bytes()
        text = raw.decode("utf-8-sig")
        lines = text.splitlines()
        size_kb = len(raw) / 1024.0
        if len(lines) > SKILL_MAX_LINES or size_kb > SKILL_MAX_KB:
            errors.append(
                f"Skill budget exceeded for {rel}: {len(lines)} lines / {size_kb:.1f} KB "
                f"(limit: {SKILL_MAX_LINES} lines / {SKILL_MAX_KB} KB)."
            )
        fm_match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
        if not fm_match:
            errors.append(f"Missing YAML frontmatter block in {rel}")
            continue
        fm_block = fm_match.group(1)
        if len(fm_block) > 1024:
            errors.append(f"Frontmatter exceeds 1024 chars in {rel} ({len(fm_block)} chars)")
        fields = {}
        for fm_line in fm_block.splitlines():
            if ":" in fm_line and not fm_line.startswith((" ", "\t")):
                k, v = fm_line.split(":", 1)
                fields[k.strip()] = v.strip().strip("\"'")
        name = fields.get("name", "")
        desc = fields.get("description", "")
        if not name or not SKILL_NAME_RE.match(name) or name != skill_dir.name:
            errors.append(
                f"Invalid skill frontmatter name '{name}' in {rel} "
                f"(must match directory '{skill_dir.name}' using [a-z0-9-]+)"
            )
        if not desc.startswith("Use when "):
            errors.append(
                f"Skill description in {rel} must start with 'Use when ' for progressive discovery"
            )
    return errors


def main() -> int:
    checks = [
        ("Python syntax", check_python_syntax),
        ("Manifest JSON", check_manifests),
        ("Config includes", check_config_includes),
        ("Duplicate sections (per file)", check_duplicate_sections_in_same_file),
        ("Secret & CAN UUID scan", check_secrets),
        ("Doc size & line budgets", check_doc_budgets),
        ("Workspace agent skills", check_agent_skills),
    ]
    all_errors = []
    for name, fn in checks:
        errs = fn()
        status = "PASS" if not errs else f"FAIL ({len(errs)})"
        print(f"[{status}] {name}")
        for e in errs:
            print(f"  - {e}")
        all_errors.extend(errs)
    if all_errors:
        print(f"\nValidation failed with {len(all_errors)} error(s).")
        return 1
    print("\nAll static validation checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
