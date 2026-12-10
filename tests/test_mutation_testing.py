"""Tests for the omeka-s-mutation-testing helper scripts, using REAL Infection and StrykerJS reports.

The reports in tests/fixtures/mutation/reports were produced by running the real tools against the
disposable fixtures (see tests/integration/test_mutation_fixtures.py). Nothing here needs PHP, Node,
Docker or the network.
"""

import json
import re
import subprocess
import sys
import unittest

import helpers
from helpers import ROOT, TempDirTestCase

SKILL = ROOT / "skills" / "omeka-s-mutation-testing"
DETECT = SKILL / "scripts" / "detect_mutation_setup.py"
SUMMARIZE = SKILL / "scripts" / "summarize_mutation_report.py"
REPORTS = ROOT / "tests" / "fixtures" / "mutation" / "reports"
PHP_FIXTURE = ROOT / "tests" / "fixtures" / "mutation" / "php-module"
JS_FIXTURE = ROOT / "tests" / "fixtures" / "mutation" / "js-theme"


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True)


def summarize(name, *extra):
    done = run(SUMMARIZE, str(REPORTS / name), "--format", "json", *extra)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


class SummarizeInfectionTests(unittest.TestCase):
    def test_weak_run_counts_and_scores(self):
        result = summarize("infection-weak.json")
        self.assertEqual(result["engine"], "infection")
        self.assertEqual(result["counts"]["total"], 29)
        self.assertEqual((result["counts"]["killed"], result["counts"]["survived"]), (18, 11))
        # reported and recomputed values agree, and the denominator is stated
        self.assertEqual(result["scores"]["native_msi"], 62.07)
        self.assertEqual(result["scores"]["recomputed_msi"], 62.07)
        self.assertEqual(result["scores"]["msi_denominator"], 29)

    def test_uncovered_mutants_change_the_honest_score(self):
        weak = summarize("infection-weak.json")
        full = summarize("infection-weak-with-uncovered.json")
        self.assertEqual(full["counts"]["not_covered"], 5)
        self.assertEqual(full["scores"]["native_msi"], 52.94)
        self.assertEqual(full["scores"]["recomputed_msi"], 52.94)
        self.assertEqual(full["scores"]["native_covered_msi"], 62.07)
        self.assertLess(full["scores"]["native_msi"], weak["scores"]["native_msi"])

    def test_warns_when_uncovered_mutants_are_missing(self):
        self.assertTrue(any("--with-uncovered" in w for w in summarize("infection-weak.json")["warnings"]))
        self.assertFalse(
            any("--with-uncovered" in w for w in summarize("infection-weak-with-uncovered.json")["warnings"])
        )

    def test_improved_run_leaves_one_equivalent_survivor(self):
        result = summarize("infection-improved.json")
        survivors = [m for m in result["mutants"] if m["status"] == "survived"]
        self.assertEqual(
            [(m["file"], m["line"], m["mutator"]) for m in survivors],
            [("src/Acl/UploadPolicy.php", 14, "ReturnRemoval")],
        )
        self.assertEqual(result["counts"]["killed"], 30)

    def test_native_status_is_preserved(self):
        result = summarize("infection-weak.json")
        self.assertEqual({m["native_status"] for m in result["mutants"]}, {"escaped", "killed by tests"})

    def test_tiers_use_path_function_and_changed_lines(self):
        tiers = {
            (m["file"], m["line"]): m["tier"]
            for m in summarize("infection-weak.json")["mutants"]
            if m["status"] == "survived"
        }
        self.assertEqual(tiers[("src/Acl/UploadPolicy.php", 20)], "security")
        self.assertEqual(tiers[("src/Service/StorageQuota.php", 16)], "security")  # quota enforcement
        self.assertEqual(tiers[("Module.php", 23)], "event-wiring")  # attachListeners priority

    def test_root_option_shortens_container_paths(self):
        result = summarize("infection-weak.json", "--root", "/app")
        self.assertTrue(all(not m["file"].startswith("/app") for m in result["mutants"]))


