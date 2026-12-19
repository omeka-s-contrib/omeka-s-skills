#!/usr/bin/env python3
"""Validate every skill and repository consistency rules. Standard library only.

Usage: validate_skills.py [--skills-dir DIR] [--no-readme-check] [--quiet]

Checks (see CONTRIBUTING.md): frontmatter and Agent Skills limits, name/directory match,
unique names, version consistency with VERSION, size limits, relative links and referenced
files, no cross-skill file links, script syntax and executable bits, PHP syntax of every ```php
block in skill Markdown (when php is installed), unsafe execution
patterns, accidental secrets, markdown hygiene, README catalog freshness, and the upstream
sources manifest. Structural validation does not prove technical accuracy.
Exit code 0 when clean, 1 when errors were found.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME, MAX_DESC, MAX_COMPAT = 64, 1024, 500
MAX_LINES, MAX_TOKENS = 500, 5000

SECRET_PATTERNS = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{30,}\b")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("Anthropic/OpenAI style key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{32,}\b")),
    ("hex API credential in URL", re.compile(r"key_credential=[0-9a-fA-F]{24,}")),
]
UNSAFE_PATTERNS = [
    ("pipe from network into a shell", re.compile(r"(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b")),
    ("recursive delete of root or home", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(?:/|~|\$HOME)(?:\s|$)")),
    ("world-writable chmod", re.compile(r"chmod\s+(?:-R\s+)?0?777\b")),
]
CODE_UNSAFE = [
    ("os.system", re.compile(r"\bos\.system\(")),
    ("shell=True", re.compile(r"shell\s*=\s*True")),
    ("eval/exec", re.compile(r"(?<![\w.])(?:eval|exec)\(")),
]
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"^(\s*)(```|~~~)")
SCRIPT_EXT = {".py", ".sh", ".mjs", ".js", ".php"}
TEXT_EXT = {
    ".md",
    ".py",
    ".sh",
    ".json",
    ".jsonc",
    ".yml",
    ".yaml",
    ".php",
    ".ini",
    ".txt",
    ".mjs",
    ".js",
    ".toml",
    ".cfg",
    ".xml",
    ".html",
    "",
}


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, where, message):
        self.errors.append("%s: %s" % (where, message))

    def warn(self, where, message):
        self.warnings.append("%s: %s" % (where, message))


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(lib.REPO_ROOT))
    except ValueError:
        return str(path)


def strip_code(body: str) -> str:
    """Remove fenced code blocks so link checks ignore examples."""
    out, fence = [], None
    for line in body.split("\n"):
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(2)
            if fence is None:
                fence = marker
            elif fence == marker:
                fence = None
            continue
        if fence is None:
            out.append(line)
    return "\n".join(out)


def check_markdown(path: Path, text: str, report: Report):
    fence = None
    fence_line = 0
    h1 = 0
    for number, line in enumerate(text.split("\n"), start=1):
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(2)
            if fence is None:
                fence, fence_line = marker, number
            elif fence == marker:
                fence = None
            continue
        if fence is None and re.match(r"^# \S", line):
            h1 += 1
        if "\t" in line and fence is None:
            report.error("%s:%d" % (rel(path), number), "tab character in markdown")
        if line.rstrip() != line and fence is None and not line.endswith("  "):
            report.error("%s:%d" % (rel(path), number), "trailing whitespace")
    if fence is not None:
        report.error("%s:%d" % (rel(path), fence_line), "unclosed code fence")
    if path.name == "SKILL.md" and h1 != 1:
        report.error(rel(path), "expected exactly one H1 heading in the body (found %d)" % h1)
    if "](" in text and re.search(r"\[[^\]]*\]\(\s*\)", strip_code(text)):
        report.error(rel(path), "empty link target")


def check_links(skill_dir: Path, path: Path, body: str, report: Report):
    for target in LINK_RE.findall(strip_code(body)):
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
            continue
        clean = target.split("#", 1)[0].split("?", 1)[0]
        if not clean:
            continue
        resolved = (path.parent / clean).resolve()
        try:
            resolved.relative_to(skill_dir.resolve())
        except ValueError:
            report.error(
                rel(path), "link %r leaves the skill directory (skills must be independently installable)" % target
            )
            continue
        if not resolved.exists():
            report.error(rel(path), "broken relative link %r" % target)
    # backticked relative file references such as `scripts/foo.py` or `references/x.md`
    for ref in re.findall(r"`((?:scripts|references|assets)/[A-Za-z0-9_./-]+)`", strip_code(body)):
        if not (skill_dir / ref).exists():
            report.error(rel(path), "referenced file %r does not exist" % ref)


def check_script(path: Path, report: Report):
    where = rel(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix
    if suffix == ".py":
        try:
            compile(text, str(path), "exec")
        except SyntaxError as error:
            report.error(where, "Python syntax error: %s (line %s)" % (error.msg, error.lineno))
        for label, pattern in CODE_UNSAFE:
            if pattern.search(text):
                report.error(where, "unsafe construct in script: %s" % label)
        if not re.match(r'^(#!.*\n)?(#.*\n)*\s*(?:"""|\'\'\')', text):
            report.warn(where, "script has no module docstring documenting usage")
    elif suffix == ".sh" and shutil.which("bash"):
        result = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
        if result.returncode:
            report.error(where, "bash syntax error: %s" % result.stderr.strip())
    elif suffix in (".mjs", ".js") and shutil.which("node"):
        result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
        if result.returncode:
            report.error(where, "node syntax error: %s" % result.stderr.strip()[:200])
    elif suffix == ".php" and shutil.which("php"):
        result = subprocess.run(["php", "-l", str(path)], capture_output=True, text=True)
        if result.returncode:
            report.error(where, "php syntax error: %s" % (result.stdout + result.stderr).strip()[:200])
    if text.startswith("#!") and suffix in (".py", ".sh") and not path.stat().st_mode & 0o111:
        report.error(where, "has a shebang but is not executable (chmod +x)")


