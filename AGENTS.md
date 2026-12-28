# AGENTS.md

Instructions for coding agents maintaining **Omeka S Agent Skills**: a community collection of [Agent Skills](https://agentskills.io/specification) for Omeka S. This is an independent project, not an official Omeka product.

## Layout

- `skills/<name>/SKILL.md` is the canonical source of every skill's metadata. `references/` holds detail, `scripts/` small helpers (Python 3.8+, standard library only), `assets/` templates and vendored fixtures.
- `scripts/` repository tooling, `tests/` unit tests, fixtures and eval scenarios, `docs/sources.json` the upstream source manifest, `VERSION` the single version number.
- `README.md` catalog and `docs/sources.md` table are **generated**: edit `SKILL.md` / `docs/sources.json`, then run `make generate`.

## Principles

1. **Read upstream before changing technical guidance.** Prefer authoritative documentation and source code. Use Context7 when available (resolve the library id first), then verify against the upstream source at the tag you target when docs are thin or ambiguous. Skills must stay useful without Context7.
2. **Never invent** APIs, CLI options, classes, config keys, event names, or schema fields. If you cannot verify something, leave it out or say it is unverified.
3. **Record sources.** Add or update the entry in `docs/sources.json` (URL, tracked files, affected skills) and note the version you checked in the skill's reference file. After a human has reviewed an upstream diff, run `python3 scripts/upstream_check.py mark-reviewed <id>`.
4. **Detect the target Omeka S version before making compatibility assumptions.** Current skills are verified against Omeka S 4.3.0 (and still describe 4.2.x where the two differ).
5. **Label authority.** Distinguish official Omeka S behaviour, community specifications (Blueprints, `o-ref`, CLI extension), optional third-party tooling (Omeka-S-Cli, Playground, container images), project-specific conventions, and experimental features. Never present one image's, module's or organisation's conventions as Omeka S standards.
6. **Descriptions drive activation.** Every `description` says what the skill does and when to use it ("Use when ..."), with the keywords users actually type. Max 1024 characters.
7. **Follow the Agent Skills specification.** Only supported frontmatter fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`); `name` equals the directory; `SKILL.md` under 500 lines and about 5,000 tokens; references one level deep, relative paths only; no optional directory unless it has useful files.
8. **Skills are independent.** A skill must work without any other skill installed. It may name another skill as advice but never link to its files.
9. **Keep scripts portable and minimal.** Standard library only, documented usage in a module docstring, read-only unless the skill says otherwise, no network except where inherent (and then GET only, secrets from environment variables). No `shell=True`, `eval`, or pipe-to-shell installs.
10. **Use Omeka S and upstream PHP conventions** (PSR-2 style, Laminas/Doctrine idioms, Omeka's `Module.php` patterns). Do not import WordPress-specific standards or terminology.
11. **Preserve backward compatibility** of the public contract (README, "Versioning and stability": skill names, install paths, documented script interfaces, archive layout) within a major version; prefer adding to renaming.
12. **English only** for code, comments, documentation, issues and pull requests.
13. **Never expose credentials** and never run destructive operations (deploys with `--force`, deleting modules/users/sites, `docker compose down -v`, `core:update`) without explicit authorisation. Examples use placeholders and environment variables.
14. **Be honest about verification.** Keyword-based tests are proxies, not agent evaluations; real-tool claims (CLI behaviour, versions) are verified by running the tool in a disposable environment when practical. Say which commands you ran. Structural validation does not prove technical accuracy.

## Workflow

```bash
make check      # lint (read-only) + validate + tests + generated files; run before every pull request
make format     # the ONLY command that rewrites files (Ruff, markdownlint --fix, Biome); then re-run make check
make generate   # after changing SKILL.md descriptions or docs/sources.json
make check-core # standard-library subset, for environments without the development tools
make package    # (optional) build release archives into dist/ and verify them
make integration  # (optional) real Omeka S in Docker; needs Docker and network
```

Development tools (Ruff, skillscheck, skills-ref, jsonschema via `pip install -r requirements-dev.txt`; markdownlint-cli2 and Biome via `npm ci`; actionlint via binary or Docker) are pinned and **never** required to install or use a skill. Do not add Node or Python dependencies to a skill.

Tooling boundaries, to avoid overlap: Ruff owns Python, markdownlint-cli2 owns Markdown, Biome owns JSON/JSONC only (not Markdown or YAML), actionlint owns workflow syntax, `skills-ref` is the reference specification validator, skillscheck adds advisory skill-quality checks, and `scripts/lint.py` and `scripts/validate_skills.py` hold only project-specific policy (workflow security policy, version and licence consistency, vendored-file integrity, generated files). Never reformat the vendored schema in `skills/omeka-s-blueprints/assets/schema/`, and keep the deliberately unusual JSONC fixture excluded from Biome.

When adding or changing a skill: update its `references/`, add or adjust an eval scenario in `tests/evals/scenarios/` (deterministic keyword proxy) and, for behaviour that only a real agent can show, a case in `tests/agent_evals/evals.json`, update `docs/sources.json` if a new upstream source is used, run `make generate && make check`, and describe the verification in the pull request.

## Releases

Semantic versioning, tags `vX.Y.Z`. Bump `VERSION` and every skill's `metadata.version` together, add a `## [X.Y.Z] - YYYY-MM-DD - Subtitle` entry to `CHANGELOG.md`, merge, then push the tag; the Release workflow validates, builds archives with checksums and publishes. A release's title is its tag alone (`vX.Y.Z`), with no project name or subtitle; the subtitle stays in the changelog. Do not tag unvalidated commits. Never force-push or rewrite published tags.

## Upstream monitoring

`.github/workflows/upstream-check.yml` compares each source in `docs/sources.json` with its reviewed state and keeps one open maintenance issue up to date, with a draft pull request (branch `upstream-review`) that only records the new state. It does not edit skills: commit the updates to that branch. Never merge the draft without reviewing the diffs, because that would hide them. Any AI-assisted update must arrive as a pull request, pass `make check`, and be reviewed by a person before merging.
