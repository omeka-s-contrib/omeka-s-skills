"""Opt-in end-to-end check of the omeka-s-mutation-testing workflow with REAL Infection and StrykerJS.

Run with:  MUTATION_INTEGRATION=1 python3 -m unittest tests/integration/test_mutation_fixtures.py -v
(or: make integration-mutation). Needs network (a Docker base image, Composer and npm packages), Docker for
the PHP half and Node.js 22+ with npm for the JavaScript half. Not part of `make check`.

For each disposable fixture (tests/fixtures/mutation/*) it shows the whole improvement loop: passing baseline,
mutants generated, known survivors, an improved behavioural test, the survivors killed, and the production
source files byte-for-byte unchanged. Comparisons are like for like: the same flags and the same engine
configuration (hashed) on both sides, and `--with-uncovered` on every compared Infection run.

Reproducibility: the Docker base images are pinned by digest (tests/integration/mutation/Dockerfile) and the
fixtures install from committed lockfiles (composer.lock, package-lock.json via `composer install` and
`npm ci`). To probe NEWER dependencies without touching those pins, set MUTATION_COMPAT=1: Composer then runs
`composer update` for Infection and PHPUnit with INFECTION_CONSTRAINT / PHPUNIT_CONSTRAINT (default `*`) and npm
runs `npm install` for the Stryker and Vitest packages at their latest versions. That is a manual or scheduled
probe, not part of the regression run. MUTATION_SAVE_REPORTS=DIR copies the real reports (project root
neutralised) so the captured fixtures in tests/fixtures/mutation/reports can be refreshed.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "mutation"
SKILL_SCRIPTS = ROOT / "skills" / "omeka-s-mutation-testing" / "scripts"
SUMMARIZE = SKILL_SCRIPTS / "summarize_mutation_report.py"
ANSI = re.compile(r"\x1b\[[0-9;]*m")

ENABLED = os.environ.get("MUTATION_INTEGRATION") == "1"
COMPAT = os.environ.get("MUTATION_COMPAT") == "1"
SAVE = os.environ.get("MUTATION_SAVE_REPORTS")
DETECT = SKILL_SCRIPTS / "detect_mutation_setup.py"
INFECTION_FLAGS = "--threads=2 --no-progress --with-uncovered"  # identical for every compared run


def digest(paths):
    return {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def summarize(report, *extra):
    """Run the skill's summary script and return its JSON. The report must be the one just produced."""
    done = subprocess.run(
        [sys.executable, str(SUMMARIZE), str(report), "--format", "json", *extra], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def save_report(report, name):
    """Optionally keep a real report (MUTATION_SAVE_REPORTS=DIR) with the machine-specific root neutralised."""
    if not SAVE:
        return
    target = Path(SAVE)
    target.mkdir(parents=True, exist_ok=True)
    text = Path(report).read_text(encoding="utf-8")
    data = json.loads(text)
    if isinstance(data, dict) and "projectRoot" in data:
        data["projectRoot"] = "/work/js-theme"
        (data.get("framework") or {}).pop("branding", None)
        text = json.dumps(data, indent=2) + "\n"
    (target / name).write_text(text, encoding="utf-8")


def detect(project):
    done = subprocess.run([sys.executable, str(DETECT), str(project), "--json"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@unittest.skipUnless(ENABLED and shutil.which("docker"), "set MUTATION_INTEGRATION=1 and have Docker available")
class InfectionOnOmekaModuleFixture(unittest.TestCase):
    """Infection against a module with Module.php at the root, stubs in test/, PCOV in a container."""

    image = "omeka-s-skills-mutation-php:pinned"

    @classmethod
    def setUpClass(cls):
        subprocess.run(["docker", "build", "-q", "-t", cls.image, str(HERE / "mutation")], check=True)
        cls.work = Path(tempfile.mkdtemp(prefix="mutation-php-"))
        shutil.copytree(str(FIXTURES / "php-module"), str(cls.work / "m"))
        cls.module = cls.work / "m"
        if COMPAT:
            infection = os.environ.get("INFECTION_CONSTRAINT", "*")
            phpunit = os.environ.get("PHPUNIT_CONSTRAINT", "*")
            cls.sh(
                "composer update -q --no-interaction --no-progress -W 'infection/infection:%s' 'phpunit/phpunit:%s'"
                % (infection, phpunit)
            )
        else:
            cls.sh("composer install -q --no-interaction --no-progress")
        cls.sources = [cls.module / "Module.php", *sorted((cls.module / "src").rglob("*.php"))]
        cls.original = digest(cls.sources)
        cls.config_digest = digest([cls.module / "infection.json5"])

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
            "-e",
            "COMPOSER_ROOT_VERSION=1.0.0",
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

    def infection(self, *flags, log):
        """Run the project's installed binary (never a downloaded one). Returns the JSON log path and start time."""
        started = time.time() - 1
        self.sh("vendor/bin/infection %s --logger-json=.infection/%s" % (" ".join(flags), log))
        return self.module / ".infection" / log, started

    def run_summary(self, log, started, *extra):
        return summarize(log, "--root", str(self.module), "--run-started", "%f" % started, *extra)

    def test_workflow(self):
        # 0. the tools come from the lockfile, installed locally, and the detector sees them
        found = detect(self.module)
        self.assertEqual(found["php"]["engine"]["recommended"], "infection")
        self.assertTrue(found["php"]["vendor_bin_infection"])
        if not COMPAT:
            self.assertEqual(found["php"]["infection_version"], "0.35.15")

        # 1. baseline passes
        baseline = self.sh("vendor/bin/phpunit -c test/phpunit.xml")
        self.assertIn("OK (7 tests", baseline.stdout)

        # 2. the DEFAULT run hides uncovered mutants: it is flattering and the summary says so
        default_log, started = self.infection("--threads=2 --no-progress", log="weak-default.json")
        default = self.run_summary(default_log, started)
        self.assertEqual(default["counts"]["not_covered"], 0)
        self.assertTrue(any("--with-uncovered" in w for w in default["warnings"]))
        save_report(default_log, "infection-weak.json")

        # 3. the like-for-like baseline: --with-uncovered
        weak_log, started = self.infection(INFECTION_FLAGS, log="weak.json")
        weak = self.run_summary(weak_log, started)
        self.assertTrue(weak["definitive"], weak["problems"])
        save_report(weak_log, "infection-weak-with-uncovered.json")
        self.assertGreater(weak["counts"]["total"], 20)
        self.assertGreater(weak["counts"]["killed"], 0)
        self.assertGreater(weak["counts"]["not_covered"], 0)
        self.assertLess(weak["scores"]["native_msi"], default["scores"]["native_msi"])
        self.assertGreater(weak["scores"]["native_covered_msi"], weak["scores"]["native_msi"])
        self.assertEqual(weak["scores"]["native_msi"], weak["scores"]["recomputed_msi"])
        self.assertEqual(weak["counts"]["killed_by_static_analysis"], 0)  # no static analysis tool configured
        # Timeouts count as detected in Infection's MSI and are ignored by the test-kill score; a busy
        # machine produces some, so the two agree only when there were none.
        c = weak["counts"]
        kill_score = 100 * c["killed"] / (c["killed"] + c["survived"] + c["not_covered"])
        self.assertAlmostEqual(weak["scores"]["test_kill_score"], kill_score, delta=0.01)
        if weak["counts"]["timeout"]:
            self.assertLess(weak["scores"]["test_kill_score"], weak["scores"]["native_msi"])
        else:
            self.assertEqual(weak["scores"]["test_kill_score"], weak["scores"]["native_msi"])
        survivors = {(m["file"], m["mutator"]) for m in weak["mutants"] if m["status"] == "survived"}
        self.assertIn(("src/Acl/UploadPolicy.php", "LessThanOrEqualTo"), survivors)
        self.assertIn(("src/Service/StorageQuota.php", "Plus"), survivors)
        self.assertTrue(any(f == "Module.php" for f, _ in survivors), "Module.php must be mutated")

        # 4. narrowed runs work, and the summary refuses to call them a project score
        one_file, started = self.infection(INFECTION_FLAGS, "--filter=src/Acl/UploadPolicy.php", log="filter.json")
        filtered = self.run_summary(one_file, started, "--partial")
        self.assertFalse(filtered["definitive"])
        self.assertTrue(all(m["file"] == "src/Acl/UploadPolicy.php" for m in filtered["mutants"]))
        some_id = next(m["id"] for m in weak["mutants"] if m["status"] == "survived")
        by_id, started = self.infection(INFECTION_FLAGS, "--id=%s" % some_id, log="id.json")
        self.assertEqual(self.run_summary(by_id, started, "--partial")["counts"]["total"], 1)

        # 5. an improved behavioural test, passing on the ORIGINAL code, kills the survivors
        for path in sorted((self.module / "test-improved" / "MutationDemoTest").glob("*.php")):
            shutil.copy(str(path), str(self.module / "test" / "MutationDemoTest" / path.name))
        improved_baseline = self.sh("vendor/bin/phpunit -c test/phpunit.xml")
        self.assertRegex(improved_baseline.stdout, r"OK \(\d+ tests")
        improved_log, started = self.infection(INFECTION_FLAGS, log="improved.json")
        improved = self.run_summary(improved_log, started)
        self.assertTrue(improved["definitive"], improved["problems"])
        save_report(improved_log, "infection-improved-with-uncovered.json")
        # like for like: same flags (INFECTION_FLAGS) and the same engine configuration file
        self.assertEqual(digest([self.module / "infection.json5"]), self.config_digest)
        self.assertEqual(improved["counts"]["not_covered"], 0)
        self.assertLess(improved["counts"]["survived"], weak["counts"]["survived"])
        self.assertGreater(improved["scores"]["native_msi"], weak["scores"]["native_msi"])
        self.assertGreater(improved["scores"]["test_kill_score"], weak["scores"]["test_kill_score"])
        left = [(m["file"], m["mutator"]) for m in improved["mutants"] if m["status"] == "survived"]
        self.assertEqual(left, [("src/Acl/UploadPolicy.php", "ReturnRemoval")], "only the equivalent mutant remains")
        still = {m["id"] for m in improved["mutants"] if m["status"] == "survived"}
        fixed = {m["id"] for m in weak["mutants"] if m["status"] == "survived"} - still
        killed_now = {m["id"] for m in improved["mutants"] if m["status"] == "killed"}
        self.assertTrue(fixed and fixed <= killed_now)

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
        if COMPAT:
            cmd = [
                "npm",
                "install",
                "--no-audit",
                "--no-fund",
                "--no-progress",
                "--save-exact",
                "@stryker-mutator/core@latest",
                "@stryker-mutator/vitest-runner@latest",
                "vitest@latest",
            ]
        else:
            cmd = ["npm", "ci", "--no-audit", "--no-fund", "--no-progress"]
        subprocess.run(cmd, cwd=str(cls.theme), check=True, capture_output=True)
        cls.source = cls.theme / "asset" / "js" / "pagination.js"
        cls.original = digest([cls.source])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.work), ignore_errors=True)

    def stryker(self, *args):
        """The installed binary only: --no-install makes npx refuse instead of downloading."""
        done = subprocess.run(
            ["npx", "--no-install", "stryker", "run", *args], cwd=str(self.theme), capture_output=True, text=True
        )
        self.assertEqual(done.returncode, 0, ANSI.sub("", done.stdout + done.stderr)[-2000:])
        return ANSI.sub("", done.stdout + done.stderr)

    def summary(self, started, *extra):
        report = self.theme / "reports" / "mutation" / "mutation.json"
        return summarize(report, "--root", str(self.theme), "--run-started", "%f" % started, *extra)

    def test_workflow(self):
        found = detect(self.theme)
        self.assertEqual(found["js"]["stryker_command"], "npx --no-install stryker")
        self.assertTrue(found["js"]["stryker_local_bin"])

        base = subprocess.run(
            ["npx", "--no-install", "vitest", "run"], cwd=str(self.theme), capture_output=True, text=True
        )
        self.assertEqual(base.returncode, 0, base.stdout + base.stderr)

        self.assertIn("Initial test run succeeded", self.stryker("--dryRunOnly"))

        started = time.time() - 1
        self.stryker()
        weak = self.summary(started)
        self.assertTrue(weak["definitive"], weak["problems"])
        report = self.theme / "reports" / "mutation" / "mutation.json"
        save_report(report, "stryker-weak.json")
        self.assertGreater(weak["counts"]["total"], 20)
        self.assertGreater(weak["counts"]["killed"], 0)
        self.assertGreater(weak["counts"]["survived"], 0)
        self.assertGreater(weak["counts"]["not_covered"], 0)
        self.assertTrue(any(m["tier"] == "security" for m in weak["mutants"] if m["status"] != "killed"))
        # the printed diff is the exact mutated span, not a whole-line excerpt
        self.assertTrue(all(m["diff_kind"].startswith("exact") for m in weak["mutants"]))

        # a range run is partial; the original survivor is checked by id/line/mutator, not by the range total
        target = next(m for m in weak["mutants"] if m["status"] == "survived" and m["line"] == 12)
        started = time.time() - 1
        out = self.stryker("--mutate", "asset/js/pagination.js:11-18")
        self.assertIn("Instrumented 1 source file(s) with", out)
        ranged = self.summary(started)
        self.assertFalse(ranged["definitive"])
        self.assertTrue(any(p["kind"] == "partial" for p in ranged["problems"]))
        self.assertGreater(ranged["counts"]["total"], 1)  # several mutants, not one
        same = [
            m
            for m in ranged["mutants"]
            if (m["line"], m["mutator"], m["diff"]) == (target["line"], target["mutator"], target["diff"])
        ]
        self.assertEqual(len(same), 1)
        self.assertEqual(same[0]["status"], target["status"])

        # incremental reuse
        self.stryker("--incremental", "--force")
        again = self.stryker("--incremental")
        self.assertRegex(again, r"(\d+) of \1 mutant result\(s\) are reused")

        # improved test, passing against the original code, kills the survivors
        shutil.copy(
            str(self.theme / "test-improved" / "pagination.boundaries.test.js"), str(self.theme / "asset" / "js")
        )
        run = subprocess.run(
            ["npx", "--no-install", "vitest", "run"], cwd=str(self.theme), capture_output=True, text=True
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        started = time.time() - 1
        self.stryker("--force", "--incremental")
        improved = self.summary(started)
        self.assertTrue(improved["definitive"], improved["problems"])
        save_report(report, "stryker-improved.json")
        self.assertLess(improved["counts"]["survived"], weak["counts"]["survived"])
        self.assertEqual(improved["counts"]["not_covered"], 0)
        self.assertGreater(improved["scores"]["recomputed_msi"], weak["scores"]["recomputed_msi"])
        self.assertGreater(improved["scores"]["test_kill_score"], weak["scores"]["test_kill_score"])

        self.assertEqual(digest([self.source]), self.original)


if __name__ == "__main__":
    unittest.main()
