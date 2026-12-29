# Playground support notes

Source: `ateeducacion/omeka-s-playground` docs (`docs/blueprint-json.md`, `README.md`, `docs/getting-started.md`) at commit 6cd8e5b. Re-check on update.

- Runtime: `@php-wasm/web` in a Service Worker architecture; Omeka core extracted to an in-memory filesystem. Omeka S 4.1.1, 4.2.1 and 4.3.0 come from the official release ZIPs and develop from `omeka/omeka-s`, with unchanged PHP code (Playground ADR-0038, December 2026; before that, from SQLite branches of a fork).
- Database: stock Omeka S has no SQLite support, so [MySQL SQLite Bridge](https://github.com/erseco/mysql-sqlite-bridge) (`mysql-shim` before 0.3.0) runs its MySQL statements on a SQLite file. Differences the Playground README lists (checked with version 0.3.0): "is exactly" searches and unique values tell accented letters apart; full-text search has no relevance order; `VARCHAR` lengths and number ranges are not enforced; there is one connection, so no lock waits; geometries can be stored and read, but there are no other spatial functions (in the Mapping module, the search around a place fails).
- Saved site: database, uploads and add-ons are kept in IndexedDB for the tab that made them. Kept: on reload, with another PHP version in the address, or when a new Playground version is deployed. Not opened, but kept: with another Omeka S version in the address (the page says which one it needs). Replaced: by another Blueprint in the same tab, "Apply & Reset", "Reset Playground" or `?clean=1`.
- Provisioning order after install (Playground `docs/blueprint-json.md`, same as Omeka-S-Cli): modules and themes; `files`; vocabularies, then resource templates; users, then sites and their permissions; `settings` last; then item sets and items. Steps up to `settings` run on every boot; content is seeded once per scope.
- Schema validation: strict when `$schema` is the shared `v0` schema; other blueprints (legacy format) only warn.
- Legacy Playground-format keys (`login`, `landingPage`, `debug`, `phpConstants` at the top level) still load but should move to `install.admin` / `x-playground`.
- Make targets for local development: `make up`, `make test`, `make lint` (Node 24+, Composer).
