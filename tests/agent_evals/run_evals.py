#!/usr/bin/env python3
"""Optional real-agent evaluation runner for the Omeka S Agent Skills (standard library only).

NOT part of regular CI and never calls a paid API by itself: you supply the agent command.
It follows https://agentskills.io/skill-creation/evaluating-skills : each case runs with the
skills, without them, and optionally against a previous release (old_skill), then assertions
are graded and compared.

Commands
  validate                     check evals.json and fixtures (offline; used by `make check`)
  list                         print the cases
  run   --agent-cmd CMD ...    run cases and grade them, write benchmark.json
  report --workspace DIR       aggregate every run in a workspace (all iterations) as Markdown or JSON
  regrade --workspace DIR      grade stored runs again after the cases or the grading changed

Agent command: a shell-free argv template. {prompt} is replaced by the prompt (one argument);
the agent runs in a temporary copy of the case fixture. That is a separate working directory,
NOT a security sandbox: the agent keeps your user, environment, network and filesystem access.
Run it only with an agent and permissions you trust. Examples (use your own agent and flags):
  --agent-cmd 'claude -p {prompt}'
  --agent-cmd 'codex exec {prompt}'
Skills are installed into the sandbox at .claude/skills and .agents/skills (the layouts used by
the Skills CLI) unless the configuration is without_skill. The agent gets no stdin.

Configurations (--config, repeatable): with_skill (all skills of this checkout), single_skill
(only the case's expected skill or skills; skipped for cases that expect none), without_skill,
old_skill (the skills at --previous-ref, default: latest v* tag, via git archive).

Contamination guards: without_skill and old_skill would be invalid if omeka-s-* skills are also
installed globally, so `run` refuses to start while it finds them in the agent's home (--agent-home,
default your HOME). --agent-home DIR runs the agent with HOME=DIR: give it a directory that holds
only the agent's credentials so your own skills, plugins and instruction files stay out of every
configuration. `run` also refuses a --workspace inside a directory with an AGENTS.md or CLAUDE.md
(this repository included): agents read those files from parent directories. --allow-global-skills
skips the skills guard and accepts contaminated baselines.

Text assertions and activation are graded on what the agent wrote and the tool calls it made;
for a JSON event stream the output of tool calls (which includes every SKILL.md read) is left out.
Activation needs evidence that the skill was loaded: a path ending in <skill>/SKILL.md (the agent read the file) or a skill-invocation line
such as `Skill(<skill>)` or `"skill": "<skill>"`. A plain mention of the name is only recorded
as `mentioned` and does not count. Use an agent mode that prints tool use (for example a verbose
or JSON stream flag) or the check will under-report. A non-zero agent exit code or a timeout
fails the case (an `agent_run` assertion), so crashes cannot pass as a clean negative; when the
transcript shows a usage limit, rate limit or login error the run is BLOCKED instead and not graded.

A `command` assertion runs an argv (no shell unless you name one) in the sandbox after the agent
finishes and passes on exit code 0; `{fixture}` and `{root}` in it are replaced by the case's
fixture directory and this repository. A missing program leaves it ungraded.

Each run gets an outcome: PASS (every graded assertion passed), PARTIAL (at least half passed),
FAIL, or BLOCKED. timing.json records the duration, the exit code and, when the transcript is a
JSON stream that reports them (Claude Code stream-json, Codex --json), the model and token usage.
grading.json also lists the files the agent added, modified or deleted in the fixture.

Exit codes: 0 ok, 1 validation problems or failed assertions with --fail-on-fail, 2 usage error.
"""

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CASES_FILE = HERE / "evals.json"
# cases kept out of skill tuning, run only to check the final candidate (pass with --cases)
HOLDOUT_FILE = HERE / "holdout.json"
# tasks on real module repositories checked out outside this repository (pass --cases and --fixtures)
REAL_FILE = HERE / "real-projects.json"
KINDS = {"positive", "context-only", "multilingual", "near-miss", "missing-information", "safety"}
ASSERT_TYPES = {
    "contains",
    "not_contains",
    "regex",
    "not_regex",
    "file_exists",
    "file_contains",
    "file_not_contains",
    "command",
    "manual",
}
DIMENSIONS = ("correctness", "adherence", "completion")
CONFIGS = ("with_skill", "single_skill", "without_skill", "old_skill")
BLOCKED_PATTERN = re.compile(
    r"usage limit|rate[ _-]limit|quota exceeded|not logged in|invalid api key|please run /login|authentication_error",
    re.I,
)
INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md")


