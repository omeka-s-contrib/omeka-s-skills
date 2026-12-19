"""Tests for the omeka-s-mutation-testing helper scripts, using REAL Infection and StrykerJS reports.

The reports in tests/fixtures/mutation/reports were produced by running the real tools against the
disposable fixtures (see tests/integration/test_mutation_fixtures.py). Nothing here needs PHP, Node,
Docker or the network.
"""

import json
import os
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
        result = summarize("infection-improved-with-uncovered.json")
        survivors = [m for m in result["mutants"] if m["status"] == "survived"]
        self.assertEqual(
            [(m["file"], m["line"], m["mutator"]) for m in survivors],
            [("src/Acl/UploadPolicy.php", 14, "ReturnRemoval")],
        )
        self.assertEqual((result["counts"]["killed"], result["counts"]["not_covered"]), (33, 0))
        self.assertEqual(result["scores"]["native_msi"], 97.06)

    def test_before_and_after_use_the_same_scope(self):
        """Both runs used --with-uncovered, so the denominators are the same mutants and the comparison is fair."""
        weak = summarize("infection-weak-with-uncovered.json")
        improved = summarize("infection-improved-with-uncovered.json")
        self.assertEqual(weak["counts"]["total"], improved["counts"]["total"])
        self.assertEqual(
            {(m["file"], m["line"], m["mutator"]) for m in weak["mutants"]},
            {(m["file"], m["line"], m["mutator"]) for m in improved["mutants"]},
        )
        self.assertEqual(weak["scores"]["msi_denominator"], improved["scores"]["msi_denominator"])
        self.assertGreater(improved["scores"]["native_msi"], weak["scores"]["native_msi"])
        # the default-scope weak run is NOT comparable: fewer mutants, flattering score
        default = summarize("infection-weak.json")
        self.assertLess(default["counts"]["total"], weak["counts"]["total"])
        self.assertGreater(default["scores"]["native_msi"], weak["scores"]["native_msi"])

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


def infection_data(
    killed=0, sa=0, escaped=0, uncovered=0, timed_out=0, errors=0, syntax=0, ignored=0, skipped=0, **override
):
    """A synthetic Infection JSON log with consistent counters (the keys are the real ones, read from JsonReporter)."""

    def mutant(index, label):
        return {
            "id": "%s%d" % (label, index),
            "mutator": {
                "mutatorName": "Plus",
                "originalFilePath": "/app/src/Service/StorageQuota.php",
                "originalStartLine": 10,
                "originalSourceCode": "<?php\nclass A {\n function f() {\n return 1 + 1;\n }\n}\n",
            },
            "diff": "--- a\n+++ b\n@@ -1 +1 @@\n- return 1 + 1;\n+ return 1 - 1;\n",
        }

    groups = {
        "killed": killed,
        "killedByStaticAnalysis": sa,
        "escaped": escaped,
        "uncovered": uncovered,
        "timeouted": timed_out,
        "errored": errors,
        "syntaxErrors": syntax,
        "ignored": ignored,
    }
    data = {name: [mutant(i, name) for i in range(n)] for name, n in groups.items()}
    total = sum(groups.values()) + skipped
    tested = total - skipped - ignored
    detected = killed + sa + errors + syntax + timed_out
    stats = {
        "totalMutantsCount": total,
        "killedCount": killed,
        "killedByStaticAnalysisCount": sa,
        "escapedCount": escaped,
        "notCoveredCount": uncovered,
        "timeOutCount": timed_out,
        "errorCount": errors,
        "syntaxErrorCount": syntax,
        "ignoredCount": ignored,
        "skippedCount": skipped,
        "msi": round(100.0 * detected / tested, 2) if tested else 0,
        "coveredCodeMsi": round(100.0 * detected / (tested - uncovered), 2) if tested - uncovered else 0,
        "mutationCodeCoverage": 100,
    }
    data["stats"] = stats
    data.update(override)
    return data


def stryker_mutant(index, status, line=1, mutator="EqualityOperator", replacement="a !== b"):
    return {
        "id": str(index),
        "mutatorName": mutator,
        "replacement": replacement,
        "status": status,
        "location": {"start": {"line": line, "column": 4}, "end": {"line": line, "column": 10}},
    }


