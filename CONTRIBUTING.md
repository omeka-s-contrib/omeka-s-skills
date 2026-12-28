# Contributing

Thanks for helping make AI agents more useful for Omeka S. This is a community project; governance is deliberately light and nobody is assigned responsibilities without agreeing to them.

Be kind and constructive. Everything (issues, code, docs) is in English.

## Ways to contribute

- **Report a mistake** in a skill: open an "Incorrect or outdated skill guidance" issue with the upstream source that shows what is right.
- **Propose a skill**: open a "New skill proposal" issue first so scope and naming can be agreed before you invest time.
- **Improve tooling, tests, docs.**
- **Share real-world feedback**: where did an agent follow a skill and still go wrong?

## Proposing and scoping a skill

A good skill is an actionable workflow, not a copy of upstream documentation:

- It names the situations that should activate it ("Use when ...") and the inspection steps to run first.
- It has decision rules, common mistakes, security considerations and verification commands.
- It is verifiable against official documentation or source code for a named Omeka S (or tool) version.
- It is independent: it does not require another skill to function.
- Names are lowercase, hyphenated, prefixed `omeka-s-`, and match the directory.

Prefer fewer, excellent skills to many shallow ones. Unfinished ideas go in [docs/roadmap.md](docs/roadmap.md), not in `skills/`.

## Implementing

1. Fork, branch from `main`.
2. Read [AGENTS.md](AGENTS.md); it applies to humans too.
3. Research upstream first (docs, source at the target tag). Record sources in `docs/sources.json` and the skill's `references/`.
4. Write `skills/<name>/SKILL.md` (frontmatter limits: name <= 64 chars, description <= 1024, only supported fields) and move detail into `references/`. Keep `SKILL.md` concise (< 500 lines).
5. Add helper scripts only when they save real effort; standard library only; documented; read-only by default.
6. Add an eval scenario in `tests/evals/scenarios/` (an expected activation plus the guidance that must be present).
7. Run:

   ```bash
   make format     # explicit: applies Ruff, markdownlint and Biome fixes (CI never does)
   make generate   # README catalog and sources table
   make check      # read-only lint, validation, tests, generated files
   ```

   `make check` needs the development tools once: `python -m pip install -r requirements-dev.txt` (Python 3.11+), `npm ci`, and Docker or an `actionlint` binary. Without them, `make check-core` runs the standard-library subset. The tools are for contributors only; nobody needs them to install or use a skill.

## Pull requests and review

- One focused change per pull request; use the template.
- Explain how you verified claims (links to source files and versions; commands you ran). Say what you could not verify.
- CI must pass. Reviewers check accuracy against upstream first, then activation wording, then style.
- Do not include credentials, personal data, or content you do not have the right to share. Vendored upstream files keep their licence and a provenance note.

## Maintaining skills

- Upstream changes arrive as a maintenance issue from the scheduled workflow, with a draft pull request (branch `upstream-review`) that already records the new state. Review the linked diffs, commit the updates of the affected skills to that branch, and mark it as ready. In any other pull request, record the review with `python3 scripts/upstream_check.py mark-reviewed <id>`.
- Never push technical guidance straight to `main`.
- Releases follow semantic versioning; the public contract is in the README ("Versioning and stability"). Breaking it (renaming or removing a skill, changing a script's documented interface or the archive layout) needs a major version and a changelog note.

## What `make check` verifies (and does not)

It runs established tools (Ruff, markdownlint-cli2, Biome for JSON, actionlint, skillscheck, `skills-ref`) plus project-specific checks: frontmatter and specification limits, name/directory consistency, version consistency, size limits, relative links and referenced files, script syntax, unsafe execution patterns and accidental secrets, markdown hygiene, generated files, the source manifest, unit tests and eval scenarios. It does **not** prove that the guidance is technically correct or that an agent will use it well; reviewers and real-world use do that.

## Formatting rules of thumb

- Do not hand-format: run `make format`. It never touches the vendored Blueprint schema, and `tests/fixtures/blueprints/valid-demo.blueprint.jsonc` is excluded from Biome because it deliberately contains comments and trailing commas.
- Markdown rules allow long lines (descriptions, URLs, tables) and code blocks without a language. Front matter in `SKILL.md` is YAML that tools must not rewrite.
- Generated Markdown (README catalog, `docs/sources.md`) is produced already lint-clean; if you change a generator, run `make lint-markdown` after `make generate`.
