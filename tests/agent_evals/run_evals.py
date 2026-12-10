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

Agent command: a shell-free argv template. {prompt} is replaced by the prompt (one argument);
the agent runs in a temporary copy of the case fixture. That is a separate working directory,
NOT a security sandbox: the agent keeps your user, environment, network and filesystem access.
Run it only with an agent and permissions you trust. Examples (use your own agent and flags):
  --agent-cmd 'claude -p {prompt}'
  --agent-cmd 'codex exec {prompt}'
Skills are installed into the sandbox at .claude/skills and .agents/skills (the layouts used by
the Skills CLI) unless the configuration is without_skill.

Configurations (--config, repeatable): with_skill (this checkout), without_skill,
old_skill (the skills at --previous-ref, default: latest v* tag, via git archive).

Contamination guard: without_skill and old_skill would be invalid if omeka-s-* skills are also
installed globally (for example ~/.claude/skills or ~/.agents/skills), so `run` refuses to start
while it finds them. Remove them for the run, or pass --allow-global-skills and accept that
the baselines are contaminated.

Activation is graded from the transcript (stdout+stderr) and needs evidence that the skill was
loaded: a path ending in <skill>/SKILL.md (the agent read the file) or a skill-invocation line
such as `Skill(<skill>)` or `"skill": "<skill>"`. A plain mention of the name is only recorded
as `mentioned` and does not count. Use an agent mode that prints tool use (for example a verbose
or JSON stream flag) or the check will under-report. A non-zero agent exit code or a timeout
fails the case (an `agent_run` assertion), so crashes cannot pass as a clean negative.

