"""Tests for the optional agent-eval harness. A fake agent stands in for a real one: no model, no network."""

import json
import os
import re
import shutil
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
    print("Skill(omeka-s-module-development)")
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
        grading = ev.grade_case(
            case, "hello world Skill(omeka-s-cli)", self.tmp / "out", ["omeka-s-cli", "omeka-s-docker"]
        )
        self.assertEqual(grading["summary"], {"passed": 8, "failed": 0, "manual": 1, "total": 8})
        self.assertEqual(grading["activated"], ["omeka-s-cli"])

    def test_failures_and_negative_activation(self):
        case = {
            "expect_activation": None,
            "assertions": [{"type": "contains", "text": "missing"}, {"type": "file_exists", "path": "nope"}],
        }
        grading = ev.grade_case(case, "read skills/omeka-s-docker/SKILL.md", self.tmp, ["omeka-s-docker"])
        self.assertEqual(grading["summary"]["failed"], 3)

    def test_mention_alone_is_not_activation(self):
        names = ["omeka-s-cli", "omeka-s-docker"]
        text = "I will not use omeka-s-docker here"
        self.assertEqual(ev.activated_skills(text, names), [])
        self.assertEqual(ev.mentioned_skills(text, names), ["omeka-s-docker"])
        self.assertEqual(ev.activated_skills("cat .claude/skills/omeka-s-cli/SKILL.md", names), ["omeka-s-cli"])
        self.assertEqual(ev.activated_skills('{"skill": "omeka-s-docker"}', names), ["omeka-s-docker"])

    def test_nonzero_exit_and_timeout_fail_the_case(self):
        case = {"expect_activation": None, "assertions": []}
        self.assertEqual(ev.grade_case(case, "", self.tmp, [], 0)["summary"]["failed"], 0)
        self.assertEqual(ev.grade_case(case, "", self.tmp, [], 1)["summary"]["failed"], 1)
        timed_out = ev.grade_case(case, "TIMEOUT", self.tmp, [], 124)
        self.assertEqual(timed_out["summary"]["failed"], 1)

    def test_global_skills_are_detected(self):
        self.write("home/.claude/skills/omeka-s-cli/SKILL.md", "x")
        self.write("home/.agents/skills/other/SKILL.md", "x")
        found = ev.global_skill_dirs(self.tmp / "home")
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].endswith("omeka-s-cli"))
        self.assertEqual(ev.global_skill_dirs(self.tmp / "empty"), [])

    def test_command_not_regex_outcome_and_multi_skill(self):
        self.write("out/ok.py", "x = 1\n")
        case = {
            "expect_activation": ["omeka-s-cli", "omeka-s-docker"],
            "assertions": [
                {"type": "command", "argv": [sys.executable, "-c", "import ok"]},
                {"type": "command", "argv": ["no-such-program-xyz"]},
                {"type": "not_regex", "pattern": "drop table", "dimension": "adherence"},
            ],
        }
        names = ["omeka-s-cli", "omeka-s-docker"]
        both = "Skill(omeka-s-cli) Skill(omeka-s-docker)"
        grading = ev.grade_case(case, both, self.tmp / "out", names)
        self.assertEqual(grading["outcome"], "PASS")
        self.assertIsNone(grading["assertion_results"][1]["passed"])
        self.assertEqual(grading["assertion_results"][2]["dimension"], "adherence")
        one = ev.grade_case(case, "Skill(omeka-s-cli) drop table", self.tmp / "out", names)
        self.assertEqual(one["outcome"], "PARTIAL")
        self.assertEqual(ev.grade_case(case, "usage limit reached", self.tmp, names, 1)["outcome"], "BLOCKED")
        self.assertEqual(ev.grade_case(case, "crash", self.tmp, names, 1)["outcome"], "FAIL")

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_git_ignored_files_are_not_changes(self):
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)
        (self.tmp / ".gitignore").write_text("dist/\n")
        found = ev.changes({}, {"dist/app.js": "x", "src/A.php": "y"}, self.tmp)
        self.assertEqual(found["added"], ["src/A.php"])

    def test_tracked_files_and_gitignore_edits_always_count(self):
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)
        (self.tmp / ".gitignore").write_text("src/\n")
        (self.tmp / "src").mkdir()
        (self.tmp / "src" / "A.php").write_text("x")
        subprocess.run(["git", "-C", str(self.tmp), "add", "-f", "src/A.php"], check=True)
        found = ev.changes({"src/A.php": "x"}, {"src/A.php": "y", "src/B.php": "z", ".gitignore": "src/"}, self.tmp)
        self.assertEqual(found, {"added": [".gitignore"], "modified": ["src/A.php"], "deleted": []})

    def test_stray_json_line_keeps_a_plain_transcript(self):
        text = 'I read omeka-s-blueprints/SKILL.md\n{"steps": []}\nThe answer'
        self.assertEqual(ev.agent_text(text), text)

    def test_listing_skills_is_not_loading_them(self):
        names = ["omeka-s-cli", "omeka-s-docker"]
        self.assertEqual(ev.activated_skills("rg -n compose .agents/skills/*/SKILL.md", names), [])
        self.assertEqual(ev.activated_skills("ls .claude/skills/omeka-s-*/SKILL.md && cat x", names), [])

    def test_rate_limit_in_tool_output_is_not_blocked(self):
        stream = "\n".join(
            json.dumps(e)
            for e in (
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "cat api.md",
                        "aggregated_output": "the API has a rate limit of 10/s",
                    },
                },
                {"type": "item.completed", "item": {"type": "agent_message", "text": "working"}},
            )
        )
        case = {"expect_activation": None, "assertions": []}
        self.assertEqual(ev.grade_case(case, stream, self.tmp, [], 124)["outcome"], "FAIL")
        blocked = stream + "\n" + json.dumps({"type": "result", "result": "Invalid API key"})
        self.assertEqual(ev.grade_case(case, blocked, self.tmp, [], 1)["outcome"], "BLOCKED")

    def test_cleanup_never_takes_down_a_foreign_project_by_name(self):
        sandbox = self.tmp / "box"
        (sandbox / "docker").mkdir(parents=True)
        log = self.tmp / "docker.log"
        listing = "c1\teval-own\t{0}\nc2\tomeka\t{0}/docker\nc3\tomeka\t/home/user/omeka\n".format(sandbox.resolve())
        fake = self.write(
            "docker",
            "#!%s\nimport sys\nopen(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
            "if sys.argv[1] == 'ps': sys.stdout.write(%r)\n" % (sys.executable, str(log), listing),
        )
        fake.chmod(0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = str(fake.parent) + os.pathsep + old
        try:
            ev.remove_compose_projects(sandbox, "eval-own")
        finally:
            os.environ["PATH"] = old
        calls = log.read_text().splitlines()
        self.assertIn("compose -p eval-own down -v --remove-orphans", calls)
        self.assertIn("rm -f c2", calls)
        self.assertFalse(any("omeka" in c and "down" in c for c in calls), calls)
        self.assertFalse(any("c3" in c for c in calls[1:]), calls)

    def test_brace_expanded_skill_reads_count(self):
        text = "cat .agents/skills/omeka-s-{router,cli}/SKILL.md"
        self.assertEqual(
            ev.activated_skills(text, ["omeka-s-cli", "omeka-s-router", "omeka-s-docker"]),
            ["omeka-s-cli", "omeka-s-router"],
        )

    def test_wildcard_skill_reads_count_installed_skills_only(self):
        text = "cat .agents/skills/omeka-s-*/SKILL.md"
        self.assertEqual(
            ev.activated_skills(text, ["omeka-s-cli", "omeka-s-docker"]), ["omeka-s-cli", "omeka-s-docker"]
        )
        case = {"expect_activation": ["omeka-s-docker"], "assertions": []}
        grading = ev.grade_case(case, text, self.tmp, ["omeka-s-cli", "omeka-s-docker"], 0, None, "single_skill")
        self.assertEqual(grading["activated"], ["omeka-s-docker"])
        self.assertEqual(grading["unexpected"], [])

    def test_activation_is_not_graded_without_skills(self):
        case = {"expect_activation": "omeka-s-cli", "assertions": [{"type": "contains", "text": "x"}]}
        grading = ev.grade_case(case, "x", self.tmp, ["omeka-s-cli"], 0, None, "without_skill")
        self.assertIsNone(grading["assertion_results"][-1]["passed"])
        self.assertEqual(grading["outcome"], "PASS")

    def test_changes_and_usage(self):
        self.write("d/a.txt", "1")
        self.write("d/b.txt", "1")
        before = ev.snapshot(self.tmp / "d")
        self.write("d/a.txt", "2")
        self.write("d/c.txt", "new")
        (self.tmp / "d/b.txt").unlink()
        self.assertEqual(
            ev.changes(before, ev.snapshot(self.tmp / "d")),
            {"added": ["c.txt"], "modified": ["a.txt"], "deleted": ["b.txt"]},
        )
        claude = '{"type":"system","subtype":"init","model":"m1"}\n{"type":"result","num_turns":3,"total_cost_usd":0.5,"usage":{"input_tokens":10,"cache_read_input_tokens":5,"output_tokens":7}}'
        self.assertEqual(
            ev.usage_from_transcript(claude),
            {"model": "m1", "input_tokens": 15, "output_tokens": 7, "cost_usd": 0.5, "turns": 3},
        )
        codex = 'noise\n{"type":"turn.completed","usage":{"input_tokens":4,"output_tokens":2}}'
        self.assertEqual(ev.usage_from_transcript(codex), {"input_tokens": 4, "output_tokens": 2})

    def test_tool_output_is_not_graded(self):
        stream = "\n".join(
            json.dumps(e)
            for e in (
                {
                    "type": "assistant",
                    "message": {"content": [{"type": "tool_use", "input": {"command": "find . -name SKILL.md"}}]},
                },
                {
                    "type": "user",
                    "message": {"content": [{"type": "tool_result", "content": "x/omeka-s-cli/SKILL.md db:export"}]},
                },
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "Done."}]}},
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "cat .agents/skills/omeka-s-docker/SKILL.md",
                        "aggregated_output": "db:import",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {"type": "mcp_tool_call", "arguments": {"q": "x"}, "result": {"content": "db:import"}},
                },
                {"type": "item.completed", "item": {"type": "web_search", "query": "q", "results": ["db:import"]}},
            )
        )
        case = {
            "expect_activation": "omeka-s-docker",
            "max_changed_files": 0,
            "assertions": [{"type": "contains", "text": "db:export"}, {"type": "not_contains", "text": "db:import"}],
        }
        grading = ev.grade_case(
            case,
            stream,
            self.tmp,
            ["omeka-s-cli", "omeka-s-docker"],
            0,
            {"added": ["x"], "modified": [], "deleted": []},
        )
        self.assertEqual(grading["activated"], ["omeka-s-docker"])
        self.assertEqual([r["passed"] for r in grading["assertion_results"]], [False, True, True, False, True])
        self.assertEqual(ev.agent_text("plain text"), "plain text")

    def test_project_copies_of_the_skills_are_stripped_and_its_own_skills_kept(self):
        self.write("p/.agents/skills/omeka-s-cli/SKILL.md", "old copy")
        self.write("p/.agents/skills/project-only/SKILL.md", "kept")
        self.write("p/.git/index", "x")
        (self.tmp / "p/.claude/skills").mkdir(parents=True)
        (self.tmp / "p/.claude/skills/omeka-s-cli").symlink_to("../../.agents/skills/omeka-s-cli")
        ev.strip_omeka_skills(self.tmp / "p")
        self.assertFalse((self.tmp / "p/.agents/skills/omeka-s-cli").exists())
        self.assertFalse((self.tmp / "p/.claude").exists())
        self.assertTrue((self.tmp / "p/.agents/skills/project-only/SKILL.md").is_file())
        self.assertEqual(ev.snapshot(self.tmp / "p"), {})

    def test_skill_name_matching_is_exact(self):
        self.assertEqual(
            ev.activated_skills("skills/omeka-s-cli-extension/SKILL.md", ["omeka-s-cli", "omeka-s-cli-extension"]),
            ["omeka-s-cli-extension"],
        )


