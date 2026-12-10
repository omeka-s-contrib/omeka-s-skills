"""Every skill must work when installed alone: no repository root, no sibling skills."""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import helpers

import skills_lib as lib
import validate_skills as v

REPO_ONLY = re.compile(
    r"docs/sources|docs/roadmap|tests/(?:evals|fixtures|agent_evals)|scripts/(?:validate_skills|lint|package_skills|upstream_check|generate_readme|skills_lib)|AGENTS\.md|CONTRIBUTING\.md|\bmake (?:check|generate|validate)"
)


class StandaloneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="omeka-standalone-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def install_alone(self, skill_dir):
        target = self.tmp / "install" / "skills" / skill_dir.name
        shutil.copytree(str(skill_dir), str(target), ignore=shutil.ignore_patterns("__pycache__"))
        return target

    def test_each_skill_validates_in_isolation(self):
        for skill_dir in lib.discover_skill_dirs():
            with self.subTest(skill_dir.name):
                alone = self.install_alone(skill_dir)
                report = v.Report()
                v.validate_skill(alone, helpers.VERSION, report, {})
                self.assertEqual(report.errors, [], report.errors)

    def test_no_references_to_repository_only_files(self):
        for skill_dir in lib.discover_skill_dirs():
            for path in skill_dir.rglob("*"):
                if path.is_file() and path.suffix in (".md", ".py", ".json", ".ini", ".php"):
                    text = path.read_text(encoding="utf-8")
                    if path.name == "blueprint-schema.json":
                        continue
                    for match in REPO_ONLY.finditer(text):
                        line = text[: match.start()].count("\n") + 1
                        self.fail(
                            "%s:%d mentions repository-only path %r"
                            % (path.relative_to(helpers.ROOT), line, match.group(0))
                        )

    def test_scripts_run_from_another_directory(self):
        elsewhere = self.tmp / "cwd"
        elsewhere.mkdir()
        for skill_dir in lib.discover_skill_dirs():
            alone = self.install_alone(skill_dir)
            for script in sorted((alone / "scripts").glob("*.py")) if (alone / "scripts").is_dir() else []:
                with self.subTest("%s/%s" % (skill_dir.name, script.name)):
                    result = subprocess.run(
                        [sys.executable, "-I", str(script), "--help"],
                        capture_output=True,
                        text=True,
                        cwd=str(elsewhere),
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("usage", result.stdout.lower())
                    self.assertNotIn("Traceback", result.stderr)

    def test_bundled_assets_are_found_without_the_repository(self):
        alone = self.install_alone(helpers.ROOT / "skills" / "omeka-s-blueprints")
        schema = alone / "assets" / "schema" / "blueprint-schema.json"
        self.assertTrue(schema.is_file())
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(alone / "scripts/check_blueprint.py"),
                str(alone / "assets/examples/minimal.blueprint.json"),
            ],
            capture_output=True,
            text=True,
            cwd=str(self.tmp),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cross_skill_mentions_are_advice_only(self):
        names = {d.name for d in lib.discover_skill_dirs()}
        link = re.compile(r"\]\(([^)#]+)\)")
        for skill_dir in lib.discover_skill_dirs():
            for path in skill_dir.rglob("*.md"):
                for target in link.findall(path.read_text(encoding="utf-8")):
                    self.assertFalse(
                        any(n in target for n in names - {skill_dir.name}),
                        "%s links to a sibling skill: %s" % (path, target),
                    )


if __name__ == "__main__":
    unittest.main()


class AuthorityLabelTests(unittest.TestCase):
    """Skills about community specifications or third-party tools must say so near the top."""

    EXPECTED = {
        "omeka-s-cli": ("third-party",),
        "omeka-s-playground": ("community",),
        "omeka-s-docker": ("community",),
        "omeka-s-cli-extension": ("community",),
        "omeka-s-blueprints": ("community specification",),
        "omeka-s-linked-data": ("community convention",),
    }

    def test_authority_is_stated_early(self):
        for name, words in self.EXPECTED.items():
            body = (helpers.ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
            head = "\n".join(body.splitlines()[:16]).lower()
            for word in words:
                self.assertIn(word, head, "%s should say it is %s within its first lines" % (name, word))
