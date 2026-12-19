---
name: omeka-s-cli
description: Install, configure, administer, back up, migrate, and script Omeka S instances from the shell with the optional third-party Omeka-S-Cli (omeka-s-cli), including download or update core to the latest release (core:update, core:migrate), back up and restore SQL dumps (db:export, db:import), copy an instance to a new server, create config/database.ini, install modules and themes, manage users, API keys, sites, settings, vocabularies and items, check core:status. Use when automating Omeka S administration in a terminal or CI, or when backing up, restoring or updating an instance. For Blueprint files use the blueprints skill; for containers use the Docker skill.
license: MIT (complete terms in LICENSE.txt)
compatibility: Needs a shell and the third-party Omeka-S-Cli (PHP 8.2+ per its documentation) installed; some commands need network access and a database; db:export, db:import and core:update --migrate need Omeka-S-Cli 1.0.0 or later, db:clear 1.0.1; db:export and db:import also need the MariaDB or MySQL client tools.
metadata:
  author: omeka-s-contrib
  version: "1.0.1"
---

# Omeka S CLI (Omeka-S-Cli)

`omeka-s-cli` is a community command line tool from GhentCDH (<https://github.com/GhentCDH/Omeka-S-Cli>). It is third-party tooling, not part of Omeka S core. Commands here were checked against release v1.0.1. Command sets change between releases: confirm with `omeka-s-cli --help` and `omeka-s-cli <command> --help` on the installed version before relying on an option.

## When to use

Setting up or maintaining an instance without clicking through the admin UI; repeatable installs; backups, restores and copies to another server; core and module updates; bulk module/theme operations; seeding content; CI and Docker provisioning.

## 1. Inspect first

```bash
omeka-s-cli --version            # tool version (PHP 8.2+, pdo_mysql and zip extensions; Omeka S 4+)
omeka-s-cli core:status          # installed | not_installed | installed,needs_migration
omeka-s-cli core:version         # code on disk (add --installed for the DB version)
omeka-s-cli module:list --json
```

- It finds the installation from the current directory upwards (a directory with `bootstrap.php`, `application/config/application.config.php`, `modules/`, `themes/`, `files/`). Elsewhere pass `--base-path DIR` (`-b`).
- Run module, theme and content commands as the web server user (the owner of `files/`), or files it creates may be unwritable by the web server. The core code (`core:download`, `core:update`) may belong to a deploy user if the web server can read it and write to `files/`.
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

Idempotent provisioning: the `--is-installed`, `--needs-migration` and `--is-ready` flags answer by exit code: 0 yes, 1 no, and exit 255 when the database can't be reached (a host that does not answer takes up to 10 seconds). Install only on 1, so an unreachable database is not mistaken for an empty one:

```bash
rc=0; omeka-s-cli core:status --is-installed || rc=$?
if [ "$rc" -eq 1 ]; then omeka-s-cli core:install ...; elif [ "$rc" -ne 0 ]; then exit "$rc"; fi
```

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

Back up, restore, copy (needs `mariadb-client` or the MySQL client tools):

```bash
omeka-s-cli db:export ~/backups/omeka-"$(date +%F)".sql.gz       # outside the Omeka S folder; .gz compresses
tar -czf ~/backups/omeka-files-"$(date +%F)".tar.gz -C /var/www/omeka-s files   # media are not in the dump
omeka-s-cli db:import --force ~/backups/omeka-2026-12-09.sql.gz  # replaces the WHOLE database, no undo
omeka-s-cli db:export --gzip - | omeka-s-cli --base-path /srv/omeka-new db:import - --force   # copy
```

- The dump holds password hashes and API keys: the CLI writes it mode 600 and refuses a path inside the Omeka S folder. Keep it private; a dump redirected from stdout gets your umask, not 600.
- `db:import` drops every table, view, routine and event first. Export the current database before importing, and act on its warnings afterwards (`run core:migrate`, `run module:upgrade <Name>`, missing modules or themes).
- Use `.gz` dumps and `--gzip` in pipes: a cut-short gzip is refused, cut-short plain SQL loads in part.
- `db:clear --force` empties the database (every table, view, routine and event; no client tools needed). Omeka S is then no longer installed: reinstall with `core:install` or a blueprint deploy with the core phase. No undo: export first.
- The `db:*` commands work on MySQL and MariaDB only; they refuse a `database.ini` with another driver (such as `pdo_sqlite`).

Update core (back up first):

```bash
omeka-s-cli db:export ~/backups/omeka-before-update.sql.gz   # plus a copy of files/
omeka-s-cli core:update --migrate      # latest; pin with core:update 4.3.0 --migrate
omeka-s-cli core:status --is-ready && omeka-s-cli core:version --installed
```

- It replaces `application/`, `vendor/` and the root files; `config/`, `files/`, `logs/`, `modules/`, `themes/` stay. Files are staged first (`--stage-dir DIR` to stage outside every web root, same filesystem) and rolled back if the swap fails.
- `--backup` keeps only the replaced core files (`~/.omeka-s-cli/backups/core/...`), not the database and not `files/`.
- A customised `.htaccess` is replaced; the old one is saved as `.htaccess.bak-<date-time>`: merge it back.
- Without `--migrate` the status becomes `needs_migration` and module, theme, user, site, item and settings commands refuse with `Run core:migrate first.` until `core:migrate` runs; `core:*` and `db:*` still work.

Details, options and limits: [references/backup-and-update.md](references/backup-and-update.md).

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
- Destructive commands (`db:import`, `db:clear`, `db:export --force` over an existing file, `module:uninstall` (removes the module's data), `module:delete --force`, `theme:delete --force`, `item:delete --force` / `item-set:delete --force` (everything the filters match), `user:delete`, `site:delete`, `vocabulary:delete`, `custom-vocabulary:delete`, `resource-template:delete`, `core:update`, `blueprint:deploy --force`, `core:download --force`) need explicit user approval on anything that is not a throwaway instance. Run the `--dry-run` form first when one exists; `user:delete`, `site:delete` and `vocabulary:delete` neither ask nor offer `--dry-run`.
- `core:update`, `db:import` and `db:clear` have no `--dry-run`: the backup taken before them is the safety net.
- Pin versions (`core:download DIR 4.3.0`, `module:download name:1.2.3`) in reproducible scripts and CI.
- `module:download` checks compatibility with the installed Omeka S version; `--force` overrides it. Do not use `--force` just to silence an error: read the message.
- Before `core:update`, `module:update --upgrade`, `db:import`, `db:clear` or `blueprint:deploy` on a real instance, take a `db:export` and a copy of `files/` (or confirm a recent backup exists).
- When the instance or `omeka-s-cli` is not reachable from where you run, do not stop at asking where it is: give the exact command sequence you would run (backup, the change, verification), with placeholders for what is missing, and ask for those details and for approval together.
- Cache lives in `~/.cache/omeka-s-cli`; core file backups (`core:update --backup`) in `~/.omeka-s-cli/backups`.

## 5. Common mistakes

- Running as `root` while the web server runs as `www-data`.
- Forgetting `--base-path` in scripts run from another directory.
- Deploying with the default admin password.
- Treating `module:update` as complete: pending database upgrades need `--upgrade` or `module:upgrade`.
- Taking `core:update --backup` for a full backup: it keeps core files only.
- Treating a `.sql` dump as a complete backup: `files/` holds the media.
- Reading `Run core:migrate first.` as a broken instance: it is the migration gate after a core update.
- `db:export` failing with `Neither mariadb-dump and mariadb nor mysqldump and mysql were found`: install the client tools.
- Treating every non-zero exit of `core:status --is-installed` as "not installed": exit 255 means the database can't be reached.
- Assuming a command exists in the installed release: `db:export`, `db:import` and `core:update --migrate` need 1.0.0 or later, `db:clear` 1.0.1. Check `--version` and `--help`.

## 6. Verify

```bash
omeka-s-cli core:status --is-ready && echo ready
omeka-s-cli module:list --json | jq -r '.[] | select(.state != "active") | .id'
```

Report which commands you actually ran and their exit codes.

## References

- [references/commands.md](references/commands.md): command index and install notes.
- [references/backup-and-update.md](references/backup-and-update.md): `db:export`/`db:import`/`db:clear` and `core:update`/`core:migrate` in detail.
- Docs: <https://ghentcdh.github.io/Omeka-S-Cli/>
