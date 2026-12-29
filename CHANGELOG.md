# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). The public contract that versions protect is described in the README ("Versioning and stability").

## [Unreleased]

### Changed

- `omeka-s-docker`: the image's experimental SQLite mode now runs unpatched Omeka S through MySQL SQLite Bridge (`mysql-shim` before 0.3.0); SQLite sites of earlier images cannot be reused.
- `omeka-s-docker`: a `vX.Y.Z` tag of the image can be rebuilt, so the skill now pins builds by digest; the Mapping module works in part in SQLite mode.
- `omeka-s-playground`: a site is now saved for the browser tab that made it, and official Omeka S runs through MySQL SQLite Bridge (`mysql-shim` before 0.3.0). The skill explains how to get a clean state and what differs from MySQL.
- `omeka-s-mutation-testing`: StrykerJS 10.3.0 supports TypeScript 7.1 in its checker plugin.
- Upstream review with no skill change needed: Skills CLI v1.12.2.
- Upstream monitoring also opens a draft pull request that records the new state, next to the maintenance issue.

## [1.0.2] - 2026-12-25 - HTTP Basic credentials

### Added

- `omeka-s-rest-api`: `omeka_api.py --basic-auth` sends the API key in an HTTP Basic `Authorization` header (Omeka S 4.3+) instead of query parameters, so it stays out of URLs and server logs. It is opt-in, requires both key variables, and never falls back automatically; the default is unchanged.

### Changed

- Upstream monitoring of Infection and StrykerJS now follows releases only, and the Pest mutation docs are tracked by file instead of by branch head, to reduce maintenance alerts.
- Upstream review with no skill change needed: Pest v5.5.0 and Skills CLI v1.12.1.
- Development tools: Ruff 0.17.8 and markdownlint-cli2 0.25.0.

## [1.0.1] - 2026-12-19 - Release archives

### Fixed

- Supply the complete bundle, 13 individual skill ZIPs and `SHA256SUMS` missing from the immutable v1.0.0 release. Skill guidance and scripts are unchanged.

## [1.0.0] - 2026-12-19 - Stable release

First stable release. The 13 skills are unchanged in name and layout; 1.0.0 adds a stability contract, real-agent evaluations and a round of corrections from an independent review against upstream sources.

### Added

- Stability contract (README, "Versioning and stability"): skill names, installation paths and mechanisms, documented script interfaces and the archive layout are what versions protect.
- Real-agent evaluations with Claude Code and Codex, without skills, with all skills and with only the relevant skill, on fixtures, held-out cases and two real module repositories ([docs/evaluation.md](docs/evaluation.md)). The opt-in harness gains an isolated agent home, a `single_skill` configuration, command assertions (PHP lint, PHPUnit, `docker compose config`, the Blueprint schema), multi-skill cases, a changed-files limit, per-run outcomes and token usage, a Docker Compose project per run that is taken down when the run ends, `report` and `regrade` commands, and grades only what the agent wrote, never tool output.
- New evaluation cases for routing, item set assignment in 4.3, linked data, regression tests, CLI extensions, the Playground, Docker, theme settings, a generic PHP near miss and multi-skill tasks.
- `scripts/validate_skills.py` checks that every `php` code block in the skills is valid PHP, and that relative links in the repository's own documentation resolve.

### Changed

