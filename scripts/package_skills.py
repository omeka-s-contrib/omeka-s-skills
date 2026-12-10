#!/usr/bin/env python3
"""Build deterministic release archives and checksums. Standard library only.

Usage: package_skills.py [--out DIR]
       package_skills.py --verify DIR      check an existing dist directory (checksums + contents)

Creates in DIR (default: dist/):
  <skill>-<version>.zip              one archive per skill (top-level folder = skill name)
  omeka-s-skills-<version>.zip       all skills, plus LICENSE and THIRD_PARTY_NOTICES.txt at the top level
  SHA256SUMS                         checksums of every archive (sha256sum format)

Every skill archive contains the skill's own LICENSE.txt (complete MIT notice) and, when the skill
bundles third-party material, its THIRD_PARTY_NOTICES.txt.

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
    files = [
        p
        for p in sorted(directory.rglob("*"))
        if p.is_file() and not (EXCLUDE_PARTS & set(p.parts)) and p.suffix != ".pyc"
    ]
    for path in files:
        arcname = "%s/%s" % (prefix, path.relative_to(directory).as_posix())
        info = zipfile.ZipInfo(arcname, date_time=FIXED_TIME)
        info.compress_type = zipfile.ZIP_DEFLATED
        executable = path.stat().st_mode & 0o111
        info.external_attr = (0o100755 if executable else 0o100644) << 16
        archive.writestr(info, path.read_bytes())


def add_bytes(archive: zipfile.ZipFile, arcname: str, data: bytes):
    info = zipfile.ZipInfo(arcname, date_time=FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def combined_notices(skill_dirs):
    parts = [
        "Third-party notices for Omeka S Agent Skills\n=============================================\n",
        "This distribution is MIT licensed (see LICENSE). The following skills bundle third-party material.\n",
    ]
    for skill_dir in skill_dirs:
        notice = skill_dir / "THIRD_PARTY_NOTICES.txt"
        if notice.is_file():
            parts.append("--- %s ---\n%s" % (skill_dir.name, notice.read_text(encoding="utf-8")))
            for extra in sorted(skill_dir.rglob("LICENSE-*.txt")):
                parts.append(
                    "\n[%s/%s]\n%s"
                    % (skill_dir.name, extra.relative_to(skill_dir).as_posix(), extra.read_text(encoding="utf-8"))
                )
    return "\n".join(parts).rstrip() + "\n"


def verify(directory: Path, version: str):
    """Return a list of problems with an existing dist directory."""
    problems = []
    sums = directory / "SHA256SUMS"
    if not sums.is_file():
        return ["SHA256SUMS is missing"]
    listed = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        listed[name] = digest
    skill_names = [d.name for d in lib.discover_skill_dirs()]
    expected = sorted(["%s-%s.zip" % (n, version) for n in skill_names] + ["omeka-s-skills-%s.zip" % version])
    if sorted(listed) != expected:
        problems.append("SHA256SUMS lists %s, expected %s" % (sorted(listed), expected))
    for name, digest in listed.items():
        path = directory / name
        if not path.is_file():
            problems.append("%s listed but missing" % name)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            problems.append("%s checksum mismatch" % name)
    for path in sorted(directory.glob("*.zip")):
        try:
            archive = zipfile.ZipFile(str(path))
        except zipfile.BadZipFile:
            problems.append("%s is not a valid zip" % path.name)
            continue
        with archive:
            names = archive.namelist()
            for entry in names:
                if (
                    entry.startswith("/")
                    or ".." in entry.split("/")
                    or "__pycache__" in entry
                    or entry.endswith(".pyc")
                ):
                    problems.append("%s contains unsafe or unwanted entry %s" % (path.name, entry))
            if path.name.startswith("omeka-s-skills-"):
                required = (
                    ["LICENSE", "THIRD_PARTY_NOTICES.txt"]
                    + ["skills/%s/SKILL.md" % n for n in skill_names]
                    + ["skills/%s/LICENSE.txt" % n for n in skill_names]
                )
            else:
                skill = path.name[: -len("-%s.zip" % version)]
                required = ["%s/SKILL.md" % skill, "%s/LICENSE.txt" % skill]
                if (lib.SKILLS_DIR / skill / "THIRD_PARTY_NOTICES.txt").is_file():
                    required.append("%s/THIRD_PARTY_NOTICES.txt" % skill)
                if any(not e.startswith(skill + "/") for e in names):
                    problems.append("%s has entries outside %s/" % (path.name, skill))
            for entry in required:
                if entry not in names:
                    problems.append("%s is missing %s" % (path.name, entry))
            for entry in names:
                if entry.endswith("LICENSE.txt") and archive.read(entry).decode("utf-8") != (
                    lib.REPO_ROOT / "LICENSE"
                ).read_text(encoding="utf-8"):
                    problems.append("%s: %s is not the complete repository license" % (path.name, entry))
    return problems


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
        add_bytes(archive, "LICENSE", (lib.REPO_ROOT / "LICENSE").read_bytes())
        add_bytes(archive, "THIRD_PARTY_NOTICES.txt", combined_notices(skill_dirs).encode("utf-8"))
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
    parser.add_argument("--verify", metavar="DIR", help="verify an existing dist directory instead of building")
    args = parser.parse_args(argv)
    version = (lib.REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if args.verify:
        problems = verify(Path(args.verify), version)
        for problem in problems:
            print("ERROR " + problem)
        print("Verified %s: %d problem(s)." % (args.verify, len(problems)))
        return 1 if problems else 0
    produced = build(Path(args.out), version)
    print("Wrote %d archives and SHA256SUMS to %s" % (len(produced), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
