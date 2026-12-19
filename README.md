# Omeka S Agent Skills

[![CI](https://github.com/omeka-s-contrib/omeka-s-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/omeka-s-contrib/omeka-s-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/omeka-s-contrib/omeka-s-skills)](LICENSE)
[![Release](https://img.shields.io/github/v/release/omeka-s-contrib/omeka-s-skills?sort=semver)](https://github.com/omeka-s-contrib/omeka-s-skills/releases)
[![skills.sh](https://skills.sh/b/omeka-s-contrib/omeka-s-skills)](https://skills.sh/omeka-s-contrib/omeka-s-skills)

Community-maintained Agent Skills for [Omeka S](https://omeka.org/s/), the open-source web publishing platform for universities, galleries, libraries, archives, and museums.

These skills provide AI coding agents with practical, reusable knowledge for developing modules and themes, working with the REST API, managing instances, authoring Blueprints, testing, and deploying Omeka S.

Built on the open [Agent Skills](https://agentskills.io/) specification, they are designed to work across compatible AI agents without requiring a particular vendor or model.

> **Independent project.** This is a community initiative. It is not an official Omeka product and is not endorsed by the Omeka project or its maintainers.

## Quick installation

Requires Node.js 22.20 or later for the [Skills CLI](https://github.com/vercel-labs/skills).

```bash
# Project-local (installs into the current project)
npx skills add omeka-s-contrib/omeka-s-skills

# Global (available in every project)
npx skills add omeka-s-contrib/omeka-s-skills -g

# See what is available before installing
npx skills add omeka-s-contrib/omeka-s-skills --list
```

Non-interactive (scripts, CI, devcontainers): add `-y`, name the agents and skills explicitly, and optionally `--copy` (copy files instead of symlinking) and `--json` (machine-readable results; not combinable with `--list`):

```bash
npx skills add omeka-s-contrib/omeka-s-skills --skill '*' -a claude-code -a codex -y --copy
npx skills add omeka-s-contrib/omeka-s-skills --skill omeka-s-router -g -a claude-code -y --json
```

Try a skill once without installing it: `npx skills use omeka-s-contrib/omeka-s-skills@omeka-s-router` prints a ready-made prompt that embeds the skill (pipe it to your agent if you like).

> **skills.sh.** The directory at <https://skills.sh> builds its listing from installs reported by the Skills CLI; this repository's page is <https://skills.sh/omeka-s-contrib/omeka-s-skills>. The badge above is served by skills.sh and may show "resource not found" until its counters catch up. Installing with `npx skills add` does not depend on the directory.

Install one skill, or target one agent:

```bash
npx skills add omeka-s-contrib/omeka-s-skills --skill omeka-s-module-development
npx skills add omeka-s-contrib/omeka-s-skills -a claude-code
npx skills add omeka-s-contrib/omeka-s-skills -a codex
npx skills add omeka-s-contrib/omeka-s-skills --skill omeka-s-blueprints --skill omeka-s-cli -a cursor -y
```

Pin a release instead of the default branch: `npx skills add omeka-s-contrib/omeka-s-skills@v1.0.0`.

## Available skills

Every skill is independent: install any subset. The table below is generated from each `SKILL.md` (`make generate`).

<!-- skills:start -->

13 skills, version 0.3.0.

| Skill | What it covers |
| --- | --- |
| [`omeka-s-router`](skills/omeka-s-router/SKILL.md) | Classify an Omeka S project (core installation, module, theme, Blueprint, CLI extension, Docker setup) and its target version when the repository type is unclear or a task spans several areas, for example a module that ships a theme, a Blueprint and a compose file. |
| [`omeka-s-module-development`](skills/omeka-s-module-development/SKILL.md) | Develop, extend, debug, and package Omeka S modules (PHP, Laminas, Doctrine), including Module.php and AbstractModule, config/module.ini, module.config.php, service factories, event listeners, API adapters, entities, forms, controllers, routes, jobs, and the install/upgrade lifecycle. |
| [`omeka-s-theme-development`](skills/omeka-s-theme-development/SKILL.md) | Create, customize, and debug Omeka S themes, including config/theme.ini, theme settings, view/layout/layout.phtml, .phtml template overrides, resource page blocks, block templates, assets (CSS, JS, Sass), assetUrl, themeSetting, and packaging. |
| [`omeka-s-rest-api`](skills/omeka-s-rest-api/SKILL.md) | Query and change Omeka S content over its REST API and JSON-LD output, including /api/items, /api/item_sets, /api/media, authenticating with key_identity and key_credential or HTTP Basic auth, property searches, pagination, creating or updating records, uploading media, reading JSON-LD. |
| [`omeka-s-testing`](skills/omeka-s-testing/SKILL.md) | Plan, write, and run tests for Omeka S modules and themes, including PHPUnit with Omeka\Test\DbTestCase or AbstractHttpControllerTestCase, stubbing Omeka and Laminas classes, the application/test database.ini, fixtures, PHP lint and coding standards, GitHub Actions for PHP, and Playwright browser checks. |
| [`omeka-s-security`](skills/omeka-s-security/SKILL.md) | Review and harden Omeka S modules, themes, and deployments, including ACL and permissions, API access, user input, forms and CSRF, XSS escaping in .phtml templates, SQL and Doctrine queries, file uploads and media ingesters, API keys, config/database.ini, and file permissions. |
| [`omeka-s-cli`](skills/omeka-s-cli/SKILL.md) | Install, configure, administer, back up, migrate, and script Omeka S instances from the shell with the optional third-party Omeka-S-Cli (omeka-s-cli), including download or update core to the latest release (core:update, core:migrate), back up and restore SQL dumps (db:export, db:import), copy an instance to a new server, create config/database.ini, install modules and themes, manage users, API keys, sites, settings, vocabularies and items, check core:status. |
| [`omeka-s-blueprints`](skills/omeka-s-blueprints/SKILL.md) | Author, validate, deploy, export, and bundle Omeka S Blueprints, the community JSON format that declares an Omeka S environment (install, modules, themes, vocabularies, resource templates, users, sites, items). |
| [`omeka-s-playground`](skills/omeka-s-playground/SKILL.md) | Run Omeka S in the browser with the third-party Omeka S Playground (WebAssembly PHP) for demos, bug reproduction, and module, theme or pull request previews. |
| [`omeka-s-linked-data`](skills/omeka-s-linked-data/SKILL.md) | Work with Omeka S metadata as linked data, including RDF vocabularies (Dublin Core, schema.org, SKOS, custom vocabularies), importing vocabularies, resource templates, data types, JSON-LD output and @context, and portable references between installations with the community o-ref:id and o-ref:ref terms. |
| [`omeka-s-cli-extension`](skills/omeka-s-cli-extension/SKILL.md) | Add commands to the third-party Omeka-S-Cli from an Omeka S module using the omeka-s-contrib/omeka-s-cli-extension interfaces (implement OSC\Extension\Command, declare a Definition, register commands under the omeka_s_cli key in module.config.php, use Context, Input, Output and Reporter). |
| [`omeka-s-docker`](skills/omeka-s-docker/SKILL.md) | Run, build, and troubleshoot Omeka S in containers with Docker and Docker Compose, including Dockerfiles and compose.yaml for Omeka S, MySQL or MariaDB services, mounting modules and themes, persisting files and database volumes, and the community erseco/alpine-omeka-s image and its environment variables. |
| [`omeka-s-mutation-testing`](skills/omeka-s-mutation-testing/SKILL.md) | Apply mutation testing with Infection for PHP and StrykerJS for JavaScript or TypeScript in Omeka S modules and themes, then turn surviving mutants into stronger PHPUnit, Vitest, Jest or Mocha tests without changing production code. |

<!-- skills:end -->

## Example prompts

- "Inspect this repository and tell me what kind of Omeka S project it is, then list the Omeka S and PHP versions it targets."
- "Add a setting to this module's config form and a listener that shows it on the admin item page. Check the event names against Omeka S 4.3."
- "Write a Blueprint for a demo site with Common, a default-theme site, and one editor, and validate it."
- "Use the REST API to export every public item in item set 12, following pagination."
- "Review this module for ACL, XSS and CSRF problems and list findings with file and line."
- "Use mutation testing on this module (Infection for PHP, StrykerJS for JavaScript if there is any) with the existing test setup. Include uncovered mutants, start with security and data integrity, and strengthen the tests to kill the surviving mutants that matter, without changing production code, weakening assertions or suppressing mutants. Report comparable before-and-after scores, the survivors left, the tests added and any production bugs found."
- "Give me a Playground link that boots this module from its release ZIP."
- "Create a `docker compose` development stack for this module with a MariaDB service."

## Supported agents, tested versus specified

The skills are plain `SKILL.md` folders with no vendor-specific syntax, so any client that implements the [Agent Skills specification](https://agentskills.io/specification) can read them. That is *specified* compatibility. What this repository actually *tests* is narrower:

| Claim | How it is verified | Status |
| --- | --- | --- |
| Every skill passes the reference validator (`skills-ref validate`) | CI, on every push | Tested |
| `npx skills` (v1.11.0) lists all skills and installs them project-locally and globally (`-g`) for `claude-code`, `codex`, `cursor`, `github-copilot`, `gemini-cli`, and from a published release tag | CI `install-local` and `install-release` jobs | Tested (file layout only) |
| A given agent activates the right skill and follows it | Not part of regular CI. Opt-in real-agent evaluations in `tests/agent_evals/` were run with Claude Code and Codex for 1.0.0 ([results](docs/evaluation.md)) | **Measured for two agents, not verified by CI**; results depend on your agent and model |
| Helper scripts run on Python 3.9, 3.12 and 3.13 | CI | Tested. Python 3.8 was checked once locally and is the stated minimum; it is not in CI |
| Node.js for the Skills CLI | Node 22 in CI | Tested; the CLI states 22.20+ |

Where the Skills CLI puts files (verified by running it, `--copy`; `-g` is the user-level scope):

| Agent (`-a`) | Project install | Global install (`-g`) |
| --- | --- | --- |
| `claude-code` | `.claude/skills/` | `~/.claude/skills/` |
| `codex`, `cursor`, `github-copilot`, `gemini-cli` | `.agents/skills/` | `~/.agents/skills/` |

Other agents listed by the CLI (`npx skills add --help`) use their own directories; the CLI is the authority for those, and they are not tested here.

Limitations to be aware of:

- Whether and when an agent activates a skill depends on that agent; descriptions are written to help, not to guarantee it. The keyword-based tests in `tests/` are deterministic *proxies* for description quality, not agent evaluations.
- **Online use.** Installing needs network access (GitHub). Once installed, the skills are plain files and work offline, with these exceptions: the optional REST helper talks to your own Omeka S instance, `uv run`/`pipx run` for the schema validator download `jsonschema` the first time, and anything an agent decides to fetch from upstream.
- Skills never require another skill, an MCP server or Context7. Some include small helper scripts (Python 3.8+, standard library only, except the schema validator, which declares one pinned dependency for an isolated runner). The guidance still stands without running them.
- Where a skill references third-party tools (Omeka-S-Cli, the Playground, a container image) it says so. Those tools change faster than Omeka S core; confirm options with `--help` on your installed version.
- Skills describe the Omeka S 4.x line (verified against 4.3.0, with 4.2.x differences noted) and **not Omeka Classic**. Check your target version first: the `omeka-s-router` skill shows how.
- Structural validation in CI (`make check`) does not prove technical accuracy or agent performance.

## Versioning and stability

Releases follow [Semantic Versioning](https://semver.org/). From 1.0.0 the **public contract** is:

- **Skill names**: the 13 directory and `name` values listed above. A skill is not renamed or removed within a major version.
- **Installation paths and mechanisms**: `skills/<name>/` in this repository (what `npx skills add omeka-s-contrib/omeka-s-skills[@vX.Y.Z]` and manual copies use), and the release archives (`<skill>-<version>.zip` with the skill as its top-level folder, `omeka-s-skills-<version>.zip`, `SHA256SUMS`).
- **Helper scripts**: each `skills/*/scripts/*.py` path, its documented arguments and options, exit codes, and machine-readable output (`--json`, `--envelope`). Text output meant for people may change.

| Change | Version |
| --- | --- |
| Compatible corrections, upstream re-verification, maintenance | PATCH |
| Backward-compatible improvements: new skills, new script options or JSON fields, broader guidance | MINOR |
| Renaming or removing a skill, a script or a documented option; changing an exit code or the meaning of a JSON field; changing the archive layout | MAJOR |

Not part of the contract: the wording of `SKILL.md` and references, examples, which upstream versions the guidance targets (it follows Omeka S, Omeka-S-Cli and the other tools as they release), and repository tooling under `scripts/` and `tests/`. Skills guide agents; they do not make an agent's behaviour deterministic, and no compatibility with every agent is promised beyond the tested matrix below.

## Updating and removing

```bash
npx skills update                  # update installed skills
npx skills list                    # see what is installed
npx skills remove omeka-s-cli      # remove one skill
```

Project installs are recorded in `skills-lock.json`; commit it to share the exact set with your team (`npx skills install` restores it).

## Manual installation

Copy a skill folder (it must keep its name) into your agent's skills directory:

```bash
git clone https://github.com/omeka-s-contrib/omeka-s-skills.git
cp -R omeka-s-skills/skills/omeka-s-module-development ~/.claude/skills/        # Claude Code, global
cp -R omeka-s-skills/skills/omeka-s-module-development .agents/skills/          # Codex and others, project
```

Project-local installs travel with the repository and suit team conventions; global installs follow you across projects. Prefer project-local when a project targets a specific Omeka S version.

## Relationship with the Omeka S ecosystem

- **Official Omeka S**: core ([omeka/omeka-s](https://github.com/omeka/omeka-s)), the [developer documentation](https://omeka.org/s/docs/developer/), [modules](https://github.com/omeka-s-modules) and [themes](https://github.com/omeka-s-themes). The skills defer to these.
- **Community specifications** under [omeka-s-contrib](https://github.com/omeka-s-contrib): [Blueprints](https://github.com/omeka-s-contrib/omeka-s-blueprints), [`o-ref`](https://github.com/omeka-s-contrib/omeka-s-ref), [CLI extension interfaces](https://github.com/omeka-s-contrib/omeka-s-cli-extension).
- **Optional third-party tools**: [Omeka-S-Cli](https://github.com/GhentCDH/Omeka-S-Cli), the [Omeka S Playground](https://github.com/ateeducacion/omeka-s-playground), and container images such as [alpine-omeka-s](https://github.com/erseco/alpine-omeka-s).

Skills say which of these a statement comes from. Upstream sources and review status are in [docs/sources.md](docs/sources.md); a scheduled workflow reports upstream changes for human review.

## Development

`make` is the developer interface. There are two layers, so you can work without installing anything extra:

| Layer | Needs | Commands |
| --- | --- | --- |
| Core (standard library) | Python 3.8+ | `make check-core` (workflow policy, skill validation, tests, generated files), or `make validate`, `make test`, `make lint-policy` individually |
| Full (development tools) | `pip install -r requirements-dev.txt`, `npm ci`, Docker or `actionlint` | `make check` (what CI runs), `make lint`, `make format` |

None of the development tools is needed to install or use a skill. Their versions are pinned in `requirements-dev.txt`, `package.json` / `package-lock.json` and the Makefile (`ACTIONLINT_VERSION`), and Dependabot keeps them current.

```bash
make lint            # read-only: Ruff, markdownlint-cli2, Biome (JSON), actionlint, skillscheck, repository policy
make lint-python     # Ruff lint + format check
make lint-markdown   # markdownlint-cli2 on every Markdown file
make lint-actions    # actionlint on .github/workflows
make validate        # skill rules (stdlib) + skills-ref, the reference Agent Skills validator
make test            # unit tests, eval proxies, fixtures
make format          # APPLIES fixes (Ruff, markdownlint --fix, Biome) and regenerates generated files; never run by CI
make check           # lint + validate + tests + generated files; CI runs exactly this, without modifying files
make package         # build and verify release archives (dist/)
make integration     # opt-in: real Omeka S + Omeka-S-Cli in Docker
make integration-mutation  # opt-in: real Infection and StrykerJS on the disposable fixtures (Docker, Node.js)
```

Optional real-agent evaluations (bring your own agent command, never run in CI) are described in [tests/agent_evals/README.md](tests/agent_evals/README.md).

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) (for coding agents maintaining this repository).

## Contributing

Corrections, new skill proposals, and real-world feedback are welcome: open an issue (templates provided) or a pull request. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first. The roadmap is in [docs/roadmap.md](docs/roadmap.md). Security reports: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). The Blueprint JSON Schema copy under `skills/omeka-s-blueprints/assets/schema/` is MIT-licensed upstream content, vendored unchanged (see its README).

## Disclaimer

Community-maintained and provided as is. Always review changes an AI agent proposes, never run destructive commands against production instances without a backup, and keep credentials out of prompts and repositories.
