#!/usr/bin/env python3
"""Build deterministic release archives and checksums. Standard library only.

Usage: package_skills.py [--out DIR]

Creates in DIR (default: dist/):
  <skill>-<version>.zip              one archive per skill (top-level folder = skill name)
  omeka-s-skills-<version>.zip       all skills
  SHA256SUMS                         checksums of every archive (sha256sum format)

Archives are reproducible: sorted entries, fixed timestamps and permissions, so the same
sources always produce the same checksums. Only skill files are packaged.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

FIXED_TIME = (1980, 1, 1, 0, 0, 0)
EXCLUDE_PARTS = {"__pycache__", ".git", "node_modules", ".DS_Store"}


def add_tree(archive: zipfile.ZipFile, directory: Path, prefix: str):
    files = [p for p in sorted(directory.rglob("*")) if p.is_file() and not (EXCLUDE_PARTS & set(p.parts)) and p.suffix != ".pyc"]
    for path in files:
        arcname = "%s/%s" % (prefix, path.relative_to(directory).as_posix())
        info = zipfile.ZipInfo(arcname, date_time=FIXED_TIME)
        info.compress_type = zipfile.ZIP_DEFLATED
        executable = path.stat().st_mode & 0o111
        info.external_attr = (0o100755 if executable else 0o100644) << 16
        archive.writestr(info, path.read_bytes())


def build(out: Path, version: str):
    out.mkdir(parents=True, exist_ok=True)
    skill_dirs = lib.discover_skill_dirs()
    produced = []
    for skill_dir in skill_dirs:
        target = out / ("%s-%s.zip" % (skill_dir.name, version))
        with zipfile.ZipFile(target, "w") as archive:
            add_tree(archive, skill_dir, skill_dir.name)
        produced.append(target)
    bundle = out / ("omeka-s-skills-%s.zip" % version)
    with zipfile.ZipFile(bundle, "w") as archive:
        for skill_dir in skill_dirs:
            add_tree(archive, skill_dir, "skills/" + skill_dir.name)
    produced.append(bundle)
    lines = []
    for path in sorted(produced):
        lines.append("%s  %s" % (hashlib.sha256(path.read_bytes()).hexdigest(), path.name))
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return produced


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--out", default=str(lib.REPO_ROOT / "dist"))
    args = parser.parse_args(argv)
    version = (lib.REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    produced = build(Path(args.out), version)
    print("Wrote %d archives and SHA256SUMS to %s" % (len(produced), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
