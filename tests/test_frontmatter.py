import unittest

import helpers  # noqa: F401

import skills_lib as lib


class FrontmatterTests(unittest.TestCase):
    def test_parses_scalars_and_metadata(self):
        data = lib.parse_frontmatter(
            'name: a-b\ndescription: Does it. Use when x.\nmetadata:\n  author: me\n  version: "1.0.0"'
        )
        self.assertEqual(data["name"], "a-b")
        self.assertEqual(data["metadata"], {"author": "me", "version": "1.0.0"})

    def test_rejects_unquoted_colon_space(self):
        with self.assertRaises(lib.FrontmatterError):
            lib.parse_frontmatter("description: Use this: it breaks YAML")

    def test_allows_colon_without_space(self):
        self.assertEqual(
            lib.parse_frontmatter("description: fields like o:id work")["description"], "fields like o:id work"
        )

    def test_rejects_duplicate_keys(self):
        with self.assertRaises(lib.FrontmatterError):
            lib.parse_frontmatter("name: a\nname: b")

    def test_rejects_missing_delimiters(self):
        with self.assertRaises(lib.FrontmatterError):
            lib.split_frontmatter("no frontmatter")
        with self.assertRaises(lib.FrontmatterError):
            lib.split_frontmatter("---\nname: a\n")

    def test_first_sentences(self):
        self.assertEqual(lib.first_sentences("Does a thing. Use when asked."), "Does a thing.")


if __name__ == "__main__":
    unittest.main()
