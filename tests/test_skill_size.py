import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SkillSizeTest(unittest.TestCase):
    """スキルが文脈に載せる量が、tools/skill-budget.json の上限を超えていないか。"""

    def test_skills_stay_within_budget(self):
        r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "skill_size.py"),
                            "--check", str(ROOT / "tools" / "skill-budget.json")],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_counts_characters_not_bytes(self):
        r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "skill_size.py"), "--json"],
                           capture_output=True, text=True, encoding="utf-8")
        import json
        data = json.loads(r.stdout)
        skill_md = ROOT / ".github" / "skills" / "tech-writing-ja" / "SKILL.md"
        self.assertLess(data["tech-writing-ja"]["skill_md"], len(skill_md.read_bytes()))


if __name__ == "__main__":
    unittest.main()
