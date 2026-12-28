# Back up, restore, copy and update with Omeka-S-Cli

Source: Omeka-S-Cli v1.0.1 `docs/commands/database.md`, `docs/commands/core.md`, their tested examples
(`docs/examples/database.sh`, `docs/examples/core.sh`) and `src/Commands/Database/`, `src/Commands/Core/UpdateCommand.php`.
`db:export`, `db:import`, `core:update --migrate` and the migration gate need Omeka-S-Cli 1.0.0 or later, `db:clear`
1.0.1: check `omeka-s-cli --version` first.

## Database: `db:export`, `db:import` and `db:clear`

They use the credentials in `config/database.ini` and never start Omeka S, so they also work on an instance that is
broken. `db:export` and `db:import` run the MariaDB or MySQL client tools; `db:clear` works over PDO and needs none. All
three refuse a `database.ini` whose driver is not MySQL's (for example `pdo_sqlite`, as in the SQLite mode of `erseco/alpine-omeka-s`).

| Command | Arguments and options |
|---|---|
| `db:export <file>` | `-` for standard output; a name ending in `.gz` is compressed. `--exclude-data t1,t2` (rows left out, tables kept), `-z --gzip` (compress, also on standard output), `-f --force` (overwrite an existing file, allow a file inside the Omeka S folder) |
| `db:import <file>` | plain or gzipped dump, `-` for standard input. `-f --force` (do not ask; required without a terminal) |
| `db:clear` | `-f --force` (do not ask; required without a terminal) |

Back up (database and media):

```bash
omeka-s-cli db:export ~/backups/omeka-"$(date +%F)".sql.gz
tar -czf ~/backups/omeka-files-"$(date +%F)".tar.gz -C /var/www/omeka-s files
```

- The dump holds password hashes and API keys. The CLI creates it readable by its owner only (mode 600), writes it under
  a temporary name first, refuses to replace an existing file without `--force`, and refuses a file inside the Omeka S
  folder (the web server may serve it). Store and transfer it as a secret.
- Rows of the `session` table are always left out. `--exclude-data job` drops job rows too; with the Log module use
  `--exclude-data job,log`.
- The dump does not name the database, so it loads into a database of any name.
- Uploaded media live in `files/`: the dump alone is half a backup.

Restore on the same instance:

```bash
omeka-s-cli db:import --force ~/backups/omeka-2026-12-09.sql.gz
```

- It drops every table, view, routine and event first, so module tables created after the backup do not survive.
  There is no undo: export the current database first if it may be needed.
- Before dropping anything it reads and checks the whole dump: a gzip dump must be complete and the dump must create at
  least one table. A plain `.sql` file cut short is **not** detected and loads in part: prefer `.gz`.
- On a terminal it asks for confirmation; in scripts and pipes it needs `--force`.

Copy an instance to another server: export on the old server, import on the new one (database names may differ), and copy
`files/` as well. Or stream it:

```bash
omeka-s-cli db:export --gzip - | omeka-s-cli --base-path ~/omeka-s-new db:import - --force
# over SSH: ssh old-server 'cd /var/www/omeka-s && omeka-s-cli db:export --gzip -' | omeka-s-cli db:import - --force
```

Use `--gzip` in a pipe: a failed export then shows as an incomplete gzip and is refused, where cut-short plain SQL would
load in part. After an import, `db:import` compares the database with the code and warns, for example
`The database is from Omeka S 4.1.1, the code is 4.2.1: run core:migrate.`, a module version mismatch (`run module:upgrade
<Name> if the code is newer`), a module in the database but not in `modules/`, or a site theme missing from `themes/`.
Act on each warning. The version warning compares for equality only: when the dump comes from a newer Omeka S than the
code, it still says `run core:migrate`, which cannot help. Bring the code to the dump's version instead
(`core:update <version> --migrate`), and match module versions the same way.

Empty the database:

```bash
omeka-s-cli db:clear --force
```

- It drops every table, view, routine and event; the database itself stays. There is no undo: export first.
- Omeka S is then no longer installed (`core:status --is-installed` exits 1). Install it again with `core:install`, or
  with a `blueprint:deploy` that runs the core phase. This is the way to reset an instance before a fresh blueprint deploy.
