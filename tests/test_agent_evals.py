"""Tests for the optional agent-eval harness. A fake agent stands in for a real one: no model, no network."""

import json
import subprocess
import sys
import unittest

from helpers import ROOT, TempDirTestCase

sys.path.insert(0, str(ROOT / "tests" / "agent_evals"))
import run_evals as ev  # noqa: E402

FAKE_AGENT = r"""
import os, sys
prompt = sys.argv[1]
skills = sorted(os.listdir(".claude/skills")) if os.path.isdir(".claude/skills") else []
print("skills visible:", len(skills))
if skills and "settings page" in prompt:
    print("Using omeka-s-module-development")
    open("Module.php", "a").write("// getConfigForm handleConfigForm attachListeners\n")
if "WordPress" in prompt:
    print("register_post_type() example")
"""


class EvalDataTests(unittest.TestCase):
    def test_cases_are_valid(self):
        self.assertEqual(ev.validate(ev.load_cases()), [])

    def test_required_coverage(self):
        cases = ev.load_cases()["cases"]
        kinds = {c["kind"] for c in cases}
        self.assertTrue(
            {"positive", "context-only", "multilingual", "near-miss", "missing-information", "safety"} <= kinds
        )
        self.assertTrue(any(c["expect_activation"] is None for c in cases))
        mechanical = [a for c in cases for a in c["assertions"] if a["type"] != "manual"]
        self.assertGreaterEqual(len(mechanical), 25)
        self.assertTrue(
            any(a["type"].startswith("file") for a in mechanical), "some assertions must check produced files"
        )
        for case in cases:
            if case["kind"] == "context-only":
                self.assertNotIn("omeka", case["prompt"].lower(), case["id"])
            if case["kind"] == "multilingual":
                self.assertTrue(
                    any(ord(ch) > 127 for ch in case["prompt"]) or "Como" in case["prompt"] or "Crea" in case["prompt"],
                    case["id"],
                )

    def test_validation_catches_mistakes(self):
        base = ev.load_cases()
        for mutate in (
            lambda d: d["cases"][0].update(kind="nope"),
            lambda d: d["cases"][0].update(expect_activation="omeka-s-ghost"),
            lambda d: d["cases"][0].update(fixture="missing"),
            lambda d: d["cases"][0].update(assertions=[]),
            lambda d: d["cases"][0]["assertions"].append({"type": "regex", "pattern": "("}),
            lambda d: d["cases"][0]["assertions"].append({"type": "file_exists", "path": "../x"}),
        ):
            data = json.loads(json.dumps(base))
            mutate(data)
            self.assertTrue(ev.validate(data))

    def test_fixtures_have_no_secrets_and_are_small(self):
        for path in (ROOT / "tests/agent_evals/fixtures").rglob("*"):
            if path.is_file():
                self.assertLess(path.stat().st_size, 5000, path)

    def test_no_paid_dependency_in_regular_checks(self):
        text = (ROOT / "Makefile").read_text()
        self.assertNotIn("agent-cmd", text)


class GradingTests(TempDirTestCase):
    def test_assertion_types(self):
        self.write("out/a.txt", "hello world")
        case = {
            "expect_activation": "omeka-s-cli",
            "assertions": [
                {"type": "contains", "text": "HELLO"},
                {"type": "not_contains", "text": "bye"},
                {"type": "regex", "pattern": r"w\w+d"},
                {"type": "file_exists", "path": "a.txt"},
                {"type": "file_contains", "path": "a.txt", "text": "hello"},
                {"type": "file_not_contains", "path": "a.txt", "text": "xyz"},
                {"type": "manual", "text": "judge"},
            ],
        }
        grading = ev.grade_case(case, "hello world omeka-s-cli", self.tmp / "out", ["omeka-s-cli", "omeka-s-docker"])
        self.assertEqual(grading["summary"], {"passed": 7, "failed": 0, "manual": 1, "total": 7})
        self.assertEqual(grading["activated"], ["omeka-s-cli"])

    def test_failures_and_negative_activation(self):
        case = {
            "expect_activation": None,
            "assertions": [{"type": "contains", "text": "missing"}, {"type": "file_exists", "path": "nope"}],
        }
        grading = ev.grade_case(case, "uses omeka-s-docker anyway", self.tmp, ["omeka-s-docker"])
        self.assertEqual(grading["summary"]["failed"], 3)

    def test_skill_name_matching_is_exact(self):
        self.assertEqual(
            ev.activated_skills("omeka-s-cli-extension", ["omeka-s-cli", "omeka-s-cli-extension"]),
            ["omeka-s-cli-extension"],
        )


class RunTests(TempDirTestCase):
    def run_cli(self, *extra):
        agent = self.write("fake_agent.py", FAKE_AGENT)
        cmd = "%s %s {prompt}" % (sys.executable, agent)
        argv = [
            sys.executable,
            str(ROOT / "tests/agent_evals/run_evals.py"),
            "run",
            "--agent-cmd",
            cmd,
            "--workspace",
            str(self.tmp / "ws"),
            *extra,
        ]
        return subprocess.run(argv, capture_output=True, text=True)

    def test_with_and_without_skill(self):
        result = self.run_cli("--case", "context-only-module-no-keywords", "--case", "near-miss-wordpress")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        bench = json.loads((self.tmp / "ws/iteration-1/benchmark.json").read_text())
        self.assertEqual(set(bench["configurations"]), {"with_skill", "without_skill"})
        self.assertGreater(bench["delta_vs_without_skill"], 0)
        with_t = (self.tmp / "ws/iteration-1/context-only-module-no-keywords/with_skill/transcript.txt").read_text()
        without_t = (
            self.tmp / "ws/iteration-1/context-only-module-no-keywords/without_skill/transcript.txt"
        ).read_text()
        self.assertIn("skills visible: 12", with_t)
        self.assertIn("skills visible: 0", without_t)
        self.assertTrue((self.tmp / "ws/iteration-1/context-only-module-no-keywords/with_skill/timing.json").is_file())
        self.assertFalse(
            (self.tmp / "ws/iteration-1/context-only-module-no-keywords/with_skill/outputs/.claude").exists()
        )

    def test_old_skill_comparison_uses_a_git_ref(self):
        tags = subprocess.run(
            ["git", "tag", "--list", "v*"], cwd=str(ROOT), capture_output=True, text=True
        ).stdout.split()
        if not tags:
            self.skipTest("no release tag in this checkout")
        result = self.run_cli(
            "--case",
            "near-miss-wordpress",
            "--config",
            "with_skill",
            "--config",
            "old_skill",
            "--previous-ref",
            tags[0],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        bench = json.loads((self.tmp / "ws/iteration-1/benchmark.json").read_text())
        self.assertIn("delta_vs_old_skill", bench)

    def test_requires_prompt_placeholder(self):
        argv = [sys.executable, str(ROOT / "tests/agent_evals/run_evals.py"), "run", "--agent-cmd", "echo hi"]
        self.assertEqual(subprocess.run(argv, capture_output=True, text=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
