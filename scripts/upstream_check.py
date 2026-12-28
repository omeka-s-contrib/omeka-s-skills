#!/usr/bin/env python3
"""Monitor upstream sources listed in docs/sources.json and report meaningful changes.

Commands
  check          Fetch the current state of every source, compare it with the reviewed
                 state, print a Markdown report (and optional JSON). Exit 0 always unless
                 --fail-on-change (exit 3 when something changed) or --fail-on-error (exit 2 when a source could not be checked) is given.
                 Report sections: changes, sources that could not be checked, reviews older than 120 days.
  mark-reviewed  Record the current upstream state as reviewed for the given source ids
                 (or --all). Run this only after a human has reviewed the upstream diff.
                 With --report FILE (the JSON written by check) it records the state of that
                 report instead of fetching it again: scripts/upstream_draft_pr.sh uses it to
                 prepare a draft pull request, which a human reviews before merging.
  render         Regenerate the generated table in docs/sources.md (--check to verify).

Design notes
  * No credentials or paid services are needed. GITHUB_TOKEN (optional) only raises GitHub
    API rate limits.
  * Nothing here edits skill instructions: it only produces a report and updates the
    "reviewed" bookkeeping after human review.
  * Detects: new releases/tags, content changes of tracked files (git blob SHAs), and
    content changes of tracked web pages (SHA-256 of the fetched bytes).
Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills_lib as lib  # noqa: E402

MANIFEST = lib.REPO_ROOT / "docs" / "sources.json"
LINE_WIDTH = 120  # biome.json formatter.lineWidth


def format_json(data, indent=2):
    """Serialise like the repository's Biome formatter, so a rewritten manifest passes `biome check`.

    Objects are always expanded (Biome keeps an object expanded when it already is); an array of
    scalars stays on one line when it fits within LINE_WIDTH, otherwise one item per line.
    """

    def scalar(value):
        return json.dumps(value, ensure_ascii=False)

    def render(value, level, prefix, suffix):
        pad = " " * (indent * level)
        if isinstance(value, dict):
            if not value:
                return [pad + prefix + "{}" + suffix]
            lines = [pad + prefix + "{"]
            items = list(value.items())
            for i, (key, item) in enumerate(items):
                lines += render(item, level + 1, scalar(key) + ": ", "," if i < len(items) - 1 else "")
            return lines + [pad + "}" + suffix]
        if isinstance(value, list):
            if not value:
                return [pad + prefix + "[]" + suffix]
            if not any(isinstance(item, (dict, list)) for item in value):
                flat = pad + prefix + "[" + ", ".join(scalar(item) for item in value) + "]" + suffix
                if len(flat) <= LINE_WIDTH:
                    return [flat]
            lines = [pad + prefix + "["]
            for i, item in enumerate(value):
                lines += render(item, level + 1, "", "," if i < len(value) - 1 else "")
            return lines + [pad + "]" + suffix]
        return [pad + prefix + scalar(value) + suffix]

    return "\n".join(render(data, 0, "", "")) + "\n"


SOURCES_MD = lib.REPO_ROOT / "docs" / "sources.md"
START, END = "<!-- sources:start -->", "<!-- sources:end -->"
API = "https://api.github.com"


class FetchError(Exception):
    pass


RETRIES = 3
STALE_DAYS = 120


def http_get(url, headers=None, binary=False, sleep=time.sleep):
    """GET with retries for transient failures (network errors, HTTP 429/5xx). Other 4xx fail at once."""
    request = urllib.request.Request(  # noqa: S310 - https URLs from the reviewed manifest
        url, headers=dict({"User-Agent": "omeka-s-skills-upstream-check"}, **(headers or {}))
    )
    last = None
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - https URLs from the reviewed manifest
                data = response.read()
                return data if binary else data.decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            last = FetchError("HTTP %s for %s" % (error.code, url))
            if error.code != 429 and error.code < 500:
                raise last from None
        except (urllib.error.URLError, OSError) as error:
            last = FetchError("%s for %s" % (error, url))
        if attempt < RETRIES - 1:
            sleep(2**attempt)
    raise last


def github_json(path):
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    return json.loads(http_get(API + path, headers))


class Observer:
    """Fetches the current upstream state. Replaceable in tests."""

    def github_release(self, repo):
        try:
            return github_json("/repos/%s/releases/latest" % repo)["tag_name"]
        except FetchError as error:
            if "HTTP 404" in str(error):
                return None
            raise

    def github_tag(self, repo):
        tags = github_json("/repos/%s/tags?per_page=1" % repo)
        return tags[0]["name"] if tags else None

    def github_head(self, repo, ref):
        return github_json("/repos/%s/commits/%s" % (repo, ref))["sha"]

    def github_blob(self, repo, ref, path):
        data = github_json("/repos/%s/contents/%s?ref=%s" % (repo, path, ref))
        if isinstance(data, list):
            raise FetchError("%s is a directory; track files, not directories" % path)
        return data["sha"]

    def web_hash(self, url):
        return hashlib.sha256(http_get(url, binary=True)).hexdigest()


def observe(source, observer):
    track = source["track"]
    state = {}
    repo = source.get("repo")
    if track.get("release"):
        state["release"] = observer.github_release(repo)
    if track.get("tag"):
        state["tag"] = observer.github_tag(repo)
    if track.get("head"):
        state["head"] = observer.github_head(repo, track["head"])
    if track.get("files"):
        ref = track.get("ref", "HEAD")
        state["files"] = {path: observer.github_blob(repo, ref, path) for path in track["files"]}
    if track.get("urls"):
        state["urls"] = {url: observer.web_hash(url) for url in track["urls"]}
    return state


def diff_state(source, current):
    """Return a list of human-readable change descriptions."""
    reviewed = source.get("reviewed") or {}
    changes = []
    for key in ("release", "tag", "head"):
        if key in current and current[key] != reviewed.get(key):
            changes.append("%s: %s -> %s" % (key, reviewed.get(key) or "(none)", current[key] or "(none)"))
    repo, ref = source.get("repo"), source["track"].get("ref", "HEAD")
    for group in ("files", "urls"):
        old, new = reviewed.get(group, {}), current.get(group, {})
        for item in sorted(set(old) | set(new)):
            if old.get(item) != new.get(item):
                text = "%s changed: %s" % (group[:-1], item)
                if group == "files" and repo:
                    text += " (history: https://github.com/%s/commits/%s/%s)" % (repo, ref, item)
                changes.append(text)
    return changes


def compare_url(source, current):
    repo, reviewed = source.get("repo"), source.get("reviewed") or {}
    if not repo:
        return None
    for key in ("release", "tag"):
        if current.get(key) and reviewed.get(key) and current[key] != reviewed[key]:
            return "https://github.com/%s/compare/%s...%s" % (repo, reviewed[key], current[key])
    return "https://github.com/%s/commits/%s" % (repo, source["track"].get("ref", "HEAD"))


def load_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def all_skill_names():
    return [d.name for d in lib.discover_skill_dirs()]


def expand_affects(affects, skills):
    out = []
    for item in affects:
        for name in skills if item == "*" else [item]:
            if name not in out:
                out.append(name)
    return out


def run_check(manifest, observer, skills):
    results = []
    for source in manifest["sources"]:
        entry = {"id": source["id"], "title": source["title"], "url": source["url"], "changes": [], "error": None}
        try:
            current = observe(source, observer)
            entry["current"] = current
            entry["changes"] = diff_state(source, current)
            entry["compare"] = compare_url(source, current) if entry["changes"] else None
        except FetchError as error:
            entry["error"] = str(error)
        entry["affects"] = expand_affects(source.get("affects", []), skills)
        entry["stale_days"] = review_age_days(source)
        entry["stale"] = entry["stale_days"] is None or entry["stale_days"] > STALE_DAYS
        results.append(entry)
    return results


def review_age_days(source, today=None):
    """Days since the recorded review, or None when there is no (valid) review date."""
    date = (source.get("reviewed") or {}).get("date")
    try:
        reviewed = datetime.date.fromisoformat(date)
    except (TypeError, ValueError):
        return None
    return ((today or datetime.date.today()) - reviewed).days


def needs_attention(results):
    """True when a human should look: upstream changes, sources that could not be checked, or stale reviews."""
    return any(r["changes"] or r["error"] or r.get("stale") for r in results)


def render_report(results):
    changed = [r for r in results if r["changes"]]
    errors = [r for r in results if r["error"]]
    lines = ["# Upstream change report", ""]
    lines.append(
        "Generated by `scripts/upstream_check.py`. %d of %d sources changed; %d could not be checked."
        % (len(changed), len(results), len(errors))
    )
    lines.append("")
    if changed:
        lines.append("## Changed sources")
        for r in changed:
            lines.append("")
            lines.append("### %s (`%s`)" % (r["title"], r["id"]))
            lines.append("- Source: %s" % r["url"])
            if r.get("compare"):
                lines.append("- Diff: %s" % r["compare"])
            lines.append(
                "- Affected skills: %s" % (", ".join("`%s`" % s for s in r["affects"]) or "none (repository docs only)")
            )
            for change in r["changes"]:
                lines.append("  - %s" % change)
    else:
        lines.append("No tracked upstream changes since the last review.")
    if errors:
        lines.extend(
            [
                "",
                "## Sources that could not be checked",
                "",
                "These are NOT confirmed unchanged: the check failed, so upstream may have changed. Re-run the workflow; if it keeps failing, check the URL or repository.",
            ]
        )
        for r in errors:
            lines.append("- `%s`: %s" % (r["id"], r["error"]))
    stale = [r for r in results if r.get("stale") and not r["error"]]
    if stale:
        lines.extend(["", "## Reviews older than %d days" % STALE_DAYS, ""])
        for r in stale:
            lines.append(
                "- `%s`: %s"
                % (
                    r["id"],
                    "no review date recorded"
                    if r["stale_days"] is None
                    else "last reviewed %d days ago" % r["stale_days"],
                )
            )
    lines.extend(
        [
            "",
            "## Next steps",
            "",
            "1. Read the upstream diffs linked above; check each affected skill against the new behaviour.",
            "2. Update the skills in a pull request (never push technical guidance straight to `main`). The workflow opens a draft one for this, in the `upstream-review` branch.",
            "3. Run `make check`.",
            "4. Record the review: the draft pull request already does. In any other one, run `python3 scripts/upstream_check.py mark-reviewed <id>` and commit `docs/sources.json`.",
        ]
    )
    return "\n".join(lines) + "\n"


def cmd_check(args):
    manifest = load_manifest()
    results = run_check(manifest, Observer(), all_skill_names())
    report = render_report(results)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
    else:
        sys.stdout.write(report)
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if args.fail_on_error and any(r["error"] for r in results):
        return 2
    if args.fail_on_change and any(r["changes"] for r in results):
        return 3
    return 0


def reported_states(results):
    """State of each source in a check report that needs a review and could be checked."""
    return {r["id"]: r["current"] for r in results if (r["changes"] or r.get("stale")) and not r["error"]}


def cmd_mark(args):
    manifest = load_manifest()
    ids = {s["id"] for s in manifest["sources"]}
    states = {}
    if args.report:
        if args.ids or args.all:
            print("--report cannot be combined with source ids or --all", file=sys.stderr)
            return 2
        states = reported_states(json.loads(Path(args.report).read_text(encoding="utf-8")))
        if not states:
            print("Nothing to record in %s" % args.report)
            return 0
    wanted = set(states) if args.report else ids if args.all else set(args.ids)
    unknown = wanted - ids
    if unknown or not wanted:
        print("unknown or missing source ids: %s" % ", ".join(sorted(unknown)) or "none given", file=sys.stderr)
        return 2
    observer = Observer()
    today = datetime.date.today().isoformat()
    for source in manifest["sources"]:
        if source["id"] in wanted:
            try:
                state = states.get(source["id"]) or observe(source, observer)
            except FetchError as error:
                print("cannot record %s: %s" % (source["id"], error), file=sys.stderr)
                return 2
            state["date"] = today
            source["reviewed"] = state
    MANIFEST.write_text(format_json(manifest), encoding="utf-8")
    print("Recorded reviewed state for: %s" % ", ".join(sorted(wanted)))
    return 0


def table(manifest):
    rows = ["| Source | Kind | Tracked | Reviewed | Affects |", "| --- | --- | --- | --- | --- |"]
    for s in manifest["sources"]:
        tracked = []
        t = s["track"]
        if t.get("release"):
            tracked.append("releases")
        if t.get("tag"):
            tracked.append("tags")
        if t.get("head"):
            tracked.append("`%s` head" % t["head"])
        if t.get("files"):
            tracked.append("%d file(s)" % len(t["files"]))
        if t.get("urls"):
            tracked.append("%d page(s)" % len(t["urls"]))
        r = s.get("reviewed") or {}
        reviewed = r.get("release") or r.get("tag") or (r.get("head") or "")[:7] or "-"
        affects = ", ".join("`%s`" % a for a in s.get("affects", []))
        rows.append(
            "| [%s](%s) | %s | %s | %s (%s) | %s |"
            % (s["title"], s["url"], s["kind"], ", ".join(tracked), reviewed, r.get("date", "never"), affects)
        )
    return "\n".join(rows)


def render_sources_md():
    text = SOURCES_MD.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise SystemExit("docs/sources.md is missing the %s / %s markers" % (START, END))
    head, rest = text.split(START, 1)
    _old, tail = rest.split(END, 1)
    return "%s%s\n\n%s\n\n%s%s" % (head, START, table(load_manifest()), END, tail)


def cmd_render(args):
    expected = render_sources_md()
    if args.check:
        if SOURCES_MD.read_text(encoding="utf-8") != expected:
            print("ERROR docs/sources.md is out of date: run 'make generate'")
            return 1
        print("docs/sources.md is up to date.")
        return 0
    SOURCES_MD.write_text(expected, encoding="utf-8")
    print("docs/sources.md updated.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("--output")
    check.add_argument("--json")
    check.add_argument("--fail-on-change", action="store_true", help="exit 3 when upstream changed")
    check.add_argument("--fail-on-error", action="store_true", help="exit 2 when any source could not be checked")
    check.set_defaults(func=cmd_check)
    mark = sub.add_parser("mark-reviewed")
    mark.add_argument("ids", nargs="*")
    mark.add_argument("--all", action="store_true")
    mark.add_argument("--report", help="record the states in this JSON report of check, without fetching them")
    mark.set_defaults(func=cmd_mark)
    render = sub.add_parser("render")
    render.add_argument("--check", action="store_true")
    render.set_defaults(func=cmd_render)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
