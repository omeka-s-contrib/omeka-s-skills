"""Opt-in integration tests against a disposable real Omeka S (Docker).

Run with:  OMEKA_INTEGRATION=1 python3 -m unittest tests/integration/test_integration.py   (or: make integration)

Uses the community image erseco/alpine-omeka-s (Omeka S 4.3.x with Omeka-S-Cli) plus MariaDB from
compose.yaml, on a random loopback port, in its own compose project that is removed afterwards.
Needs Docker with the Compose plugin and network access to pull images. Not part of `make check`.
Set OMEKA_IMAGE to test another image tag, and OMEKA_INTEGRATION_CLI_UPDATE=1 to run
`omeka-s-cli self-update` inside the throwaway container first (the image may bundle an older CLI).
"""

import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
COMPOSE = HERE / "compose.yaml"
API_SCRIPT = ROOT / "skills/omeka-s-rest-api/scripts/omeka_api.py"
SCHEMA_SCRIPT = ROOT / "skills/omeka-s-blueprints/scripts/validate_schema.py"
EXAMPLES = ROOT / "skills/omeka-s-blueprints/assets/examples"
FIXTURES = ROOT / "tests/fixtures/blueprints"
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def schema_runner():
    """uv (isolated jsonschema) when present, else this interpreter if it can import jsonschema."""
    if shutil.which("uv"):
        return ["uv", "run", "--quiet", str(SCHEMA_SCRIPT)]
    try:
        import jsonschema  # noqa: F401
    except ImportError:
        return None
    return [sys.executable, str(SCHEMA_SCRIPT)]


ENABLED = os.environ.get("OMEKA_INTEGRATION") == "1" and shutil.which("docker")


