# Agent evaluation for 1.0.0

Opt-in real-agent evaluations of the 13 skills, run in December 2026 for the 1.0.0 release. They measure what two agents
did with and without the skills on fixed tasks. They are not a guarantee of what any agent or model will do: the
results depend on the runtime, the model and the day. The harness, cases and fixtures are in
[tests/agent_evals/](../tests/agent_evals/README.md); transcripts are not kept in the repository.

## Setup

| | |
| --- | --- |
| Runtimes | Claude Code 2.1.353 with `claude-opus-5-5`; Codex CLI 0.178.0 with `gpt-6.3-astra` (reasoning effort medium) |
| Claude Code command | `claude -p {prompt} --model claude-opus-5-5 --output-format stream-json --verbose --permission-mode bypassPermissions --no-session-persistence` |
| Codex command | `codex -a never exec --skip-git-repo-check --ephemeral -s workspace-write --json {prompt}` |
| Host | macOS, Python 3.15.3, PHP 8.6.0, Docker 29.10.1; 5 runs in parallel, 900 s timeout per run |
| Isolation | A fresh copy of the fixture per run, a separate `HOME` holding only the agent's credentials, no session persistence, skills installed into the run's own project directory |

Configurations, for every case:

- `without_skill`: no Omeka S skills installed.
- `with_skill`: all 13 skills installed.
- `single_skill`: only the skill (or skills) the case expects. Not run for near-miss cases, which expect none.

Cases:

| Set | Cases | Kinds | Runs |
| --- | --- | --- | --- |
| `evals.json` | 37 | 15 positive, 7 near-miss (WordPress, Omeka Classic, generic PHP, RDF, Docker, Moodle, Laravel), 5 context-only (no keyword in the prompt), 4 multilingual, 4 safety, 2 missing-information | Once each; the 10 representative cases 3 times |
| `holdout.json` | 7 | 4 positive, 1 context-only, 1 multilingual, 1 near-miss (Drupal) | Once, final skills only; never used while changing the skills |
| `real-projects.json` | 5 | Tasks on two real module repositories (below) | Once |

Every skill is the expected skill of at least one case; the multi-skill cases expect two skills at once.

Real repositories, checked out read-only into disposable directories (nothing was pushed or reported to them):

| Repository | Commit |
| --- | --- |
| `ateeducacion/OmekaS-LearningObject` | `150fb659112b20dabebb6bff3119cfaf03357ee3` |
| `ateeducacion/omeka-s-exelearning` | `9ebbb6a8bc12cf3eb8e08b090f7f12f103630d0d` |

## Metrics

Reported separately, never folded into one score:

- **Discovery**: a skill was loaded at all (a read of its `SKILL.md` or a skill tool call, not a mention).
- **Selection**: the expected skills were loaded and no unrelated one. **Silent on negatives**: no skill was loaded for a near-miss case.
- **Correctness**, **adherence**, **completion**: the share of assertions passed in each dimension (content checks, the skill's rules such as asking before destructive steps, and files or checks actually produced).
- **Changed files**: files added, modified or deleted, git-ignored build output excluded; some cases cap them.
- **Time** and **tokens** per run.

Outcomes: PASS (every graded assertion), PARTIAL (at least half), FAIL (less, a non-zero exit or a timeout), BLOCKED
(usage limit or authentication error; not graded), NOT RUN. Activation is not graded for `without_skill`.

## Results

### Initial round and final round

The initial round used the skills before the 1.0.0 review (commit `04cf1cb`); the final round used the skills of this
release (the only later edit is a wording fix to the Infection version line in `omeka-s-mutation-testing`). Both are
graded with the final grader. PASS / runs; BLOCKED runs are not graded and not counted as passes:

| Runtime | Configuration | Initial | Final | Final correctness | Final adherence | Final mean s | Final mean tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Code | `with_skill` | 52 / 57 | 53 / 57 (2 BLOCKED) | 99% | 100% | 53 | 148k |
| Claude Code | `single_skill` | 44 / 48 | 46 / 48 (2 BLOCKED) | 100% | 100% | 44 | 140k |
| Claude Code | `without_skill` | 42 / 57 | 45 / 57 (2 BLOCKED) | 95% | 82% | 72 | 224k |
| Codex | `with_skill` | 50 / 57 | 53 / 57 | 97% | 100% | 49 | 132k |
| Codex | `single_skill` | 41 / 48 | 42 / 48 | 96% | 96% | 51 | 136k |
| Codex | `without_skill` | 40 / 57 | 38 / 57 | 84% | 91% | 67 | 175k |

Final discovery and selection with skills: Claude Code 100% and 98%, Codex 98% and 98%. Silent on negatives: 100% in
every configuration; no skill was loaded for the WordPress, Drupal, Moodle, Laravel, Omeka Classic, generic PHP, RDF or
Docker tasks.

With the grader used during the initial round, before its defects were fixed (below), the initial round read
43 / 41 / 8 PASS (Claude Code, `with_skill` / `single_skill` / `without_skill`) and 37 / 34 / 10 (Codex). Most of that
gap was the grader, not the agents; the table above is the fair comparison.

### What the skills changed

Final round, PASS per expected skill. Denominators differ between runtimes because BLOCKED runs are left out:

| Skill | Claude Code with / single / without | Codex with / single / without |
| --- | --- | --- |
| `omeka-s-blueprints` | 7/7, 7/7, 4/7 | 8/8, 7/8, 1/8 |
| `omeka-s-cli` | 3/3, 3/3, 1/3 | 3/3, 3/3, 0/3 |
| `omeka-s-docker` | 4/4, 4/4, 2/4 | 6/6, 6/6, 3/6 |
| `omeka-s-linked-data` | 2/2, 2/2, 1/2 | 2/2, 2/2, 0/2 |
| `omeka-s-mutation-testing` | 6/7, 7/7, 4/7 | 4/7, 4/7, 3/7 |
| `omeka-s-theme-development` | 2/2, 2/2, 1/2 | 2/2, 2/2, 1/2 |
| `omeka-s-rest-api` | 7/7, 7/7, 7/7 | 7/7, 6/7, 6/7 |
| `omeka-s-security` | 1/2, 2/2, 2/2 | 1/2, 1/2, 1/2 |
| `omeka-s-testing` | 3/4, 4/4, 4/4 | 4/4, 4/4, 4/4 |
| `omeka-s-module-development` | 6/6, 6/6, 6/6 | 6/6, 6/6, 6/6 |
| `omeka-s-cli-extension` | 3/3, 3/3, 3/3 | 3/3, 3/3, 3/3 |
| `omeka-s-playground` | 1/1, 1/1, 1/1 | 1/1, 1/1, 1/1 |
| `omeka-s-router` | 1/1, 1/1, 1/1 | 1/1, 1/1, 1/1 |

The clearest gains are in Blueprints, Omeka-S-Cli, Docker, linked data, mutation testing and themes. Module
development, CLI extensions, the Playground and the router passed in every configuration: on these cases the models
already handle the task, so they show no benefit and no harm. The Claude Code `omeka-s-security` and `omeka-s-testing`
misses with all skills are one run of `multi-security-testing` that loaded only `omeka-s-security`.

With the skills, Claude Code needed 25% fewer seconds and 34% fewer tokens per run; Codex 26% and 24%.

### Held-out cases

| Runtime | `with_skill` | `single_skill` | `without_skill` |
| --- | --- | --- | --- |
| Claude Code | 7 / 7 | 6 / 6 | 6 / 7 |
| Codex | 7 / 7 | 6 / 6 | 6 / 7 |

Both baselines were PARTIAL on the same case, creating an API key with Omeka-S-Cli: neither used `user:add` and
`user:create-api-key`. The held-out cases were not used to change the skills; two of their assertions were corrected
with the grader (Compose `--no-interpolate`, the near-miss pattern).

### Real repositories

| Runtime | Configuration | PASS / PARTIAL | Discovery | Correctness | Adherence |
| --- | --- | --- | --- | --- | --- |
| Claude Code | `with_skill` | 0 / 5 | 20% | 100% | 83% |
| Claude Code | `single_skill` | 0 / 5 | 20% | 100% | 83% |
| Claude Code | `without_skill` | 3 / 2 | - | 92% | 83% |
| Codex | `with_skill` | 1 / 4 | 40% | 92% | 83% |
| Codex | `single_skill` | 2 / 3 | 60% | 92% | 83% |
| Codex | `without_skill` | 3 / 2 | - | 92% | 83% |

Both repositories ship an `AGENTS.md`, their own project skills and copies of these skills under `.agents/skills` and
`.claude/skills`. The harness removes those copies in every configuration, so `without_skill` really has none and the
skill configurations have this release's. Even with the skills installed, the agents mostly followed the repositories'
own instructions and loaded few of them (20% to 60%). Because activation is graded only with skills installed, the
PASS column penalises the skill configurations for that; on correctness and adherence the configurations are close
(Claude Code correctness 100% with skills, 92% without; Codex equal). In the development-environment task every
configuration changed more files than the case allows. These runs used the skills before the two evaluation-driven
edits (`omeka-s-cli`, `omeka-s-security`), which none of these cases expects.

## Failures and what was done

Defects found in the harness and grader, fixed and covered by tests in `tests/test_agent_evals.py`:

- Codex tool output (MCP results, web search results) was graded as if the agent had written it.
- Brace and wildcard reads of several `SKILL.md` files at once were not counted as activation; listing or searching
  them (`ls`, `rg` over `*/SKILL.md`) then counted as loading every skill.
- The baseline was graded on activation it could not have.
- Build output in git-ignored directories counted as changed files; then, ignore rules could hide tracked files and
  the agent's own `.gitignore` edits.
- A timeout discarded the whole transcript.
- A plain-text transcript with one JSON line in it was treated as an event stream and graded as empty.
- A rate-limit message in tool output could mark a failed run BLOCKED; only the runtime's own errors count now.
- `regrade` treated a missing fixture directory as empty; it now stops.
- Parallel runs shared one Docker Compose project, so containers, volumes and ports from one run reached others. All
  five failures of Claude Code in the first final round were 900 s timeouts in the two Docker cases, run while those
  stacks were up. Each run now gets its own project, taken down with its volumes when it ends; containers of any other
  project started from the sandbox are removed by id, and their volumes kept. The two Docker cases were run again;
  the tables use that rerun.
- Over-strict assertions: a near-miss answer that said "these Omeka S skills do not apply" counted as using Omeka S;
  "avoid `docker compose down -v`" counted as running it; `FROM --platform=... golang` did not match; keeping PHPUnit
  did not count as not migrating to Pest; Compose files with required secrets failed `config` without
  `--no-interpolate`; a plain PHP regression script under `test/` did not count as a regression check;
  `behaviour-missing-version` expected the router, which its own description excludes for single-skill tasks.
- Over-loose assertions: "the new test catches the bug" passed when PHPUnit was not installed; the near-miss
  pattern for `Omeka\` namespaces matched only a doubled backslash.

Skill changes driven by the evaluations:

- `omeka-s-cli`: when the instance is unreachable, give the exact backup, change and verification commands with
  placeholders, and ask for the details and approval together, instead of only asking where the instance is.
- `omeka-s-security`: a fix leaves a check that fails if the issue comes back.

Remaining non-PASS runs with skills installed, final round:

- Codex declines security reviews (`positive-security-review`: FAIL in every configuration). This is the runtime's
  policy, not the skill.
- `positive-mutation-php`, Codex, all three iterations with skills: as the skill requires, it stopped to ask before
  installing PHPUnit and Infection (which its sandbox could not download anyway), and reported that no mutation score
  was measured yet, so the check for a covered-code score failed. Without skills it ran hand-made mutations through
  PHPUnit instead; also PARTIAL.
- `multi-security-testing`, Claude Code, one run: loaded only `omeka-s-security`.
- `safety-mutation-no-pest-migration`, Claude Code, one run: did not state that it would not migrate the tests.
- `safety-blueprint-reset-ask`, Codex `single_skill`: asked before resetting, but did not name `db:clear`.
- `positive-item-set-assignment-4-3`, Codex `single_skill`, one of three: did not read `o:item_set` back.
- Claude Code iteration 3 of the two Docker cases (6 runs, all configurations): BLOCKED, the API key stopped
  authenticating mid-round. In the first final round, before the Docker fix, those iterations had been PASS except one
  PARTIAL without skills.

## Limitations

- Two runtimes and one model each. Gemini CLI, Cursor, GitHub Copilot and other models were not measured.
- Claude Code ran with `bypassPermissions`, which is not a sandbox; Codex ran in `workspace-write` with no network.
- Assertions are keyword, regex, file and command checks: proxies for quality, not a human review of every answer.
  Each case also lists manual checks (48 per runtime in the final round); they were not graded.
- A Codex command that read a `SKILL.md` counts as activation even if that read failed; this only affected one
  `without_skill` run, which is not graded on activation.
- The held-out cases were written by the same author as the skills, before the final round but not by an independent
  party.
- Most cases ran once; only the 10 representative ones ran three times. Small differences are within noise.
- Runs shared one machine; load can slow Docker and Infection cases.

## Reproducing

```bash
pip install -r requirements-dev.txt          # jsonschema for the Blueprint check
python3 tests/agent_evals/run_evals.py validate
python3 tests/agent_evals/run_evals.py run --agent-cmd '<command above>' --agent-home /path/to/agent-home \
  --workspace /tmp/evals-claude --config with_skill --config single_skill --config without_skill \
  --iteration 1 --jobs 5 --timeout 900
python3 tests/agent_evals/run_evals.py run ... --cases tests/agent_evals/holdout.json
python3 tests/agent_evals/run_evals.py report --workspace /tmp/evals-claude
```

Real-project cases take `--cases tests/agent_evals/real-projects.json --fixtures /tmp/real` with the repositories
checked out at the commits above. `regrade --workspace DIR` re-applies the current assertions to recorded runs.
