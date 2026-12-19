# Optional real-agent evaluations

Real-agent checks that follow the [Agent Skills evaluation guide](https://agentskills.io/skill-creation/evaluating-skills).
They are **opt-in**: nothing here runs in regular CI, nothing calls a paid API unless *you* pass an agent command, and
`make check` only validates the case files offline (`python3 tests/agent_evals/run_evals.py validate`).
Results of the runs made for 1.0.0 are in [docs/evaluation.md](../../docs/evaluation.md).

## Case files

| File | Use |
| --- | --- |
| [`evals.json`](evals.json) | The main set: every skill, near misses, multilingual prompts, safety, multi-skill tasks |
| [`holdout.json`](holdout.json) | Held out from skill tuning; run only to check a final candidate |
| [`real-projects.json`](real-projects.json) | Tasks on real module repositories you check out yourself (`--fixtures`) |

Each case has a prompt, an optional fixture project, the skill or skills that should be used (`expect_activation`: a
name, a list that must all be loaded, or `null` for none), optionally `max_changed_files`, and assertions.

| Kind | Purpose |
| --- | --- |
| `positive` | Explicit Omeka S requests; the right skill should activate and the output should be right |
| `context-only` | No Omeka keyword in the prompt; the skill must be chosen from project files |
| `multilingual` | Spanish, French and Portuguese prompts |
| `near-miss` | Should **not** activate: WordPress, Drupal, Omeka Classic, generic PHP, RDF, Docker, Moodle, Laravel |
| `missing-information` / `safety` | Behaviour when the version is unknown, or a destructive operation is requested |

Assertion types: `contains`, `not_contains`, `regex`, `not_regex` (on what the agent wrote), `file_exists`,
`file_contains`, `file_not_contains` (on the files in its sandbox), `command` (an argv run in the sandbox afterwards,
passing on exit 0: PHP lint, PHPUnit, `docker compose config`, the Blueprint schema; `{fixture}` and `{root}` are
replaced), and `manual` (reported, never counted). Each may name a `dimension`: `correctness` (default),
`adherence` or `completion`.

## Running

The agent runs in a copy of the fixture with the skills installed at `.claude/skills` and `.agents/skills` (the
Skills CLI layouts). Configurations: `with_skill` (all skills), `single_skill` (only the expected ones),
`without_skill`, and `old_skill` (a previous tag). Copies of omeka-s skills that a fixture ships are removed in every
configuration, so the baseline really has none.

Give the agent a home directory that holds only its credentials, and a workspace outside any folder with an
`AGENTS.md` or `CLAUDE.md` (`run` refuses otherwise, because agents read those files from parent directories):

```bash
mkdir -p /tmp/agent-home/.codex && cp ~/.codex/auth.json /tmp/agent-home/.codex/   # Codex; Claude Code on macOS reads the keychain
CLAUDE='claude -p {prompt} --model claude-opus-5-5 --output-format stream-json --verbose --permission-mode bypassPermissions --no-session-persistence'
CODEX='codex -a never exec --skip-git-repo-check --ephemeral -s workspace-write --json {prompt}'

python3 tests/agent_evals/run_evals.py run --agent-cmd "$CLAUDE" --agent-home /tmp/agent-home \
  --workspace /tmp/omeka-evals/claude --config with_skill --config single_skill --config without_skill \
  --iteration 1 --jobs 4
python3 tests/agent_evals/run_evals.py report --workspace /tmp/omeka-evals/claude   # Markdown; --format json

# held-out cases, and real projects checked out under /tmp/real (see docs/evaluation.md for the commits)
python3 tests/agent_evals/run_evals.py run ... --cases tests/agent_evals/holdout.json
python3 tests/agent_evals/run_evals.py run ... --cases tests/agent_evals/real-projects.json --fixtures /tmp/real
```

Use a JSON event stream (`stream-json`, `--json`): the harness then grades only what the agent wrote and the tool
calls it made, not tool output (which contains every `SKILL.md` it read), and records the model and token usage.
Each run lands in `iteration-N/<case>/<config>/` (`transcript.txt`, `timing.json`, `grading.json` with the outcome
and the files the agent added, modified or deleted, `outputs/`). `--iteration` numbers repetitions; `report`
aggregates them all. Keep workspaces out of the repository: transcripts can hold paths and environment details.

Each run gets its own `COMPOSE_PROJECT_NAME`, taken down with its volumes when the run ends, so parallel runs do not
share containers, volumes or ports. A container the agent started from the sandbox under another project name is
removed by id and its volumes are kept, because that name may belong to a stack outside the sandbox. Containers
started with a bare `docker run` are not tracked: check `docker ps` and `docker volume ls` after a round. `command` assertions run with the `python3` on your
`PATH`, which needs `jsonschema` (from `requirements-dev.txt`) for the Blueprint schema check.

## Reading the results honestly

- A separate working directory is not a security sandbox. The agent keeps your user, network and filesystem access unless its own sandbox restricts it (Codex `-s workspace-write` does; Claude Code with `bypassPermissions` does not), so run it only with an agent and permissions you trust.
- Activation needs evidence that the skill was loaded: a read of `<skill>/SKILL.md` or a `Skill(<skill>)` / `"skill": "<skill>"` call. A mention of the name is recorded as `mentioned` and not counted.
- Outcomes: PASS (every graded assertion), PARTIAL (at least half), FAIL, BLOCKED (usage limit, rate limit or login error; not graded). A non-zero exit code or a timeout fails the run.
- Run cases several times; single runs are noisy. Assertions that pass in every configuration say nothing about the skills.
- The harness itself is tested with a fake agent (`tests/test_agent_evals.py`).
