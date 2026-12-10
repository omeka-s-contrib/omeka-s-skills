# Omeka S Agent Skills

[![CI](https://github.com/omeka-s-contrib/omeka-s-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/omeka-s-contrib/omeka-s-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/omeka-s-contrib/omeka-s-skills)](LICENSE)
[![Release](https://img.shields.io/github/v/release/omeka-s-contrib/omeka-s-skills?sort=semver)](https://github.com/omeka-s-contrib/omeka-s-skills/releases)

Community-maintained Agent Skills for [Omeka S](https://omeka.org/s/), the open-source web publishing platform for universities, galleries, libraries, archives, and museums.

These skills provide AI coding agents with practical, reusable knowledge for developing modules and themes, working with the REST API, managing instances, authoring Blueprints, testing, and deploying Omeka S.

Built on the open [Agent Skills](https://agentskills.io/) specification, they are designed to work across compatible AI agents without requiring a particular vendor or model.

> **Independent project.** This is a community initiative. It is not an official Omeka product and is not endorsed by the Omeka project or its maintainers. This is an early release (`v0.x`): expect corrections as the skills meet real projects.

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

Install one skill, or target one agent:

```bash
npx skills add omeka-s-contrib/omeka-s-skills --skill omeka-s-module-development
npx skills add omeka-s-contrib/omeka-s-skills -a claude-code
npx skills add omeka-s-contrib/omeka-s-skills -a codex
npx skills add omeka-s-contrib/omeka-s-skills --skill omeka-s-blueprints --skill omeka-s-cli -a cursor -y
```

Pin a release instead of the default branch: `npx skills add omeka-s-contrib/omeka-s-skills@v0.1.0`.

## Available skills

Every skill is independent: install any subset. The table below is generated from each `SKILL.md` (`make generate`).

<!-- skills:start -->

12 skills, version 0.1.0.

| Skill | What it covers |
| --- | --- |
| [`omeka-s-router`](skills/omeka-s-router/SKILL.md) | Detect what kind of Omeka S project a repository or directory is (core installation, module, theme, Blueprint, CLI extension, Docker setup) and route the task to the right workflow. |
| [`omeka-s-module-development`](skills/omeka-s-module-development/SKILL.md) | Develop, extend, debug, and maintain Omeka S modules. |
| [`omeka-s-theme-development`](skills/omeka-s-theme-development/SKILL.md) | Create, customize, debug, and maintain Omeka S themes. |
| [`omeka-s-rest-api`](skills/omeka-s-rest-api/SKILL.md) | Query and manipulate Omeka S content through its REST API and JSON-LD output. |
| [`omeka-s-testing`](skills/omeka-s-testing/SKILL.md) | Plan, write, and run tests for Omeka S modules, themes, and instances. |
| [`omeka-s-security`](skills/omeka-s-security/SKILL.md) | Review and harden Omeka S modules, themes, and deployments for security. |
| [`omeka-s-cli`](skills/omeka-s-cli/SKILL.md) | Install, configure, administer, migrate, and automate Omeka S instances from the shell with Omeka-S-Cli (omeka-s-cli). |
| [`omeka-s-blueprints`](skills/omeka-s-blueprints/SKILL.md) | Author, validate, deploy, export, bundle, and maintain Omeka S Blueprints, the shared declarative JSON format that describes an Omeka S environment (install, modules, themes, files, vocabularies, resource templates, settings, users, sites, item sets, items). |
| [`omeka-s-playground`](skills/omeka-s-playground/SKILL.md) | Run Omeka S entirely in the browser with the Omeka S Playground (WebAssembly PHP) for demos, bug reproduction, module and theme previews, and pull request previews. |
| [`omeka-s-linked-data`](skills/omeka-s-linked-data/SKILL.md) | Work with Omeka S metadata as linked data. |
| [`omeka-s-cli-extension`](skills/omeka-s-cli-extension/SKILL.md) | Add commands to Omeka-S-Cli from an Omeka S module using the omeka-s-contrib/omeka-s-cli-extension interfaces. |
| [`omeka-s-docker`](skills/omeka-s-docker/SKILL.md) | Run, build, and troubleshoot Omeka S in containers with Docker and Docker Compose. |

<!-- skills:end -->

## Example prompts

- "Inspect this repository and tell me what kind of Omeka S project it is, then list the Omeka S and PHP versions it targets."
- "Add a setting to this module's config form and a listener that shows it on the admin item page. Check the event names against Omeka S 4.2."
- "Write a Blueprint for a demo site with Common, a default-theme site, and one editor, and validate it."
- "Use the REST API to export every public item in item set 12, following pagination."
- "Review this module for ACL, XSS and CSRF problems and list findings with file and line."
- "Give me a Playground link that boots this module from its release ZIP."
- "Create a `docker compose` development stack for this module with a MariaDB service."

## Supported agents and limitations

The skills are plain `SKILL.md` folders with no vendor-specific syntax. The Skills CLI installs them into each agent's skills directory; the CLI documents these agents (see its [supported agents](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)):

| Agent | `-a` name | Project directory | Global directory |
| --- | --- | --- | --- |
| Claude Code | `claude-code` | `.claude/skills/` | `~/.claude/skills/` |
| OpenAI Codex | `codex` | `.agents/skills/` | `~/.agents/skills/` |
| Cursor | `cursor` | `.agents/skills/` | `~/.cursor/skills/` |
| GitHub Copilot | `github-copilot` | `.agents/skills/` | `~/.copilot/skills/` |
| Gemini CLI | `gemini-cli` | `.agents/skills/` | `~/.gemini/skills/` |

Other Agent Skills-compatible agents work if they read `SKILL.md` folders; run `npx skills add ... --list` and see the CLI docs for the rest.

Limitations to be aware of:

- Whether and when an agent activates a skill depends on that agent; descriptions are written to help, not to guarantee it.
- Skills never require another skill, an MCP server, or network access. Some include small Python 3.8+ helper scripts (standard library only) that an agent may run if it can execute commands; the guidance still stands without them.
- Where a skill references third-party tools (Omeka-S-Cli, the Playground, a container image), it says so. Those tools change faster than Omeka S core; confirm options with `--help` on your installed version.
- Skills describe the Omeka S 4.x line (verified against 4.2.1). Check your target version first: the `omeka-s-router` skill shows how.
- Structural validation in CI (`make check`) does not prove technical accuracy or agent performance.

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

Requires Python 3.9+ (standard library only for the checks). Optional: `jsonschema` and `skills-ref` (see `requirements-dev.txt`, Python 3.11+ for `skills-ref`).

```bash
make validate    # validate every skill and repository rule
make test        # unit tests, activation evals, fixtures
make lint        # script syntax and markdown hygiene
make generate    # regenerate README catalog and docs/sources.md
make check       # everything CI runs, offline
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) (for coding agents maintaining this repository).

## Contributing

Corrections, new skill proposals, and real-world feedback are welcome: open an issue (templates provided) or a pull request. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first. The roadmap is in [docs/roadmap.md](docs/roadmap.md). Security reports: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). The Blueprint JSON Schema copy under `skills/omeka-s-blueprints/assets/schema/` is MIT-licensed upstream content, vendored unchanged (see its README).

## Disclaimer

Community-maintained and provided as is. Always review changes an AI agent proposes, never run destructive commands against production instances without a backup, and keep credentials out of prompts and repositories.
