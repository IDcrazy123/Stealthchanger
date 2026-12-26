---
name: closing-session-handoff
description: Use when finishing a development, debugging, calibration, or documentation task that modified repository files or printer state, or when rotating hot documentation files near line or byte limits.
---

# Closing Session & 3-Tier Documentation Handoff

## Core Principle

Preserve complete engineering continuity for the next AI Agent while keeping startup context strictly bounded (`ADR-008`), enforced automatically by `tests/validate_repo.py`.

## When NOT to Use

- **Skip completely for Tier 1 read-only tasks** (pure Q&A, code explanations, read-only printer/log checks with zero repo or printer state changes). Do not churn `PROJECT_STATE.md` or `CHANGELOG.md` when nothing changed.

## 3-Tier Documentation Budgets & Rotation Rules

| File (Hot Tier) | Hard Cap (`validate_repo.py`) | Rotation Target (`docs/archive/`) |
|---|---|---|
| `AGENTS.md` | `≤ 180 lines` / `≤ 20 KB` | Move detailed procedures into `docs/*.md` or `.agents/skills/*` |
| `docs/PROJECT_STATE.md` | `≤ 120 lines` / `≤ 16 KB` | Keep snapshot + 5–7 newest highlights; move older items to `docs/archive/SESSION_LOG-YYYY-MM.md` |
| `docs/KNOWN_ISSUES.md` | `≤ 120 lines` / `≤ 16 KB` | Keep open/monitoring issues only; move `RESOLVED` items to `docs/archive/RESOLVED_ISSUES.md` |
| `CHANGELOG.md` | `≤ 160 lines` / `≤ 20 KB` | Rotate older dated sections to `docs/archive/CHANGELOG-YYYY-MM.md` |

- **Warm Tier (`docs/ARCHITECTURE.md`, `HARDWARE.md`, `TOOLCHANGER.md`, `MACROS.md`, `CALIBRATION.md`, `DEPLOYMENT.md`, `TROUBLESHOOTING.md`, `DECISIONS.md`):** Update **in-place** when facts or ADRs change; never append session diaries. Tag claims accurately (`VERIFIED`, `UNVERIFIED`, `ASSUMPTION`, `UNKNOWN`, `TODO`, `BLOCKED`).

## Pre-Commit & Git Hygiene Checklist

1. **Update memory files concisely:** `docs/PROJECT_STATE.md`, `CHANGELOG.md`, plus `docs/DECISIONS.md` (new `ADR-*`), `docs/KNOWN_ISSUES.md`, or `docs/INDEX.md` if affected.
2. **Run full verification suite (must PASS 100% after doc edits):**
   ```sh
   python tests/validate_repo.py
   python -m unittest discover -s tests -v
   ```
3. **Scoped Git Staging Only:** Run `git status -sb` and `git diff --stat`. Stage **only** files belonging to the current task (`git add <explicit-paths>`); never run `git add -A` or discard uncommitted user changes outside task scope. Commit using **Conventional Commits** on a non-`main` branch unless instructed otherwise.

## Final Handoff Report Contract (Required Shape)

End the session response with a concise structured summary covering these 7 items in order:
1. **What & Why:** Changes made and root cause / engineering goal.
2. **Modified Files & Commit:** Clickable links to changed files, branch name, and commit hash.
3. **Verified Checks:** Exact commands run (`validate_repo.py`, `unittest`, dry-run, etc.) and pass counts.
4. **Unverified / Hardware Pending:** Anything not yet tested on physical hardware (never claim hardware pass from static/unit tests).
5. **Remaining Risks & Rollback:** Residual risks and how to revert if needed.
6. **Deployment Status:** Explicitly state `Local repo only (not deployed to voron-local)` or verified live commit + backup ID.
7. **Next Steps:** Recommended immediate follow-up task.
