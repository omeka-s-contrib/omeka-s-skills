"""Runs scripts/upstream_draft_pr.sh against throwaway git repositories and a fake `gh`."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import helpers

import upstream_check as up

BRANCH = "upstream-review"
FAKE_GH = """#!/bin/sh
echo "$*" >> "$GH_LOG"
case "$1 $2" in
  "pr list") cat "$GH_OPEN_PR" ;;
  "pr create") cat >> "$GH_LOG"; echo 7 > "$GH_OPEN_PR" ;;
  "pr edit") cat >> "$GH_LOG" ;;
esac
"""


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "needs git and bash")
class DraftPullRequestTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.origin, self.work = self.tmp / "origin.git", self.tmp / "work"
        (self.tmp / "bin").mkdir()
        gh = self.tmp / "bin" / "gh"
        gh.write_text(FAKE_GH, encoding="utf-8")
        gh.chmod(0o755)
        self.log, self.open_pr = self.tmp / "gh.log", self.tmp / "open_pr"
        self.log.touch()
        self.open_pr.touch()
        self.env = dict(
            os.environ,
            PATH="%s%s%s" % (self.tmp / "bin", os.pathsep, os.environ["PATH"]),
            GH_LOG=str(self.log),
            GH_OPEN_PR=str(self.open_pr),
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_SYSTEM=os.devnull,
        )
        for name in ("scripts", "docs"):
            shutil.copytree(helpers.ROOT / name, self.work / name, ignore=shutil.ignore_patterns("__pycache__"))
        (self.work / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
        self.git("init", "--quiet", "--bare", str(self.origin), cwd=self.tmp)
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("remote", "add", "origin", str(self.origin))
        self.commit("Start", "person@example.org")
        self.git("push", "--quiet", "origin", "main")
        self.git("fetch", "--quiet", "origin")

    def git(self, *args, cwd=None):
        done = subprocess.run(
            ["git", *args], cwd=cwd or self.work, env=self.env, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def commit(self, message, email):
        self.git("add", "--all")
        self.git("-c", "user.name=Someone", "-c", "user.email=" + email, "commit", "--quiet", "-m", message)

    def remote(self, ref):
        return self.git("rev-parse", ref, cwd=self.origin)

    def run_script(self, release, error=None):
        """Run the script as the workflow does: from a clean main, with the report of the check."""
        self.git("switch", "--quiet", "--force", "main")
        source = up.load_manifest()["sources"][0]
        current = {k: v for k, v in source["reviewed"].items() if k != "date"}
        current["release"] = release
        report = [{"id": source["id"], "changes": ["release"], "error": error, "stale": False, "current": current}]
        path = self.tmp / "report.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        done = subprocess.run(
            ["bash", "scripts/upstream_draft_pr.sh", "42", str(path)],
            cwd=self.work,
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return self.log.read_text(encoding="utf-8")

    def test_opens_a_draft_that_only_records_the_reported_state(self):
        main = self.remote("main")
        log = self.run_script("v99.0.0")
        self.assertIn("pr create --draft --base main --head " + BRANCH, log)
        self.assertIn("Closes #42", log)
        self.assertIn("Nobody has reviewed", log)
        self.assertEqual(self.remote("main"), main)
        changed = self.git("diff", "--name-only", "main", BRANCH, cwd=self.origin).splitlines()
        self.assertEqual(changed, ["docs/sources.json", "docs/sources.md"])
        self.assertIn('"release": "v99.0.0"', self.git("show", BRANCH + ":docs/sources.json", cwd=self.origin))

    def test_same_state_does_not_push_or_open_again(self):
        self.run_script("v99.0.0")
        before = self.remote(BRANCH)
        log = self.run_script("v99.0.0")
        self.assertEqual(self.remote(BRANCH), before)
        self.assertEqual(log.count("pr create"), 1)
        self.assertNotIn("pr edit", log)

    def test_new_state_replaces_the_commit_and_returns_to_draft(self):
        self.run_script("v99.0.0")
        log = self.run_script("v99.1.0")
        self.assertIn('"release": "v99.1.0"', self.git("show", BRANCH + ":docs/sources.json", cwd=self.origin))
        self.assertEqual(self.git("rev-list", "--count", "main.." + BRANCH, cwd=self.origin), "1")
        self.assertIn("pr ready 7 --undo", log)
        self.assertEqual(log.count("pr create"), 1)

    def test_branch_with_someone_elses_commit_is_left_alone(self):
        self.run_script("v99.0.0")
        (self.work / "docs" / "review.md").write_text("Reviewed\n", encoding="utf-8")
        self.commit("Update a skill", "person@example.org")
        self.git("push", "--quiet", "origin", BRANCH)
        before, log = self.remote(BRANCH), self.log.read_text(encoding="utf-8")
        self.assertEqual(self.run_script("v99.1.0"), log)
        self.assertEqual(self.remote(BRANCH), before)

    def test_source_that_could_not_be_checked_is_not_recorded(self):
        self.assertEqual(self.run_script("v99.0.0", error="boom"), "")
        self.assertEqual(self.git("branch", "--list", BRANCH, cwd=self.origin), "")


if __name__ == "__main__":
    unittest.main()