PHP_BLOCK = re.compile(r"^```php\n(.*?)^```", re.M | re.S)


def check_php_blocks(path: Path, text: str, report: Report):
    """Every ```php example must be complete, valid PHP (a missing <?php is added)."""
    if not shutil.which("php"):
        return
    for number, match in enumerate(PHP_BLOCK.finditer(text), 1):
        code = match.group(1)
        source = code if code.lstrip().startswith("<?php") else "<?php\n" + code
        result = subprocess.run(["php", "-l"], input=source, capture_output=True, text=True)
        if result.returncode:
            detail = (result.stdout + result.stderr).strip().splitlines()
            report.error(rel(path), "```php block %d is not valid PHP: %s" % (number, (detail or ["?"])[0][:160]))


def scan_text_files(root: Path, report: Report):
    for path in lib.iter_files(root):
        if path.suffix not in TEXT_EXT or ".git" in path.parts:
            continue
        if "tests" in path.parts and "fixtures" in path.parts:
            continue  # fixtures intentionally contain bad examples
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.split("\n"), start=1):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    report.error("%s:%d" % (rel(path), number), "possible secret (%s)" % label)
            if path.suffix in (".md", ".sh", ".yml", ".yaml") and path.name != "validate_skills.py":
                for label, pattern in UNSAFE_PATTERNS:
                    if pattern.search(line):
                        report.error(
                            "%s:%d" % (rel(path), number), "unsafe or undocumented execution pattern: %s" % label
                        )


