import tempfile
import unittest
from pathlib import Path
from unittest import mock

import validate_repo


class AgentSkillsValidationTests(unittest.TestCase):
    def test_repository_skills_pass_validation(self) -> None:
        self.assertEqual(validate_repo.check_agent_skills(), [])
        self.assertEqual(validate_repo.check_doc_budgets(), [])

    def test_rejects_bad_skill_description_and_name_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_dir = root / ".agents" / "skills" / "bad-skill"
            bad_dir.mkdir(parents=True)
            (bad_dir / "SKILL.md").write_text(
                "---\nname: wrong-name\ndescription: Workflow summary instead of trigger\n---\n# Bad\n",
                encoding="utf-8",
            )
            with mock.patch.object(validate_repo, "REPO_ROOT", root):
                errors = validate_repo.check_agent_skills()
            self.assertEqual(len(errors), 2)
            self.assertTrue(any("Invalid skill frontmatter name" in e for e in errors))
            self.assertTrue(any("must start with 'Use when '" in e for e in errors))

    def test_rejects_over_budget_skill_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            big_dir = root / ".agents" / "skills" / "oversized-skill"
            big_dir.mkdir(parents=True)
            body = "\n".join(f"line {i}" for i in range(validate_repo.SKILL_MAX_LINES + 5))
            (big_dir / "SKILL.md").write_text(
                f"---\nname: oversized-skill\ndescription: Use when testing budget enforcement.\n---\n{body}\n",
                encoding="utf-8",
            )
            with mock.patch.object(validate_repo, "REPO_ROOT", root):
                errors = validate_repo.check_agent_skills()
            self.assertEqual(len(errors), 1)
            self.assertIn("Skill budget exceeded", errors[0])


if __name__ == "__main__":
    unittest.main()