def stryker_data(statuses, source="x\nif (a === b) {}\n", **extra):
    mutants = [stryker_mutant(i, st, line=2) for i, st in enumerate(statuses)]
    data = {"schemaVersion": "1.0", "files": {"a.js": {"source": source, "mutants": mutants}}}
    data.update(extra)
    return data


class ScoreSeparationTests(TempDirTestCase):
    def summarize(self, data, *extra):
        path = self.write("r.json", json.dumps(data))
        done = run(SUMMARIZE, str(path), "--format", "json", *extra)
        self.assertIn(done.returncode, (0, 3), done.stderr)
        return json.loads(done.stdout)

    def test_static_analysis_kills_are_not_test_kills(self):
        result = self.summarize(infection_data(killed=2, sa=6, escaped=2))
        counts, scores = result["counts"], result["scores"]
        self.assertEqual((counts["killed"], counts["killed_by_static_analysis"]), (2, 6))
        self.assertEqual(scores["native_msi"], 80.0)  # (2 + 6) / 10: the engine's own number is preserved
        self.assertEqual(scores["recomputed_msi"], 80.0)
        self.assertEqual(scores["test_kill_score"], 50.0)  # 2 / (2 + 2): assertion-only
        self.assertEqual(scores["test_kill_denominator"], 4)
        self.assertTrue(any("mostly static-analysis" in w for w in result["warnings"]))
        self.assertTrue(result["definitive"], result["problems"])

    def test_harness_check_ignores_static_analysis_kills(self):
        result = self.summarize(infection_data(killed=0, sa=5, escaped=1))
        warning = " ".join(result["warnings"])
        self.assertIn("No mutant was killed by a failing test", warning)
        self.assertIn("Static analysis killed 5", warning)

    def test_timeouts_and_errors_are_neither_credit_nor_penalty_for_test_kills(self):
        result = self.summarize(infection_data(killed=3, escaped=1, uncovered=1, timed_out=2, errors=1, syntax=1))
        scores = result["scores"]
        self.assertEqual(scores["test_kill_score"], 60.0)  # 3 / (3 + 1 + 1)
        self.assertEqual(scores["covered_test_kill_score"], 75.0)  # 3 / (3 + 1)
        self.assertEqual(
            scores["native_msi"], round(100.0 * 7 / 9, 2)
        )  # tests + timeouts + errors all count in the MSI
        self.assertEqual(scores["test_kill_formula"], "killed by tests / (killed by tests + survived + not covered)")

    def test_stryker_timeouts_and_compile_errors_do_not_count_as_test_kills(self):
        result = self.summarize(
            stryker_data(["Killed", "Timeout", "CompileError", "RuntimeError", "Survived", "NoCoverage"])
        )
        scores = result["scores"]
        self.assertEqual(
            scores["recomputed_msi"], 50.0
        )  # (killed + timeout) / (killed + timeout + survived + no coverage)
        self.assertEqual(scores["test_kill_score"], round(100.0 / 3, 2))  # 1 / (1 + 1 + 1)
        self.assertEqual(result["counts"]["killed_by_static_analysis"], 0)

    def test_real_reports_are_unchanged_by_the_split(self):
        weak = summarize("infection-weak-with-uncovered.json")
        self.assertEqual(weak["scores"]["native_msi"], 52.94)
        self.assertEqual(weak["scores"]["test_kill_score"], 52.94)
        self.assertEqual(weak["scores"]["covered_test_kill_score"], 62.07)


