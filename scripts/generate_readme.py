#!/usr/bin/env python3
"""Generate (or check) the skills catalog inside README.md from SKILL.md metadata.

Usage: generate_readme.py [--write | --check]

Replaces the text between the markers
  <!-- skills:start --> ... <!-- skills:end -->
with a table built from each skill's frontmatter. Default is --check, which exits 1 when
the README is out of date. Standard library only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

START, END = "<!-- skills:start -->", "<!-- skills:end -->"
README = lib.REPO_ROOT / "README.md"

ORDER = [
    "omeka-s-router",
    "omeka-s-module-development",
    "omeka-s-theme-development",
    "omeka-s-rest-api",
    "omeka-s-testing",
    "omeka-s-security",
    "omeka-s-cli",
    "omeka-s-blueprints",
    "omeka-s-playground",
    "omeka-s-linked-data",
    "omeka-s-cli-extension",
    "omeka-s-docker",
]


def catalog() -> str:
    skills = []
    for skill_dir in lib.discover_skill_dirs():
        data = lib.load_skill(skill_dir)["frontmatter"]
        skills.append((data["name"], data["description"], data.get("metadata", {}).get("version", "")))
    skills.sort(key=lambda s: (ORDER.index(s[0]) if s[0] in ORDER else len(ORDER), s[0]))
    rows = ["| Skill | What it covers |", "| --- | --- |"]
    for name, description, _version in skills:
        summary = lib.first_sentences(description).replace("|", "\\|")
        rows.append("| [`%s`](skills/%s/SKILL.md) | %s |" % (name, name, summary))
    return "%d skills, version %s.\n\n%s" % (
        len(skills),
        (lib.REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip(),
        "\n".join(rows),
    )


def render(readme_text: str) -> str:
    if START not in readme_text or END not in readme_text:
        raise SystemExit("README.md is missing the %s / %s markers" % (START, END))
    head, rest = readme_text.split(START, 1)
    _old, tail = rest.split(END, 1)
    return "%s%s\n\n%s\n\n%s%s" % (head, START, catalog(), END, tail)


def check():
    if not README.is_file():
        return "README.md does not exist"
    current = README.read_text(encoding="utf-8")
    try:
        expected = render(current)
    except SystemExit as error:
        return str(error)
    if current != expected:
        return "skills catalog is out of date: run 'make generate'"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.write:
        README.write_text(render(README.read_text(encoding="utf-8")), encoding="utf-8")
        print("README.md catalog updated.")
        return 0
    problem = check()
    if problem:
        print("ERROR " + problem)
        return 1
    print("README.md catalog is up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
