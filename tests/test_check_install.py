"""Offline checks of the option handling in scripts/check_install.py (the Skills CLI itself is covered in CI)."""

import subprocess
import sys
import unittest

from helpers import ROOT

SCRIPT = ROOT / "scripts" / "check_install.py"


class CheckInstallOptionTests(unittest.TestCase):
    def run_script(self, *extra):
        # --npx python3 passes the availability check; an invalid --skills name must stop before any install.
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--source",
                ".",
                "--agent",
                "claude-code",
                "--scope",
                "project",
                "--npx",
                sys.executable,
                *extra,
            ],
            capture_output=True,
            text=True,
        )

    def test_unknown_skill_name_is_rejected_before_installing(self):
        done = self.run_script("--skills", "omeka-s-router,not-a-skill")
        self.assertEqual(done.returncode, 2)
        self.assertIn("not-a-skill", done.stderr)

    def test_help_documents_the_option(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertIn("--skills", done.stdout)


if __name__ == "__main__":
    unittest.main()
