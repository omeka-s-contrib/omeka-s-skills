import copy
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
    "id": "x",
    "title": "X",
    "kind": "github-repo",
    "repo": "o/x",
    "url": "https://github.com/o/x",
    "track": {"release": True, "ref": "main", "files": ["a.md"], "urls": ["https://example.org/p"]},
    "affects": ["omeka-s-cli", "*"],
    "reviewed": {
        "date": __import__("datetime").date.today().isoformat(),
        "release": "v1.0.0",
        "files": {"a.md": "blob0"},
        "urls": {"https://example.org/p": "hash0"},
    },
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
        result = self.check(
            FakeObserver(release="v1.1.0", blobs={"a.md": "blob1"}, pages={"https://example.org/p": "hash1"})
        )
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

    def test_fetch_errors_alone_need_attention(self):
        results = [self.check(FakeObserver(fail=True))]
        self.assertTrue(up.needs_attention(results))
        self.assertIn("NOT confirmed unchanged", up.render_report(results))

    def test_nothing_needs_attention_when_clean_and_fresh(self):
        self.assertFalse(up.needs_attention([self.check(FakeObserver())]))

    def test_stale_reviews_are_reported(self):
        old = copy.deepcopy(SOURCE)
        old["reviewed"]["date"] = "2000-01-01"
        result = self.check(FakeObserver(), old)
        self.assertTrue(result["stale"])
        self.assertTrue(up.needs_attention([result]))
        self.assertIn("Reviews older than", up.render_report([result]))
        self.assertIsNone(up.review_age_days({"reviewed": {}}))
        self.assertEqual(
            up.review_age_days({"reviewed": {"date": "2026-01-01"}}, today=__import__("datetime").date(2026, 1, 31)), 30
        )

    def test_partial_failure_does_not_hide_other_sources(self):
        class Mixed(FakeObserver):
            def github_release(self, repo):
                if repo == "o/bad":
                    raise up.FetchError("boom")
                return "v2.0.0"

        bad = dict(copy.deepcopy(SOURCE), id="bad", repo="o/bad", title="Bad")
        results = up.run_check({"sources": [copy.deepcopy(SOURCE), bad]}, Mixed(), SKILLS)
        self.assertEqual([bool(r["changes"]) for r in results], [True, False])
        self.assertEqual([bool(r["error"]) for r in results], [False, True])

    def test_http_retries_transient_errors_but_not_client_errors(self):
        import io
        import urllib.error

        calls = []

        def flaky(request, timeout):
            calls.append(1)
            if len(calls) < 3:
                raise urllib.error.HTTPError(request.full_url, 503, "unavailable", {}, io.BytesIO())
            return io.BytesIO(b"ok")

        original = up.urllib.request.urlopen
        up.urllib.request.urlopen = flaky
        try:
            self.assertEqual(up.http_get("http://x", sleep=lambda s: None), "ok")
            self.assertEqual(len(calls), 3)
            calls.clear()

            def missing(request, timeout):
                calls.append(1)
                raise urllib.error.HTTPError(request.full_url, 404, "nf", {}, io.BytesIO())

            up.urllib.request.urlopen = missing
            with self.assertRaises(up.FetchError):
                up.http_get("http://x", sleep=lambda s: None)
            self.assertEqual(len(calls), 1)
        finally:
            up.urllib.request.urlopen = original

    def test_workflow_can_only_open_issues_never_change_code(self):
        text = (helpers.ROOT / ".github/workflows/upstream-check.yml").read_text()
        self.assertIn("issues: write", text)
        for forbidden in (
            "contents: write",
            "pull-requests: write",
            "git push",
            "git commit",
            "gh pr create",
            "pull_request_target",
        ):
            self.assertNotIn(forbidden, text)
        self.assertEqual(
            text.count("gh issue create"), 1, "issues are deduplicated through one label and one create path"
        )
        self.assertIn("--state open", text)

    def test_manifest_is_written_as_biome_formats_it(self):
        """mark-reviewed rewrites docs/sources.json: the output must already pass `biome check`."""
        text = up.MANIFEST.read_text(encoding="utf-8")
        self.assertEqual(up.format_json(up.json.loads(text)), text)

    def test_format_json_collapses_only_short_scalar_arrays(self):
        data = {"short": ["a", "b"], "empty": [], "obj": {}, "long": ["x" * 60, "y" * 60], "nested": [{"k": 1}]}
        self.assertEqual(
            up.format_json(data),
            "{\n"
            '  "short": ["a", "b"],\n'
            '  "empty": [],\n'
            '  "obj": {},\n'
            '  "long": [\n'
            '    "%s",\n'
            '    "%s"\n'
            "  ],\n"
            '  "nested": [\n'
            "    {\n"
            '      "k": 1\n'
            "    }\n"
            "  ]\n"
            "}\n" % ("x" * 60, "y" * 60),
        )

    def test_format_json_line_width_boundary_matches_biome(self):
        # Both outputs were checked against `biome format` with lineWidth 120.
        lines = up.format_json({"k1": ["a" * 50, "b" * 53], "k2": ["a" * 50, "b" * 55]}).splitlines()
        self.assertEqual(len(lines[1]), 120)
        self.assertTrue(lines[1].endswith("],"))
        self.assertEqual(lines[2], '  "k2": [')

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