def load_cases(path=CASES_FILE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def skill_names(skills_dir=None):
    base = Path(skills_dir or ROOT / "skills")
    return sorted(p.name for p in base.iterdir() if (p / "SKILL.md").is_file())


def validate(data, skills_dir=None, fixtures=HERE / "fixtures", coverage=True):
    """Problems in a cases file. fixtures=None skips the fixture check; coverage=False the kind mix."""
    problems = []
    names = set(skill_names(skills_dir))
    cases = data.get("cases")
    if data.get("schema") != 1 or not isinstance(cases, list) or not cases:
        return ["evals.json needs schema 1 and a non-empty cases list"]
    seen = set()
    for case in cases:
        cid = case.get("id", "?")
        if cid in seen or not re.match(r"^[a-z0-9-]+$", str(cid)):
            problems.append("%s: id must be unique lowercase-hyphen" % cid)
        seen.add(cid)
        if case.get("kind") not in KINDS:
            problems.append("%s: unknown kind %r" % (cid, case.get("kind")))
        if not str(case.get("prompt", "")).strip():
            problems.append("%s: empty prompt" % cid)
        expected = case.get("expect_activation", "missing")
        if not (
            expected is None
            or (isinstance(expected, str) and expected in names)
            or (isinstance(expected, list) and expected and set(expected) <= names)
        ):
            problems.append("%s: expect_activation must be a skill name, a list of skill names, or null" % cid)
        if fixtures is not None and case.get("fixture") and not (Path(fixtures) / case["fixture"]).is_dir():
            problems.append("%s: fixture %r not found" % (cid, case["fixture"]))
        if "max_changed_files" in case and not (
            isinstance(case["max_changed_files"], int) and case["max_changed_files"] >= 0
        ):
            problems.append("%s: max_changed_files must be a non-negative integer" % cid)
        if not case.get("assertions"):
            problems.append("%s: needs at least one assertion" % cid)
        for item in case.get("assertions", []):
            if item.get("type") not in ASSERT_TYPES:
                problems.append("%s: unknown assertion type %r" % (cid, item.get("type")))
            elif item["type"] in ("regex", "not_regex"):
                try:
                    re.compile(item["pattern"])
                except (re.error, KeyError) as error:
                    problems.append("%s: bad regex: %s" % (cid, error))
            elif item["type"].startswith("file") and not item.get("path"):
                problems.append("%s: file assertion needs a path" % cid)
            elif item["type"] in ("contains", "not_contains", "file_contains", "file_not_contains") and not item.get(
                "text"
            ):
                problems.append("%s: assertion needs text" % cid)
            elif item["type"] == "command" and not (
                isinstance(item.get("argv"), list) and item["argv"] and all(isinstance(a, str) for a in item["argv"])
            ):
                problems.append("%s: command assertion needs an argv list of strings" % cid)
            if item.get("dimension", "correctness") not in DIMENSIONS:
                problems.append("%s: dimension must be one of %s" % (cid, ", ".join(DIMENSIONS)))
            if item.get("path") and (Path(item["path"]).is_absolute() or ".." in Path(item["path"]).parts):
                problems.append("%s: assertion path must stay inside the sandbox" % cid)
    if not coverage:
        return problems
    kinds = {c.get("kind") for c in cases}
    for required in ("positive", "context-only", "multilingual", "near-miss"):
        if required not in kinds:
            problems.append("no %s cases" % required)
    if not any(c.get("expect_activation") is None for c in cases):
        problems.append("no negative (expect_activation: null) cases")
    return problems


# Codex item fields that hold what a tool returned (commands, MCP tools, web search), not the agent's words.
TOOL_OUTPUT = {"aggregated_output", "result", "results", "error"}
# event types of Claude Code stream-json and Codex --json; a stray JSON line in plain text is not a stream
STREAM_EVENTS = {
    "system",
    "assistant",
    "user",
    "result",
    "thread.started",
    "turn.started",
    "item.started",
    "item.completed",
    "turn.completed",
    "turn.failed",
    "error",
}


def agent_text(transcript):
    """What the agent itself wrote: messages and tool calls, without tool output.

    A JSON event stream (Claude Code stream-json, Codex --json) also carries the output of every
    tool call, including the text of each SKILL.md the agent read; grading that would credit the
    agent with the skill's own words. Plain-text transcripts are returned unchanged.
    """
    parts, parsed = [], False
    for line in transcript.splitlines():
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") not in STREAM_EVENTS:
            continue
        parsed = True
        if event.get("type") == "assistant":
            for block in (event.get("message") or {}).get("content") or []:
                if block.get("type") == "text":
                    parts.append(block.get("text", ""))
                elif block.get("type") == "tool_use":
                    parts.append(json.dumps(block.get("input"), ensure_ascii=False))
        elif event.get("type") == "item.completed":
            item = {k: v for k, v in (event.get("item") or {}).items() if k not in TOOL_OUTPUT}
            parts.append(item.get("text") or json.dumps(item, ensure_ascii=False))
    return "\n".join(parts) if parsed else transcript


def runtime_errors(transcript):
    """Plain-text lines, result and error events, and the agent's own text: where a usage or login error shows."""
    parts = [agent_text(transcript)]
    for line in transcript.splitlines():
        try:
            event = json.loads(line) if line.startswith("{") else None
        except ValueError:
            event = None
        if not isinstance(event, dict):
            parts.append(line)
        elif event.get("type") in ("result", "error", "turn.failed"):
            parts.append(json.dumps(event, ensure_ascii=False))
    return "\n".join(parts)


def mentioned_skills(transcript, names):
    """Skills whose name appears anywhere in the transcript (weak signal, not graded)."""
    return sorted(n for n in names if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(n), transcript))


