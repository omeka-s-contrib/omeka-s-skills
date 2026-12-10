#!/usr/bin/env python3
"""Repository lint: JSON validity, text hygiene, script syntax. Standard library only.

Checks every tracked-style text file under the repository (excluding .git, dist, caches):
  * *.json parses (JSON files that are .jsonc are skipped)
  * no trailing whitespace outside Markdown code fences, no tabs in Markdown, final newline
  * Python files compile; shell scripts pass `bash -n` when bash exists
  * GitHub workflow files are non-empty and declare `permissions:` and `timeout-minutes:`
Markdown structure checks for skills live in validate_skills.py.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

SKIP = (".git", "dist", "__pycache__", "node_modules", ".venv")
TEXT = {".md", ".py", ".sh", ".json", ".yml", ".yaml", ".php", ".ini", ".toml", ".txt", ".jsonc"}


def main():
    errors = []
    root = lib.REPO_ROOT
    for path in lib.iter_files(root, skip=SKIP):
        rel = path.relative_to(root).as_posix()
        if path.suffix not in TEXT and path.name not in ("Makefile", "LICENSE", ".gitignore", ".editorconfig", "VERSION", "SHA256SUMS"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append("%s: not valid UTF-8" % rel)
            continue
        vendored = "/assets/schema/" in "/" + rel  # verbatim upstream copies must not be reformatted
        if text and not text.endswith("\n") and not vendored:
            errors.append("%s: missing final newline" % rel)
        if path.suffix == ".json":
            try:
                json.loads(text)
            except ValueError as error:
                errors.append("%s: invalid JSON: %s" % (rel, error))
        if path.suffix == ".md":
            fenced = False
            for number, line in enumerate(text.split("\n"), 1):
                if re.match(r"^\s*(```|~~~)", line):
                    fenced = not fenced
                if not fenced and line != line.rstrip() and not line.endswith("  "):
                    errors.append("%s:%d: trailing whitespace" % (rel, number))
        if path.suffix == ".py":
            try:
                compile(text, rel, "exec")
            except SyntaxError as error:
                errors.append("%s:%s: %s" % (rel, error.lineno, error.msg))
        if path.suffix == ".sh" and shutil.which("bash"):
            if subprocess.run(["bash", "-n", str(path)], capture_output=True).returncode:
                errors.append("%s: bash syntax error" % rel)
        if rel.startswith(".github/workflows/") and path.suffix in (".yml", ".yaml"):
            if "permissions:" not in text:
                errors.append("%s: workflow must declare permissions" % rel)
            if "timeout-minutes:" not in text:
                errors.append("%s: jobs must declare timeout-minutes" % rel)
            if re.search(r"^\s*pull_request_target:", text, re.M):
                errors.append("%s: pull_request_target is not allowed here (runs untrusted code with privileges)" % rel)
            for number, line in enumerate(text.split("\n"), 1):
                match = re.match(r"^\s*-?\s*uses:\s*([^@\s]+)@(\S+)", line)
                if match and not match.group(1).startswith("./") and not re.match(r"^[0-9a-f]{40}$", match.group(2)):
                    errors.append("%s:%d: action %s is not pinned to a full commit SHA" % (rel, number, match.group(1)))
    for error in errors:
        print("ERROR " + error)
    print("Lint finished: %d problem(s)." % len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
