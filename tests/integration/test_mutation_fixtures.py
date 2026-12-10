"""Opt-in end-to-end check of the omeka-s-mutation-testing workflow with REAL Infection and StrykerJS.

Run with:  MUTATION_INTEGRATION=1 python3 -m unittest tests/integration/test_mutation_fixtures.py -v
(or: make integration-mutation). Needs network (Composer and npm packages, a Docker base image),
Docker for the PHP half and Node.js 22+ with npm for the JavaScript half. Not part of `make check`.

For each disposable fixture (tests/fixtures/mutation/*) it shows the whole improvement loop:
passing baseline, mutants generated, known survivors, an improved behavioural test, the survivors
killed, and the production source files byte-for-byte unchanged. Environment overrides:
INFECTION_CONSTRAINT (default ^0.35), PHP_IMAGE_TAG.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "mutation"
SKILL_SCRIPTS = ROOT / "skills" / "omeka-s-mutation-testing" / "scripts"
SUMMARIZE = SKILL_SCRIPTS / "summarize_mutation_report.py"
ANSI = re.compile(r"\x1b\[[0-9;]*m")

ENABLED = os.environ.get("MUTATION_INTEGRATION") == "1"


def digest(paths):
    return {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def summarize(report, *extra):
    done = subprocess.run(
        [sys.executable, str(SUMMARIZE), str(report), "--format", "json", *extra], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@unittest.skipUnless(ENABLED and shutil.which("docker"), "set MUTATION_INTEGRATION=1 and have Docker available")
class InfectionOnOmekaModuleFixture(unittest.TestCase):
    """Infection against a module with Module.php at the root, stubs in test/, PCOV in a container."""

    image = "omeka-s-skills-mutation-php:%s" % os.environ.get("PHP_IMAGE_TAG", str(os.getpid()))

    @classmethod
    def setUpClass(cls):
        subprocess.run(["docker", "build", "-q", "-t", cls.image, str(HERE / "mutation")], check=True)
        cls.work = Path(tempfile.mkdtemp(prefix="mutation-php-"))
        shutil.copytree(str(FIXTURES / "php-module"), str(cls.work / "m"))
        cls.module = cls.work / "m"
        constraint = os.environ.get("INFECTION_CONSTRAINT", "^0.35")
        cls.sh(
            "composer install -q --no-interaction --no-progress && composer require -q --dev --no-interaction --no-progress 'infection/infection:%s'"
            % constraint
        )
        cls.sources = [cls.module / "Module.php", *sorted((cls.module / "src").rglob("*.php"))]
        cls.original = digest(cls.sources)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.work), ignore_errors=True)

    @classmethod
    def sh(cls, script, check=True):
        argv = [
            "docker",
            "run",
            "--rm",
            "-u",
            "%d:%d" % (os.getuid(), os.getgid()),
            "-e",
            "HOME=/tmp",
            "-e",
            "COMPOSER_HOME=/tmp/composer",
            "-v",
            "%s:/app" % cls.module,
            "-w",
            "/app",
            cls.image,
            "sh",
            "-c",
            script,
        ]
        done = subprocess.run(argv, capture_output=True, text=True)
        if check and done.returncode:
            raise AssertionError("%s\n%s\n%s" % (script, done.stdout[-1500:], done.stderr[-1500:]))
        return done

    def infection(self, *flags, log="weak.json"):
        done = self.sh(
            "vendor/bin/infection --threads=2 --no-progress --logger-json=.infection/%s %s" % (log, " ".join(flags))
        )
        return self.module / ".infection" / log, done.stdout

    def test_workflow(self):
        # 1. baseline passes
        baseline = self.sh("vendor/bin/phpunit -c test/phpunit.xml")
        self.assertIn("OK (7 tests", baseline.stdout)

        # 2. mutants are generated, known survivors exist, and Module.php is mutated
        weak_log, _ = self.infection(log="weak.json")
        weak = summarize(weak_log, "--root", str(self.module))
        self.assertGreater(weak["counts"]["total"], 20)
        self.assertGreater(weak["counts"]["killed"], 0)
        survivors = {(m["file"], m["mutator"]) for m in weak["mutants"] if m["status"] == "survived"}
        self.assertIn(("src/Acl/UploadPolicy.php", "LessThanOrEqualTo"), survivors)
        self.assertIn(("src/Service/StorageQuota.php", "Plus"), survivors)
        self.assertTrue(any(f == "Module.php" for f, _ in survivors), "Module.php must be mutated")
        self.assertTrue(any("not-covered" in w or "--with-uncovered" in w for w in weak["warnings"]))

        # 3. --with-uncovered reveals mutants the default hides and lowers the honest score
        full_log, _ = self.infection("--with-uncovered", log="weak-uncovered.json")
        full = summarize(full_log, "--root", str(self.module))
        self.assertGreater(full["counts"]["not_covered"], 0)
        self.assertLess(full["scores"]["native_msi"], weak["scores"]["native_msi"])

        # 4. documented narrowing options work
        one_file, _ = self.infection("--filter=src/Acl/UploadPolicy.php", log="filter.json")
        filtered = summarize(one_file, "--root", str(self.module))
        self.assertTrue(all(m["file"] == "src/Acl/UploadPolicy.php" for m in filtered["mutants"]))
        some_id = next(m["id"] for m in weak["mutants"] if m["status"] == "survived")
        by_id, _ = self.infection("--id=%s" % some_id, log="id.json")
        self.assertEqual(summarize(by_id)["counts"]["total"], 1)

        # 5. an improved behavioural test kills the survivors; the new tests pass on the ORIGINAL code
        for path in sorted((self.module / "test-improved" / "MutationDemoTest").glob("*.php")):
            shutil.copy(str(path), str(self.module / "test" / "MutationDemoTest" / path.name))
        self.sh("vendor/bin/phpunit -c test/phpunit.xml")
        improved_log, _ = self.infection(log="improved.json")
        improved = summarize(improved_log, "--root", str(self.module))
        self.assertLess(improved["counts"]["survived"], weak["counts"]["survived"])
        left = [(m["file"], m["mutator"]) for m in improved["mutants"] if m["status"] == "survived"]
        self.assertEqual(
            left, [("src/Acl/UploadPolicy.php", "ReturnRemoval")], "only the equivalent mutant should remain"
        )
        # every survivor id from the weak run that is not the equivalent one is now killed, by id
        killed_now = {m["id"] for m in improved["mutants"] if m["status"] == "killed"}
        fixed = {m["id"] for m in weak["mutants"] if m["status"] == "survived"} - {
            m["id"] for m in improved["mutants"] if m["status"] == "survived"
        }
        self.assertTrue(fixed <= killed_now)

        # 6. production code untouched
        self.assertEqual(digest(self.sources), self.original)


NODE = shutil.which("node") and shutil.which("npm")


@unittest.skipUnless(ENABLED and NODE, "set MUTATION_INTEGRATION=1 and have Node.js with npm available")
class StrykerOnThemeFixture(unittest.TestCase):
    """StrykerJS with Vitest against a theme script."""

    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix="mutation-js-"))
        cls.theme = cls.work / "t"
        shutil.copytree(str(FIXTURES / "js-theme"), str(cls.theme))
        subprocess.run(
            ["npm", "install", "--no-audit", "--no-fund", "--no-progress"],
            cwd=str(cls.theme),
            check=True,
            capture_output=True,
        )
        cls.source = cls.theme / "asset" / "js" / "pagination.js"
        cls.original = digest([cls.source])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.work), ignore_errors=True)

    def stryker(self, *args):
        done = subprocess.run(["npx", "stryker", "run", *args], cwd=str(self.theme), capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, ANSI.sub("", done.stdout + done.stderr)[-2000:])
        return ANSI.sub("", done.stdout + done.stderr)

    def test_workflow(self):
        base = subprocess.run(["npx", "vitest", "run"], cwd=str(self.theme), capture_output=True, text=True)
        self.assertEqual(base.returncode, 0, base.stdout + base.stderr)

        dry = self.stryker("--dryRunOnly")
        self.assertIn("Initial test run succeeded", dry)

        self.stryker()
        report = self.theme / "reports" / "mutation" / "mutation.json"
        weak = summarize(report, "--root", str(self.theme))
        self.assertGreater(weak["counts"]["total"], 20)
        self.assertGreater(weak["counts"]["killed"], 0)
        self.assertGreater(weak["counts"]["survived"], 0)
        self.assertGreater(weak["counts"]["not_covered"], 0)
        self.assertTrue(any(m["tier"] == "security" for m in weak["mutants"] if m["status"] != "killed"))

        # range-limited run and incremental reuse
        out = self.stryker("--mutate", "asset/js/pagination.js:11-18")
        self.assertIn("Instrumented 1 source file(s) with", out)
        self.stryker("--incremental", "--force")
        again = self.stryker("--incremental")
        self.assertIn("32 of 32 mutant result(s) are reused", again)

        # improved test, passing against the original code, kills the survivors
        shutil.copy(
            str(self.theme / "test-improved" / "pagination.boundaries.test.js"), str(self.theme / "asset" / "js")
        )
        again = subprocess.run(["npx", "vitest", "run"], cwd=str(self.theme), capture_output=True, text=True)
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.stryker("--force", "--incremental")
        improved = summarize(report, "--root", str(self.theme))
        self.assertLess(improved["counts"]["survived"], weak["counts"]["survived"])
        self.assertEqual(improved["counts"]["not_covered"], 0)
        self.assertGreater(improved["scores"]["recomputed_msi"], weak["scores"]["recomputed_msi"])

        self.assertEqual(digest([self.source]), self.original)


if __name__ == "__main__":
    unittest.main()
