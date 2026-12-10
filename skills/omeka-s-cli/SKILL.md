---
name: omeka-s-cli
description: Install, configure, administer, migrate, and script Omeka S instances from the shell with the optional third-party Omeka-S-Cli (omeka-s-cli), including download or update core, create config/database.ini, install modules and themes, manage users, API keys, sites, settings, vocabularies and items, check core:status. Use when automating Omeka S administration in a terminal or CI. For Blueprint files use the blueprints skill; for containers use the Docker skill.
license: MIT (complete terms in LICENSE.txt)
compatibility: Needs a shell and the third-party Omeka-S-Cli (PHP 8.2+ per its documentation) installed; some commands need network access and a database.
metadata:
  author: omeka-s-contrib
  version: "0.1.2"
---

# Omeka S CLI (Omeka-S-Cli)

`omeka-s-cli` is a community command line tool from GhentCDH (<https://github.com/GhentCDH/Omeka-S-Cli>). It is third-party tooling, not part of Omeka S core. Commands here were checked against the project's tested documentation examples (release v0.22.0). Command sets change between releases: confirm with `omeka-s-cli --help` and `omeka-s-cli <command> --help` on the installed version before relying on an option.

## When to use

Setting up or maintaining an instance without clicking through the admin UI; repeatable installs; bulk module/theme operations; seeding content; CI and Docker provisioning.

## 1. Inspect first

```bash
omeka-s-cli --version            # tool version (PHP 8.2+, pdo_mysql and zip extensions; Omeka S 4+)
omeka-s-cli core:status          # not_installed | needs_migration | installed
omeka-s-cli core:version         # code on disk (add --installed for the DB version)
omeka-s-cli module:list --json
```

- It finds the installation from the current directory upwards (a directory with `bootstrap.php`, `application/config/application.config.php`, `modules/`, `themes/`, `files/`). Elsewhere pass `--base-path DIR` (`-b`).
- Run it as the user that owns the Omeka S files (usually the web server user), or files it creates may be unwritable by the web server.
- If `omeka-s-cli` is not installed, say so; install instructions are in [references/commands.md](references/commands.md). Do not pipe a download into a shell without telling the user.

## 2. Output and safety conventions

- Messages go to stderr, data (tables, JSON, CSV) to stdout; exit code is non-zero on failure (127 for an unknown command).
- Machine-readable output: `--json`, `--csv`, `--table`. `-q` quiet, `-v`/`-vv` more detail, `--color always|never`, `NO_COLOR=1`.
- `--dry-run` previews many mutating commands; use it first. `--offline` (or `OMEKA_S_CLI_OFFLINE=1`) avoids network lookups.
- Pass secrets via environment variables (`--password "$ADMIN_PASSWORD"`), never inline literals.
- `core:install` without `--admin-email`/`--admin-password` creates `admin@example.com` / `admin`. Always set both.

## 3. Common workflows

Fresh install (empty dir, existing empty database):

```bash
omeka-s-cli core:download /var/www/omeka-s            # latest; add a version to pin
cd /var/www/omeka-s
omeka-s-cli config:create-db-ini --host db --dbname omeka --username omeka --password "$DB_PASSWORD"
omeka-s-cli core:install --title "Digital Collections" --admin-email admin@example.org \
  --admin-password "$ADMIN_PASSWORD" --time-zone Europe/Brussels --locale en_US
```

Idempotent provisioning: `omeka-s-cli core:status --is-installed || omeka-s-cli core:install ...` (the `--is-installed`, `--needs-migration`, `--is-ready` flags answer by exit code).

Modules and themes:

```bash
omeka-s-cli module:search mapping
omeka-s-cli module:download common --install          # catalogue name; pin with common:3.4.72
omeka-s-cli module:download gh:omeka-s-modules/CSSEditor#v1.3.1   # git ref; or a ZIP URL/path
omeka-s-cli module:list --outdated
omeka-s-cli module:update --all --upgrade --dry-run
omeka-s-cli module:disable Sharing && omeka-s-cli module:enable Sharing
omeka-s-cli theme:download freedom && omeka-s-cli site:add "Exhibits" --slug exhibits --theme freedom
```

Update core (back up the database and files first):

```bash
omeka-s-cli core:update --backup && omeka-s-cli core:migrate && omeka-s-cli core:status --is-ready
```

Users, settings, content:

```bash
omeka-s-cli user:list --json
omeka-s-cli user:create-api-key <user-id-or-email> <label>   # secrets are printed once: capture them safely
omeka-s-cli config:get pagination_per_page; omeka-s-cli config:set pagination_per_page 50
omeka-s-cli item:list --property dcterms:identifier=obj-1 --json
omeka-s-cli item:export <id> --reference-by dcterms:identifier
omeka-s-cli item:import file.jsonld --dry-run
```

Blueprints (declarative whole-instance setup): see `omeka-s-blueprints`. Vocabularies and resource templates: see `omeka-s-linked-data`.

## 4. Decision rules

- Prefer `--json` plus `jq` over parsing tables.
- Destructive commands (`module:delete --force`, `user:delete`, `site:delete`, `core:update`, `blueprint:deploy --force`, `core:download --force`) need explicit user approval on anything that is not a throwaway instance. Run the `--dry-run` form first when one exists.
- Pin versions (`core:download DIR 4.2.1`, `module:download name:1.2.3`) in reproducible scripts and CI.
- `module:download` checks compatibility with the installed Omeka S version; `--force` overrides it. Do not use `--force` just to silence an error: read the message.
- Cache lives in `~/.cache/omeka-s-cli`; backups (`--backup`) in `~/.omeka-s-cli/backups`.

## 5. Common mistakes

- Running as `root` while the web server runs as `www-data`.
- Forgetting `--base-path` in scripts run from another directory.
- Deploying with the default admin password.
- Treating `module:update` as complete: pending database upgrades need `--upgrade` or `module:upgrade`.
- Assuming a command exists in older releases; check `--help`.

## 6. Verify

```bash
omeka-s-cli core:status --is-ready && echo ready
omeka-s-cli module:list --json | jq -r '.[] | select(.state != "active") | .id'
```

Report which commands you actually ran and their exit codes.

## References

- [references/commands.md](references/commands.md): command index and install notes.
- Docs: <https://ghentcdh.github.io/Omeka-S-Cli/>
