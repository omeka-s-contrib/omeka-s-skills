import copy
import json
import unittest

import helpers  # noqa: F401
import upstream_check as up


class FakeObserver(up.Observer):
    def __init__(self, release="v1.0.0", blobs=None, pages=None, fail=False):
        self.release, self.blobs, self.pages, self.fail = release, blobs or {}, pages or {}, fail

    def github_release(self, repo):
        if self.fail:
            raise up.FetchError("boom")
        return self.release

    def github_tag(self, repo):
        return self.release

    def github_head(self, repo, ref):
        return "abc1234"

    def github_blob(self, repo, ref, path):
        return self.blobs.get(path, "blob0")

    def web_hash(self, url):
        return self.pages.get(url, "hash0")


SOURCE = {
    "id": "x", "title": "X", "kind": "github-repo", "repo": "o/x", "url": "https://github.com/o/x",
    "track": {"release": True, "ref": "main", "files": ["a.md"], "urls": ["https://example.org/p"]},
    "affects": ["omeka-s-cli", "*"],
    "reviewed": {"release": "v1.0.0", "files": {"a.md": "blob0"}, "urls": {"https://example.org/p": "hash0"}},
}
SKILLS = ["omeka-s-cli", "omeka-s-docker"]


class UpstreamTests(unittest.TestCase):
    def check(self, observer, source=SOURCE):
        return up.run_check({"sources": [copy.deepcopy(source)]}, observer, SKILLS)[0]

    def test_no_change(self):
        result = self.check(FakeObserver())
        self.assertEqual(result["changes"], [])
        self.assertIsNone(result["error"])

    def test_new_release_and_changed_file_and_page(self):
        result = self.check(FakeObserver(release="v1.1.0", blobs={"a.md": "blob1"}, pages={"https://example.org/p": "hash1"}))
        text = " | ".join(result["changes"])
        self.assertIn("release: v1.0.0 -> v1.1.0", text)
        self.assertIn("file changed: a.md", text)
        self.assertIn("url changed: https://example.org/p", text)
        self.assertEqual(result["compare"], "https://github.com/o/x/compare/v1.0.0...v1.1.0")

    def test_affects_expands_wildcard_without_duplicates(self):
        self.assertEqual(self.check(FakeObserver())["affects"], ["omeka-s-cli", "omeka-s-docker"])

    def test_fetch_error_is_reported_not_raised(self):
        result = self.check(FakeObserver(fail=True))
        self.assertEqual(result["error"], "boom")

    def test_report_is_deterministic_and_actionable(self):
        results = [self.check(FakeObserver(release="v2.0.0"))]
        report = up.render_report(results)
        self.assertEqual(report, up.render_report(results))
        self.assertIn("Affected skills", report)
        self.assertIn("mark-reviewed", report)
        self.assertIn("never push technical guidance straight to `main`", report)

    def test_quiet_report_when_unchanged(self):
        self.assertIn("No tracked upstream changes", up.render_report([self.check(FakeObserver())]))

    def test_manifest_matches_skills_and_is_reviewed(self):
        manifest = up.load_manifest()
        names = set(up.all_skill_names())
        for source in manifest["sources"]:
            self.assertTrue(source["reviewed"], source["id"])
            for item in source["affects"]:
                self.assertTrue(item in names or item in ("*", "repo"), (source["id"], item))
        self.assertEqual(len({s["id"] for s in manifest["sources"]}), len(manifest["sources"]))

    def test_generated_sources_table_is_current(self):
        self.assertEqual(up.SOURCES_MD.read_text(encoding="utf-8"), up.render_sources_md())


if __name__ == "__main__":
    unittest.main()
