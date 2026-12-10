#!/usr/bin/env python3
"""Repository policy checks that no generic linter provides. Standard library only.

Generic linting is delegated to established tools (see the Makefile):
  Ruff (Python), markdownlint-cli2 (Markdown), Biome (JSON/JSONC), actionlint (workflow syntax),
  skillscheck and skills-ref (skill structure). This script keeps only the project's own policy for
  GitHub Actions workflows, so it still runs where those tools are not installed:

  * every workflow declares top-level `permissions:`
  * every job declares `timeout-minutes:`
  * every `uses:` of a third-party action is pinned to a full commit SHA
  * `pull_request_target` is not used (it runs untrusted code with privileges)
  * workflows contain no `curl|sh`-style pipe-to-shell installs

Exit codes: 0 no problems, 1 policy violations.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

PIPE_TO_SHELL = re.compile(r"(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b")


def check_workflow(rel: str, text: str) -> list[str]:
    errors = []
    if not text.strip():
        return ["%s: workflow is empty" % rel]
    if not re.search(r"^permissions:", text, re.M):
        errors.append("%s: workflow must declare top-level permissions (least privilege)" % rel)
    jobs = re.search(r"^jobs:\s*$", text, re.M)
    if jobs:
        body = text[jobs.end() :]
        job_ids = re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", body, re.M)
        if body.count("timeout-minutes:") < len(job_ids):
            errors.append(
                "%s: every job must declare timeout-minutes (%d jobs, %d timeouts)"
                % (rel, len(job_ids), body.count("timeout-minutes:"))
            )
    if re.search(r"^\s*pull_request_target:", text, re.M):
        errors.append("%s: pull_request_target is not allowed (runs untrusted code with privileges)" % rel)
    for number, line in enumerate(text.split("\n"), 1):
        match = re.match(r"^\s*-?\s*uses:\s*([^@\s]+)@(\S+)", line)
        if match and not match.group(1).startswith("./") and not re.match(r"^[0-9a-f]{40}$", match.group(2)):
            errors.append("%s:%d: action %s is not pinned to a full commit SHA" % (rel, number, match.group(1)))
        if PIPE_TO_SHELL.search(line):
            errors.append("%s:%d: pipe-to-shell install is not allowed" % (rel, number))
    return errors


def main() -> int:
    errors = []
    workflows = sorted((lib.REPO_ROOT / ".github" / "workflows").glob("*.y*ml"))
    if not workflows:
        errors.append(".github/workflows: no workflows found")
    for path in workflows:
        errors.extend(check_workflow(path.relative_to(lib.REPO_ROOT).as_posix(), path.read_text(encoding="utf-8")))
    for error in errors:
        print("ERROR " + error)
    print("Policy lint finished: %d workflow(s), %d problem(s)." % (len(workflows), len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