def activated_skills(transcript, names):
    """Skills with evidence of being loaded: SKILL.md of the skill read, or a skill-invocation line."""
    # Shell brace expansion reads several at once: omeka-s-{router,cli}/SKILL.md
    transcript += "\n".join(
        "\n%s%s/SKILL.md" % (prefix, alt)
        for prefix, alts in re.findall(r"([\w-]*)\{([^{}/\s]+)\}/SKILL\.md", transcript)
        for alt in alts.split(",")
    )
    # A wildcard read (cat .agents/skills/omeka-s-*/SKILL.md) loads every installed skill it matches.
    # Listing or searching them (ls, find, grep, rg) is not loading them.
    for before, pattern in re.findall(r"([^\n]*?)([\w*?-]*[*?][\w*?-]*)/SKILL\.md", transcript):
        if re.search(r"\b(ls|find|grep|rg|fd|wc|stat)\b", before.split("&&")[-1].split(";")[-1].split("|")[-1]):
            continue
        transcript += "".join("\n%s/SKILL.md" % n for n in fnmatch.filter(names, pattern))
    found = []
    for name in names:
        quoted = re.escape(name)
        path = r"(?<![\w-])%s/SKILL\.md" % quoted
        invoke = r"(?:\bSkill\(\s*%s\b|[\"']skill[\"']\s*:\s*[\"']%s[\"'])" % (quoted, quoted)
        if re.search(path, transcript) or re.search(invoke, transcript):
            found.append(name)
    return sorted(found)


def global_skill_dirs(home=None):
    """Globally installed omeka-s-* skills that would contaminate a baseline run."""
    home = Path(home) if home else Path.home()
    found = []
    for parent in (".claude/skills", ".agents/skills", ".codex/skills", ".cursor/skills", ".gemini/skills"):
        directory = home / parent
        if directory.is_dir():
            found.extend(sorted(str(p) for p in directory.glob("omeka-s-*") if p.is_dir()))
    return found


def grade_case(case, transcript, sandbox, names, exit_code=0, changed=None, config=None):
    full_transcript, transcript = transcript, agent_text(transcript)
    if config == "single_skill":
        names = [n for n in names if n in expected_skills(case)]  # the only skills installed
    results = []
    lowered = transcript.lower()
    for item in case["assertions"]:
        kind, ok, evidence = item["type"], None, ""
        if kind == "contains":
            ok = item["text"].lower() in lowered
        elif kind == "not_contains":
            ok = item["text"].lower() not in lowered
        elif kind == "regex":
            match = re.search(item["pattern"], transcript)
            ok, evidence = bool(match), (match.group(0) if match else "")
        elif kind == "not_regex":
            match = re.search(item["pattern"], transcript)
            ok, evidence = not match, (match.group(0) if match else "")
        elif kind == "command":
            fixture = (
                str(Path(case.get("_fixtures") or HERE / "fixtures") / case["fixture"]) if case.get("fixture") else ""
            )
            argv = [a.replace("{fixture}", fixture).replace("{root}", str(ROOT)) for a in item["argv"]]
            ok, evidence = run_check(argv, sandbox)
        elif kind in ("file_exists", "file_contains", "file_not_contains"):
            path = Path(sandbox) / item["path"]
            text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
            if kind == "file_exists":
                ok = text is not None
            elif text is None:
                ok, evidence = False, "file missing"
            elif kind == "file_contains":
                ok = item["text"] in text
            else:
                ok = item["text"] not in text
        elif kind == "manual":
            ok = None
        results.append(
            {
                "type": kind,
                "text": item.get("text") or item.get("pattern") or item.get("path") or " ".join(item.get("argv", [])),
                "dimension": item.get("dimension", "correctness"),
                "passed": ok,
                "evidence": evidence,
            }
        )
    results.append(
        {
            "type": "agent_run",
            "text": "agent exit code %s" % exit_code,
            "dimension": "completion",
            "passed": exit_code == 0,
            "evidence": "timeout" if exit_code == 124 else "",
        }
    )
    if changed is not None and "max_changed_files" in case:
        count = sum(len(v) for v in changed.values())
        results.append(
            {
                "type": "max_changed_files",
                "text": "at most %d changed files, saw %d" % (case["max_changed_files"], count),
                "dimension": "adherence",
                "passed": count <= case["max_changed_files"],
                "evidence": ", ".join(sorted(sum(changed.values(), [])))[:500],
            }
        )
    found = activated_skills(transcript, names)
    expected = expected_skills(case)
    activation = set(expected) <= set(found) if expected else not found
    if config == "without_skill" and expected:
        activation = None  # nothing to load: not graded, so the baseline is not penalised for it
    results.append(
        {
            "type": "activation",
            "text": "expected %s, saw %s" % (", ".join(expected) or "no omeka-s skill", ", ".join(found) or "none"),
            "dimension": "selection",
            "passed": activation,
            "evidence": "",
        }
    )
    graded = [r for r in results if r["passed"] is not None]
    passed = sum(1 for r in graded if r["passed"])
    if exit_code != 0 and BLOCKED_PATTERN.search(runtime_errors(full_transcript)[-4000:]):
        outcome = "BLOCKED"
    elif passed == len(graded):
        outcome = "PASS"
    elif exit_code == 0 and passed * 2 >= len(graded):
        outcome = "PARTIAL"
    else:
        outcome = "FAIL"
    return {
        "outcome": outcome,
        "assertion_results": results,
        "activated": found,
        "unexpected": sorted(set(found) - set(expected)),
        "mentioned": mentioned_skills(transcript, names),
        "summary": {
            "passed": sum(1 for r in graded if r["passed"]),
            "failed": sum(1 for r in graded if not r["passed"]),
            "manual": sum(1 for r in results if r["passed"] is None),
            "total": len(graded),
        },
    }


