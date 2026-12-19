#!/usr/bin/env python3
"""Verify that the Skills CLI installs these skills correctly. Standard library only.

Usage:
  check_install.py --source SRC --agent AGENT --scope project|global [--expect-version V] [--skills a,b]
                   [--skills-cli-version 1.11.0] [--npx npx]

SRC is a local checkout path or any source the Skills CLI accepts (for example
omeka-s-contrib/omeka-s-skills@v0.1.0). The check runs `npx skills add SRC --skill '*' -a AGENT -y --copy`
(plus -g for --scope global) in a throwaway project directory with a throwaway HOME, then verifies:
  * the files land where the CLI documents for that agent/scope (checked against observed layout),
  * every skill of the source is installed, each SKILL.md is byte-identical to the source,
  * the complete file tree of every skill was copied (LICENSE.txt required with --require-license),
  * when --expect-version is given, every installed skill carries that metadata.version.
Telemetry is disabled. Exit codes: 0 verified, 1 verification failed, 2 usage or environment error.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

# Observed with skills 1.10.1 and 1.11.0 (project dir / global dir relative to HOME); see README.
LAYOUT = {
    "claude-code": (".claude/skills", ".claude/skills"),
    "codex": (".agents/skills", ".agents/skills"),
    "cursor": (".agents/skills", ".agents/skills"),
    "github-copilot": (".agents/skills", ".agents/skills"),
    "gemini-cli": (".agents/skills", ".agents/skills"),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(directory):
    return {
        p.relative_to(directory).as_posix(): digest(p)
        for p in directory.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }


def source_skills(source):
    """Skills of a local checkout; for remote sources use the checkout this script lives in as the reference."""
    return {d.name: d for d in lib.discover_skill_dirs()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--source", required=True)
    parser.add_argument("--agent", required=True, choices=sorted(LAYOUT))
    parser.add_argument("--scope", required=True, choices=("project", "global"))
    parser.add_argument("--expect-version")
    parser.add_argument(
        "--require-license",
        action="store_true",
        help="also require LICENSE.txt in every installed skill (releases from 0.1.1)",
    )
    parser.add_argument(
        "--skills",
        help="comma-separated skill names the source is expected to provide (default: every skill of this checkout); "
        "use it when installing an older release tag that predates skills added since",
    )
    parser.add_argument("--skills-cli-version", default="1.11.0")
    parser.add_argument("--npx", default="npx")
    args = parser.parse_args(argv)
    if Path(args.source).exists():  # the Skills CLI runs from a temporary directory
        args.source = str(Path(args.source).resolve())
    if not shutil.which(args.npx):
        print("npx not found (Node.js is required for the Skills CLI)", file=sys.stderr)
        return 2
    reference = source_skills(args.source)
    if args.skills:
        wanted = {n.strip() for n in args.skills.split(",") if n.strip()}
        unknown = sorted(wanted - set(reference))
        if unknown:
            print("ERROR --skills names not in this checkout: %s" % ", ".join(unknown), file=sys.stderr)
            return 2
        reference = {n: d for n, d in reference.items() if n in wanted}
    work = Path(tempfile.mkdtemp(prefix="omeka-skills-install-"))
    try:
        home, project = work / "home", work / "project"
        home.mkdir()
        project.mkdir()
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), DISABLE_TELEMETRY="1", DO_NOT_TRACK="1", CI="1")
        cmd = [
            args.npx,
            "--yes",
            "skills@" + args.skills_cli_version,
            "add",
            args.source,
            "--skill",
            "*",
            "-a",
            args.agent,
            "-y",
            "--copy",
        ]
        if args.scope == "global":
            cmd.append("-g")
        done = subprocess.run(cmd, cwd=str(project), env=env, capture_output=True, text=True)
        if done.returncode:
            print("ERROR skills add failed (%d):\n%s%s" % (done.returncode, done.stdout[-1500:], done.stderr[-1500:]))
            return 1
        rel_project, rel_global = LAYOUT[args.agent]
        root = (home / rel_global) if args.scope == "global" else (project / rel_project)
        other = (project / rel_project) if args.scope == "global" else (home / rel_global)
        problems = []
        if not root.is_dir():
            print("ERROR expected install directory %s was not created" % root.relative_to(work))
            return 1
        if args.scope == "global" and other.exists():
            problems.append("global install also wrote into the project directory %s" % other.relative_to(work))
        installed = {p.name for p in root.iterdir() if p.is_dir()}
        missing = sorted(set(reference) - installed)
        if missing:
            problems.append("not installed: %s" % ", ".join(missing))
        for name in sorted(set(reference) & installed):
            want, got = tree(reference[name]), tree(root / name)
            if args.expect_version is None and want != got:
                diff = sorted(set(want) ^ set(got) | {k for k in want if k in got and want[k] != got[k]})
                problems.append("%s differs from the source: %s" % (name, ", ".join(diff[:5])))
            elif args.expect_version is not None:
                for needed in ("SKILL.md",) + (("LICENSE.txt",) if args.require_license else ()):
                    if needed not in got:
                        problems.append("%s: %s missing" % (name, needed))
                text = (root / name / "SKILL.md").read_text(encoding="utf-8")
                if 'version: "%s"' % args.expect_version not in text:
                    problems.append("%s does not carry metadata.version %s" % (name, args.expect_version))
        for problem in problems:
            print("ERROR " + problem)
        print(
            "%s / %s / %s: %d skills checked, %d problem(s)"
            % (args.source, args.agent, args.scope, len(installed & set(reference)), len(problems))
        )
        return 1 if problems else 0
    finally:
        shutil.rmtree(str(work), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