class ReportIntegrityTests(TempDirTestCase):
    def summarize(self, data, *extra, expect=(0, 3)):
        path = self.write("r.json", json.dumps(data))
        done = run(SUMMARIZE, str(path), "--format", "json", *extra)
        self.assertIn(done.returncode, expect, done.stderr)
        return json.loads(done.stdout), path

    def kinds(self, result):
        return {p["kind"] for p in result["problems"]}

    def test_complete_report_is_definitive(self):
        result, _ = self.summarize(infection_data(killed=4, escaped=1, uncovered=1))
        self.assertTrue(result["definitive"])
        self.assertEqual(result["problems"], [])

    def test_listed_mutants_that_disagree_with_the_counters(self):
        data = infection_data(killed=3, escaped=2)
        data["escaped"].pop()  # the log lists one fewer than stats.escapedCount
        result, _ = self.summarize(data)
        self.assertFalse(result["definitive"])
        self.assertIn("inconsistent", self.kinds(result))

    def test_counters_that_do_not_add_up(self):
        data = infection_data(killed=3, escaped=2)
        data["stats"]["totalMutantsCount"] = 9
        result, _ = self.summarize(data)
        self.assertIn("inconsistent", self.kinds(result))
        self.assertTrue(any("add up" in p["text"] for p in result["problems"]))

    def test_missing_stats_and_missing_lists_are_incomplete(self):
        data = infection_data(killed=3, escaped=2)
        del data["stats"]["killedCount"]
        del data["uncovered"]
        result, _ = self.summarize(data)
        self.assertEqual(self.kinds(result), {"incomplete"})

    def test_no_tested_mutants_has_no_denominator(self):
        result, _ = self.summarize(infection_data(ignored=4))
        self.assertIn("invalid", self.kinds(result))
        self.assertIsNone(result["scores"]["recomputed_msi"])
        self.assertFalse(result["definitive"])

    def test_everything_uncovered_has_no_covered_denominator(self):
        result, _ = self.summarize(infection_data(uncovered=3))
        self.assertTrue(any("covered-code score has no denominator" in p["text"] for p in result["problems"]))
        self.assertIsNone(result["scores"]["recomputed_covered_msi"])

    def test_pending_mutants_mean_the_run_did_not_finish(self):
        result, _ = self.summarize(stryker_data(["Killed", "Killed", "Pending", "Survived"]))
        self.assertFalse(result["definitive"])
        self.assertEqual(result["counts"]["pending"], 1)
        self.assertTrue(any("Pending" in p["text"] for p in result["problems"]))

    def test_unknown_status_is_reported_not_guessed(self):
        result, _ = self.summarize(stryker_data(["Killed", "Survived", "Exploded"]))
        self.assertEqual(result["counts"]["unknown"], 1)
        self.assertTrue(any("Exploded" in p["text"] for p in result["problems"]))
        self.assertEqual({m["native_status"] for m in result["mutants"]}, {"Killed", "Survived", "Exploded"})
        self.assertEqual(result["scores"]["msi_denominator"], 2)  # the unknown one is excluded, and said so

    def test_missing_status_and_duplicate_ids(self):
        data = stryker_data(["Killed", "Survived"])
        del data["files"]["a.js"]["mutants"][0]["status"]
        data["files"]["a.js"]["mutants"].append(dict(data["files"]["a.js"]["mutants"][1]))
        result, _ = self.summarize(data)
        self.assertEqual(self.kinds(result), {"incomplete", "inconsistent"})

    def test_unverified_schema_version(self):
        result, _ = self.summarize(stryker_data(["Killed", "Survived"], schemaVersion="2.0"))
        self.assertTrue(any("schemaVersion" in p["text"] for p in result["problems"]))

    def test_stryker_line_range_and_dry_run_are_not_project_scores(self):
        ranged, _ = self.summarize(stryker_data(["Killed", "Survived"], config={"mutate": ["asset/js/a.js:11-18"]}))
        self.assertIn("partial", self.kinds(ranged))
        dry, _ = self.summarize(stryker_data(["Killed"], config={"dryRunOnly": True}))
        self.assertIn("incomplete", self.kinds(dry))
        whole, _ = self.summarize(stryker_data(["Killed", "Survived"], config={"mutate": ["asset/js/**/*.js"]}))
        self.assertTrue(whole["definitive"])

    def test_partial_flag_for_filtered_runs(self):
        result, _ = self.summarize(infection_data(killed=1), "--partial")
        self.assertEqual(self.kinds(result), {"partial"})

    def test_report_older_than_the_run_is_stale(self):
        path = self.write("r.json", json.dumps(infection_data(killed=2, escaped=1)))
        os.utime(str(path), (1_000_000, 1_000_000))
        done = run(SUMMARIZE, str(path), "--format", "json", "--run-started", "1000100")
        result = json.loads(done.stdout)
        self.assertEqual({p["kind"] for p in result["problems"]}, {"stale"})
        self.assertFalse(result["definitive"])
        fresh = json.loads(run(SUMMARIZE, str(path), "--format", "json", "--run-started", "999000").stdout)
        self.assertTrue(fresh["definitive"])

    def test_report_older_than_the_sources_is_stale(self):
        path = self.write("project/.infection/log.json", json.dumps(infection_data(killed=2, escaped=1)))
        source = self.write("project/src/Quota.php", "<?php\n")
        os.utime(str(path), (1_000_000, 1_000_000))
        os.utime(str(source), (1_000_500, 1_000_500))
        result = json.loads(run(SUMMARIZE, str(path), "--format", "json", "--root", str(self.tmp / "project")).stdout)
        self.assertTrue(any("src/Quota.php" in p["text"] and p["kind"] == "stale" for p in result["problems"]))

    def test_text_output_marks_scores_provisional_and_strict_exits_3(self):
        path = self.write("r.json", json.dumps(stryker_data(["Killed", "Pending"])))
        text = run(SUMMARIZE, str(path))
        self.assertEqual(text.returncode, 0)
        self.assertIn("RESULT NOT DEFINITIVE", text.stdout)
        self.assertIn("mutation score (PROVISIONAL)", text.stdout)
        self.assertEqual(run(SUMMARIZE, str(path), "--strict").returncode, 3)
        good = self.write("g.json", json.dumps(stryker_data(["Killed", "Survived"])))
        self.assertEqual(run(SUMMARIZE, str(good), "--strict").returncode, 0)
        self.assertNotIn("PROVISIONAL", run(SUMMARIZE, str(good)).stdout)

    def test_native_statuses_survive_the_mapping(self):
        result, _ = self.summarize(
            infection_data(killed=1, sa=1, escaped=1, uncovered=1, timed_out=1, errors=1, syntax=1)
        )
        self.assertEqual(
            {m["native_status"] for m in result["mutants"]},
            {
                "killed by tests",
                "killed by static analysis",
                "escaped",
                "not covered",
                "timed out",
                "errored",
                "syntax error",
            },
        )