def validate_skill(skill_dir: Path, version: str, report: Report, names: dict):
    where = rel(skill_dir / "SKILL.md")
    if not (skill_dir / "SKILL.md").is_file():
        report.error(rel(skill_dir), "missing SKILL.md")
        return
    try:
        skill = lib.load_skill(skill_dir)
    except (lib.FrontmatterError, UnicodeDecodeError) as error:
        report.error(where, "frontmatter: %s" % error)
        return
    front = skill["frontmatter"]
    for key in front:
        if key not in lib.ALLOWED_FIELDS:
            report.error(where, "unsupported frontmatter field %r" % key)
    name = front.get("name", "")
    if not name:
        report.error(where, "missing required field 'name'")
    else:
        if len(name) > MAX_NAME:
            report.error(where, "name longer than %d characters" % MAX_NAME)
        if not NAME_RE.match(name):
            report.error(where, "name %r must be lowercase letters, digits and single hyphens" % name)
        if name != skill_dir.name:
            report.error(where, "name %r does not match directory %r" % (name, skill_dir.name))
        if name in names:
            report.error(where, "duplicate skill name %r (also in %s)" % (name, names[name]))
        names[name] = rel(skill_dir)
    description = front.get("description", "")
    if not description:
        report.error(where, "missing required field 'description'")
    else:
        if len(description) > MAX_DESC:
            report.error(where, "description is %d characters (max %d)" % (len(description), MAX_DESC))
        if "Use when" not in description and "use when" not in description:
            report.error(where, "description should say when to activate the skill ('Use when ...')")
        if "<" in description or ">" in description:
            report.error(where, "description must not contain angle brackets")
    if front.get("license") is None:
        report.error(where, "missing 'license'")
    compat = front.get("compatibility")
    if compat is not None and not (1 <= len(compat) <= MAX_COMPAT):
        report.error(where, "compatibility must be 1-%d characters" % MAX_COMPAT)
    metadata = front.get("metadata", {})
    if not isinstance(metadata, dict):
        report.error(where, "metadata must be a map of strings")
        metadata = {}
    if metadata.get("version") != version:
        report.error(where, "metadata.version %r does not match VERSION %r" % (metadata.get("version"), version))
    if metadata.get("author") in (None, ""):
        report.error(where, "metadata.author is required by this repository")
    lines = skill["text"].count("\n") + 1
    if lines > MAX_LINES:
        report.error(where, "SKILL.md has %d lines (max %d)" % (lines, MAX_LINES))
    tokens = len(skill["text"]) // 4
    if tokens > MAX_TOKENS:
        report.error(where, "SKILL.md is about %d tokens (max %d; heuristic chars/4)" % (tokens, MAX_TOKENS))
    check_markdown(skill["path"], skill["text"], report)
    check_links(skill_dir, skill["path"], skill["body"], report)
    check_php_blocks(skill["path"], skill["text"], report)
    for path in lib.iter_files(skill_dir):
        if path.suffix == ".md" and path != skill["path"]:
            text = path.read_text(encoding="utf-8")
            check_markdown(path, text, report)
            check_links(skill_dir, path, text, report)
            check_php_blocks(path, text, report)
        if path.suffix in SCRIPT_EXT:
            check_script(path, report)
    for sub in ("scripts", "references", "assets"):
        directory = skill_dir / sub
        if directory.exists() and not any(p.is_file() for p in directory.rglob("*")):
            report.error(rel(directory), "optional directory exists but is empty")
    other = [n for n in (p.name for p in lib.discover_skill_dirs(skill_dir.parent)) if n != skill_dir.name]
    for path in [skill["path"]] + [p for p in lib.iter_files(skill_dir) if p.suffix == ".md"]:
        for target in LINK_RE.findall(path.read_text(encoding="utf-8")):
            if any(("/" + o + "/") in target or target.startswith(o + "/") for o in other):
                report.error(rel(path), "links into another skill (%r); skills must not depend on each other" % target)


def check_doc_links(root: Path, report: Report):
    """Relative links in the repository's own Markdown (README, docs/, test READMEs) must resolve."""
    files = sorted(root.glob("*.md")) + sorted(root.glob("docs/**/*.md")) + sorted(root.glob("tests/**/README.md"))
    for path in files:
        for target in LINK_RE.findall(strip_code(path.read_text(encoding="utf-8"))):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if clean and not (path.parent / clean).exists():
                report.error(str(path.relative_to(root)), "broken relative link %r" % target)


def validate_sources(skill_names, report: Report):
    path = lib.REPO_ROOT / "docs" / "sources.json"
    if not path.is_file():
        report.error("docs/sources.json", "missing upstream source manifest")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        report.error("docs/sources.json", "invalid JSON: %s" % error)
        return
    seen_ids = set()
    covered = set()
    for source in data.get("sources", []):
        sid = source.get("id", "?")
        if sid in seen_ids:
            report.error("docs/sources.json", "duplicate source id %r" % sid)
        seen_ids.add(sid)
        for field in ("id", "title", "kind", "url", "affects", "track"):
            if field not in source:
                report.error("docs/sources.json", "source %r lacks %r" % (sid, field))
        for skill in source.get("affects", []):
            if skill in ("*", "repo"):
                covered.update(skill_names if skill == "*" else ())
                continue
            if skill not in skill_names:
                report.error("docs/sources.json", "source %r affects unknown skill %r" % (sid, skill))
            covered.add(skill)
        if not source.get("reviewed"):
            report.error(
                "docs/sources.json", "source %r has no reviewed state (run upstream_check.py mark-reviewed)" % sid
            )
    check_vendored_schema(data, report)
    for name in skill_names:
        if name not in covered:
            report.warn("docs/sources.json", "skill %r is not linked to any upstream source" % name)


