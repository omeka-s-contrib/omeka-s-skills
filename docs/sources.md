# Sources

Everything the skills state about Omeka S and its ecosystem comes from the sources below, read directly (documentation, release notes, and upstream source code). Context7 was used while writing them but is not needed to use them.

## Authority levels

Skills distinguish these categories; when you edit a skill, keep the distinction explicit:

| Level | Meaning | Examples |
| --- | --- | --- |
| Official | Omeka S core and the official developer/user documentation | `omeka/omeka-s`, `omeka/omeka-s-developer`, `omeka-s-modules`, `omeka-s-themes` |
| Community specification | Shared formats maintained by `omeka-s-contrib` | Blueprints, `o-ref`, CLI extension interfaces |
| Third-party tooling | Optional tools, not part of Omeka S | Omeka-S-Cli, Omeka S Playground, `erseco/alpine-omeka-s` |
| Project convention | One module or organisation's habits | ModuleTemplate stubs, image environment variables |
| Experimental | Documented as experimental or unreleased upstream | Image SQLite mode, `develop` branch features |

## Monitored upstream sources

The table is generated from [`sources.json`](sources.json) (`make generate`). A scheduled workflow compares each source with its last *reviewed* state and opens or updates one maintenance issue and one draft pull request that records the new state. "Reviewed" is only advanced by a human: by merging that pull request after reading the diffs, or with `python3 scripts/upstream_check.py mark-reviewed <id>`.

Infection and StrykerJS are monitored at release time. Review the release diff for changes to scoring, report formats, configuration and runtime requirements. For Pest documentation, only changes to `mutation-testing.md` on `5.x` trigger a content alert. Periodic review reminders still apply.

<!-- sources:start -->

| Source | Kind | Tracked | Reviewed | Affects |
| --- | --- | --- | --- | --- |
| [Omeka S core](https://github.com/omeka/omeka-s) | github-repo | releases, 12 file(s) | v4.3.0 (2026-12-19) | `omeka-s-router`, `omeka-s-module-development`, `omeka-s-theme-development`, `omeka-s-rest-api`, `omeka-s-testing`, `omeka-s-security`, `omeka-s-docker`, `omeka-s-mutation-testing` |
| [Omeka S developer documentation (source)](https://omeka.org/s/docs/developer/) | github-repo | `HEAD` head, 9 file(s) | 62b7813 (2026-12-19) | `omeka-s-module-development`, `omeka-s-theme-development`, `omeka-s-rest-api`, `omeka-s-security`, `omeka-s-linked-data` |
| [Omeka-S-Cli](https://github.com/GhentCDH/Omeka-S-Cli) | github-repo | releases, 21 file(s) | v1.0.1 (2026-12-19) | `omeka-s-cli`, `omeka-s-blueprints`, `omeka-s-linked-data`, `omeka-s-cli-extension`, `omeka-s-docker`, `omeka-s-router` |
| [Omeka S Blueprints](https://omeka-s-contrib.github.io/omeka-s-blueprints/) | github-repo | releases, 3 file(s) | v0.2.0 (2026-12-10) | `omeka-s-blueprints`, `omeka-s-playground`, `omeka-s-linked-data`, `omeka-s-cli`, `omeka-s-docker` |
| [Omeka S references (o-ref)](https://omeka-s-contrib.github.io/omeka-s-ref/) | github-repo | tags, 2 file(s) | - (2026-12-10) | `omeka-s-linked-data`, `omeka-s-blueprints` |
| [Omeka S CLI extension interfaces](https://github.com/omeka-s-contrib/omeka-s-cli-extension) | github-repo | tags, 4 file(s) | v0.2.0 (2026-12-10) | `omeka-s-cli-extension`, `omeka-s-cli` |
| [Omeka S Playground](https://github.com/ateeducacion/omeka-s-playground) | github-repo | 4 file(s) | - (2026-12-28) | `omeka-s-playground`, `omeka-s-blueprints`, `omeka-s-testing` |
| [Omeka S Playground PR preview action](https://github.com/ateeducacion/action-omeka-s-playground-pr-preview) | github-repo | tags, 2 file(s) | v1.2.0 (2026-12-10) | `omeka-s-playground` |
| [alpine-omeka-s (container image)](https://github.com/erseco/alpine-omeka-s) | github-repo | releases, 2 file(s) | v4.3.0 (2026-12-28) | `omeka-s-docker` |
| [Omeka S ModuleTemplate](https://github.com/ateeducacion/omeka-s-ModuleTemplate) | github-repo | 6 file(s) | - (2026-12-19) | `omeka-s-module-development`, `omeka-s-testing`, `omeka-s-mutation-testing` |
| [Agent Skills specification](https://agentskills.io/specification) | github-repo | `main` head, 3 file(s) | 83021e2 (2026-12-10) | `*` |
| [Skills CLI (vercel-labs/skills)](https://github.com/vercel-labs/skills) | github-repo | releases, 4 file(s) | v1.12.2 (2026-12-28) | `repo` |
| [Infection (PHP mutation testing)](https://infection.github.io/) | github-repo | releases | 0.35.16 (2026-12-19) | `omeka-s-mutation-testing` |
| [StrykerJS (JavaScript mutation testing)](https://stryker-mutator.io/docs/stryker-js/introduction/) | github-repo | releases | v10.3.0 (2026-12-28) | `omeka-s-mutation-testing` |
| [Pest (PHP testing framework, built-in mutation testing)](https://pestphp.com/docs/mutation-testing) | github-repo | releases, 1 file(s) | v5.5.0 (2026-12-21) | `omeka-s-mutation-testing` |
| [Pest documentation: mutation testing](https://pestphp.com/docs/mutation-testing) | github-repo | 1 file(s) | - (2026-12-19) | `omeka-s-mutation-testing` |

<!-- sources:end -->

## Other material consulted

- Agent Skills specification and conventions: <https://agentskills.io/specification>, <https://github.com/agentskills/agentskills> (including the `skills-ref` validator).
- Skills CLI and directory: <https://github.com/vercel-labs/skills>, <https://skills.sh/>.
- Repository patterns reviewed (architecture inspiration only, no content copied): [WordPress/agent-skills](https://github.com/WordPress/agent-skills), [soderlind/skills](https://github.com/soderlind/skills), [anthropics/skills](https://github.com/anthropics/skills), [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills).
- Omeka S representative modules and themes read for patterns: `omeka-s-modules/CSVImport`, `CSSEditor`; `omeka-s-themes/default`, `freedom`; `ateeducacion/omeka-s-ModuleTemplate`, `omeka-s-IsolatedSites`.
- Framework documentation retrieved through Context7: Omeka S (`/omeka/omeka-s`), Omeka S Blueprints (`/omeka-s-contrib/omeka-s-blueprints`), and the Skills CLI (`/vercel-labs/skills`). Where Context7 returned thin results, claims were verified against upstream source at the tag named in each skill's references.

## Existing Omeka S agent-skill initiatives

A search of GitHub (repositories and `SKILL.md` files mentioning Omeka) on 2026-12-10 found no existing public Omeka S Agent Skills collection. Some upstream projects ship their own agent guidance files (for example `AGENTS.md` in Omeka-S-Cli and the ModuleTemplate); those are repository-specific and complement, rather than duplicate, these skills.