class SummarizeStrykerTests(unittest.TestCase):
    def test_weak_run_scores_follow_the_documented_definitions(self):
        result = summarize("stryker-weak.json")
        self.assertEqual(result["engine"], "stryker")
        self.assertEqual(result["engine_version"], "10.1.1")
        counts = result["counts"]
        self.assertEqual(
            (counts["total"], counts["killed"], counts["survived"], counts["not_covered"]), (32, 19, 10, 3)
        )
        self.assertEqual(result["scores"]["recomputed_msi"], 59.38)  # 19 / 32, matches Stryker's table
        self.assertEqual(result["scores"]["recomputed_covered_msi"], 65.52)  # 19 / 29
        self.assertEqual(result["scores"]["msi_denominator"], 32)
        self.assertEqual(result["scores"]["covered_msi_denominator"], 29)
        self.assertIsNone(result["scores"]["native_msi"])

    def test_improved_run(self):
        result = summarize("stryker-improved.json")
        self.assertEqual(result["counts"]["not_covered"], 0)
        self.assertEqual(result["counts"]["survived"], 3)  # all three are equivalent boundary mutants
        self.assertEqual(result["scores"]["recomputed_msi"], 90.63)

    def test_url_validation_survivors_are_security_tier(self):
        result = summarize("stryker-weak.json")
        security = {m["line"] for m in result["mutants"] if m["tier"] == "security" and m["status"] != "killed"}
        self.assertTrue({26, 27} <= security)

    def test_scores_of_the_two_engines_are_never_merged(self):
        text = run(SUMMARIZE, str(REPORTS / "stryker-weak.json")).stdout
        self.assertIn("engine: stryker", text)
        self.assertNotIn("infection", text)


class SummarizeRobustnessTests(TempDirTestCase):
    def test_zero_mutants_is_a_warning_not_a_pass(self):
        path = self.write("empty.json", json.dumps({"schemaVersion": "1.0", "files": {}}))
        result = json.loads(run(SUMMARIZE, str(path), "--format", "json").stdout)
        self.assertEqual(result["counts"]["total"], 0)
        self.assertTrue(any("ZERO mutants" in w for w in result["warnings"]))

    def test_all_timeouts_is_flagged(self):
        mutants = [
            {
                "id": str(i),
                "mutatorName": "X",
                "replacement": "",
                "status": "Timeout",
                "location": {"start": {"line": 1}, "end": {"line": 1}},
            }
            for i in range(5)
        ]
        mutants.append(
            {
                "id": "9",
                "mutatorName": "X",
                "replacement": "",
                "status": "Killed",
                "location": {"start": {"line": 1}, "end": {"line": 1}},
            }
        )
        path = self.write(
            "t.json", json.dumps({"schemaVersion": "1.0", "files": {"a.js": {"source": "x", "mutants": mutants}}})
        )
        result = json.loads(run(SUMMARIZE, str(path), "--format", "json").stdout)
        self.assertTrue(any("false pass" in w for w in result["warnings"]))

    def test_nothing_killed_is_flagged(self):
        mutant = {
            "id": "1",
            "mutatorName": "X",
            "replacement": "",
            "status": "Survived",
            "location": {"start": {"line": 1}, "end": {"line": 1}},
        }
        path = self.write(
            "s.json", json.dumps({"schemaVersion": "1.0", "files": {"a.js": {"source": "x", "mutants": [mutant]}}})
        )
        result = json.loads(run(SUMMARIZE, str(path), "--format", "json").stdout)
        self.assertTrue(any("harness" in w for w in result["warnings"]))

    def test_stryker_errors_are_excluded_from_the_score(self):
        def mutant(i, status):
            return {
                "id": str(i),
                "mutatorName": "X",
                "replacement": "",
                "status": status,
                "location": {"start": {"line": 1}, "end": {"line": 1}},
            }

        mutants = [
            mutant(1, "Killed"),
            mutant(2, "Survived"),
            mutant(3, "RuntimeError"),
            mutant(4, "CompileError"),
            mutant(5, "Ignored"),
        ]
        path = self.write(
            "e.json", json.dumps({"schemaVersion": "1.0", "files": {"a.js": {"source": "x", "mutants": mutants}}})
        )
        result = json.loads(run(SUMMARIZE, str(path), "--format", "json").stdout)
        self.assertEqual(result["scores"]["recomputed_msi"], 50.0)
        self.assertEqual(result["scores"]["msi_denominator"], 2)

    def test_unrecognised_and_missing_input(self):
        bad = self.write("bad.json", json.dumps({"hello": 1}))
        self.assertEqual(run(SUMMARIZE, str(bad)).returncode, 1)
        self.assertEqual(run(SUMMARIZE, str(self.tmp / "missing.json")).returncode, 1)
        broken = self.write("broken.json", "{not json")
        self.assertEqual(run(SUMMARIZE, str(broken)).returncode, 1)

    def test_text_output_lists_both_scores_and_denominators(self):
        text = run(SUMMARIZE, str(REPORTS / "infection-weak-with-uncovered.json")).stdout
        self.assertIn("mutation score: 52.94%", text)
        self.assertIn("covered-code score: 62.07%", text)
        self.assertIn("denominator 34", text)
        self.assertIn("denominator 29", text)


