import contextlib
import io
import unittest

import helpers  # noqa: F401

import release_notes as rn

import skills_lib as lib


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = rn.main(list(argv))
    return code, out.getvalue()


class ReleaseTitleTests(unittest.TestCase):
    def test_title_is_the_tag_alone(self):
        version = (lib.REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(run("--title", "v" + version), (0, "v%s\n" % version))

    def test_title_ignores_a_changelog_subtitle(self):
        # 0.2.0's heading has a subtitle ("Mutation testing skill") that must not reach the title
        self.assertEqual(run("--title", "v0.2.0"), (0, "v0.2.0\n"))

    def test_malformed_tag_or_missing_entry_fails(self):
        self.assertEqual(run("--title", "0.2.0")[0], 2)
        self.assertEqual(run("--title", "v9.9.9")[0], 2)


if __name__ == "__main__":
    unittest.main()
