#!/usr/bin/env python3
"""Normalise an Infection or StrykerJS JSON mutation report. Read-only, standard library only (Python 3.8+).

Usage:
    python3 summarize_mutation_report.py REPORT.json [--engine auto|infection|stryker]
                                         [--format text|json] [--top N] [--root DIR]

Inputs:
    Infection  the file written by `--logger-json` or `logs.json` (keys: stats, escaped, killed, ...)
    StrykerJS  the file written by the `json` reporter (keys: schemaVersion, files, ...)

It maps each engine's statuses onto one vocabulary (killed, survived, not_covered, timeout, error,
compile_error, ignored) while keeping the native status, reports each engine's own scores with their
denominators, tiers the survivors for Omeka S (security, data integrity, business logic, event wiring)
and prints harness warnings. It never merges Infection and Stryker numbers into one percentage.

Exit codes: 0 report read, 2 unreadable or unrecognised input.
"""

import argparse
import json
import re
import sys
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TIERS = ("security", "data-integrity", "business-logic", "event-wiring")
TIER_LABEL = {
    "security": "1 security control",
    "data-integrity": "2 data integrity",
    "business-logic": "3 business logic",
    "event-wiring": "4 integration and event wiring",
}
# Matched against the original source around the mutant (the statement for Infection, the lines for Stryker).
SECURITY = re.compile(
    r"\bacl\b|isAllowed|getAcl|assertAcl|Permissions|getIdentity|getUser\(|isPermitted|authoriz|authenticat|"
    r"\brole|\bperm|csrf|escape|htmlspecialchars|strip_tags|sanitiz|filter_var|FILTER_|InputFilter|valid|"
    r"upload|mime|extension|quota|isPublic|is_public|visibility|\bowner|password|token|hash_equals|"
    r"setParameter|bindValue|createQueryBuilder|innerHTML|DOMPurify|href|origin|startsWith|javascript:",
    re.I,
)
DATA = re.compile(
    r"persist|flush|\bremove\(|EntityManager|->(update|create|delete|batch\w+)\(|setSetting|getSetting|"
    r"settings\(|transaction|commit|rollback|SchemaTool|\binstall\(|\bupgrade\(|uninstall|JsonLd|"
    r"jsonSerialize|json_encode|json_decode|\bimport|\bexport|file_put_contents|unlink|ALTER TABLE|"
    r"CREATE TABLE|JSON\.(parse|stringify)|localStorage|fetch\(",
    re.I,
)
WIRING = re.compile(
    r"attach\(|attachListeners|getConfig|service_manager|factories|'listeners'|EventManager|->trigger\(|"
    r"\bpriority|\bapi\.[a-z_.]+|\bview\.[a-z_.]+|Factory|addEventListener|\.on\(",
    re.I,
)


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit("error: cannot read %s: %s" % (path, error)) from None
    if not isinstance(data, dict):
        raise SystemExit("error: %s is not a JSON object" % path)
    return data


def detect_engine(data):
    if "stats" in data and "escaped" in data:
        return "infection"
    if "files" in data and "schemaVersion" in data:
        return "stryker"
    raise SystemExit("error: not an Infection (stats/escaped) or StrykerJS (schemaVersion/files) JSON report")


def rel(path, root):
    text = str(path)
    if root:
        base = str(Path(root).resolve())
        if text.startswith(base):
            return text[len(base) :].lstrip("/")
    for marker in ("/app/", "/work/", "/workspace/"):
        if text.startswith(marker):
            return text[len(marker) :]
    return text


FUNCTION = re.compile(
    r"function\s+&?(\w+)|(?:^|\s)(?:async\s+)?(\w+)\s*\([^)]*\)\s*(?:\{|=>)|(\w+)\s*[:=]\s*(?:async\s+)?(?:function|\([^)]*\)\s*=>)"
)


def enclosing_function(source_lines, line):
    """Name of the nearest function or method declared at or above `line` (best effort)."""
    if not line or not source_lines:
        return ""
    for index in range(min(line, len(source_lines)) - 1, -1, -1):
        match = FUNCTION.search(source_lines[index])
        if match and (match.group(1) or match.group(2) or match.group(3)) not in (
            "if",
            "for",
            "while",
            "switch",
            "catch",
            "return",
        ):
            return match.group(1) or match.group(2) or match.group(3)
    return ""


def changed_lines(diff):
    return "\n".join(row[1:] for row in diff.splitlines() if row[:1] in "+-" and row[:3] not in ("+++", "---"))


def tier_for(path, text):
    if SECURITY.search(text):
        return "security"
    if DATA.search(text):
        return "data-integrity"
    if WIRING.search(text):
        return "event-wiring"
    return "business-logic"