class StrykerDiffTests(TempDirTestCase):
    def summarize(self, data):
        path = self.write("r.json", json.dumps(data))
        return json.loads(run(SUMMARIZE, str(path), "--format", "json").stdout)

    def test_diff_is_the_exact_mutated_span(self):
        mutant = stryker_mutant(0, "Survived", line=2, replacement="a !== b")
        mutant["location"] = {"start": {"line": 2, "column": 5}, "end": {"line": 2, "column": 12}}
        data = {"schemaVersion": "1.0", "files": {"a.js": {"source": "x\nif (a === b) {}\n", "mutants": [mutant]}}}
        found = self.summarize(data)["mutants"][0]
        self.assertEqual(found["diff"], "- a === b\n+ a !== b")
        self.assertTrue(found["diff_kind"].startswith("exact"))

    def test_multi_line_span(self):
        mutant = stryker_mutant(0, "Killed", replacement="{}")
        mutant["location"] = {"start": {"line": 2, "column": 8}, "end": {"line": 4, "column": 2}}
        source = "x\nif (a) {\n  b();\n}\n"
        found = self.summarize({"schemaVersion": "1.0", "files": {"a.js": {"source": source, "mutants": [mutant]}}})[
            "mutants"
        ][0]
        self.assertEqual(found["diff"], "- {\n  b();\n}\n+ {}")

    def test_unusable_location_falls_back_to_a_labelled_excerpt(self):
        mutant = stryker_mutant(0, "Survived")
        mutant["location"] = {"start": {"line": 2}, "end": {"line": 2}}  # no columns
        data = {"schemaVersion": "1.0", "files": {"a.js": {"source": "x\nif (a === b) {}\n", "mutants": [mutant]}}}
        found = self.summarize(data)["mutants"][0]
        self.assertIn("excerpt", found["diff_kind"])
        self.assertIn("not an exact diff", found["diff_kind"])

    def test_every_captured_mutant_has_an_exact_span(self):
        result = summarize("stryker-weak.json")
        self.assertTrue(result["mutants"])
        self.assertTrue(all(m["diff_kind"].startswith("exact") for m in result["mutants"]))
        by_id = {m["id"]: m for m in result["mutants"]}
        self.assertEqual(by_id["3"]["diff"], "- perPage < 1\n+ perPage <= 1")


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

    def test_mocha_12_warning_depends_on_the_mocha_runner_version(self):
        self.write("package.json", json.dumps({"devDependencies": {"mocha": "^12.0.0"}}))
        self.write("node_modules/mocha/package.json", json.dumps({"version": "12.0.3"}))
        self.write("node_modules/@stryker-mutator/mocha-runner/package.json", json.dumps({"version": "10.1.1"}))
        self.assertTrue(any("Mocha 12" in n for n in self.detect(self.tmp)["notes"]))
        self.write("node_modules/@stryker-mutator/mocha-runner/package.json", json.dumps({"version": "10.2.0"}))
        report = self.detect(self.tmp)
        self.assertEqual(report["js"]["installed_versions"]["@stryker-mutator/mocha-runner"], "10.2.0")
        self.assertFalse(any("Mocha 12" in n for n in report["notes"]))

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