def git_blob_sha(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 - git blob id, not a security use


def check_licenses(report: Report):
    """Every skill ships the complete MIT notice (it is copied alone by installers); vendored files keep upstream attribution."""
    root_license = (lib.REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    for skill_dir in lib.discover_skill_dirs():
        copy = skill_dir / "LICENSE.txt"
        if not copy.is_file():
            report.error(rel(skill_dir), "missing LICENSE.txt (copy of the repository LICENSE)")
        elif copy.read_text(encoding="utf-8") != root_license:
            report.error(rel(copy), "differs from the repository LICENSE; copy it again")
    notice = lib.SKILLS_DIR / "omeka-s-blueprints" / "THIRD_PARTY_NOTICES.txt"
    upstream = lib.SKILLS_DIR / "omeka-s-blueprints" / "assets" / "schema" / "LICENSE-omeka-s-blueprints.txt"
    if (lib.SKILLS_DIR / "omeka-s-blueprints" / "assets" / "schema" / "blueprint-schema.json").is_file():
        for needed in (notice, upstream):
            if not needed.is_file():
                report.error(rel(needed), "vendored schema requires upstream attribution file")


def check_vendored_schema(manifest, report: Report):
    """The vendored Blueprint schema must equal the upstream file recorded as reviewed."""
    vendored = lib.SKILLS_DIR / "omeka-s-blueprints" / "assets" / "schema" / "blueprint-schema.json"
    if not vendored.is_file():
        return
    for source in manifest.get("sources", []):
        if source.get("id") == "omeka-s-blueprints":
            reviewed = (source.get("reviewed") or {}).get("files", {}).get("assets/schema/blueprint-schema.json")
            if reviewed and reviewed != git_blob_sha(vendored):
                report.error(
                    rel(vendored),
                    "vendored schema differs from the reviewed upstream blob %s; refresh it and re-run mark-reviewed"
                    % reviewed[:10],
                )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--skills-dir", default=str(lib.SKILLS_DIR))
    parser.add_argument("--no-readme-check", action="store_true")
    parser.add_argument("--no-repo-checks", action="store_true", help="only validate the skills in --skills-dir")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    report = Report()
    skills_dir = Path(args.skills_dir)
    version_file = lib.REPO_ROOT / "VERSION"
    version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else None
    if version is None or not re.match(r"^\d+\.\d+\.\d+$", version):
        report.error("VERSION", "missing or not a semantic version X.Y.Z")
        version = version or ""

    dirs = lib.discover_skill_dirs(skills_dir)
    if not dirs:
        report.error(rel(skills_dir), "no skills found")
    names = {}
    for skill_dir in dirs:
        validate_skill(skill_dir, version, report, names)

    if not args.no_repo_checks:
        scan_text_files(lib.REPO_ROOT, report)
        validate_sources(set(names), report)
        check_doc_links(lib.REPO_ROOT, report)
        check_licenses(report)
        if not args.no_readme_check:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import generate_readme  # noqa: WPS433

            try:
                problem = generate_readme.check()
            except lib.FrontmatterError as error:
                problem = "cannot generate the catalog because a SKILL.md frontmatter is invalid: %s" % error
            if problem:
                report.error("README.md", problem)
        changelog = lib.REPO_ROOT / "CHANGELOG.md"
        if changelog.is_file() and ("## [%s]" % version) not in changelog.read_text(encoding="utf-8"):
            report.error("CHANGELOG.md", "no entry for version %s" % version)

    for warning in report.warnings:
        print("WARNING " + warning)
    for error in report.errors:
        print("ERROR   " + error)
    if not args.quiet:
        print(
            "Checked %d skill(s): %d error(s), %d warning(s)." % (len(dirs), len(report.errors), len(report.warnings))
        )
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
