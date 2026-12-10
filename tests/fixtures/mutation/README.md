# Mutation testing fixtures

Disposable projects with known surviving mutants, used only by the tests of the `omeka-s-mutation-testing` skill. They are not examples of good Omeka S code.

| Fixture | Engine | What it shows |
| --- | --- | --- |
| `php-module/` | Infection with PHPUnit, PCOV in Docker | A module with a root `Module.php`, stubbed Omeka classes in `test/`, a weak suite, and `test-improved/` that kills the survivors |
| `js-theme/` | StrykerJS with Vitest | A theme script with a weak suite and `test-improved/` |
| `reports/` | both | Real reports captured from those runs, used as regression data |

`make integration-mutation` runs the whole loop with the real tools: baseline, mutants, survivors, an improved test that passes on the original code, survivors killed, production files unchanged (hashed).

## Pinned on purpose

- `php-module/composer.lock` and `js-theme/package-lock.json` are committed, and the integration test installs with `composer install` and `npm ci`.
- The Docker base images in `tests/integration/mutation/Dockerfile` are pinned by tag and digest.
- To try newer dependencies without touching the pins, run the integration test with `MUTATION_COMPAT=1` (see the docstring of `tests/integration/test_mutation_fixtures.py`). To refresh the captured reports, set `MUTATION_SAVE_REPORTS` to a directory and copy the files into `reports/`.

## The reports

| File | Run |
| --- | --- |
| `infection-weak.json` | weak suite, default Infection run (uncovered lines are not mutated, so the score is flattering) |
| `infection-weak-with-uncovered.json` | weak suite, `--with-uncovered` (the baseline to compare) |
| `infection-improved-with-uncovered.json` | improved suite, same flags and configuration (the "after") |
| `stryker-weak.json`, `stryker-improved.json` | Stryker full runs, project root neutralised |

## Known defect, reported and not patched

`js-theme/asset/js/pagination.js` `safeHref('//evil.example')` returns the URL: a protocol-relative link is accepted. It was found while writing the improved tests. The skill's rule is to report such a finding and leave production code alone, so the helper is unchanged and the improved tests deliberately do not assert on it.

The three Stryker survivors and the one Infection survivor that remain after improvement are equivalent mutants (boundary comparisons whose branches return the same value).
