#!/usr/bin/env python3
"""Print the GitHub release title or notes for a tag. Standard library only.

Usage: release_notes.py (--title | --notes) TAG

Notes come from docs/release-notes/<TAG>.md when it exists, otherwise from the matching
CHANGELOG.md section. The title is "Omeka S Agent Skills <TAG>" plus an optional subtitle
taken from the changelog heading:  ## [0.1.0] - 2026-12-10 - Initial release
Exits non-zero when the tag is malformed or has no changelog entry.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+)$")
HEADING = re.compile(r"^## \[(?P<v>[^\]]+)\](?: - (?P<date>\d{4}-\d{2}-\d{2}))?(?: [-—–] (?P<sub>.+))?\s*$")


def sections(changelog: str):
    current, buffer, found = None, [], {}
    for line in changelog.split("\n"):
        match = HEADING.match(line)
        if match:
            if current:
                found[current["v"]] = (current, "\n".join(buffer).strip())
            current, buffer = match.groupdict(), []
        elif line.startswith("## "):
            if current:
                found[current["v"]] = (current, "\n".join(buffer).strip())
            current, buffer = None, []
        elif current:
            buffer.append(line)
    if current:
        found[current["v"]] = (current, "\n".join(buffer).strip())
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--title", action="store_true")
    mode.add_argument("--notes", action="store_true")
    parser.add_argument("tag")
    args = parser.parse_args(argv)
    match = TAG_RE.match(args.tag)
    if not match:
        print("tag must look like vX.Y.Z, got %r" % args.tag, file=sys.stderr)
        return 2
    version = match.group(1)
    found = sections((lib.REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    if version not in found:
        print("CHANGELOG.md has no entry for %s" % version, file=sys.stderr)
        return 2
    meta, body = found[version]
    if args.title:
        subtitle = meta.get("sub")
        print("Omeka S Agent Skills %s%s" % (args.tag, " — " + subtitle if subtitle else ""))
        return 0
    custom = lib.REPO_ROOT / "docs" / "release-notes" / (args.tag + ".md")
    print(custom.read_text(encoding="utf-8").rstrip() if custom.is_file() else body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