def pct(numerator, denominator):
    """Percentage rounded half up to two decimals, like Infection (PHP_ROUND_HALF_UP) and Stryker's reports."""
    if not denominator:
        return None
    return float((Decimal(100) * numerator / Decimal(denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


INFECTION_GROUPS = (
    ("killed", "killed", "killed by tests"),
    ("killedByStaticAnalysis", "killed", "killed by static analysis"),
    ("escaped", "survived", "escaped"),
    ("uncovered", "not_covered", "not covered"),
    ("timeouted", "timeout", "timed out"),
    ("errored", "error", "errored"),
    ("syntaxErrors", "compile_error", "syntax error"),
    ("ignored", "ignored", "ignored"),
)


def read_infection(data, root):
    stats = data.get("stats") or {}
    mutants = []
    for group, status, native in INFECTION_GROUPS:
        for item in data.get(group) or []:
            mutator = item.get("mutator") or {}
            path = rel(mutator.get("originalFilePath", "?"), root)
            original = mutator.get("originalSourceCode", "") or ""
            diff = item.get("diff", "") or ""
            context = "\n".join(
                [path, enclosing_function(original.splitlines(), mutator.get("originalStartLine")), changed_lines(diff)]
            )
            mutants.append(
                {
                    "id": item.get("id"),
                    "status": status,
                    "native_status": native,
                    "file": path,
                    "line": mutator.get("originalStartLine"),
                    "mutator": mutator.get("mutatorName"),
                    "function": enclosing_function(original.splitlines(), mutator.get("originalStartLine")),
                    "diff": diff.strip(),
                    "tier": tier_for(path, context),
                }
            )
    killed = stats.get("killedCount", 0) + stats.get("killedByStaticAnalysisCount", 0)
    errors = stats.get("errorCount", 0) + stats.get("syntaxErrorCount", 0)
    timeouts = stats.get("timeOutCount", 0)
    not_covered = stats.get("notCoveredCount", 0)
    tested = stats.get("totalMutantsCount", 0) - stats.get("skippedCount", 0) - stats.get("ignoredCount", 0)
    detected = killed + errors + timeouts
    scores = {
        "native_msi": stats.get("msi"),
        "native_covered_msi": stats.get("coveredCodeMsi"),
        "native_mutation_code_coverage": stats.get("mutationCodeCoverage"),
        "recomputed_msi": pct(detected, tested),
        "recomputed_covered_msi": pct(detected, tested - not_covered),
        "msi_formula": "(killed + killed by static analysis + errors + syntax errors + timeouts) / (total - skipped - ignored)",
        "covered_msi_formula": "same numerator / (total - skipped - ignored - not covered)",
        "msi_denominator": tested,
        "covered_msi_denominator": tested - not_covered,
        "errors_and_timeouts": "counted as detected (Infection); --with-timeouts / timeoutsAsEscaped changes timeouts",
    }
    counts = {
        "total": stats.get("totalMutantsCount", 0),
        "killed": killed,
        "survived": stats.get("escapedCount", 0),
        "not_covered": not_covered,
        "timeout": timeouts,
        "error": stats.get("errorCount", 0),
        "compile_error": stats.get("syntaxErrorCount", 0),
        "ignored": stats.get("ignoredCount", 0),
        "skipped": stats.get("skippedCount", 0),
    }
    return {"engine": "infection", "engine_version": None, "counts": counts, "scores": scores, "mutants": mutants}


STRYKER_STATUS = {
    "Killed": "killed",
    "Survived": "survived",
    "NoCoverage": "not_covered",
    "Timeout": "timeout",
    "RuntimeError": "error",
    "CompileError": "compile_error",
    "Ignored": "ignored",
    "Pending": "pending",
}


def read_stryker(data, root):
    mutants = []
    for file_name, entry in (data.get("files") or {}).items():
        source_lines = (entry.get("source") or "").splitlines()
        for item in entry.get("mutants") or []:
            location = (item.get("location") or {}).get("start") or {}
            end = (item.get("location") or {}).get("end") or location
            line, end_line = location.get("line"), end.get("line")
            snippet = ""
            if line and source_lines:
                snippet = "\n".join(source_lines[line - 1 : (end_line or line)])
            context = "\n".join(
                [file_name, enclosing_function(source_lines, line), snippet, item.get("replacement") or ""]
            )
            native = item.get("status", "?")
            mutants.append(
                {
                    "id": str(item.get("id")),
                    "status": STRYKER_STATUS.get(native, native.lower()),
                    "native_status": native,
                    "file": rel(file_name, root),
                    "line": line,
                    "mutator": item.get("mutatorName"),
                    "function": enclosing_function(source_lines, line),
                    "diff": "- %s\n+ %s" % (snippet.strip(), (item.get("replacement") or "").strip()),
                    "tier": tier_for(file_name, context),
                }
            )
    c = Counter(m["status"] for m in mutants)
    detected = c["killed"] + c["timeout"]
    valid = detected + c["survived"] + c["not_covered"]
    covered = detected + c["survived"]
    scores = {
        "native_msi": None,
        "native_covered_msi": None,
        "recomputed_msi": pct(detected, valid),
        "recomputed_covered_msi": pct(detected, covered),
        "msi_formula": "(killed + timeout) / (killed + timeout + survived + no coverage)",
        "covered_msi_formula": "(killed + timeout) / (killed + timeout + survived)",
        "msi_denominator": valid,
        "covered_msi_denominator": covered,
        "errors_and_timeouts": "timeouts counted as detected; runtime and compile errors excluded from the score (Stryker)",
        "note": "the JSON report stores no score: computed here from the statuses with Stryker's documented definitions",
    }
    counts = {
        "total": len(mutants),
        "killed": c["killed"],
        "survived": c["survived"],
        "not_covered": c["not_covered"],
        "timeout": c["timeout"],
        "error": c["error"],
        "compile_error": c["compile_error"],
        "ignored": c["ignored"],
        "pending": c["pending"],
    }
    framework = data.get("framework") or {}
    return {
        "engine": "stryker",
        "engine_version": framework.get("version"),
        "counts": counts,
        "scores": scores,
        "mutants": mutants,
    }


def warnings_for(result):
    counts, scores, found = result["counts"], result["scores"], []
    detected = counts["killed"] + counts["timeout"]
    if counts["total"] == 0:
        found.append(
            "ZERO mutants were generated: this is a setup failure, not a pass (wrong source scope, filter, or coverage)."
        )
    if counts["total"] and counts["killed"] == 0:
        found.append(
            "No mutant was killed by a failing test: suspect the harness (wrong coverage path, tests not run, mutant not applied) before blaming the tests."
        )
    if detected and counts["timeout"] / float(detected) >= 0.3:
        found.append(
            "Timeouts are %d of %d detected mutants: a score built on timeouts is a false pass. Re-run with fewer workers and compare."
            % (counts["timeout"], detected)
        )
    error_total = counts["error"] + counts["compile_error"]
    if counts["total"] and error_total / float(counts["total"]) >= 0.2:
        found.append(
            "%d of %d mutants errored: investigate the infrastructure (not the tests)." % (error_total, counts["total"])
        )
    if result["engine"] == "infection":
        if counts["not_covered"] == 0:
            found.append(
                "No not-covered mutants are listed. Infection omits mutants on lines no test executes unless it was run with --with-uncovered, so the MSI can be optimistic."
            )
        native, recomputed = scores["native_msi"], scores["recomputed_msi"]
        if native is not None and recomputed is not None and abs(native - recomputed) > 0.05:
            found.append(
                "Reported MSI %.2f differs from the recomputed %.2f: timeouts may be configured as escaped."
                % (native, recomputed)
            )
    return found


def render_text(result, top):
    counts, scores = result["counts"], result["scores"]
    lines = ["engine: %s%s" % (result["engine"], " " + result["engine_version"] if result["engine_version"] else "")]
    lines.append(
        "mutants: %d total | killed %d | survived %d | not covered %d | timeout %d | error %d | compile error %d | ignored %d"
        % (
            counts["total"],
            counts["killed"],
            counts["survived"],
            counts["not_covered"],
            counts["timeout"],
            counts["error"],
            counts["compile_error"],
            counts["ignored"],
        )
    )
    msi = scores["native_msi"] if scores["native_msi"] is not None else scores["recomputed_msi"]
    cov = scores["native_covered_msi"] if scores["native_covered_msi"] is not None else scores["recomputed_covered_msi"]
    lines.append("mutation score: %s%% (denominator %s)" % (msi, scores["msi_denominator"]))
    lines.append("covered-code score: %s%% (denominator %s)" % (cov, scores["covered_msi_denominator"]))
    lines.append("scoring: " + scores["errors_and_timeouts"])
    for warning in result["warnings"]:
        lines.append("WARNING: " + warning)
    survivors = [m for m in result["mutants"] if m["status"] in ("survived", "not_covered")]
    by_tier = {tier: [m for m in survivors if m["tier"] == tier] for tier in TIERS}
    lines.append("")
    lines.append(
        "survivors by tier (survived + not covered; tiers are a regex heuristic over file path, enclosing function and changed lines: check each one):"
    )
    for tier in TIERS:
        group = by_tier[tier]
        lines.append("  tier %s: %d" % (TIER_LABEL[tier], len(group)))
        for mutant in group[:top]:
            lines.append(
                "    %s:%s  %s  [%s]  id=%s"
                % (mutant["file"], mutant["line"], mutant["mutator"], mutant["native_status"], mutant["id"])
            )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("report")
    parser.add_argument("--engine", choices=("auto", "infection", "stryker"), default="auto")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--top", type=int, default=15, help="survivors listed per tier in text output")
    parser.add_argument("--root", help="project root, used to shorten file paths")
    args = parser.parse_args(argv)
    data = load(args.report)
    engine = detect_engine(data) if args.engine == "auto" else args.engine
    result = read_infection(data, args.root) if engine == "infection" else read_stryker(data, args.root)
    result["warnings"] = warnings_for(result)
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result, args.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