Exit codes: 0 ok, 1 validation problems or failed assertions with --fail-on-fail, 2 usage error.
"""

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CASES_FILE = HERE / "evals.json"
KINDS = {"positive", "context-only", "multilingual", "near-miss", "missing-information", "safety"}
ASSERT_TYPES = {"contains", "not_contains", "regex", "file_exists", "file_contains", "file_not_contains", "manual"}
CONFIGS = ("with_skill", "without_skill", "old_skill")


def load_cases(path=CASES_FILE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def skill_names(skills_dir=None):
    base = Path(skills_dir or ROOT / "skills")
    return sorted(p.name for p in base.iterdir() if (p / "SKILL.md").is_file())


def validate(data, skills_dir=None, fixtures=HERE / "fixtures"):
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
        if "expect_activation" not in case or (
            case["expect_activation"] is not None and case["expect_activation"] not in names
        ):
            problems.append("%s: expect_activation must be a skill name or null" % cid)
        if case.get("fixture") and not (fixtures / case["fixture"]).is_dir():
            problems.append("%s: fixture %r not found" % (cid, case["fixture"]))
        if not case.get("assertions"):
            problems.append("%s: needs at least one assertion" % cid)
        for item in case.get("assertions", []):
            if item.get("type") not in ASSERT_TYPES:
                problems.append("%s: unknown assertion type %r" % (cid, item.get("type")))
            elif item["type"] == "regex":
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
            if item.get("path") and (Path(item["path"]).is_absolute() or ".." in Path(item["path"]).parts):
                problems.append("%s: assertion path must stay inside the sandbox" % cid)
    kinds = {c.get("kind") for c in cases}
    for required in ("positive", "context-only", "multilingual", "near-miss"):
        if required not in kinds:
            problems.append("no %s cases" % required)
    if not any(c.get("expect_activation") is None for c in cases):
        problems.append("no negative (expect_activation: null) cases")
    return problems


def mentioned_skills(transcript, names):
    """Skills whose name appears anywhere in the transcript (weak signal, not graded)."""
    return sorted(n for n in names if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(n), transcript))


def activated_skills(transcript, names):
    """Skills with evidence of being loaded: SKILL.md of the skill read, or a skill-invocation line."""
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


def grade_case(case, transcript, sandbox, names, exit_code=0):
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
                "text": item.get("text") or item.get("pattern") or item.get("path"),
                "passed": ok,
                "evidence": evidence,
            }
        )
    results.append(
        {
            "type": "agent_run",
            "text": "agent exit code %s" % exit_code,
            "passed": exit_code == 0,
            "evidence": "timeout" if exit_code == 124 else "",
        }
    )
    found = activated_skills(transcript, names)
    expected = case["expect_activation"]
    activation = (expected in found) if expected else (not found)
    results.append(
        {
            "type": "activation",
            "text": "expected %s, saw %s" % (expected or "no omeka-s skill", found or "none"),
            "passed": activation,
            "evidence": "",
        }
    )
    graded = [r for r in results if r["passed"] is not None]
    return {
        "assertion_results": results,
        "activated": found,
        "mentioned": mentioned_skills(transcript, names),
        "summary": {
            "passed": sum(1 for r in graded if r["passed"]),
            "failed": sum(1 for r in graded if not r["passed"]),
            "manual": sum(1 for r in results if r["passed"] is None),
            "total": len(graded),
        },
    }


def install_skills(sandbox, source_dir):
    for target in (".claude/skills", ".agents/skills"):
        dest = Path(sandbox) / target
        dest.mkdir(parents=True, exist_ok=True)
        for skill in sorted(Path(source_dir).iterdir()):
            if (skill / "SKILL.md").is_file():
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


def run_one(case, config, agent_cmd, skills_source, out_dir, timeout, names):
    sandbox = Path(out_dir) / "outputs"
    if sandbox.exists():
        shutil.rmtree(str(sandbox))
    fixture = HERE / "fixtures" / case["fixture"] if case.get("fixture") else None
    if fixture:
        shutil.copytree(str(fixture), str(sandbox))
    else:
        sandbox.mkdir(parents=True)
    if config != "without_skill":
        install_skills(sandbox, skills_source)
    argv = [part.replace("{prompt}", case["prompt"]) for part in shlex.split(agent_cmd)]
    start = time.time()
    try:
        done = subprocess.run(argv, cwd=str(sandbox), capture_output=True, text=True, timeout=timeout)
        transcript, code = done.stdout + "\n" + done.stderr, done.returncode
    except subprocess.TimeoutExpired as error:
        transcript, code = "TIMEOUT\n%s" % ((error.stdout or b"") if isinstance(error.stdout, str) else ""), 124
    duration = round(time.time() - start, 2)
    (Path(out_dir) / "transcript.txt").write_text(transcript, encoding="utf-8")
    (Path(out_dir) / "timing.json").write_text(
        json.dumps({"duration_seconds": duration, "exit_code": code}, indent=2) + "\n", encoding="utf-8"
    )
    # the installed skills are not part of the graded output
    for target in (".claude", ".agents"):
        shutil.rmtree(str(sandbox / target), ignore_errors=True)
    grading = grade_case(case, transcript, sandbox, names, code)
    (Path(out_dir) / "grading.json").write_text(json.dumps(grading, indent=2) + "\n", encoding="utf-8")
    return grading


def benchmark(workspace_iteration):
    stats = {}
    for grading_path in Path(workspace_iteration).glob("*/*/grading.json"):
        config = grading_path.parent.name
        summary = json.loads(grading_path.read_text())["summary"]
        entry = stats.setdefault(config, {"cases": 0, "passed": 0, "failed": 0, "manual": 0})
        entry["cases"] += 1
        for key in ("passed", "failed", "manual"):
            entry[key] += summary[key]
    for entry in stats.values():
        total = entry["passed"] + entry["failed"]
        entry["pass_rate"] = round(entry["passed"] / total, 3) if total else None
    result = {"configurations": stats}
    if "with_skill" in stats:
        for base in ("without_skill", "old_skill"):
            if base in stats and None not in (stats["with_skill"]["pass_rate"], stats[base]["pass_rate"]):
                result["delta_vs_" + base] = round(stats["with_skill"]["pass_rate"] - stats[base]["pass_rate"], 3)
    (Path(workspace_iteration) / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def cmd_run(args):
    data = load_cases(args.cases)
    problems = validate(data)
    if problems:
        print("\n".join("ERROR " + p for p in problems), file=sys.stderr)
        return 1
    if not args.agent_cmd or "{prompt}" not in args.agent_cmd:
        print("--agent-cmd with a {prompt} placeholder is required", file=sys.stderr)
        return 2
    configs = args.config or ["with_skill", "without_skill"]
    contaminating = global_skill_dirs()
    if contaminating and not args.allow_global_skills:
        print(
            "ERROR globally installed omeka-s skills would contaminate the baselines:\n  "
            + "\n  ".join(contaminating)
            + "\nRemove them for the run, or pass --allow-global-skills.",
            file=sys.stderr,
        )
        return 2
    selected = [c for c in data["cases"] if not args.case or c["id"] in args.case or c["kind"] in args.case]
    if not selected:
        print("no cases selected", file=sys.stderr)
        return 2
    workspace = Path(args.workspace)
    iteration = workspace / ("iteration-%d" % args.iteration)
    names = skill_names()
    tmp = Path(tempfile.mkdtemp(prefix="omeka-agent-evals-"))
    try:
        sources = {"with_skill": ROOT / "skills"}
        if "old_skill" in configs:
            sources["old_skill"], ref = previous_skills(args.previous_ref, tmp)
            print("old_skill = skills at %s" % ref)
        failed = 0
        for case in selected:
            for config in configs:
                out = iteration / case["id"] / config
                out.mkdir(parents=True, exist_ok=True)
                grading = run_one(case, config, args.agent_cmd, sources.get(config), out, args.timeout, names)
                s = grading["summary"]
                failed += s["failed"]
                print("%-38s %-13s pass %d/%d manual %d" % (case["id"], config, s["passed"], s["total"], s["manual"]))
        result = benchmark(iteration)
        print(json.dumps(result, indent=2))
        return 1 if (failed and args.fail_on_fail) else 0
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.strip().splitlines()[0],
        epilog=__doc__.split("Commands", 1)[1] if "Commands" in __doc__ else "",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("list")
    run = sub.add_parser("run")
    run.add_argument("--agent-cmd", help="agent command template containing {prompt}")
    run.add_argument("--config", action="append", choices=CONFIGS)
    run.add_argument("--case", action="append", help="case id or kind (repeatable)")
    run.add_argument("--workspace", default=str(ROOT / "agent-evals-workspace"))
    run.add_argument("--iteration", type=int, default=1)
    run.add_argument("--previous-ref")
    run.add_argument("--timeout", type=int, default=600)
    run.add_argument("--cases", default=str(CASES_FILE))
    run.add_argument("--fail-on-fail", action="store_true")
    run.add_argument(
        "--allow-global-skills", action="store_true", help="run even if omeka-s skills are installed globally"
    )
    args = parser.parse_args(argv)
    if args.command == "validate":
        problems = validate(load_cases())
        for problem in problems:
            print("ERROR " + problem)
        print("agent evals: %d problem(s)" % len(problems))
        return 1 if problems else 0
    if args.command == "list":
        for case in load_cases()["cases"]:
            print("%-38s %-20s -> %s" % (case["id"], case["kind"], case["expect_activation"] or "(no omeka-s skill)"))
        return 0
    return cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