def cli_at_least(version, minimum):
    """Compare a version string (Omeka-S-Cli or Omeka S core) such as '1.0.0' or '0.22.0-rc.1' with a (major, minor, patch) tuple."""
    numbers = tuple(int(part) for part in re.findall(r"\d+", version.split("-")[0])[:3])
    return numbers >= minimum


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@unittest.skipUnless(ENABLED, "set OMEKA_INTEGRATION=1 and have Docker available")
class RealOmekaTests(unittest.TestCase):
    project = "omeka-skills-it-%d" % os.getpid()

    @classmethod
    def compose(cls, *args, check=True, **kwargs):
        env = dict(os.environ, OMEKA_TEST_PORT=str(cls.port))
        return subprocess.run(
            ["docker", "compose", "-p", cls.project, "-f", str(COMPOSE), *args],
            capture_output=True,
            text=True,
            env=env,
            check=check,
            **kwargs,
        )

    @classmethod
    def cli(cls, *args, check=True):
        result = cls.compose("exec", "-T", "omeka", "omeka-s-cli", *args, check=False)
        result.stdout, result.stderr = ANSI.sub("", result.stdout), ANSI.sub("", result.stderr)
        if check and result.returncode:
            raise AssertionError(
                "omeka-s-cli %s failed (%s): %s%s" % (" ".join(args), result.returncode, result.stdout, result.stderr)
            )
        return result

    @classmethod
    def api_key(cls, email, label):
        table = cls.cli("user:create-api-key", email, label).stdout
        row = [c.strip() for c in table.splitlines() if label in c][0].split("|")
        return row[1].strip(), row[2].strip()

    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.base = "http://127.0.0.1:%d" % cls.port
        cls.addClassCleanup(lambda: cls.compose("down", "-v", "--remove-orphans", check=False))
        cls.compose("up", "-d")
        deadline = time.time() + 240
        while time.time() < deadline:
            try:
                if urllib.request.urlopen(cls.base + "/", timeout=5).status == 200:
                    break
            except OSError:
                time.sleep(3)
        else:
            raise unittest.SkipTest("Omeka S did not become ready in time")
        if os.environ.get("OMEKA_INTEGRATION_CLI_UPDATE") == "1":
            cls.compose("exec", "-T", "-u", "root", "omeka", "omeka-s-cli", "self-update")
        cls.cli_version = cls.cli("--version").stdout.strip().splitlines()[-1]
        cls.core_version = cls.cli("core:version").stdout.strip()
        cls.identity, cls.credential = cls.api_key("admin@example.org", "it-test")
        cls.cli("dummy:create-items", "-n", "12")

    def api(self, *args, auth=False, allow_http=False):
        env = {"PATH": os.environ.get("PATH", ""), "OMEKA_URL": self.base}
        if auth:
            env.update(OMEKA_KEY_IDENTITY=self.identity, OMEKA_KEY_CREDENTIAL=self.credential)
        argv = [sys.executable, str(API_SCRIPT), *args] + (["--allow-insecure-http"] if allow_http else [])
        return subprocess.run(argv, capture_output=True, text=True, env=env)

    def test_core_is_the_expected_version(self):
        self.assertRegex(self.cli("core:version").stdout.strip(), r"^4\.\d+\.\d+$")
        self.assertIn("installed", self.cli("core:status").stdout)

    def test_rest_helper_full_and_truncated_exports(self):
        full = self.api("items", "--per-page", "5", "--max-pages", "5", "--envelope", auth=True, allow_http=True)
        self.assertEqual(full.returncode, 0, full.stderr)
        data = json.loads(full.stdout)
        self.assertEqual((len(data["results"]), data["total_results"], data["truncated"]), (12, 12, False))
        cut = self.api("items", "--per-page", "5", "--max-pages", "1", "--envelope", auth=True, allow_http=True)
        self.assertEqual(cut.returncode, 3, cut.stderr)
        self.assertTrue(json.loads(cut.stdout)["truncated"])

    def test_rest_helper_refuses_credentials_over_plain_http(self):
        result = self.api("items", auth=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(self.credential, result.stdout + result.stderr)

    def test_rest_helper_single_record_and_anonymous_read(self):
        listing = json.loads(self.api("items", "--per-page", "1").stdout)
        record = self.api("items", "--id", str(listing[0]["o:id"]))
        self.assertEqual(record.returncode, 0, record.stderr)
        self.assertEqual(json.loads(record.stdout)["o:id"], listing[0]["o:id"])
        self.assertEqual(self.api("items", "--id", "999999").returncode, 1)

    def get_status(self, path, headers=None):
        request = urllib.request.Request(self.base + path, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            error.close()
            return error.code, None

    def post_json(self, path, payload, key):
        query = "?key_identity=%s&key_credential=%s" % key
        request = urllib.request.Request(
            self.base + path + query,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            status, created = response.status, json.load(response)
        self.addCleanup(self.delete, path, created["o:id"])
        return status, created

    def delete(self, path, record_id):
        query = "?key_identity=%s&key_credential=%s" % (self.identity, self.credential)
        request = urllib.request.Request("%s%s/%s%s" % (self.base, path, record_id, query), method="DELETE")
        urllib.request.urlopen(request, timeout=10).close()

    def test_closed_item_set_assignment_by_an_editor(self):
        """4.3.0+: without can-assign-items, a closed item set the user does not own is dropped silently (200)."""
        admin = (self.identity, self.credential)
        _, closed = self.post_json("/api/item_sets", {"o:is_open": False}, admin)
        _, open_set = self.post_json("/api/item_sets", {"o:is_open": True}, admin)
        self.cli("user:add", "editor@example.org", "IT Editor", "editor", "--ignore-existing")
        editor = self.api_key("editor@example.org", "it-editor")
        payload = {"o:item_set": [{"o:id": closed["o:id"]}, {"o:id": open_set["o:id"]}]}
        status, item = self.post_json("/api/items", payload, editor)
        self.assertEqual(status, 200)
        assigned = sorted(s["o:id"] for s in item["o:item_set"])
        if cli_at_least(self.core_version, (4, 3, 0)):
            self.assertEqual(assigned, [open_set["o:id"]], "the closed item set is dropped without an error")
        else:
            self.assertEqual(assigned, sorted([closed["o:id"], open_set["o:id"]]))

    def test_api_key_in_basic_auth_header(self):
        """4.3.0+ reads the key from Authorization: Basic; query parameters win when present."""
        if not cli_at_least(self.core_version, (4, 3, 0)):
            self.skipTest("Basic auth for API keys needs Omeka S 4.3.0, found %s" % self.core_version)
        token = base64.b64encode(("%s:%s" % (self.identity, self.credential)).encode()).decode()
        basic = {"Authorization": "Basic " + token}
        status, users = self.get_status("/api/users", basic)
        self.assertEqual(status, 200)
        self.assertIn("admin@example.org", [u.get("o:email") for u in users])
        _, anonymous = self.get_status("/api/users")
        self.assertNotIn("admin@example.org", [u.get("o:email") for u in anonymous or []])
        status, _ = self.get_status("/api/users?key_identity=wrong&key_credential=wrong", basic)
        self.assertNotEqual(status, 200, "query parameters must take priority over the header")

    def test_blueprint_validation_agrees_with_the_schema_script(self):
        """CLI 1.0.0+ validates against schema v0.2.0 and must agree with the vendored v0.2.0 script; older CLIs reject v0.2.0 keys."""
        compatible_valid = [
            EXAMPLES / "minimal.blueprint.json",
            EXAMPLES / "site-with-content.blueprint.json",
            FIXTURES / "valid-demo.blueprint.jsonc",
        ]
        invalid = [
            FIXTURES / n
            for n in (
                "invalid-unknown-key.json",
                "invalid-module-state.json",
                "invalid-legacy-login.json",
                "invalid-absolute-source.json",
            )
        ]
        v020_only = FIXTURES / "valid-v020-features.blueprint.json"
        runner = schema_runner()
        if not runner:
            self.skipTest("needs uv or jsonschema for the schema comparison")
        for path in compatible_valid + invalid + [v020_only]:
            subprocess.run(
                ["docker", "cp", str(path), "%s-omeka-1:/tmp/%s" % (self.project, path.name)],
                check=True,
                capture_output=True,
            )
        for path in compatible_valid:
            with self.subTest("valid", file=path.name):
                self.assertEqual(self.cli("blueprint:validate", "/tmp/" + path.name, check=False).returncode, 0)
                self.assertEqual(subprocess.run(runner + [str(path)], capture_output=True).returncode, 0)
        for path in invalid:
            with self.subTest("invalid", file=path.name):
                result = self.cli("blueprint:validate", "/tmp/" + path.name, check=False)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("invalid", result.stdout + result.stderr)
                self.assertEqual(subprocess.run(runner + [str(path)], capture_output=True).returncode, 1)
        self.assertEqual(subprocess.run(runner + [str(v020_only)], capture_output=True).returncode, 0)
        result = self.cli("blueprint:validate", "/tmp/" + v020_only.name, check=False)
        if cli_at_least(self.cli_version, (1, 0, 0)):
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:  # up to 0.22.0 the CLI validates against v0.1.0
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("onError", result.stdout + result.stderr)

    def test_blueprint_dry_run_then_deploy_then_read_back_over_the_api(self):
        subprocess.run(
            [
                "docker",
                "cp",
                str(HERE / "blueprints/deploy-test.blueprint.json"),
                "%s-omeka-1:/tmp/deploy-test.blueprint.json" % self.project,
            ],
            check=True,
            capture_output=True,
        )
        path = "/tmp/deploy-test.blueprint.json"
        self.assertEqual(self.cli("blueprint:validate", path).returncode, 0)
        dry = self.cli("blueprint:deploy", path, "--skip", "core", "--dry-run")
        output = dry.stdout + dry.stderr  # CLI 0.21 prints progress on stdout, 0.22 on stderr
        self.assertIn("it-site", output)
        self.assertRegex(output.lower(), r"dry run|would")
        before = json.loads(self.api("sites").stdout)
        self.assertNotIn("it-site", [s["o:slug"] for s in before], "a dry run must not create anything")
        self.cli("blueprint:deploy", path, "--skip", "core", "--force")
        after = json.loads(self.api("sites").stdout)
        self.assertIn("it-site", [s["o:slug"] for s in after])
        again = self.cli("blueprint:deploy", path, "--skip", "core", "--force")
        self.assertEqual(again.returncode, 0)
        self.assertEqual(
            [s["o:slug"] for s in json.loads(self.api("sites").stdout)].count("it-site"), 1, "deploy is idempotent"
        )

    def test_documented_cli_commands_exist(self):
        listing = self.cli("--help").stdout
        for command in (
            "blueprint:validate",
            "blueprint:deploy",
            "blueprint:export",
            "blueprint:bundle",
            "core:status",
            "user:create-api-key",
            "item:export",
            "item-set:export",
            "module:list",
            "dummy:create-items",
            "core:migrate",
        ) + (
            (("db:export", "db:import") if cli_at_least(self.cli_version, (1, 0, 0)) else ())
            + (("db:clear",) if cli_at_least(self.cli_version, (1, 0, 1)) else ())
        ):
            self.assertIn(
                command,
                listing,
                "%s is documented by the CLI skill but missing in CLI %s" % (command, self.cli_version),
            )


if __name__ == "__main__":
    unittest.main()
