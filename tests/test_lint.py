import unittest

import helpers  # noqa: F401

import lint

GOOD = """name: ok
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
"""


class WorkflowPolicyTests(unittest.TestCase):
    def errors(self, text):
        return lint.check_workflow("w.yml", text)

    def test_good_workflow_passes(self):
        self.assertEqual(self.errors(GOOD), [])

    def test_missing_permissions(self):
        self.assertTrue(
            any("permissions" in e for e in self.errors(GOOD.replace("permissions:\n  contents: read\n", "")))
        )

    def test_missing_timeout(self):
        self.assertTrue(any("timeout-minutes" in e for e in self.errors(GOOD.replace("    timeout-minutes: 5\n", ""))))

    def test_each_job_needs_a_timeout(self):
        two_jobs = GOOD + "  other:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"
        self.assertTrue(any("every job" in e for e in self.errors(two_jobs)))

    def test_unpinned_action(self):
        self.assertTrue(
            any("not pinned" in e for e in self.errors(GOOD.replace("3d3c42e5aac5ba805825da76410c181273ba90b1", "v4")))
        )

    def test_local_actions_are_exempt(self):
        self.assertEqual(self.errors(GOOD + "      - uses: ./.github/actions/x\n"), [])

    def test_pull_request_target_forbidden(self):
        self.assertTrue(any("pull_request_target" in e for e in self.errors("on:\n  pull_request_target:\n" + GOOD)))

    def test_pipe_to_shell_forbidden(self):
        bad = GOOD + "      - run: curl -fsSL https://example.org/i" + ".sh | " + "bash\n"
        self.assertTrue(any("pipe-to-shell" in e for e in self.errors(bad)))

    def test_repository_workflows_comply(self):
        self.assertEqual(lint.main(), 0)


class ToolingConfigTests(unittest.TestCase):
    """The tool configuration must keep protecting vendored and semantic files."""

    def read(self, name):
        return (helpers.ROOT / name).read_text(encoding="utf-8")

    def test_vendored_schema_is_excluded_from_formatters(self):
        self.assertIn("!skills/omeka-s-blueprints/assets/schema", self.read("biome.json"))

    def test_jsonc_fixture_with_trailing_commas_is_not_reformatted(self):
        self.assertIn("valid-demo.blueprint.jsonc", self.read("biome.json"))
        self.assertRegex(self.read("tests/fixtures/blueprints/valid-demo.blueprint.jsonc"), r",\s*\]")

    def test_tool_versions_are_pinned(self):
        import json
        import re

        dev = json.loads(self.read("package.json"))["devDependencies"]
        for name, version in dev.items():
            self.assertRegex(version, r"^\d+\.\d+\.\d+$", name)
        for line in self.read("requirements-dev.txt").splitlines():
            if line and not line.startswith("#"):
                self.assertTrue("==" in line or " @ git+" in line, line)
        self.assertTrue(re.search(r"ACTIONLINT_VERSION \?= \d+\.\d+\.\d+", self.read("Makefile")))
        self.assertTrue((helpers.ROOT / "package-lock.json").is_file())

    def test_ci_never_runs_the_formatters_that_write(self):
        for workflow in (helpers.ROOT / ".github/workflows").glob("*.yml"):
            text = workflow.read_text(encoding="utf-8")
            for forbidden in ("make format", "--fix", "--write", "ruff format ."):
                self.assertNotIn(forbidden, text, workflow.name)

    def test_format_target_is_the_only_writer_in_the_makefile(self):
        makefile = self.read("Makefile")
        check_block = makefile.split("\ncheck:")[1].split("\n\n")[0]
        self.assertNotIn("format", check_block.replace("agent-evals-validate", ""))
        lint_targets = makefile.split("lint-python:")[1].split("format:")[0]
        self.assertNotIn("--fix", lint_targets)
        self.assertNotIn("--write", lint_targets)


if __name__ == "__main__":
    unittest.main()