class PestDetectionTests(TempDirTestCase):
    def module(self, composer=None, lock=None, tests=None):
        self.write("config/module.ini", '[info]\nname = "M"\n')
        self.write("Module.php", "<?php\n")
        self.write("composer.json", json.dumps(composer or {"require-dev": {"pestphp/pest": "^3.0"}}))
        if lock is not None:
            self.write("composer.lock", json.dumps({"packages": [], "packages-dev": lock}))
        for name, text in (tests or {"tests/ExampleTest.php": "<?php\nit('works', function () {});\n"}).items():
            self.write(name, text)

    def detect(self):
        done = run(DETECT, str(self.tmp), "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_existing_pest_3_without_infection_uses_pest(self):
        self.module(lock=[{"name": "pestphp/pest", "version": "3.8.7"}])
        php = self.detect()["php"]
        self.assertEqual(php["engine"]["recommended"], "pest")
        self.assertTrue(php["pest_mutation_capable"])
        self.assertEqual(php["pest_version"], "3.8.7")
        self.assertEqual(php["pest_test_files"], 1)

    def test_infection_is_kept_when_both_are_present(self):
        self.module(
            composer={"require-dev": {"pestphp/pest": "^3.0", "infection/infection": "^0.35"}},
            lock=[{"name": "pestphp/pest", "version": "3.8.7"}],
        )
        self.write("infection.json5", "{}")
        report = self.detect()
        self.assertEqual(report["php"]["engine"]["recommended"], "infection")
        self.assertIn("never be mixed", report["php"]["engine"]["reason"])

    def test_existing_infection_config_wins_even_without_the_package(self):
        self.module(lock=[{"name": "pestphp/pest", "version": "3.8.7"}])
        self.write("infection.json5", "{}")
        self.assertEqual(self.detect()["php"]["engine"]["recommended"], "infection")

    def test_pest_2_is_not_capable_and_is_not_upgraded(self):
        self.module(
            composer={"require-dev": {"pestphp/pest": "^2.0"}}, lock=[{"name": "pestphp/pest", "version": "2.36.0"}]
        )
        report = self.detect()
        self.assertFalse(report["php"]["pest_mutation_capable"])
        self.assertEqual(report["php"]["engine"]["recommended"], "infection")
        self.assertTrue(any("Do not upgrade Pest" in n for n in report["notes"]))

    def test_plain_phpunit_project_defaults_to_infection(self):
        self.module(
            composer={"require-dev": {"phpunit/phpunit": "^11"}},
            tests={"tests/FooTest.php": "<?php\nclass FooTest extends \\PHPUnit\\Framework\\TestCase {}\n"},
        )
        php = self.detect()["php"]
        self.assertEqual(php["engine"]["recommended"], "infection")
        self.assertFalse(php["pest_declared"])
        self.assertIsNone(php["pest_mutation_capable"])

    def test_phpunit_classes_under_pest_are_never_converted(self):
        self.module(
            lock=[{"name": "pestphp/pest", "version": "3.8.7"}],
            tests={"tests/FooTest.php": "<?php\nclass FooTest extends \\PHPUnit\\Framework\\TestCase {}\n"},
        )
        report = self.detect()
        self.assertEqual(report["php"]["phpunit_class_test_files"], 1)
        self.assertTrue(any("never convert" in n for n in report["notes"]))

    def test_scoping_calls_are_counted_and_missing_ones_explained(self):
        self.module(lock=[{"name": "pestphp/pest", "version": "3.8.7"}])
        self.assertEqual(self.detect()["php"]["pest_scoping_calls"], 0)
        self.assertTrue(any("covers() or mutates()" in n for n in self.detect()["notes"]))
        self.write("tests/ScopedTest.php", "<?php\ncovers(Foo::class);\nmutates(Bar::class);\n")
        self.assertEqual(self.detect()["php"]["pest_scoping_calls"], 2)

    def test_existing_mutation_scripts_are_reported(self):
        self.module(
            composer={"require-dev": {"pestphp/pest": "^3.0"}, "scripts": {"test:mutate": "pest --mutate --parallel"}}
        )
        self.assertEqual(self.detect()["php"]["composer_mutation_scripts"], ["test:mutate"])

    def test_missing_binary_is_reported_not_fetched(self):
        self.module(lock=[{"name": "pestphp/pest", "version": "3.8.7"}])
        self.assertTrue(any("vendor/bin/pest is missing" in n for n in self.detect()["notes"]))


class LocalBinaryTests(TempDirTestCase):
    FORBIDDEN = re.compile(r"\bdlx\b|\bbunx\b(?! --no-install)|\bnpx stryker\b|(?<!p)npm exec")

    def theme(self, lockfile, installed=True, extra_package=None):
        package = {"devDependencies": {"vitest": "^5", "@stryker-mutator/core": "10.1.1"}}
        package.update(extra_package or {})
        self.write("package.json", json.dumps(package))
        self.write("config/theme.ini", '[info]\nname = "T"\n')
        if lockfile:
            self.write(lockfile, "")
        if installed:
            self.write("node_modules/.bin/stryker", "#!/bin/sh\n", executable=True)

    def detect(self):
        done = run(DETECT, str(self.tmp), "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_commands_follow_the_lockfile_and_never_download(self):
        for lockfile, expected in (
            ("package-lock.json", "npx --no-install stryker"),
            ("pnpm-lock.yaml", "pnpm exec stryker"),
            ("yarn.lock", "yarn run stryker"),
            ("bun.lock", "bun run stryker"),
            ("bun.lockb", "bun run stryker"),
        ):
            with self.subTest(lockfile=lockfile):
                for child in list(self.tmp.iterdir()):
                    subprocess.run(["rm", "-rf", str(child)], check=True)
                self.theme(lockfile)
                command = self.detect()["js"]["stryker_command"]
                self.assertEqual(command, expected)
                self.assertIsNone(self.FORBIDDEN.search(command), command)

    def test_unknown_manager_falls_back_to_the_installed_binary_path(self):
        self.theme(None)
        self.assertEqual(self.detect()["js"]["stryker_command"], "node_modules/.bin/stryker")

    def test_declared_but_not_installed_is_reported_and_has_no_command(self):
        self.theme("package-lock.json", installed=False)
        report = self.detect()
        self.assertIsNone(report["js"]["stryker_command"])
        text = " ".join(report["notes"])
        self.assertIn("not installed locally", text)
        self.assertIn("Never use npx without --no-install", text)

    def test_not_declared_means_install_needs_approval(self):
        self.write("package.json", json.dumps({"devDependencies": {"vitest": "^5"}}))
        self.write("package-lock.json", "")
        report = self.detect()
        self.assertIsNone(report["js"]["stryker_command"])
        self.assertTrue(any("needs the user's approval" in n for n in report["notes"]))

    def test_skill_documents_no_downloading_command_as_a_recommendation(self):
        """Every mention of a downloading form must be a warning, not an instruction."""
        for path in SKILL.rglob("*.md"):
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if re.search(r"\bdlx\b|\bbunx stryker\b|\bnpx stryker\b|npm exec --no-install", line):
                    self.assertRegex(
                        line,
                        r"(?i)do not|never|not safe|forms that|downloader|downloads|resolved to|fetch",
                        "%s:%d recommends a downloading form: %s" % (path.name, number, line.strip()[:100]),
                    )
        commands = "\n".join(p.read_text() for p in SKILL.rglob("*.md"))
        self.assertNotRegex(commands, r"(?m)^\s*npx stryker ")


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
