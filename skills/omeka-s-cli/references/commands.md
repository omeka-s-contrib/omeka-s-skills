# Omeka-S-Cli command index

Extracted from the command names registered in the Omeka-S-Cli source at v1.0.1 (`src/Commands/**`). Run `omeka-s-cli` with no arguments for the list your installed version supports.

| Domain | Commands |
|---|---|
| core | `core:download`, `core:install`, `core:status`, `core:version`, `core:update`, `core:migrate` |
| db | `db:export`, `db:import` (need the MariaDB or MySQL client tools), `db:clear` (empties the database); MySQL/MariaDB only; see [backup-and-update.md](backup-and-update.md) |
| config | `config:create-db-ini`, `config:get`, `config:set`, `config:list`, `config:export`, `config:import`, `config:modules`, `config:themes` |
| module | `module:search`, `module:repositories`, `module:download`, `module:install`, `module:list`, `module:status`, `module:enable`, `module:disable`, `module:update`, `module:upgrade`, `module:uninstall`, `module:delete` |
| theme | `theme:search`, `theme:download`, `theme:list`, `theme:status`, `theme:update`, `theme:delete` |
| user | `user:add`, `user:list`, `user:exists`, `user:update`, `user:update-password`, `user:enable`, `user:disable`, `user:delete`, `user:create-api-key`, `user:list-api-keys`, `user:delete-api-key` |
| site | `site:add`, `site:list`, `site:update`, `site:delete`, `site:set-permission`, `site:list-permissions`, `site:delete-permission` |
| vocabulary | `vocabulary:search`, `vocabulary:list`, `vocabulary:import`, `vocabulary:import-from-repo`, `vocabulary:create-import-config`, `vocabulary:delete` |
| custom-vocabulary | `custom-vocabulary:list`, `:import`, `:export`, `:delete` |
| resource-template | `resource-template:list`, `:import`, `:export`, `:delete` |
| item / item-set | `item:` and `item-set:` each with `list`, `search`, `export`, `import`, `delete` (same implementation, different resource type) |
| media | `media:add`, `media:ingesters` |
| dummy | `dummy:create-items`, `dummy:create-item-sets` |
| blueprint | `blueprint:validate`, `blueprint:deploy`, `blueprint:export`, `blueprint:bundle`, `blueprint:download` |
| other | `self-update` |

Modules can add commands while they are active (`omeka-s-cli --skip-extensions` hides them); see `omeka-s-cli-extension`.

## Installing the tool

Upstream publishes a PHAR on GitHub Releases:

```bash
curl -fsSL -o omeka-s-cli https://github.com/GhentCDH/Omeka-S-Cli/releases/latest/download/omeka-s-cli.phar
# verify the download (checksum or release page) before installing
sudo install -m 0755 omeka-s-cli /usr/local/bin/omeka-s-cli
```

Install it where every user can reach it (`/usr/local/bin`), not in a home directory: commands that change an installation usually run as the web server user. Pin a release tag instead of `latest` in reproducible builds, and verify its sha256. Containers: `erseco/alpine-omeka-s` bundles a pinned CLI that its maintainer bumps after each Omeka-S-Cli release (see `omeka-s-docker`); check `omeka-s-cli --version` in the container.

## Referring to files

Several commands accept a path, a URL, or `gh:owner/repo@ref:path` / `gl:` sources (for example `config:import gh:GhentCDH/Omeka-S-Cli@v0.20.0:docs/examples/files/settings/core.setting.jsonc --dry-run`).
