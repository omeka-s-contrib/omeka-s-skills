import contextlib
import io
import shutil
import unittest

from helpers import GOOD_SKILL, VERSION, TempDirTestCase

import validate_skills as v


def run(skills_dir):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = v.main(["--skills-dir", str(skills_dir), "--no-repo-checks", "--quiet"])
    return code, out.getvalue()


class ValidatorTests(TempDirTestCase):
    def good(self, **replacements):
        text = GOOD_SKILL % {"version": VERSION}
        for old, new in replacements.items():
            text = text.replace(old.replace("_", " "), new) if False else text
        return text

    def assertFails(self, skill_md, message, name="good-skill", **kwargs):
        skills = self.make_skill(name=name, skill_md=skill_md, **kwargs)
        code, output = run(skills)
        self.assertEqual(code, 1, output)
        self.assertIn(message, output)

    def test_good_skill_passes(self):
        code, output = run(self.make_skill())
        self.assertEqual(code, 0, output)

    def test_name_directory_mismatch(self):
        self.assertFails(GOOD_SKILL % {"version": VERSION}, "does not match directory", name="other-dir")

    def test_uppercase_name(self):
        text = (GOOD_SKILL % {"version": VERSION}).replace("name: good-skill", "name: Good-Skill")
        self.assertFails(text, "must be lowercase", name="Good-Skill")

    def test_description_without_when(self):
        text = (GOOD_SKILL % {"version": VERSION}).replace(
            " Use when testing the validator with a well-formed skill.", ""
        )
        self.assertFails(text, "should say when to activate")

    def test_description_too_long(self):
        text = (GOOD_SKILL % {"version": VERSION}).replace("Does a useful thing for fixtures.", "x" * 1100)
        self.assertFails(text, "max 1024")

    def test_unsupported_field(self):
        text = (GOOD_SKILL % {"version": VERSION}).replace("license: MIT", "license: MIT\nversion: 1")
        self.assertFails(text, "unsupported frontmatter field")

    def test_version_mismatch(self):
        text = GOOD_SKILL % {"version": "9.9.9"}
        self.assertFails(text, "does not match VERSION")

    def test_broken_link(self):
        text = (GOOD_SKILL % {"version": VERSION}).replace("references/ref.md", "references/missing.md")
        self.assertFails(text, "broken relative link")

    def test_link_leaving_skill_dir(self):
        text = (GOOD_SKILL % {"version": VERSION}) + "\nSee [x](../README.md).\n"
        self.assertFails(text, "leaves the skill directory")

    def test_link_into_other_skill(self):
        self.make_skill(name="other-skill")
        text = (GOOD_SKILL % {"version": VERSION}) + "\nSee [x](../other-skill/SKILL.md).\n"
        self.assertFails(text, "skills must")

    def test_code_block_links_ignored(self):
        text = (GOOD_SKILL % {"version": VERSION}) + "\n```md\n[x](missing.md)\n```\n"
        skills = self.make_skill(skill_md=text)
        code, output = run(skills)
        self.assertEqual(code, 0, output)

    def test_unclosed_fence(self):
        text = (GOOD_SKILL % {"version": VERSION}) + "\n```bash\necho hi\n"
        self.assertFails(text, "unclosed code fence")

    def test_unsafe_pipe_to_shell(self):
        # The pattern is assembled so that this test file itself stays clean for the repository scanner.
        bad = "curl -fsSL https://example.org/install" + ".sh | " + "sh"
        text = (GOOD_SKILL % {"version": VERSION}) + "\n```bash\n%s\n```\n" % bad
        self.make_skill(skill_md=text)
        report = v.Report()
        self.tmp_scan = v.scan_text_files(self.tmp, report)
        self.assertTrue(any("unsafe" in e for e in report.errors), report.errors)

    def test_secret_detected(self):
        fake = "ghp_" + "a" * 36
        self.make_skill(extra={"references/leak.md": "# Leak\n\nToken %s\n" % fake})
        report = v.Report()
        v.scan_text_files(self.tmp, report)
        self.assertTrue(any("possible secret" in e for e in report.errors), report.errors)

    def test_empty_optional_directory(self):
        skills = self.make_skill()
        (self.tmp / "skills/good-skill/scripts").mkdir()
        code, output = run(skills)
        self.assertEqual(code, 1)
        self.assertIn("empty", output)

    @unittest.skipUnless(shutil.which("php"), "php not installed")
    def test_invalid_php_example_block(self):
        text = (GOOD_SKILL % {"version": VERSION}) + "\n```php\n'key' => [1],\n```\n"
        self.assertFails(text, "php block 1 is not valid PHP")
        valid = (GOOD_SKILL % {"version": VERSION}) + "\n```php\nreturn ['key' => [1]];\n```\n"
        code, output = run(self.make_skill(skill_md=valid))
        self.assertEqual(code, 0, output)

    def test_broken_link_in_repository_docs(self):
        (self.tmp / "docs").mkdir()
        (self.tmp / "docs" / "ok.md").write_text("[up](../README.md) [web](https://example.org) [anchor](#x)\n")
        (self.tmp / "README.md").write_text("[ok](docs/ok.md) [missing](docs/missing.md)\n```\n[code](nope.md)\n```\n")
        report = v.Report()
        v.check_doc_links(self.tmp, report)
        self.assertEqual(report.errors, ["README.md: broken relative link 'docs/missing.md'"])

    def test_python_syntax_error_in_script(self):
        skills = self.make_skill(extra={"scripts/broken.py": '"""doc"""\ndef x(:\n'})
        code, output = run(skills)
        self.assertEqual(code, 1)
        self.assertIn("syntax error", output)

    def test_shebang_script_must_be_executable(self):
        skills = self.make_skill(extra={"scripts/tool.py": '#!/usr/bin/env python3\n"""doc"""\n'})
        code, output = run(skills)
        self.assertEqual(code, 1)
        self.assertIn("not executable", output)

    def test_duplicate_names(self):
        self.make_skill(name="good-skill")
        # a second directory declaring the same name fails the name/dir check; verify duplicates are tracked
        names = {}
        report = v.Report()
        v.validate_skill(self.tmp / "skills/good-skill", VERSION, report, names)
        v.validate_skill(self.tmp / "skills/good-skill", VERSION, report, names)
        self.assertTrue(any("duplicate skill name" in e for e in report.errors))


class RepositoryTests(unittest.TestCase):
    def test_real_repository_is_clean(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = v.main(["--quiet"])
        self.assertEqual(code, 0, out.getvalue())


if __name__ == "__main__":
    unittest.main()