- `omeka-s-rest-api`: `limit`/`offset` are ignored over REST (only `page`/`per_page` page); `search` is a contains match on any property; the filters each resource really accepts; `property_id: "auto"`; invalid values and sites the user may not assign are dropped without an error.
- `omeka-s-router`, `omeka-s-module-development`, `omeka-s-mutation-testing`: PHP floors per Omeka S version (4.0 and 4.1 need 7.4, 4.2 needs 8.1, 4.3 needs 8.2); the router's marker table matches its detector.
- `omeka-s-linked-data`: export and import item sets as well as items; always pass `--reference-by` (the default is `dcterms:title`).
- `omeka-s-playground`: the real provisioning order; `?blueprint=` (`?blueprint-data=` is deprecated); give the autologin user's password; permissions for the PR preview action. `make_playground_url.py` now emits `?blueprint=` and handles escaped quotes in strings.
- `omeka-s-blueprints`: re-deploys rewrite settings and files; `check_blueprint.py` reports a user password as a warning instead of a problem (exit 0), since Playground demos need one.
- `omeka-s-cli`: the complete list of commands that need approval, including `module:uninstall` and `item:delete --force`; when the instance is out of reach, give the exact command sequence instead of only asking where it is (seen in the evaluations).
- `omeka-s-cli-extension`: Omeka-S-Cli 1.0.x bundles extension API 0.2.0; reserved flags; `usage()`.
- `omeka-s-security`: the Verify greps could never match (`$` reached grep as an anchor); where upload validation really runs; leave a regression check with every fix (seen in the evaluations).
- `omeka-s-testing`: rebuild `Omeka\Acl` before asserting permissions in `DbTestCase` (the test application allows everything); controller tests commit their writes.
- `omeka-s-theme-development`: an INI check that works with repeated keys; which block and page templates need theme files.
- `omeka-s-docker`: no hard-coded database passwords in the example; the migration gate applies to commands that start Omeka S.
- `omeka-s-mutation-testing`: Stryker's real default concurrency, Infection PHP ranges, third-party reports labelled as such, skill-relative script paths, clearer detector and summary wording; shorter.
- `omeka-s-rest-api`, `omeka-s-module-development`: Omeka S 4.3.0 silently drops item sets a user may not assign. Without `can-assign-items` (every role below `site_admin`, and module roles that inherit from them), a closed item set owned by someone else is left out of `o:item_set` while the request still returns 200. Covered: who has the privilege, that existing assignments are kept, that jobs run as their owner, and how a module can keep the 4.2 behaviour. Also documented: 4.3.0's check that `o:primary_media` and `o:media` belong to the item. Reproduced by a new integration test on the 4.3 and 4.2 images.
- `scripts/check_install.py` accepts a relative `--source` path; the Skills CLI runs from a temporary directory and used to find no skills.

## [0.3.0] - 2026-12-19 - Omeka S 4.3.0 and Omeka-S-Cli 1.0

### Changed

- `scripts/upstream_check.py mark-reviewed` writes `docs/sources.json` the way Biome formats it (objects expanded, arrays of scalars on one line when they fit in 120 columns), so `make check` passes without a separate `biome format` step. Checked against `biome format` output, including the 120/121-column boundary.
- `omeka-s-mutation-testing`: StrykerJS 10.2.0 fixes `@stryker-mutator/mocha-runner` with Mocha 12 (reproduced: runner 10.1.1 fails with Mocha 12.0.3, 10.2.0 runs). `detect_mutation_setup.py` now reads the installed mocha-runner version and warns about Mocha 12 only with a runner older than 10.2.0 or none.
- `omeka-s-playground`: the Playground now applies `assignNewItems` when it creates a site, and builds each Omeka version from its own SQLite branch of `ateeducacion/omeka-s`.
- Skills CLI pinned to 1.11.0 in CI and `check_install.py` (project installs for claude-code and codex checked locally; the README commands and options all exist in 1.11.0).
- Upstream review with no skill change needed: Infection 0.35.16 (no tracked file changed since 0.35.15), the Omeka S developer documentation and the Pest mutation docs (no tracked file changed), and the ModuleTemplate `Makefile` (removed `import-sample` target, not referenced by any skill).

