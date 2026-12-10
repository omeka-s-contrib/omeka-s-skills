"""Run the Agent Skills reference validator when it is installed (Python 3.11+)."""

import shutil
import subprocess
import unittest

import helpers  # noqa: F401

import skills_lib as lib


@unittest.skipUnless(shutil.which("skills-ref"), "skills-ref not installed (see requirements-dev.txt)")
class SkillsRefTests(unittest.TestCase):
    def test_every_skill_is_valid(self):
        for skill_dir in lib.discover_skill_dirs():
            with self.subTest(skill_dir.name):
                result = subprocess.run(["skills-ref", "validate", str(skill_dir)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
