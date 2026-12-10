import unittest

import helpers  # noqa: F401

import generate_readme as g


class ReadmeTests(unittest.TestCase):
    def test_catalog_lists_every_skill_once(self):
        import skills_lib as lib

        text = g.catalog()
        for skill_dir in lib.discover_skill_dirs():
            self.assertEqual(text.count("[`%s`]" % skill_dir.name), 1, skill_dir.name)

    def test_render_is_idempotent(self):
        once = g.render(g.README.read_text(encoding="utf-8"))
        self.assertEqual(once, g.render(once))

    def test_readme_is_current(self):
        self.assertIsNone(g.check())

    def test_missing_markers_fail(self):
        with self.assertRaises(SystemExit):
            g.render("# no markers")


if __name__ == "__main__":
    unittest.main()
