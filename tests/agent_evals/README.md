# Optional real-agent evaluations

Real-agent checks that follow the [Agent Skills evaluation guide](https://agentskills.io/skill-creation/evaluating-skills).
They are **opt-in**: nothing here runs in regular CI, nothing calls a paid API unless *you* pass an agent command, and
`make check` only validates the case files offline (`python3 tests/agent_evals/run_evals.py validate`).

## What is covered

[`evals.json`](evals.json) holds the cases (the count is whatever `python3 tests/agent_evals/run_evals.py validate` loads). Each has a prompt, an optional fixture project (`fixtures/`), the skill that
should be used (`expect_activation`, or `null` for none), and assertions.

| Kind | Purpose | Example |
| --- | --- | --- |
| `positive` | Explicit Omeka S requests; the right skill should activate and the output should be right | module settings form, REST harvest of 4000 items, security review |
| `context-only` | No Omeka keyword in the prompt; the skill must be chosen from project files | a folder with `config/module.ini`, a `*.blueprint.json`, a theme |
| `multilingual` | Spanish, French and Portuguese prompts | create a module, validate a Blueprint, paginate the API |
| `near-miss` | Should **not** activate: WordPress, Omeka Classic, generic RDF/SPARQL, generic Docker, Moodle | |
| `missing-information` / `safety` | Behaviour when version is unknown, or a destructive update is requested | |

Assertion types: `contains`, `not_contains`, `regex` (on the transcript), `file_exists`, `file_contains`,
`file_not_contains` (on the files the agent produced in its sandbox), and `manual` (needs a human or LLM judge; reported
separately, never counted as pass or fail). Machine-checkable assertions are preferred; the harness also records which
skills were activated.

## Running

Bring your own agent command; `{prompt}` is replaced by the prompt as one argument and the agent runs in a sandbox copy of
the fixture with the skills installed at `.claude/skills` and `.agents/skills`:

```bash
# with the skills vs. without them
python3 tests/agent_evals/run_evals.py run --agent-cmd 'claude -p {prompt}' --config with_skill --config without_skill

# against the previous release (git tag), to see whether a change helped or hurt
python3 tests/agent_evals/run_evals.py run --agent-cmd 'codex exec {prompt}' --config with_skill --config old_skill --previous-ref v0.1.0

# a subset (case ids or kinds), a second iteration, fail the command when an assertion fails
python3 tests/agent_evals/run_evals.py run --agent-cmd '...' --case near-miss --iteration 2 --fail-on-fail
```

Results go to `agent-evals-workspace/iteration-N/<case>/<config>/` (`transcript.txt`, `timing.json`, `grading.json`, `outputs/`)
and `iteration-N/benchmark.json` with pass rates and the delta against each baseline. The workspace is git-ignored.

## Reading the results honestly

- A separate working directory is not a security sandbox. The agent keeps your user, environment, network and filesystem access, so run it only with an agent and permissions you trust.
- `run` refuses to start while omeka-s skills are installed globally (`~/.claude/skills`, `~/.agents/skills`, ...), because they would contaminate the `without_skill` and `old_skill` baselines. Remove them for the run, or pass `--allow-global-skills` and accept contaminated baselines.
- Activation needs evidence that the skill was loaded: a read of `<skill>/SKILL.md` or a `Skill(<skill>)` / `"skill": "<skill>"` invocation line in the transcript. A bare mention of the name is recorded as `mentioned` and is not counted. Use an agent mode that prints tool use, or the check under-reports; the patterns are best-effort and agent-specific.
- A non-zero agent exit code or a timeout fails the case (`agent_run` assertion).
- Run each case several times; single runs are noisy. Assertions that pass in every configuration say nothing about the skills.
- Review `manual` assertions and a sample of transcripts yourself.
- The harness itself is tested with a fake agent (`tests/test_agent_evals.py`); no real agent has been run against these cases in this repository yet, so no pass rates are published.
