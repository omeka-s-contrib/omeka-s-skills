# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/). Before 1.0, minor versions may contain breaking changes to skills or scripts.

## [Unreleased]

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

[Unreleased]: https://github.com/omeka-s-contrib/omeka-s-skills/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/omeka-s-contrib/omeka-s-skills/releases/tag/v0.1.0
