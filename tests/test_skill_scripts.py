import base64
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, TempDirTestCase

SKILLS = ROOT / "skills"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_script(path, *args):
    return subprocess.run([sys.executable, str(path), *args], capture_output=True, text=True)


class DetectProjectTests(TempDirTestCase):
    script = SKILLS / "omeka-s-router" / "scripts" / "detect_omeka_project.py"

    def detect(self, root=None):
        result = run_script(self.script, str(root or self.tmp))
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_module(self):
        self.write(
            "config/module.ini", '[info]\nname = "My Module"\nversion = "1.2.3"\nomeka_version_constraint = "^4.0.0"\n'
        )
        self.write("Module.php", "<?php\nclass Module extends \\Omeka\\Module\\AbstractModule {}\n")
        found = self.detect()
        self.assertEqual(found["kinds"], ["omeka-s-module"])
        self.assertEqual(found["findings"][0]["version"], "1.2.3")
        self.assertEqual(found["findings"][0]["omeka_version_constraint"], "^4.0.0")
        self.assertIn("omeka-s-module-development", found["suggested_skills"])

    def test_theme(self):
        self.write("config/theme.ini", '[info]\nname = "Mine"\nversion = "0.1.0"\n')
        self.write("view/layout/layout.phtml", "<?php echo $this->content;")
        found = self.detect()
        self.assertEqual(found["kinds"], ["omeka-s-theme"])
        self.assertTrue(found["findings"][0]["has_layout"])

    def test_core_with_version(self):
        self.write("bootstrap.php", "<?php")
        self.write("application/config/application.config.php", "<?php return [];")
        self.write("application/Module.php", "<?php\nclass Module { const VERSION = '4.2.1'; }\n")
        found = self.detect()
        self.assertEqual(found["kinds"], ["omeka-s-core"])
        self.assertEqual(found["findings"][0]["version"], "4.2.1")

    def test_blueprint_and_docker(self):
        self.write("site.blueprint.json", "{}")
        self.write("compose.yaml", "services:\n  omeka:\n    image: erseco/alpine-omeka-s\n")
        found = self.detect()
        self.assertIn("omeka-s-blueprint", found["kinds"])
        self.assertIn("omeka-s-docker", found["kinds"])

    def test_cli_extension(self):
        self.write("config/module.config.php", "<?php return ['omeka_s_cli' => ['commands' => []]];")
        self.assertIn("omeka-s-cli-extension", self.detect()["kinds"])

    def test_unknown_directory_gives_hint(self):
        self.write("README.md", "# nothing")
        found = self.detect()
        self.assertEqual(found["kinds"], ["unknown"])
        self.assertIn("hint", found)

    def test_missing_directory_is_an_error(self):
        result = run_script(self.script, str(self.tmp / "nope"))
        self.assertEqual(result.returncode, 2)


class BlueprintCheckTests(unittest.TestCase):
    script = SKILLS / "omeka-s-blueprints" / "scripts" / "check_blueprint.py"
    fixtures = ROOT / "tests" / "fixtures" / "blueprints"

    def test_valid_examples_and_fixture(self):
        paths = list((SKILLS / "omeka-s-blueprints" / "assets" / "examples").glob("*.json")) + [
            self.fixtures / "valid-demo.blueprint.jsonc"
        ]
        self.assertGreaterEqual(len(paths), 3)
        for path in paths:
            with self.subTest(path.name):
                result = run_script(self.script, str(path))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_fixtures_are_flagged(self):
        paths = sorted(self.fixtures.glob("invalid-*.json"))
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            with self.subTest(path.name):
                result = run_script(self.script, str(path))
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("PROBLEM", result.stdout)

    def test_unreadable_input(self):
        self.assertEqual(run_script(self.script, "/nonexistent.json").returncode, 2)

    def test_password_is_a_warning_not_a_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.blueprint.json"
            path.write_text('{"users": [{"email": "e@example.org", "role": "editor", "password": "demo"}]}')
            result = run_script(self.script, str(path))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("WARNING: users[0] sets a password", result.stdout)


class BlueprintSchemaTests(unittest.TestCase):
    """Validate examples against the vendored upstream schema when jsonschema is installed."""

    def setUp(self):
        try:
            import jsonschema  # noqa: F401
        except ImportError:
            self.skipTest("jsonschema not installed (pip install -r requirements-dev.txt)")
        schema = json.loads((SKILLS / "omeka-s-blueprints" / "assets" / "schema" / "blueprint-schema.json").read_text())
        from jsonschema import Draft202012Validator

        Draft202012Validator.check_schema(schema)
        self.validator = Draft202012Validator(schema)

    def test_examples_validate(self):
        for path in (SKILLS / "omeka-s-blueprints" / "assets" / "examples").glob("*.json"):
            with self.subTest(path.name):
                errors = [e.message for e in self.validator.iter_errors(json.loads(path.read_text()))]
                self.assertEqual(errors, [])

    def test_schema_level_invalid_fixtures_fail(self):
        schema_invalid = [
            "invalid-module-state",
            "invalid-legacy-login",
            "invalid-unknown-key",
            "invalid-absolute-source",
        ]
        for name in schema_invalid:
            with self.subTest(name):
                document = json.loads((ROOT / "tests" / "fixtures" / "blueprints" / (name + ".json")).read_text())
                self.assertTrue(list(self.validator.iter_errors(document)))


class PlaygroundUrlTests(TempDirTestCase):
    script = SKILLS / "omeka-s-playground" / "scripts" / "make_playground_url.py"

    def test_roundtrip(self):
        path = self.write("bp.jsonc", '{\n // comment\n "install": {"title": "Ünïcode", },\n}\n')
        result = run_script(self.script, str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        url = result.stdout.strip()
        self.assertTrue(url.startswith("https://ateeducacion.github.io/omeka-s-playground/?blueprint="))
        payload = url.split("blueprint=", 1)[1]
        payload += "=" * (-len(payload) % 4)
        self.assertEqual(json.loads(base64.urlsafe_b64decode(payload)), {"install": {"title": "Ünïcode"}})

    def test_escaped_quote_inside_a_string(self):
        path = self.write("esc.json", '{"meta": {"title": "a\\" // b"}}')
        result = run_script(self.script, str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = result.stdout.strip().split("blueprint=", 1)[1]
        payload += "=" * (-len(payload) % 4)
        self.assertEqual(json.loads(base64.urlsafe_b64decode(payload)), {"meta": {"title": 'a" // b'}})

    def test_invalid_input(self):
        path = self.write("bad.json", "{not json")
        self.assertEqual(run_script(self.script, str(path)).returncode, 2)


class ApiClientTests(unittest.TestCase):
    script = SKILLS / "omeka-s-rest-api" / "scripts" / "omeka_api.py"

    def test_requires_base_url(self):
        env = {"PATH": "/usr/bin:/bin"}
        result = subprocess.run([sys.executable, str(self.script), "items"], capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 2)
        self.assertIn("OMEKA_URL", result.stderr)

    def test_url_building_and_redaction(self):
        module = load(self.script)
        url = module.build_url("https://x.example/omeka/", "items", None, [("page", 2), ("per_page", 5)])
        self.assertEqual(url, "https://x.example/omeka/api/items?page=2&per_page=5")
        self.assertEqual(module.redact("bad secretvalue here", ("secretvalue", None)), "bad *** here")

    def test_only_get_requests(self):
        text = self.script.read_text()
        for verb in ("POST", "PUT", "DELETE", "PATCH"):
            self.assertNotIn('method="%s"' % verb, text)


if __name__ == "__main__":
    unittest.main()
