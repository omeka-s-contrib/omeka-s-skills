---
name: omeka-s-blueprints
description: Author, validate, deploy, export, bundle, and maintain Omeka S Blueprints, the shared declarative JSON format that describes an Omeka S environment (install, modules, themes, files, vocabularies, resource templates, settings, users, sites, item sets, items). Use when writing or reviewing a *.blueprint.json or blueprint.jsonc file, using $schema, $import, x-playground or x-omeka-s-cli, running omeka-s-cli blueprint:validate/deploy/export/bundle, or sharing a reproducible Omeka S setup.
license: MIT
metadata:
  author: omeka-s-contrib
  version: "0.1.0"
---

# Omeka S Blueprints

A Blueprint is a JSON file in a shared, implementation-independent format (<https://github.com/omeka-s-contrib/omeka-s-blueprints>, docs at <https://omeka-s-contrib.github.io/omeka-s-blueprints/>). This is a community specification, not part of Omeka S core. Consumers include Omeka-S-Cli (`blueprint:deploy`), the Omeka S Playground, and the `erseco/alpine-omeka-s` image. Each consumer supports a subset and documents it. The format is pre-1.0 (`v0`): re-check the reference when the schema version changes.

## When to use

Writing, reviewing, validating, deploying, exporting or bundling a Blueprint; making a demo or CI environment reproducible; converting an ad hoc install script into a declarative file.

## 1. Inspect first

1. Find existing blueprints: `*.blueprint.json`, `*.blueprint.jsonc`, `blueprint.json`.
2. Read `$schema`. Use `https://omeka-s-contrib.github.io/omeka-s-blueprints/schema/v0/blueprint-schema.json` (latest `v0.x.y`, non-breaking) or a pinned `.../schema/v0.2.0/...`. Never point at `main`.
3. Which consumer will run it? Check its support matrix: Omeka-S-Cli on an existing instance, Playground in a browser, an image via `OMEKA_BLUEPRINT`. Consumer-specific settings go under `x-playground` or `x-omeka-s-cli`; other consumers ignore `x-*` keys.
4. Is `omeka-s-cli` available (`omeka-s-cli --version`)? It is the preferred validator.

## 2. Format essentials (schema v0.2.0)

Top-level keys (anything else is rejected, except keys starting with `x-`): `$schema`, `meta`, `preferredVersions`, `install`, `modules`, `themes`, `files`, `vocabularies`, `resourceTemplates`, `settings`, `users`, `itemSets`, `items`, `sites`.

- `modules`: a name string or `{name, state: download|install|activate, version, source}`. `source` is a ZIP URL, a git repo (`gh:owner/repo#ref`) or a relative path. Without `source`, the installed module or the omeka.org catalogue is used.
- `themes`: same forms without `state`. `default` ships with Omeka S.
- `files`: `{source, destination, extract}`; `destination` must stay inside the Omeka S root (no absolute paths, no `..`).
- `users`: identified by `email`; `role` (`global_admin`, `site_admin`, `editor`, `reviewer`, `author`, `researcher`, or a module role). Avoid `password` in blueprints that reach production.
- `sites`: `title`, `slug`, `theme` (must be in `themes`, `default` always counts), `isPublic`, `setAsDefault`, `permissions: [{user, role: viewer|editor|admin}]`.
- `itemSets` / `items`: sample content, or `{source: "./x.jsonld"}` portable JSON-LD entries; `onError: fail|skip`. See `omeka-s-linked-data`.
- `$import: "path-or-url"` splices another file's entries into a list. Duplicates (same identity: module name, user email, vocabulary namespace URI, site slug, ...) merge into the first entry.
- Relative paths resolve against the file that declares them and may not escape the blueprint's root; absolute paths and `file:`/`php:` schemes are rejected.
- `.jsonc` (comments, trailing commas) is read by Omeka-S-Cli and the Playground.

Details and edge cases: [references/format-notes.md](references/format-notes.md). Working examples: [assets/examples](assets/examples).

## 3. Author

1. Start from `assets/examples/minimal.blueprint.json`. Add only the keys the task needs.
2. Pin versions for reproducibility (`version` or a release ZIP/`#ref`), not branch heads.
3. Put per-consumer settings in `x-*` blocks; do not invent top-level keys.
4. Keep secrets out: pass admin passwords at deploy time (`--admin-password "$ADMIN_PASSWORD"`), not in the file.
5. Mark sample content `"onError": "skip"` so a broken link does not stop a demo.

## 4. Validate (do this before every deploy)

```bash
omeka-s-cli blueprint:validate site.blueprint.jsonc              # schema + $import + cross-references
omeka-s-cli blueprint:validate site.blueprint.jsonc --json       # machine-readable result
omeka-s-cli blueprint:validate partial.json --as modules          # validate an imported partial
omeka-s-cli blueprint:validate bundle/blueprint.json --self-contained
```

Without the CLI, validate against the vendored schema with any JSON Schema 2020-12 validator, for example:

```bash
python3 -m pip install jsonschema    # then
python3 -c "import json,sys; from jsonschema import Draft202012Validator as V; s=json.load(open('assets/schema/blueprint-schema.json')); [print(e.message) for e in V(s).iter_errors(json.load(open(sys.argv[1])))]" my.blueprint.json
```

[scripts/check_blueprint.py](scripts/check_blueprint.py) is a dependency-free pre-check for common mistakes (unknown or legacy keys, bad enums, absolute paths, escaping `destination`). It does not resolve `$import` and misses some schema rules; a clean pre-check is not a pass.

## 5. Deploy, export, bundle (Omeka-S-Cli)

```bash
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core --dry-run     # preview on an installed instance
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core --force       # apply; existing records are skipped
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core --force --update   # also reconcile changed ones
omeka-s-cli blueprint:deploy site.blueprint.jsonc --skip core,modules,themes --force   # re-apply selected phases
omeka-s-cli blueprint:export snapshot.blueprint.jsonc [--include site-permissions]
omeka-s-cli blueprint:download site.blueprint.jsonc --base-path DIR          # fetch core, modules, themes only
omeka-s-cli blueprint:bundle site.blueprint.jsonc ./bundle                   # self-contained directory
omeka-s-cli blueprint:deploy ./bundle/blueprint.json --self-contained --skip core --force
```

Omeka-S-Cli runs phases in this order: `core`, `modules`, `themes`, `files`, `vocabularies`, `resourceTemplates`, `users`, `sites`, `itemSets`, `items`, `settings` (`--skip` takes a comma-separated list of them). List modules after the modules they depend on (Common first). A config entry that cannot be applied stops the deploy. On an already installed instance the CLI demands `--force`: treat that as a prompt to confirm the instance is disposable. Repeat deploys are idempotent for records that exist (skipped unless `--update`).

## 6. Decision rules

- Validate first, `--dry-run` second, deploy third. Report each result.
- A deploy changes users, settings and sites: never run it against production without explicit approval and a backup.
- Do not copy Playground-only behaviour (autologin, MEMFS, `x-playground`) into CLI deployments or the reverse; the consumers differ (for example, Omeka-S-Cli sets no default site unless `setAsDefault`).
- When a consumer rejects something the schema allows, consult its support matrix; do not weaken the blueprint to pass.

## 7. Common mistakes

- Legacy keys from the earlier Playground format (`login`, `landingPage`, `debug`, `phpConstants` at top level). They now live under `install.admin` or `x-playground`.
- Unknown top-level keys, or `x-` keys placed inside list entries.
- `destination` with `..` or an absolute path; `source` as an absolute path.
- A site `theme` that is not in `themes`.
- Two `$import`s declaring the same module with conflicting versions (later fields override the first).
- Assuming `main` of the schema repository is stable.

## References

- [references/format-notes.md](references/format-notes.md)
- Schema copy and provenance: [assets/schema](assets/schema)