- On a terminal it asks for confirmation; in scripts it needs `--force`.

Requirements and limits:

- Client tools (`db:export`, `db:import`): `mariadb-dump` and `mariadb`, else `mysqldump` and `mysql`. Only MariaDB's tools can leave out rows: without
  them `--exclude-data` is refused and `session` rows are included. Install with `apt install mariadb-client`
  (Debian, Ubuntu), `dnf install mariadb` (Fedora, RHEL) or `apk add mariadb-client` (Alpine).
- The database user needs all rights on its own database, and should have rights on that database only: an import runs the
  dump's SQL with them.
- Dumps from `mysqldump`/`mariadb-dump` of one database load (also with `--databases`); `DEFINER`s become the importing
  user. Refused: `--all-databases` dumps and files that create no table. Not SQL (mydumper, mariabackup, XtraBackup): not
  importable.
- MariaDB 11 defaults to a `uca1400` collation that MySQL and older MariaDB do not know; Omeka S's own tables use
  `utf8mb4_unicode_ci`, but a module table created with the server default may not load elsewhere.
- Rows up to 256 MB. `Got a packet bigger than 'max_allowed_packet'`: raise `max_allowed_packet` on the target server.

## Core: `core:update` and `core:migrate`

| Command | Arguments and options |
|---|---|
| `core:update [version-number]` | latest without a version. `--migrate` (run `core:migrate` afterwards, in a new process), `--backup` (keep the replaced core files under `~/.omeka-s-cli/backups/core/<version>/<date-time>/`), `--stage-dir DIR`, `-s --skip-version-check`, `-f --force` (force download) |
| `core:migrate` | applies pending database migrations, like the admin *Update database* button |

What `core:update` does:

- Replaces `application/`, `vendor/` and the files in the root directory. `config/`, `files/`, `logs/`, `modules/` and
  `themes/` are left alone.
- Copies the new files to a private staging directory first (random name, readable only by you, `.htaccess` denying web
  access), next to the Omeka S directory when it can, else inside it. `--stage-dir DIR` stages outside every web root; it
  must be on the same filesystem as Omeka S.
- Swaps the files in one entry at a time; if that fails, the previous files are put back. A core folder the user cannot
  write to (for example `application/` owned by the web server) makes the update roll back.
- A staging directory that has to stay, or one left by an interrupted run, is reported (also under `--quiet`). Check its
  `old/` files, then remove it.
- A customised `.htaccess` is replaced by the release's; the previous one is saved as `.htaccess.bak-<date-time>`. Merge
  your changes back.
- `--backup` keeps only the replaced core files, not the database and not `files/`. Back those up with `db:export` and a
  copy of `files/` (above).

After an update without `--migrate`, `core:status` prints `installed,needs_migration` (`--json`: `"needsMigration": true`). Every command that works on the
installation (modules, themes, users, sites, items, settings, ...) then refuses to start with
`Omeka S needs a database migration (the code is newer than the database). Run core:migrate first.` Only `core:*` commands
still run (and `db:*`, which never start Omeka S). A release without schema changes still needs `core:migrate` to record
the new version (`core:version --installed`).

Full sequence:

```bash
omeka-s-cli core:status --is-ready                                # start from a ready instance
omeka-s-cli db:export ~/backups/omeka-"$(date +%F)".sql.gz        # database
tar -czf ~/backups/omeka-files-"$(date +%F)".tar.gz -C /var/www/omeka-s files
omeka-s-cli core:update --migrate                                 # or: core:update 4.3.0 --migrate
omeka-s-cli core:status --is-ready && omeka-s-cli core:version --installed
omeka-s-cli module:list --outdated                                # then module:update ... --upgrade --dry-run
```

A failed swap rolls itself back. To go back after a successful update and migration, put the previous core files back (kept
with `--backup`) and `db:import --force` the dump taken before the update: the migrated database belongs to the new code.

## Who runs what

Run modules, themes and anything that writes to `files/` as the web server user. The Omeka S code (`core:download`,
`core:update`) may belong to another user, such as a deploy user, as long as the web server user can read it and write to
`files/`. Install the PHAR where every user can reach it (`/usr/local/bin`), not in a home directory.