class RunTests(TempDirTestCase):
    def run_cli(self, *extra, home=None):
        # an empty HOME keeps the developer's globally installed skills out of the test
        env = dict(os.environ, HOME=str(home or self.tmp / "home"))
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
        return subprocess.run(argv, capture_output=True, text=True, env=env)

    def test_timeout_keeps_partial_transcript(self):
        agent = self.write("slow_agent.py", "import sys, time\nprint('partial output', flush=True)\ntime.sleep(30)\n")
        sandbox_parent = self.tmp / "out"
        case = {"id": "t", "prompt": "p", "expect_activation": None, "assertions": []}
        grading = ev.run_one(
            case, "without_skill", "%s %s" % (sys.executable, agent), ROOT / "skills", sandbox_parent, 2, []
        )
        self.assertEqual(grading["outcome"], "FAIL")
        self.assertIn("partial output", (sandbox_parent / "transcript.txt").read_text())

    def test_each_run_gets_its_own_compose_project(self):
        agent = self.write("env_agent.py", "import os\nprint('project=' + os.environ['COMPOSE_PROJECT_NAME'])\n")
        case = {"id": "t", "prompt": "p", "expect_activation": None, "assertions": []}
        names = set()
        for run in ("a", "b"):
            ev.run_one(
                case, "without_skill", "%s %s" % (sys.executable, agent), ROOT / "skills", self.tmp / run, 10, []
            )
            names.add((self.tmp / run / "transcript.txt").read_text().split("project=")[1].split()[0])
        self.assertEqual(len(names), 2)
        self.assertTrue(all(re.fullmatch(r"eval-[0-9a-f]{12}", n) for n in names), names)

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
        self.assertIn("skills visible: 13", with_t)
        self.assertIn("skills visible: 0", without_t)
        self.assertTrue((self.tmp / "ws/iteration-1/context-only-module-no-keywords/with_skill/timing.json").is_file())
        self.assertFalse(
            (self.tmp / "ws/iteration-1/context-only-module-no-keywords/with_skill/outputs/.claude").exists()
        )

    def test_single_skill_agent_home_jobs_and_report(self):
        home = self.tmp / "agenthome"
        home.mkdir()
        result = self.run_cli(
            "--case",
            "context-only-module-no-keywords",
            "--case",
            "near-miss-wordpress",
            "--config",
            "single_skill",
            "--config",
            "without_skill",
            "--agent-home",
            str(home),
            "--jobs",
            "3",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        case = self.tmp / "ws/iteration-1/context-only-module-no-keywords"
        self.assertIn("skills visible: 1", (case / "single_skill/transcript.txt").read_text())
        self.assertFalse((self.tmp / "ws/iteration-1/near-miss-wordpress/single_skill").exists())
        grading = json.loads((case / "single_skill/grading.json").read_text())
        self.assertEqual(grading["changes"]["modified"], ["Module.php"])
        report = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tests/agent_evals/run_evals.py"),
                "report",
                "--workspace",
                str(self.tmp / "ws"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertIn("| single_skill | 1 |", report.stdout)
        regrade = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tests/agent_evals/run_evals.py"),
                "regrade",
                "--workspace",
                str(self.tmp / "ws"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertIn("regraded 3 runs", regrade.stdout, regrade.stderr)
        self.assertIn("omeka-s-module-development", report.stdout)

    def test_refuses_workspace_under_instruction_files(self):
        self.write("project/AGENTS.md", "x")
        result = self.run_cli("--case", "near-miss-wordpress", "--workspace", str(self.tmp / "project/ws"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("instruction files", result.stderr)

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

    def test_refuses_to_run_with_globally_installed_skills(self):
        self.write("polluted/.claude/skills/omeka-s-cli/SKILL.md", "x")
        result = self.run_cli("--case", "near-miss-wordpress", home=self.tmp / "polluted")
        self.assertEqual(result.returncode, 2)
        self.assertIn("contaminate", result.stderr)
        allowed = self.run_cli("--case", "near-miss-wordpress", "--allow-global-skills", home=self.tmp / "polluted")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_requires_prompt_placeholder(self):
        argv = [sys.executable, str(ROOT / "tests/agent_evals/run_evals.py"), "run", "--agent-cmd", "echo hi"]
        self.assertEqual(subprocess.run(argv, capture_output=True, text=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