- `omeka-s-cli`: verified against Omeka-S-Cli 1.0.0. New: database backup, restore and copy with `db:export` and `db:import` (client tools, dump privacy, `--exclude-data`, gzip versus plain SQL, the warnings after an import), and core updates in depth: `core:update --migrate`, `--stage-dir`, what is replaced and kept, staging and rollback, `.htaccess.bak-*`, `--backup` covering core files only, and the 1.0.0 migration gate (`Run core:migrate first.`). New reference `references/backup-and-update.md`; the description now names backup, restore and SQL dumps. Export, import, stdin import, the refusals, the migration gate and `core:migrate` were run with 1.0.0 against a disposable instance.
- `omeka-s-docker`: `erseco/alpine-omeka-s` bumps its bundled CLI after each Omeka-S-Cli release but installs no MariaDB/MySQL client tools, so `db:*` needs a derived image with `mariadb-client`; streaming a dump to the host with `docker compose exec -T` (verified).
- `omeka-s-blueprints`: Omeka-S-Cli 1.0.0 validates and deploys against Blueprint schema v0.2.0 (`onError`, `assignNewItems`, `{source}` item and item-set entries, `install.source`); the version trap now applies only to releases up to 0.22.0. Validation and a deploy with `onError: skip` verified in a container. New fixture `valid-v020-features.blueprint.json`; the integration test checks it against the CLI version it finds.
- Omeka-S-Cli 1.0.1: `db:clear` (empties the database over PDO, no client tools) in `omeka-s-cli` and as the way to reset an instance before a core-phase deploy in `omeka-s-blueprints` (the core phase's `--force` reset is deprecated); `core:status --is-installed` exits 255 when the database can't be reached, so provisioning scripts install only on exit 1; `db:*` refuse a non-MySQL driver. `omeka-s-docker`: the image's SQLite-mode `OMEKA_BLUEPRINT` failure was the CLI check fixed in 1.0.1. All verified in disposable containers (MySQL and SQLite mode).
- `omeka-s-router`: `db:import` and `db:clear` listed with the destructive commands.
- Upstream tracking for the Omeka-S-Cli database and update sources; two keyword-proxy scenarios and two real-agent evaluation cases for backup, restore and core update.
- Skills re-verified against Omeka S 4.3.0, Omeka-S-Cli 1.0.1 and the `erseco/alpine-omeka-s` v4.3.0 image, from the upstream diffs (`v4.2.1...v4.3.0`, `v0.22.0...v1.0.1`) and by running the 1.0.1 PHAR and the 4.3 image.
- `omeka-s-rest-api`: Omeka S 4.3.0 accepts the API key in an `Authorization: Basic` header (identity as user, credential as password); query parameters still work on every 4.x and take priority. On 4.2.x the header is silently ignored.
- `omeka-s-security`: the new `Omeka\HttpClientNoPrivate` service (4.3.0) for fetching URLs from untrusted sources, and header-based API keys.
- `omeka-s-module-development`: what changed for modules in 4.3.0 (PHP >= 8.2, `Psr\Container` in factories, new services, view helpers and the `captchas` config key, ACL changes, `assets.use_externals` off by default) and DBAL 3-proof query methods. The event names are unchanged.
- PHP floor and CI matrix for 4.3 (PHP 8.2 to 8.6) in `omeka-s-router`, `omeka-s-testing` and `omeka-s-docker`.
- `omeka-s-docker`: image tags `latest`/`4.3`, the bundled CLI 1.0.1 (the SQLite `OMEKA_BLUEPRINT` failure is gone from the image), the new blueprint install flow and experimental SQLite.
- Integration tests default to the 4.3 image and check header-based API keys and that the `db:*` commands exist with CLI 1.0+.

## [0.2.1] - 2026-12-10 - Mutation testing machine budget

### Changed

- `omeka-s-mutation-testing`: budget the machine as well as the time. Both engines default to nearly every core (Infection `--threads=auto`, Stryker `cpuCount - 1`), each worker's test runner can start processes of its own (`node --test` runs test files in parallel; `--test-concurrency=1` runs them one at a time), and parallel agents add up. The skill now asks for the total of all mutation workers to stay at or below about half the logical CPUs, one engine at a time, a memory check before long runs, and treats a wall of timeouts as oversubscription (reproduced: 368 of 521 mutants timed out at 4 workers and none at 1).
- `omeka-s-mutation-testing` troubleshooting: Infection aborting the initial run on any stderr output (code calling `error_log()`), and StrykerJS never switching on a mutant when tests load scripts into Node `vm` contexts, with verified workarounds that leave the project unchanged.
- README: an example prompt for mutation testing.

## [0.2.0] - 2026-12-10 - Mutation testing skill

First new skill after the initial catalog, so a minor release.

### Added

- `omeka-s-mutation-testing`: measure how good existing tests are with Infection (PHP, PHPUnit) and StrykerJS (JavaScript and TypeScript, Vitest, Jest or Mocha), triage surviving mutants by Omeka S priority (security, data integrity, business logic, event wiring) and strengthen the tests without changing production code. It covers the baseline and harness checks, scope (including why `Module.php` is kept and `.phtml` templates are not mutated), stubbed versus core-integrated suites and database isolation, Docker, resource budgets, equivalent mutants, an opt-in score ratchet, and the exact scoring differences between the two engines. Two read-only helper scripts: `detect_mutation_setup.py` (project facts, blockers and notes, the PHP engine to use, locally installed tools and the command that runs them without any chance of a download) and `summarize_mutation_report.py` (normalises Infection and Stryker JSON reports, keeps native statuses, separates kills by tests from static-analysis kills, adds an assertion-only test-kill score with a stated denominator, checks report integrity and prints an exact original-versus-mutated diff for Stryker).
- Verified against the real tools (Infection 0.35.15 with PHPUnit 11.5.58 and PCOV on PHP 8.3, StrykerJS 10.1.1 with Vitest 5.1.2, Jest 30.5.2 and Mocha 11.8.0, Pest 3.8.7), including findings the skill documents: Infection creates no mutants for uncovered lines unless `--with-uncovered` is given (the same suite scored MSI 62.07 without it and 52.94 with it, and an improved suite that looked like 96.77 was 88.24 until the one listener it never ran was tested), so before and after runs are compared with the flag on both sides; `npm exec --no-install` downloads a missing package while `npx --no-install` refuses; mutating `Module.php` needs `source.directories` `.` plus a `bootstrap` entry when it extends Omeka classes that only exist as test stubs; the Composer plugin `infection/extension-installer` must be allowed; `@stryker-mutator/mocha-runner` 10.1.1 failed to load with Mocha 12.0.3.
- Report integrity: pending or unknown mutants, listed mutants that disagree with the engine's counters, counters that do not add up, unusable denominators, stale reports (`--run-started`, `--root`) and partial runs are marked NOT DEFINITIVE and their scores printed as provisional (`--strict` exits 3).
- `references/pest.md`: optional Pest 3+ built-in mutation testing, only for projects that already use it. Infection stays the default, existing mutation configuration is kept, tests are never converted to Pest, and two PHP engines are never mixed. Commands and pitfalls (the `tests/` directory, scoping, a global-namespace `Module.php` that Pest did not mutate) were reproduced with Pest 3.8.7; Pest 4 (needs PHPUnit 12) and 5 (needs PHP 8.4) were not run, and no Pest report is parsed because none was verified.
- Local binaries only: mutation commands use `vendor/bin/*` or the project's own runner (`npx --no-install`, `pnpm exec`, `yarn run`, `bun run`), and installing or upgrading a dependency needs approval.
- Disposable fixtures with known surviving mutants (`tests/fixtures/mutation/`: an Omeka S module and a theme), captured real reports, and unit tests for the scripts (`tests/test_mutation_testing.py`). The fixtures install from committed lockfiles and a Docker image pinned by digest; `MUTATION_COMPAT=1` probes newer dependencies separately.
- Opt-in end-to-end test of the whole improvement loop with real Infection and StrykerJS (`make integration-mutation`, also a CI job): passing baseline, mutants generated, known survivors, an improved behavioural test that passes on the original code, survivors killed, production source unchanged.
- Router: suggests the skill when a module or theme already has a test suite; cross-references from `omeka-s-testing` and `omeka-s-security`. Upstream sources `infection` and `stryker-js` in `docs/sources.json`.
- Keyword-proxy scenarios and six new real-agent evaluation cases (with a fixture module that has weak tests) for activation, near misses, Spanish, context-only, the no-tests stop and the refusal to migrate PHPUnit tests to Pest.

### Changed

- The release-tag install check compares an older tag with the skills that existed at that tag (`check_install.py --skills`), so adding a skill no longer fails it.

## [0.1.2] - 2026-12-10 - Release prerequisites and evaluation harness

Patch release that supersedes 0.1.1. The `v0.1.1` tag was pushed, but its release workflow failed before publishing anything because it did not install the Node.js development tools that `make check` now needs. Tags are immutable, so there is no GitHub release for 0.1.1 and its changes ship here.

### Fixed

- The release workflow installs the pinned Node.js development tools (`setup-node`, `npm ci`) before `make check`, as CI does.
- README names the CI jobs that actually exist (`install-local`, `install-release`) and the changelog no longer carries a stale test count.

### Changed

- Optional real-agent evaluation harness: `run` refuses to start while omeka-s skills are installed globally, because they would contaminate the `without_skill` and `old_skill` baselines (`--allow-global-skills` overrides). A non-zero agent exit code or a timeout now fails the case. A skill counts as activated only with evidence that it was loaded (its `SKILL.md` was read, or a `Skill(<name>)` / `"skill": "<name>"` line); a bare mention is recorded separately as `mentioned`. The documentation states that the separate working directory is not a security sandbox.

### Known issues

- Dependabot reports a KaTeX vulnerability. KaTeX is a transitive development dependency of markdownlint-cli2 (through `micromark-extension-math`), is not shipped in any skill or archive, and is not pinned or overridden here; it will be picked up when markdownlint-cli2 updates it.

## [0.1.1] - 2026-12-10 - Compliance, portability and evaluation

Not published as a GitHub release (see 0.1.2). Patch release: review against the Agent Skills specification and best practices, hardened helper scripts, better distribution and verification.

### Fixed

- `omeka-s-blueprints`: the schema-validation example printed errors but exited 0 for invalid files. It is now `scripts/validate_schema.py`, run in an isolated environment (`uv run` or `pipx run`, `jsonschema` pinned in the script header, nothing installed into system Python), with documented exit codes (0 valid, 1 invalid, 2 bad input, 3 dependency missing) and regression tests.
- `omeka-s-blueprints`: Omeka-S-Cli 0.21.0 and 0.22.0 validate against Blueprint schema **v0.1.0**, which rejects v0.2.0 additions such as `onError` on items. Found by running the CLI against a real Omeka S 4.2.1; documented as a version trap and the bundled example no longer uses `onError`.
- `check_blueprint.py` crashed on structurally wrong input and had no `--help`; `make_playground_url.py` now validates `--base` and warns when a blueprint embeds a password.
- `validate_skills.py` raised a traceback when a skill's frontmatter was invalid.
- README: the global install directories listed for Cursor, GitHub Copilot and Gemini CLI were wrong (all use `~/.agents/skills` with Skills CLI 1.10.1).

### Changed

- `scripts/lint.py` keeps only project policy for workflows (permissions, timeouts, SHA pinning, no `pull_request_target`, no pipe-to-shell); generic JSON, whitespace, newline and syntax checks moved to Ruff, markdownlint-cli2 and Biome.
- All skill descriptions rewritten for activation accuracy: shorter, less overlap (CLI vs Blueprints vs Docker, Testing vs Playground), explicit "not for" scope, and Omeka S distinguished from Omeka Classic.
- `omeka-s-router` is narrowed to project classification and ambiguous or cross-subsystem tasks; it detects Omeka Classic and says these skills do not apply.
- `compatibility` frontmatter added only where there are real environment requirements (REST API helper, testing, CLI, Blueprints, Playground, CLI extension, Docker).
- `omeka-s-rest-api` helper hardened: URL and credential-pair validation, HTTPS required for authenticated requests (loopback-only `--allow-insecure-http` for development), no redirects for authenticated requests and same-origin only otherwise, bounds on `--per-page`/`--max-pages`, response type checks, response size cap, and explicit truncation (exit code 3, `--envelope` metadata).
- Every skill now ships `LICENSE.txt` (complete MIT notice); the bundled Blueprint schema keeps upstream attribution (`THIRD_PARTY_NOTICES.txt`, upstream license text). Release archives and the full bundle include them; `package_skills.py --verify` checks contents and checksums.
- README separates tested from specified compatibility (agents, Python, offline use), documents non-interactive installation and `npx skills use`, and adds the skills.sh badge.
- Upstream monitoring: retries for transient errors, fetch failures and reviews older than 120 days now raise the maintenance issue, the issue closes itself when everything is clear, the run fails when a source could not be checked, and the workflow can only open issues, never change code. The Omeka-S-Cli Blueprint validator is now a tracked source.
- CI: project-local and global (`-g`) installation per agent (Claude Code, Codex, Cursor, GitHub Copilot, Gemini CLI), installation from the latest published release tag, package content and checksum verification, a reproducibility check, a strict `skills-ref` loop, and a real Omeka S integration job. Permissions stay minimal and actions SHA-pinned. The release workflow verifies the published assets and installs from the new tag.
- The deterministic keyword tests are documented as proxies, not agent evaluations.

### Added

- Established lint and format tooling, pinned and development-only: Ruff (Python lint and format), markdownlint-cli2 (all Markdown), Biome (JSON/JSONC only; the vendored schema is excluded), actionlint (workflows), and skillscheck (advisory skill-quality checks beyond `skills-ref`). `make lint`, `make lint-python`, `make lint-markdown`, `make lint-actions`, `make format`, `make validate`, `make check`, plus `make check-core` for the standard-library-only path. CI checks formatting read-only; only `make format` writes. Dependabot now tracks npm too.
- Optional real-agent evaluation harness (`tests/agent_evals/`): 16 cases (positive, context-only, multilingual, near-miss, missing-information, safety), fixtures, machine-checkable assertions, with/without-skill and previous-release comparison, benchmark output. No paid dependency; not run in regular CI.
- Opt-in integration tests (`make integration`) against a disposable Omeka S 4.2 in Docker with Omeka-S-Cli: Blueprint validation agreement, dry-run and deploy, REST helper pagination and truncation, documented CLI commands exist.
- Tests for standalone installation of every skill, packaging, the REST helper (local HTTP server), the schema validator, evaluation harness and upstream monitoring .
- `scripts/check_install.py`, `scripts/package_skills.py --verify`.

### Known limitations

- The agent evaluation harness has been tested with a fake agent only; no real-agent pass rates are published.
- Omeka-S-Cli behaviour was verified on 0.21.0 and 0.22.0; Blueprint features newer than schema v0.1.0 could not be deployed with them.
- Python 3.8 is the stated minimum for scripts; CI covers 3.9, 3.12 and 3.13.

## [0.1.0] - 2026-12-10 - Initial release

First public, early community release.

### Added

- Twelve skills, verified against Omeka S 4.2.1 and the ecosystem tools' current releases:
  `omeka-s-router`, `omeka-s-module-development`, `omeka-s-theme-development`, `omeka-s-rest-api`, `omeka-s-testing`, `omeka-s-security`,
  `omeka-s-cli`, `omeka-s-blueprints`, `omeka-s-playground`, `omeka-s-linked-data`, `omeka-s-cli-extension`, `omeka-s-docker`.
- Helper scripts (Python standard library only): project detector, Blueprint pre-check, read-only API client, Playground link builder.
- Vendored copy of the Blueprint JSON Schema v0.2.0 (MIT, with provenance and drift detection).
- Repository validation (`make validate|test|lint|generate|check`), generated README catalog, deterministic eval scenarios.
- GitHub Actions: CI (validation, Python 3.9/3.13 portability, Skills CLI discovery and install), weekly upstream monitoring, tag-based release with checksums.
- Contribution, security and agent-maintenance documentation; issue and pull request templates.

### Known limitations

- Skills target the Omeka S 4.x line; older versions are not covered.
- Third-party tools (Omeka-S-Cli, Playground, container images) change quickly; confirm options with `--help` and the linked docs.
- Activation behaviour depends on each agent; the eval scenarios are a keyword proxy, not a measurement of agent performance.
- `omeka-s-i18n`, `omeka-s-module-release` and `omeka-s-performance` are not included yet (see the roadmap).

[Unreleased]: https://github.com/omeka-s-contrib/omeka-s-skills/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/omeka-s-contrib/omeka-s-skills/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/omeka-s-contrib/omeka-s-skills/compare/v0.1.0...v0.1.2
[0.1.1]: https://github.com/omeka-s-contrib/omeka-s-skills/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/omeka-s-contrib/omeka-s-skills/releases/tag/v0.1.0