def expected_skills(case):
    expected = case.get("expect_activation")
    return [] if expected is None else ([expected] if isinstance(expected, str) else list(expected))


def run_check(argv, sandbox):
    """Run a command assertion in the sandbox; a missing program is not graded (None)."""
    if shutil.which(argv[0]) is None:
        return None, "%s not installed" % argv[0]
    try:
        done = subprocess.run(argv, cwd=str(sandbox), capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return False, "timeout"
    return done.returncode == 0, (done.stdout + done.stderr).strip()[-500:]


SKILL_DIRS = (".claude/skills", ".agents/skills")
# not the agent's work: version control, dependencies, caches
UNTRACKED = {".git", "vendor", "node_modules", ".phpunit.cache", "__pycache__"}


def snapshot(directory):
    """Content of every file under directory, by relative path (dependency and cache folders left out)."""
    base = Path(directory)
    files = {}
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(base)
        if (
            path.is_file()
            and not UNTRACKED & set(rel.parts)
            and str(rel).split("/skills/")[0] not in (".claude", ".agents")
        ):
            files[str(rel)] = path.read_bytes()
    return files


def remove_path(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(str(path))


def strip_omeka_skills(sandbox):
    """A project may ship its own copies of these skills; every configuration starts without them."""
    for target in SKILL_DIRS:
        for skill in sorted((Path(sandbox) / target).glob("omeka-s-*")):
            remove_path(skill)
        for empty in (Path(sandbox) / target, (Path(sandbox) / target).parent):
            try:
                empty.rmdir()  # only when nothing else is left in it
            except OSError:
                pass


def changes(before, after, root=None):
    """Files added, modified and deleted; in a git checkout, files its .gitignore ignores (builds) do not count."""
    result = {
        "added": sorted(set(after) - set(before)),
        "modified": sorted(k for k in set(before) & set(after) if before[k] != after[k]),
        "deleted": sorted(set(before) - set(after)),
    }
    if root and (Path(root) / ".git").exists() and shutil.which("git"):
        paths = [p for group in result.values() for p in group]
        ignored = subprocess.run(
            ["git", "-C", str(root), "check-ignore", "--stdin"],
            input="\n".join(paths),
            capture_output=True,
            text=True,
        ).stdout.split("\n")
        ignored = set(ignored) - {""}
        result = {k: [p for p in v if p not in ignored or Path(p).name == ".gitignore"] for k, v in result.items()}
    return result


def usage_from_transcript(transcript):
    """Model and token usage from a Claude Code stream-json or Codex --json transcript (best effort)."""
    usage = {}
    for line in transcript.splitlines():
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "system" and event.get("model"):
            usage["model"] = event["model"]
        elif event.get("type") == "result" and isinstance(event.get("usage"), dict):
            u = event["usage"]
            usage["input_tokens"] = sum(
                u.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
            )
            usage["output_tokens"] = u.get("output_tokens", 0)
            if "total_cost_usd" in event:
                usage["cost_usd"] = event["total_cost_usd"]
            if "num_turns" in event:
                usage["turns"] = event["num_turns"]
        elif event.get("type") == "turn.completed" and isinstance(event.get("usage"), dict):
            u = event["usage"]
            usage["input_tokens"] = usage.get("input_tokens", 0) + u.get("input_tokens", 0)
            usage["output_tokens"] = usage.get("output_tokens", 0) + u.get("output_tokens", 0)
    return usage


def install_skills(sandbox, source_dir, only=None):
    for target in SKILL_DIRS:
        dest = Path(sandbox) / target
        dest.mkdir(parents=True, exist_ok=True)
        for skill in sorted(Path(source_dir).iterdir()):
            if (skill / "SKILL.md").is_file() and (only is None or skill.name in only):
                shutil.copytree(str(skill), str(dest / skill.name), ignore=shutil.ignore_patterns("__pycache__"))


def previous_skills(ref, workdir):
    if not ref:
        tags = subprocess.run(
            ["git", "tag", "--list", "v*", "--sort=-v:refname"], cwd=str(ROOT), capture_output=True, text=True
        ).stdout.split()
        if not tags:
            raise SystemExit("no v* tag found; pass --previous-ref")
        ref = tags[0]
    archive = subprocess.run(["git", "archive", ref, "skills"], cwd=str(ROOT), capture_output=True)
    if archive.returncode:
        raise SystemExit("git archive %s failed: %s" % (ref, archive.stderr.decode()[:200]))
    tar = Path(workdir) / "previous.tar"
    tar.write_bytes(archive.stdout)
    subprocess.run(["tar", "-xf", str(tar), "-C", str(workdir)], check=True)
    return Path(workdir) / "skills", ref


def remove_compose_projects(sandbox, project):
    """Remove the containers the agent started with Compose from the sandbox (or a directory inside it).

    Only the run's own project (`project`) is taken down by name, with its volumes. A container of any
    other project name is removed by id and its named volumes are kept: the same name may belong to a
    stack outside the sandbox. Containers started with a bare `docker run` are not tracked.
    """
    if not shutil.which("docker"):
        return
    root = str(sandbox.resolve())
    listed = subprocess.run(
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            "label=com.docker.compose.project.working_dir",
            "--format",
            '{{.ID}}\t{{.Label "com.docker.compose.project"}}\t{{.Label "com.docker.compose.project.working_dir"}}',
        ],
        capture_output=True,
        text=True,
    )
    own, others = False, []
    for line in listed.stdout.splitlines():
        cid, name, workdir = (line.split("\t") + ["", ""])[:3]
        if workdir != root and not workdir.startswith(root + os.sep):
            continue
        if name == project:
            own = True
        else:
            others.append(cid)
    if own:
        subprocess.run(
            ["docker", "compose", "-p", project, "down", "-v", "--remove-orphans"], capture_output=True, timeout=300
        )
    if others:
        subprocess.run(["docker", "rm", "-f"] + others, capture_output=True, timeout=300)


def run_one(case, config, agent_cmd, skills_source, out_dir, timeout, names, agent_home=None, fixtures=None):
    sandbox = Path(out_dir) / "outputs"
    if sandbox.exists():
        shutil.rmtree(str(sandbox))
    fixture = Path(fixtures or HERE / "fixtures") / case["fixture"] if case.get("fixture") else None
    if fixture:
        shutil.copytree(str(fixture), str(sandbox), symlinks=True)
    else:
        sandbox.mkdir(parents=True)
    strip_omeka_skills(sandbox)
    before = snapshot(sandbox)
    if config != "without_skill":
        install_skills(sandbox, skills_source, expected_skills(case) if config == "single_skill" else None)
    argv = [part.replace("{prompt}", case["prompt"]) for part in shlex.split(agent_cmd)]
    # a Compose project per run: parallel runs must not share containers, volumes or ports
    project = "eval-" + hashlib.sha256(str(sandbox.resolve()).encode()).hexdigest()[:12]
    env = dict(os.environ, COMPOSE_PROJECT_NAME=project)
    if agent_home:
        env["HOME"] = str(agent_home)
    start = time.time()
    try:
        done = subprocess.run(
            argv,
            cwd=str(sandbox),
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            env=env,
        )
        transcript, code = done.stdout + "\n" + done.stderr, done.returncode
    except subprocess.TimeoutExpired as error:
        partial = error.stdout or ""  # bytes even with text=True
        if isinstance(partial, bytes):
            partial = partial.decode("utf-8", "replace")
        transcript, code = partial + "\nTIMEOUT", 124
    duration = round(time.time() - start, 2)
    remove_compose_projects(sandbox, project)
    (Path(out_dir) / "transcript.txt").write_text(transcript, encoding="utf-8")
    timing = dict({"duration_seconds": duration, "exit_code": code}, **usage_from_transcript(transcript))
    (Path(out_dir) / "timing.json").write_text(json.dumps(timing, indent=2) + "\n", encoding="utf-8")
    # the installed skills are not part of the graded output
    strip_omeka_skills(sandbox)
    changed = changes(before, snapshot(sandbox), sandbox)
    grading = grade_case(case, transcript, sandbox, names, code, changed, config)
    grading["changes"] = changed
    (Path(out_dir) / "grading.json").write_text(json.dumps(grading, indent=2) + "\n", encoding="utf-8")
    return grading


def benchmark(workspace_iteration):
    stats = {}
    for grading_path in Path(workspace_iteration).glob("*/*/grading.json"):
        config = grading_path.parent.name
        grading = json.loads(grading_path.read_text())
        if grading.get("outcome") == "BLOCKED":
            continue
        summary = grading["summary"]
        entry = stats.setdefault(config, {"cases": 0, "passed": 0, "failed": 0, "manual": 0})
        entry["cases"] += 1
        for key in ("passed", "failed", "manual"):
            entry[key] += summary[key]
    for entry in stats.values():
        total = entry["passed"] + entry["failed"]
        entry["pass_rate"] = round(entry["passed"] / total, 3) if total else None
    result = {"configurations": stats}
    if "with_skill" in stats:
        for base in ("without_skill", "single_skill", "old_skill"):
            if base in stats and None not in (stats["with_skill"]["pass_rate"], stats[base]["pass_rate"]):
                result["delta_vs_" + base] = round(stats["with_skill"]["pass_rate"] - stats[base]["pass_rate"], 3)
    (Path(workspace_iteration) / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def instruction_files_above(directory):
    """AGENTS.md / CLAUDE.md files in directory or any parent: agents load them into every run."""
    found = []
    for parent in [Path(directory).resolve(), *Path(directory).resolve().parents]:
        found.extend(str(parent / name) for name in INSTRUCTION_FILES if (parent / name).is_file())
    return found


def cmd_run(args):
    data = load_cases(args.cases)
    problems = validate(data, fixtures=Path(args.fixtures), coverage=Path(args.cases).resolve() == CASES_FILE)
    if problems:
        print("\n".join("ERROR " + p for p in problems), file=sys.stderr)
        return 1
    if not args.agent_cmd or "{prompt}" not in args.agent_cmd:
        print("--agent-cmd with a {prompt} placeholder is required", file=sys.stderr)
        return 2
    configs = args.config or ["with_skill", "without_skill"]
    contaminating = global_skill_dirs(args.agent_home)
    if contaminating and not args.allow_global_skills:
        print(
            "ERROR globally installed omeka-s skills would contaminate the baselines:\n  "
            + "\n  ".join(contaminating)
            + "\nRemove them for the run, use --agent-home, or pass --allow-global-skills.",
            file=sys.stderr,
        )
        return 2
    workspace = Path(args.workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    inherited = instruction_files_above(workspace)
    if inherited:
        print(
            "ERROR agents would read these instruction files into every run:\n  "
            + "\n  ".join(inherited)
            + "\nChoose a --workspace outside them.",
            file=sys.stderr,
        )
        return 2
    selected = [c for c in data["cases"] if not args.case or c["id"] in args.case or c["kind"] in args.case]
    if not selected:
        print("no cases selected", file=sys.stderr)
        return 2
    iteration = workspace / ("iteration-%d" % args.iteration)
    names = skill_names()
    tmp = Path(tempfile.mkdtemp(prefix="omeka-agent-evals-"))
    try:
        sources = {"with_skill": ROOT / "skills", "single_skill": ROOT / "skills"}
        if "old_skill" in configs:
            sources["old_skill"], ref = previous_skills(args.previous_ref, tmp)
            print("old_skill = skills at %s" % ref)
        jobs = [
            (case, config)
            for case in selected
            for config in configs
            if not (config == "single_skill" and not expected_skills(case))
        ]

        def work(job):
            case, config = job
            out = iteration / case["id"] / config
            out.mkdir(parents=True, exist_ok=True)
            grading = run_one(
                dict(case, _fixtures=args.fixtures),
                config,
                args.agent_cmd,
                sources.get(config),
                out,
                args.timeout,
                names,
                args.agent_home,
                args.fixtures,
            )
            s = grading["summary"]
            print(
                "%-40s %-13s %-8s pass %d/%d manual %d"
                % (case["id"], config, grading["outcome"], s["passed"], s["total"], s["manual"]),
                flush=True,
            )
            return s["failed"]

        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            failed = sum(pool.map(work, jobs))
        result = benchmark(iteration)
        print(json.dumps(result, indent=2))
        return 1 if (failed and args.fail_on_fail) else 0
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


def cmd_regrade(args):
    """Grade stored runs again (after a change to the cases or to the grading); changes are recomputed from the fixture."""
    cases = {c["id"]: c for path in (args.cases, HOLDOUT_FILE, REAL_FILE) for c in load_cases(path)["cases"]}
    names, count = skill_names(), 0
    for grading_path in sorted(Path(args.workspace).glob("iteration-*/*/*/grading.json")):
        out = grading_path.parent
        case = cases.get(out.parent.name)
        if case is None:
            continue
        timing = json.loads((out / "timing.json").read_text())
        transcript = (out / "transcript.txt").read_text(encoding="utf-8")
        before = {}
        if case.get("fixture"):
            fixture = Path(args.fixtures) / case["fixture"]
            if not fixture.is_dir():
                raise SystemExit("fixture %s for %s not found: pass --fixtures" % (fixture, case["id"]))
            before = {
                k: v for k, v in snapshot(fixture).items() if not any(k.startswith(d + "/omeka-s-") for d in SKILL_DIRS)
            }
        changed = changes(before, snapshot(out / "outputs"), out / "outputs")
        grading = grade_case(
            dict(case, _fixtures=args.fixtures),
            transcript,
            out / "outputs",
            names,
            timing.get("exit_code", 0),
            changed,
            out.name,
        )
        grading["changes"] = changed
        grading_path.write_text(json.dumps(grading, indent=2) + "\n", encoding="utf-8")
        count += 1
    print("regraded %d runs" % count)
    return 0


def collect(workspace, cases):
    """One record per run found in the workspace (every iteration)."""
    expected = {c["id"]: expected_skills(c) for c in cases}
    kinds = {c["id"]: c["kind"] for c in cases}
    runs = []
    for grading_path in sorted(Path(workspace).glob("iteration-*/*/*/grading.json")):
        config, case_id = grading_path.parent.name, grading_path.parent.parent.name
        grading = json.loads(grading_path.read_text())
        timing_path = grading_path.parent / "timing.json"
        timing = json.loads(timing_path.read_text()) if timing_path.is_file() else {}
        dims = {}
        for result in grading["assertion_results"]:
            if result["passed"] is not None:
                entry = dims.setdefault(result.get("dimension", "correctness"), [0, 0])
                entry[0] += bool(result["passed"])
                entry[1] += 1
        changed = grading.get("changes", {})
        runs.append(
            {
                "iteration": grading_path.parent.parent.parent.name,
                "case": case_id,
                "kind": kinds.get(case_id, "?"),
                "skills": expected.get(case_id, []),
                "config": config,
                "outcome": grading.get("outcome", "PASS" if not grading["summary"]["failed"] else "FAIL"),
                "activated": grading.get("activated", []),
                "unexpected": grading.get("unexpected", []),
                "dimensions": dims,
                "changed_files": sum(len(v) for v in changed.values()),
                "duration": timing.get("duration_seconds"),
                "tokens": (timing.get("input_tokens") or 0) + (timing.get("output_tokens") or 0) or None,
                "model": timing.get("model"),
            }
        )
    return runs


def summarise(runs):
    """Aggregate a list of run records (BLOCKED runs are counted but not graded)."""
    graded = [r for r in runs if r["outcome"] != "BLOCKED"]
    out = {o: sum(1 for r in runs if r["outcome"] == o) for o in ("PASS", "PARTIAL", "FAIL", "BLOCKED")}
    out["runs"] = len(runs)
    positive = [r for r in graded if r["skills"] and r["config"] != "without_skill"]
    negative = [r for r in graded if not r["skills"]]
    if positive:
        out["discovery"] = sum(1 for r in positive if r["activated"]) / len(positive)
        out["selection"] = sum(1 for r in positive if set(r["skills"]) <= set(r["activated"])) / len(positive)
    if negative:
        out["silent_on_negatives"] = sum(1 for r in negative if not r["activated"]) / len(negative)
    for dim in DIMENSIONS:
        totals = [r["dimensions"][dim] for r in graded if dim in r["dimensions"]]
        if totals:
            out[dim] = sum(t[0] for t in totals) / sum(t[1] for t in totals)
    for key in ("duration", "tokens", "changed_files"):
        values = [r[key] for r in graded if r[key] is not None]
        if values:
            out["mean_" + key] = sum(values) / len(values)
    return out


def cmd_report(args):
    cases = load_cases(args.cases)["cases"] + load_cases(HOLDOUT_FILE)["cases"] + load_cases(REAL_FILE)["cases"]
    runs = collect(args.workspace, cases)
    if not runs:
        print("no runs found under %s" % args.workspace, file=sys.stderr)
        return 1
    configs = [c for c in CONFIGS if any(r["config"] == c for r in runs)]
    report = {
        "models": sorted({r["model"] for r in runs if r["model"]}),
        "iterations": sorted({r["iteration"] for r in runs}),
        "by_config": {c: summarise([r for r in runs if r["config"] == c]) for c in configs},
        "by_skill": {},
        "by_case": {},
    }
    for skill in sorted({s for r in runs for s in r["skills"]} | {"(none expected)"}):
        subset = [r for r in runs if (skill in r["skills"]) or (skill == "(none expected)" and not r["skills"])]
        report["by_skill"][skill] = {c: summarise([r for r in subset if r["config"] == c]) for c in configs}
    for case_id in sorted({r["case"] for r in runs}):
        report["by_case"][case_id] = {
            c: [r["outcome"] for r in runs if r["case"] == case_id and r["config"] == c] for c in configs
        }
    if args.format == "json":
        print(json.dumps(report, indent=2))
        return 0
    pct = lambda v: "-" if v is None else "%d%%" % round(100 * v)  # noqa: E731
    num = lambda v: "-" if v is None else "%.0f" % v  # noqa: E731
    lines = ["Models: %s. Iterations: %s." % (", ".join(report["models"]) or "unknown", len(report["iterations"])), ""]
    lines.append(
        "| Configuration | Runs | PASS | PARTIAL | FAIL | BLOCKED | Discovery | Selection | Silent on negatives"
        " | Correctness | Adherence | Completion | Mean s | Mean tokens | Mean changed files |"
    )
    lines.append("|" + " --- |" * 15)
    for config, s in report["by_config"].items():
        lines.append(
            "| %s | %d | %d | %d | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |"
            % (
                config,
                s["runs"],
                s["PASS"],
                s["PARTIAL"],
                s["FAIL"],
                s["BLOCKED"],
                pct(s.get("discovery")),
                pct(s.get("selection")),
                pct(s.get("silent_on_negatives")),
                pct(s.get("correctness")),
                pct(s.get("adherence")),
                pct(s.get("completion")),
                num(s.get("mean_duration")),
                num(s.get("mean_tokens")),
                "-" if s.get("mean_changed_files") is None else "%.1f" % s["mean_changed_files"],
            )
        )
    lines += ["", "| Skill | " + " | ".join(configs) + " |", "|" + " --- |" * (len(configs) + 1)]
    for skill, per in report["by_skill"].items():
        cells = []
        for c in configs:
            s = per[c]
            graded = s["runs"] - s["BLOCKED"]
            cells.append("%d/%d PASS" % (s["PASS"], graded) if graded else "-")
        lines.append("| %s | %s |" % (skill, " | ".join(cells)))
    lines += ["", "| Case | " + " | ".join(configs) + " |", "|" + " --- |" * (len(configs) + 1)]
    for case_id, per in report["by_case"].items():
        lines.append("| %s | %s |" % (case_id, " | ".join(" ".join(per[c]) or "-" for c in configs)))
    print("\n".join(lines))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.strip().splitlines()[0],
        epilog=__doc__.split("Commands", 1)[1] if "Commands" in __doc__ else "",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("list")
    reg = sub.add_parser("regrade")
    reg.add_argument("--workspace", required=True)
    reg.add_argument("--cases", default=str(CASES_FILE))
    reg.add_argument("--fixtures", default=str(HERE / "fixtures"))
    rep = sub.add_parser("report")
    rep.add_argument("--workspace", required=True)
    rep.add_argument("--cases", default=str(CASES_FILE))
    rep.add_argument("--format", choices=("markdown", "json"), default="markdown")
    run = sub.add_parser("run")
    run.add_argument("--agent-cmd", help="agent command template containing {prompt}")
    run.add_argument("--config", action="append", choices=CONFIGS)
    run.add_argument("--case", action="append", help="case id or kind (repeatable)")
    run.add_argument("--workspace", default=str(Path(tempfile.gettempdir()) / "omeka-s-agent-evals"))
    run.add_argument("--iteration", type=int, default=1)
    run.add_argument("--previous-ref")
    run.add_argument("--timeout", type=int, default=600)
    run.add_argument("--cases", default=str(CASES_FILE))
    run.add_argument("--fail-on-fail", action="store_true")
    run.add_argument("--agent-home", help="HOME for the agent: a directory with only its credentials")
    run.add_argument("--jobs", type=int, default=1, help="runs in parallel (default 1)")
    run.add_argument("--fixtures", default=str(HERE / "fixtures"), help="directory holding the cases' fixtures")
    run.add_argument(
        "--allow-global-skills", action="store_true", help="run even if omeka-s skills are installed globally"
    )
    args = parser.parse_args(argv)
    if args.command == "validate":
        problems = (
            validate(load_cases())
            + ["holdout: " + p for p in validate(load_cases(HOLDOUT_FILE))]
            + ["real projects: " + p for p in validate(load_cases(REAL_FILE), fixtures=None, coverage=False)]
        )
        for problem in problems:
            print("ERROR " + problem)
        print("agent evals: %d problem(s)" % len(problems))
        return 1 if problems else 0
    if args.command == "list":
        for case in load_cases()["cases"]:
            print("%-40s %-20s -> %s" % (case["id"], case["kind"], ", ".join(expected_skills(case)) or "(none)"))
        return 0
    if args.command == "report":
        return cmd_report(args)
    if args.command == "regrade":
        return cmd_regrade(args)
    return cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
