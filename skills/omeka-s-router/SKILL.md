---
name: omeka-s-router
description: Detect what kind of Omeka S project a repository or directory is (core installation, module, theme, Blueprint, CLI extension, Docker setup) and route the task to the right workflow. Use when starting any Omeka S task, when the user mentions Omeka, Omeka S, omeka-s, modules or themes folders, config/module.ini, config/theme.ini, Module.php, or a blueprint.json, and you need to classify the project and pick versions, tooling and next steps.
license: MIT
metadata:
  author: omeka-s-contrib
  version: "0.1.0"
---

# Omeka S router

Classify the working directory, check versions, and choose the right workflow before changing anything.

## When to use

- First step of any Omeka S task, especially when the repository type is unclear.
- A request mentions Omeka S but not whether it concerns a module, theme, Blueprint, instance or container.

## 1. Inspect

Run the read-only detector (Python 3.8+, standard library only):

```bash
python3 scripts/detect_omeka_project.py .          # path is relative to this skill; use the skill's real location
```

It prints JSON: `kinds`, per-kind `findings` (name, version, `omeka_version_constraint`, tests found), `tooling` and `suggested_skills`. A directory can be several kinds at once (a module repo with a `blueprint.json` and a `Dockerfile`).

If the script is unavailable, look for these markers yourself:

| Kind | Markers |
|---|---|
| Core installation | `bootstrap.php`, `application/config/application.config.php`, `modules/`, `themes/`, `files/`; version in `application/Module.php` (`const VERSION`) |
| Module | `config/module.ini` (`[info]` with `name`, `version`) and `Module.php` |
| Theme | `config/theme.ini` (`[info]` with `name`) and `view/layout/layout.phtml` |
| Blueprint | `*.blueprint.json[c]`, `blueprint.json`, or a `$schema` pointing at `omeka-s-blueprints` |
| CLI extension | `omeka_s_cli` key in `config/module.config.php`, or `omeka-s-contrib/omeka-s-cli-extension` in `composer.json` |
| Docker | `Dockerfile` / `compose.yaml` that mention Omeka |

## 2. Determine versions

Never assume a version. Establish, in order:

1. Target Omeka S version: `application/Module.php`, `omeka-s-cli core:version`, or the module's `omeka_version_constraint` in `config/module.ini` / `config/theme.ini`.
2. PHP version: `php -v`, `composer.json` `require.php`, `config.platform.php`. Omeka S 4.x requires PHP 8.1 or newer (core `composer.json`).
3. Tooling present: Composer, npm, Make, PHPUnit config, GitHub Actions.

If the target version cannot be found, say so and state the version you are assuming. Do not apply 4.x-only features to a 3.x project (or the reverse) without checking.

## 3. Route

| Task | Go to workflow |
|---|---|
| Create or change a module (`Module.php`, services, events, entities, forms) | `omeka-s-module-development` |
| Create or change theme templates, assets, blocks | `omeka-s-theme-development` |
| Call or script the REST API | `omeka-s-rest-api` |
| Tests, fixtures, CI, browser checks | `omeka-s-testing` |
| Auth, ACL, uploads, XSS/CSRF/SQLi review | `omeka-s-security` |
| Install, update or administer an instance from the shell | `omeka-s-cli` |
| Write or validate a Blueprint | `omeka-s-blueprints` |
| Try something in the browser, share a reproducible demo | `omeka-s-playground` |
| Vocabularies, resource templates, JSON-LD, portable references | `omeka-s-linked-data` |
| Add commands to the CLI from a module | `omeka-s-cli-extension` |
| Containers and compose files | `omeka-s-docker` |

These are separate skills. If one is not installed, continue with the general guidance below and tell the user which skill would help.

## Ground rules that apply everywhere

- Extend Omeka S through modules, themes and configuration; do not patch `application/` core.
- Distinguish official Omeka S behaviour (core source and omeka.org docs) from community conventions (Blueprints, `o-ref`, Omeka-S-Cli) and from project-specific conventions (a particular Docker image or module template). Say which one you are relying on.
- Verify claims against the target version's source (`application/src/...`) when documentation is ambiguous.
- Do not run destructive commands (`core:update`, `module:delete --force`, `blueprint:deploy --force`, database drops) on an instance you have not been told is disposable. Prefer `--dry-run` first.
- Never print or commit credentials, API keys (`key_identity` / `key_credential`) or `config/database.ini`.

## Verification

- Re-run the detector after restructuring a project.
- State the detected kind, versions and chosen workflow back to the user before editing.

## If detection fails

`kinds: ["unknown"]` means no Omeka markers were found. Check whether you are inside a subdirectory (`modules/<Name>/` or `themes/<name>/` inside an installation), or ask: "Is this an Omeka S module, a theme, an installation, or something else?"