class DetectSetupTests(TempDirTestCase):
    def detect(self, root):
        done = run(DETECT, str(root), "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_php_module_fixture(self):
        report = self.detect(PHP_FIXTURE)
        self.assertEqual(report["omeka"]["kind"], "module")
        self.assertEqual(report["omeka"]["name"], "MutationDemo")
        self.assertTrue(report["omeka"]["module_php"])
        php = report["php"]
        self.assertEqual(php["phpunit_config"], "test/phpunit.xml")
        self.assertEqual(php["test_level"], "stubbed")
        self.assertEqual(php["infection_config"], "infection.json5")
        self.assertTrue(php["infection_plugin_allowed"])
        self.assertIn("Module.php", php["source_candidates"])
        self.assertEqual(report["js"]["test_runner"], "none")

    def test_js_theme_fixture(self):
        report = self.detect(JS_FIXTURE)
        self.assertEqual(report["omeka"]["kind"], "theme")
        js = report["js"]
        self.assertEqual(js["test_runner"], "vitest")
        self.assertEqual(js["module_type"], "module")
        self.assertTrue(js["stryker_installed"])
        self.assertEqual(js["stryker_config"], "stryker.config.json")
        self.assertIn("asset/js", js["source_candidates"])
        self.assertTrue(any("lockfile" in n for n in report["notes"]))

    def test_nothing_to_mutate_is_a_blocker(self):
        self.write("README.md", "# nothing")
        report = self.detect(self.tmp)
        self.assertTrue(report["blockers"])
        self.assertEqual(report["omeka"]["kind"], "unknown")

    def test_integration_tests_are_recognised(self):
        self.write("config/module.ini", '[info]\nname = "M"\n')
        self.write("Module.php", "<?php\n")
        self.write("composer.json", "{}")
        self.write("test/phpunit.xml", "<phpunit/>")
        self.write("test/FooTest.php", "<?php\nuse Omeka\\Test\\DbTestCase;\nclass FooTest extends DbTestCase {}\n")
        php = self.detect(self.tmp)["php"]
        self.assertEqual(php["test_level"], "core-integrated")
        self.assertTrue(any("database" in n or "disposable" in n for n in self.detect(self.tmp)["notes"]))

    def test_old_platform_php_is_reported_not_changed(self):
        self.write("config/module.ini", '[info]\nname = "M"\n')
        self.write("Module.php", "<?php\n")
        self.write("composer.json", json.dumps({"config": {"platform": {"php": "7.4"}}}))
        self.write("test/phpunit.xml", "<phpunit/>")
        report = self.detect(self.tmp)
        self.assertEqual(report["php"]["platform_php"], "7.4")
        self.assertTrue(any("platform.php" in n for n in report["notes"]))
        self.assertEqual((self.tmp / "composer.json").read_text(), json.dumps({"config": {"platform": {"php": "7.4"}}}))

    def test_mocha_12_warning(self):
        self.write("package.json", json.dumps({"devDependencies": {"mocha": "^12.0.0"}}))
        self.write("node_modules/mocha/package.json", json.dumps({"version": "12.0.3"}))
        self.assertTrue(any("Mocha 12" in n for n in self.detect(self.tmp)["notes"]))

    def test_package_manager_comes_from_the_lockfile(self):
        self.write("package.json", json.dumps({"devDependencies": {"jest": "^30.0.0"}}))
        self.write("pnpm-lock.yaml", "lockfileVersion: 9\n")
        js = self.detect(self.tmp)["js"]
        self.assertEqual((js["test_runner"], js["package_manager"]), ("jest", "pnpm"))

    def test_is_read_only(self):
        before = sorted(p.relative_to(PHP_FIXTURE).as_posix() for p in PHP_FIXTURE.rglob("*"))
        self.detect(PHP_FIXTURE)
        after = sorted(p.relative_to(PHP_FIXTURE).as_posix() for p in PHP_FIXTURE.rglob("*"))
        self.assertEqual(before, after)

    def test_missing_directory(self):
        self.assertEqual(run(DETECT, str(self.tmp / "nope")).returncode, 2)


class FixtureAndSkillTests(unittest.TestCase):
    def test_fixture_source_is_separate_from_the_improved_tests(self):
        """The improvement loop must be demonstrable without touching production files."""
        improved = list((PHP_FIXTURE / "test-improved").rglob("*.php")) + list(
            (JS_FIXTURE / "test-improved").glob("*.js")
        )
        self.assertTrue(improved)
        for path in improved:
            self.assertNotIn("src/", path.relative_to(ROOT).as_posix().split("test-improved")[0][-6:])

    def test_weak_tests_really_are_weak(self):
        text = (PHP_FIXTURE / "test" / "MutationDemoTest" / "UploadPolicyTest.php").read_text()
        self.assertNotIn("global_admin", text)  # allow-list members and the size boundary are not asserted

    def test_reports_contain_no_absolute_user_paths(self):
        for report in REPORTS.glob("*.json"):
            self.assertIsNone(re.search(r"/Users/|/home/|/private/", report.read_text()), report.name)

    def test_documented_commands_exist_in_the_references(self):
        infection = (SKILL / "references" / "infection.md").read_text()
        for flag in (
            "--with-uncovered",
            "--filter",
            "--git-diff-lines",
            "--id",
            "--skip-initial-tests",
            "--logger-json",
            "--min-msi",
        ):
            self.assertIn(flag, infection)
        stryker = (SKILL / "references" / "stryker.md").read_text()
        for flag in ("--dryRunOnly", "--incremental", "--force", "--mutate"):
            self.assertIn(flag, stryker)

    def test_skill_is_independent_of_other_skills(self):
        text = "\n".join(p.read_text() for p in SKILL.rglob("*.md"))
        self.assertIsNone(re.search(r"\]\((\.\./)+[a-z-]*skills?/|\]\(\.\./omeka", text))
        self.assertNotIn("mcp__", text)
        self.assertNotIn("context7", text.lower())

    def test_router_suggests_it_only_when_tests_exist(self):
        detector = ROOT / "skills" / "omeka-s-router" / "scripts" / "detect_omeka_project.py"
        with_tests = json.loads(run(detector, str(PHP_FIXTURE)).stdout)
        self.assertIn("omeka-s-mutation-testing", with_tests["suggested_skills"])
        js = json.loads(run(detector, str(JS_FIXTURE)).stdout)
        self.assertIn("omeka-s-mutation-testing", js["suggested_skills"])


class RouterWithoutTests(TempDirTestCase):
    def test_module_without_tests_is_not_sent_to_mutation_testing(self):
        self.write("config/module.ini", '[info]\nname = "M"\n')
        self.write("Module.php", "<?php\nclass Module extends AbstractModule {}\n")
        detector = ROOT / "skills" / "omeka-s-router" / "scripts" / "detect_omeka_project.py"
        found = json.loads(run(detector, str(self.tmp)).stdout)
        self.assertNotIn("omeka-s-mutation-testing", found["suggested_skills"])
        self.assertIn("omeka-s-testing", found["suggested_skills"])


if __name__ == "__main__":
    helpers  # noqa: B018 - imported for its sys.path side effect
    unittest.main()
