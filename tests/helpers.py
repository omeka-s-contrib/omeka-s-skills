"""Shared test helpers (standard library only)."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()

GOOD_SKILL = """---
name: good-skill
description: Does a useful thing for fixtures. Use when testing the validator with a well-formed skill.
license: MIT
metadata:
  author: tests
  version: "%(version)s"
---

# Good skill

Body text. See [the reference](references/ref.md).
"""


class TempDirTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="omeka-skills-test-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def write(self, relative, text, executable=False):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if executable:
            path.chmod(0o755)
        return path

    def make_skill(self, name="good-skill", skill_md=None, extra=None, references=True):
        text = skill_md if skill_md is not None else GOOD_SKILL % {"version": VERSION}
        if skill_md is None:
            text = text.replace("name: good-skill", "name: %s" % name)
        base = "skills/%s" % name
        self.write(base + "/SKILL.md", text)
        if references:
            self.write(base + "/references/ref.md", "# Ref\n\nText.\n")
        for relative, content in (extra or {}).items():
            self.write(base + "/" + relative, content)
        return self.tmp / "skills"
