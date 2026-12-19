# Extension API notes

Source: `omeka-s-contrib/omeka-s-cli-extension` v0.2.0 README and `src/` (files: `Command`, `Context`, `Definition`, `Input`, `Omeka`, `Output`, `OutputFormat`, `Reporter`, `Verbosity`).

- `Definition` methods chain: `name()`, `description()`, `argument($spec, $description, $filter, $default)`, `option(...)`, `usage($text)`, `outputFormats(...)`. An exception thrown from `execute()` exits 255.
- `$filter` (for example `'intval'`) converts values and may throw to refuse a value; the message is printed.
- `api` constraint is Composer-style: `^0.2` allows 0.2.x, not 0.3.
- Tests ship as a smoke test (`tests/smoke.php`) upstream; module authors can unit-test commands by constructing a fake `Input`/`Context`.
