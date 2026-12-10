"""Shared helpers: skill discovery and a minimal SKILL.md frontmatter parser.

Standard library only. The parser supports the subset of YAML that Agent Skills
frontmatter uses (scalars, quoted scalars, and a one-level ``metadata`` map). It is
deliberately strict: anything it cannot parse is an error. CI additionally runs the
reference validator (skills-ref), which uses a real YAML parser.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
ALLOWED_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


class FrontmatterError(ValueError):
    pass


def split_frontmatter(text: str):
    """Return (frontmatter_text, body_text, body_start_line)."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        raise FrontmatterError("SKILL.md must start with a '---' frontmatter delimiter")
    for index in range(1, len(lines)):
        if lines[index].rstrip() == "---":
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1 :]), index + 2
    raise FrontmatterError("frontmatter is not closed with '---'")


def _scalar(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        inner = raw[1:-1]
        if raw[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        else:
            inner = inner.replace("''", "'")
        return inner
    if raw[:1] in ("'", '"', "[", "{", "|", ">", "&", "*", "!", "%", "@", "`"):
        raise FrontmatterError("unsupported or ambiguous YAML scalar: %r (quote it)" % raw[:30])
    if re.search(r":\s", raw) or raw.endswith(":") or " #" in raw:
        raise FrontmatterError("plain scalar contains ': ' or ' #'; quote the value: %r" % raw[:60])
    return raw


def parse_frontmatter(text: str) -> dict:
    result: dict = {}
    current_map = None
    for number, line in enumerate(text.split("\n"), start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if "\t" in line[: indent + 1]:
            raise FrontmatterError("line %d: tabs are not allowed" % number)
        match = re.match(r"^(\s*)([A-Za-z0-9_.-]+):(?:\s+(.*))?$", line)
        if not match:
            raise FrontmatterError("line %d: cannot parse %r" % (number, line.strip()[:60]))
        key, value = match.group(2), match.group(3)
        if indent == 0:
            current_map = None
            if key in result:
                raise FrontmatterError("line %d: duplicate key %r" % (number, key))
            if value is None or value == "":
                result[key] = {}
                current_map = key
            else:
                result[key] = _scalar(value)
        else:
            if current_map is None:
                raise FrontmatterError("line %d: unexpected indentation" % number)
            if value is None or value == "":
                raise FrontmatterError("line %d: nested maps/lists are not supported in metadata" % number)
            if key in result[current_map]:
                raise FrontmatterError("line %d: duplicate metadata key %r" % (number, key))
            result[current_map][key] = _scalar(value)
    return result


def load_skill(skill_dir: Path) -> dict:
    path = skill_dir / "SKILL.md"
    text = path.read_text(encoding="utf-8")
    front, body, body_start = split_frontmatter(text)
    return {
        "dir": skill_dir,
        "path": path,
        "frontmatter": parse_frontmatter(front),
        "body": body,
        "body_start": body_start,
        "text": text,
    }


def discover_skill_dirs(skills_dir: Path = SKILLS_DIR):
    if not skills_dir.is_dir():
        return []
    return sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith("."))


def first_sentences(description: str) -> str:
    """The 'what it does' part of a description: everything before ' Use when'."""
    cut = description.find(" Use when")
    summary = description if cut == -1 else description[:cut]
    return summary.strip()


def iter_files(root: Path, skip=(".git", "node_modules", "__pycache__", ".venv", "dist")):
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in skip)
        for name in sorted(files):
            yield Path(current) / name
