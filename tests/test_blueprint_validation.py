"""Regression tests: schema validation must exit non-zero for invalid Blueprints."""

import json
import shutil
import subprocess
import sys
import unittest

from helpers import ROOT, TempDirTestCase

SCRIPT = ROOT / "skills/omeka-s-blueprints/scripts/validate_schema.py"
FIXTURES = ROOT / "tests/fixtures/blueprints"
EXAMPLES = ROOT / "skills/omeka-s-blueprints/assets/examples"
SCHEMA_INVALID = ["invalid-module-state", "invalid-legacy-login", "invalid-unknown-key", "invalid-absolute-source"]


def runner():
    """Command prefix that can run the script with jsonschema: uv (isolated), else this interpreter if it has jsonschema."""
    if shutil.which("uv"):
        return ["uv", "run", "--quiet", str(SCRIPT)], "uv"
    try:
        import jsonschema  # noqa: F401
    except ImportError:
        return None, None
    return [sys.executable, str(SCRIPT)], "python"


def run(prefix, *args):
    return subprocess.run(prefix + list(args), capture_output=True, text=True, cwd=str(ROOT))


class SchemaScriptTests(TempDirTestCase):
    def setUp(self):
        super().setUp()
        self.prefix, self.mode = runner()
        if not self.prefix:
            self.skipTest("neither uv nor jsonschema is available")

    def test_valid_documents_exit_zero(self):
        for path in list(EXAMPLES.glob("*.json")) + [
            FIXTURES / "valid-demo.blueprint.jsonc",
            FIXTURES / "valid-v020-features.blueprint.json",
        ]:
            with self.subTest(path.name):
                result = run(self.prefix, str(path))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_documents_exit_one(self):
        for name in SCHEMA_INVALID:
            with self.subTest(name):
                result = run(self.prefix, str(FIXTURES / (name + ".json")))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("INVALID", result.stdout)

    def test_json_output(self):
        result = run(self.prefix, "--json", str(FIXTURES / "invalid-unknown-key.json"))
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertFalse(data["valid"])
        self.assertTrue(data["errors"])

    def test_unreadable_and_malformed_input_exit_two(self):
        self.assertEqual(run(self.prefix, str(self.tmp / "missing.json")).returncode, 2)
        bad = self.write("bad.json", "{not json")
        self.assertEqual(run(self.prefix, str(bad)).returncode, 2)

    def test_jsonc_string_containing_comment_markers(self):
        path = self.write("c.jsonc", '{"meta": {"title": "a \\" // still text"}, /* c */ }\n')
        self.assertEqual(run(self.prefix, str(path)).returncode, 0)

    def test_runs_from_any_working_directory(self):
        result = subprocess.run(
            self.prefix + [str(EXAMPLES / "minimal.blueprint.json")], capture_output=True, text=True, cwd=str(self.tmp)
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class MissingDependencyTests(TempDirTestCase):
    def test_exit_three_without_jsonschema(self):
        path = self.write("a.json", "{}")
        code = (
            "import sys, runpy; sys.modules['jsonschema'] = None; sys.argv = [%r, %r]; runpy.run_path(%r, run_name='__main__')"
            % (str(SCRIPT), str(path), str(SCRIPT))
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn("uv run", result.stderr)

    def test_script_declares_pinned_dependency_for_isolated_runners(self):
        header = SCRIPT.read_text().split('"""', 1)[0]
        self.assertIn("# /// script", header)
        self.assertRegex(header, r'dependencies = \["jsonschema==\d+\.\d+\.\d+"\]')


class PreCheckAgreementTests(unittest.TestCase):
    def test_precheck_flags_every_fixture_the_schema_rejects(self):
        script = ROOT / "skills/omeka-s-blueprints/scripts/check_blueprint.py"
        for name in SCHEMA_INVALID + ["invalid-destination-escape", "invalid-site-slug"]:
            with self.subTest(name):
                result = subprocess.run(
                    [sys.executable, str(script), str(FIXTURES / (name + ".json"))], capture_output=True, text=True
                )
                self.assertIn(result.returncode, (1,), result.stdout)


if __name__ == "__main__":
    unittest.main()
