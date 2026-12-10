---
name: omeka-s-mutation-testing
description: Apply mutation testing with Infection for PHP and StrykerJS for JavaScript or TypeScript in Omeka S modules and themes, then turn surviving mutants into stronger PHPUnit, Vitest, Jest or Mocha tests without changing production code. Use when asked to measure test effectiveness, find weak or missing assertions, prove that ACL, validation, quota or event wiring tests really fail when the code breaks, raise a mutation score (MSI), or triage escaped mutants. Not for creating a test suite from scratch, for non-Omeka S projects, or for load testing.
license: MIT (complete terms in LICENSE.txt)
compatibility: Needs an existing, passing test suite. PHP needs Composer, a line-coverage driver (PCOV or Xdebug) and an Infection release that matches the project's PHP version. JavaScript needs Node.js 22+ for StrykerJS 10 and a supported test runner. Docker is optional.
metadata:
  author: omeka-s-contrib
  version: "0.2.0"
---

# Omeka S mutation testing

Mutation testing changes the code in small ways (a `<=` becomes `<`, a `return false` disappears) and re-runs the tests. A test run that still passes means the mutant **survived**: the line ran, but nothing asserted its behaviour. Line coverage says code executed. Mutation testing says whether the tests would notice if it broke.

This skill improves **tests**. It never edits production code.

## When to use

- Coverage looks healthy but regressions still reach users.
- You need evidence that permission checks, validation, upload or quota rules, settings and event wiring are really asserted.
- You want a measured, ratcheted test-quality number for a module or theme.

If there is no passing test suite, stop and say so: the first job is `omeka-s-testing`, not this one.

## Ground rules

1. Source code under test is read-only. Changes go to test files, and to mutation configuration only when the user agrees.
2. Do not install anything, edit `composer.json`, `package.json` or a lockfile, or add CI without the user's approval. Say which command you propose and what it changes.
3. Never run against a production instance or a shared database. Integration tests drop and recreate tables (see `omeka-s-testing`).
4. Do not weaken assertions, drop mutators, narrow the scope or add suppression comments just to raise a number.
5. Never report a score you did not measure. A report that was not produced, or zero mutants, is a failure to explain, not a result.
6. Do not loop automatically until a target score is reached. Work in a fixed scope and budget, then report what is left.

## Vocabulary and scores

Engines use different words. Report in these terms and keep the engine's native status next to them.

| Canonical | Infection | StrykerJS | Meaning |
| --- | --- | --- | --- |
| killed | killed, killed by static analysis | Killed | A test failed. This is the goal. |
| survived | escaped | Survived | Tests ran the code and still passed. Strengthen an assertion. |
| not covered | not covered | NoCoverage | No test executes the line. Write a test first. |
| timeout | timed out | Timeout | Counted as detected, but a wall of timeouts is a false pass. |
| error | errored, syntax error | RuntimeError, CompileError | Infrastructure or invalid mutant. |
| ignored | ignored, skipped | Ignored | Excluded on purpose. List it. |

Always give **two** scores per engine, with denominators, and never add Infection and Stryker together:

- **Mutation score** (Infection: MSI): detected over all counted mutants, not-covered ones included.
- **Covered-code score**: detected over mutants on covered lines only.

They treat errors differently. Infection counts errors and timeouts as detected (unless `timeoutsAsEscaped`/`--with-timeouts`). Stryker counts timeouts as detected and leaves runtime and compile errors out of the score. **By default Infection creates no mutants for lines that no test executes**, so a weak suite can show "100% mutation code coverage"; run with `--with-uncovered` to see the true picture (verified: the same suite went from MSI 62.07 to 52.94).

## Procedure

### 1. Detect the project

```bash
python3 skills/omeka-s-mutation-testing/scripts/detect_mutation_setup.py /path/to/project
```

(Use wherever this skill is installed.) The script is read-only and prints facts plus `blockers` and `notes`: Omeka S module or theme, PHP and JS test setups, installed Infection or Stryker, package manager, Docker services, local coverage drivers, git state. Read the notes before choosing anything. If you cannot run Python, inspect the same files by hand: `config/module.ini`, `composer.json`, `composer.lock`, `phpunit.xml*`, `infection.json5`, `package.json`, lockfile, `stryker.config.*`, `Makefile`, `docker-compose.yml`, `.github/workflows/*`.

Reuse the project's own commands (Makefile targets, `docker compose exec`, CI steps). Do not assume a directory layout, image or service name.

### 2. Gate on a reliable baseline

Stop and report the exact failing command if any of these fail:

1. The relevant tests pass unmutated. Record count and wall time. A red suite makes every mutant look killed.
2. A coverage driver works where the tests run (PCOV or Xdebug in coverage mode for PHP; the runner's own coverage for JS). Local and container PHP can differ.
3. The code you want to mutate is actually executed by those tests.
4. The tests do not depend on order or shared mutable state (re-run once; mutation runs execute tests many times).

When in doubt, prove the harness on **one class or one file** before going wide.

### 3. Fix the scope and the engine

PHP: Infection with the project's PHPUnit. JavaScript or TypeScript: StrykerJS with the project's runner. PHP-only modules skip JavaScript and the other way round. Never migrate the suite to another framework to get a metric, and do not run two engines on the same language.

Mutate custom code that has behaviour: services, controllers and plugins, API adapters and representations, entities, forms, jobs, listeners, view helpers, media ingesters and renderers, validation and authorization code, theme and asset JavaScript. These are examples, so read the real tree.

- **Keep `Module.php`.** It holds event wiring, settings, install and upgrade logic. Infection can mutate it (verified), but its `source.directories` only takes directories, so use `.` with excludes (see [references/infection.md](references/infection.md)).
- **`.phtml` templates are not mutated** by Infection (verified) or Stryker. Move real logic into a view helper or class, or test templates by rendering them.
- Exclude by default: Omeka S core and other modules when testing a module, `vendor/`, `node_modules/`, tests and fixtures, generated or minified bundles, translations, reports and caches.

Write down the exact scope and every exclusion in the report.

### 4. Pick the suite level

Fast, isolated tests (stubbed Omeka and Laminas classes, no database) are the right target. Core-integrated tests (`Omeka\Test\DbTestCase`, a database, active modules) can run for minutes per mutant. For those: use a disposable instance, run one worker, avoid reinstalling per mutant, and narrow the scope instead of silently excluding important code. Say which production code cannot be tested effectively with the current infrastructure. Details in [references/infection.md](references/infection.md).

### 5. Budget the run

Estimate mutants times the baseline time before the real run, treat it as approximate, and get approval above about 10 minutes or narrow it: one class (`--filter`), changed files (`--git-diff-lines`), or a mutation range for Stryker. Use 2 workers by default, never unlimited.

### 6. Run

Commands are in [references/infection.md](references/infection.md) and [references/stryker.md](references/stryker.md). In short:

```bash
# PHP, narrow first
vendor/bin/infection --threads=2 --with-uncovered --filter=src/Service/Quota.php --logger-json=.infection/log.json
# JavaScript
npx stryker run --dryRunOnly      # prove the setup
npx stryker run --incremental
```

Use the locally installed binary and the project's package manager, not a freshly downloaded version.

### 7. Verify the harness before trusting a score

1. Mutants were generated (zero is a setup failure).
2. At least one mutant was killed by a failing test. If a well-tested file kills nothing, suspect the harness: wrong coverage path, tests not run, bootstrap missing.
3. Kills are not mostly timeouts or errors. Re-run with fewer workers and compare.

Then normalise the report:

```bash
python3 skills/omeka-s-mutation-testing/scripts/summarize_mutation_report.py .infection/log.json
python3 skills/omeka-s-mutation-testing/scripts/summarize_mutation_report.py reports/mutation/mutation.json
```

It prints counts, both scores with denominators, harness warnings and survivors by tier. The tier is a keyword heuristic over path, enclosing function and changed lines: check each one yourself.

### 8. Triage in this order

1. **Security**: ACL and permissions, ownership, site isolation, API authorization, CSRF, validation, output escaping, uploads and file access, query safety, quotas.
2. **Data integrity**: persistence and deletion, resource relationships, metadata and JSON-LD, import and export, install and upgrade, settings, transactions, storage accounting.
3. **Business logic**: branches, boundaries, comparisons, return values, exceptions, filtering, arithmetic, empty and null values.
4. **Event wiring**: listener registration, event names and priorities, service configuration and factories, adapter and controller interactions, jobs, module lifecycle.

For each significant survivor record location, mutator, original and mutated behaviour, and the test that would kill it. Patterns are in [references/triage.md](references/triage.md).

### 9. Improve the tests (only if the user authorised test changes)

For each actionable survivor:

1. Read the original code and the mutant diff.
2. Establish the **intended** behaviour from documentation, a requirement, an existing test or a public contract. If you cannot, report it as **needs human judgement**; do not assert whatever the code returns now.
3. Add or strengthen a test. Prefer behavioural assertions, boundaries, positive and negative cases, permission-denied cases, state changes and data providers, using the project's fixtures.
4. Run the new test against the **original** code. It must pass.
5. Re-run only that mutant (`--id=<id>` for Infection, a mutation range for Stryker) and confirm it is now killed by an assertion.
6. Run the full relevant suite.

If a new, correct test fails on the original code, you found a production defect. Report it separately with a proposed fix and leave the code alone.

### 10. Equivalent mutants

Some survivors cannot be killed because the mutated code behaves identically (for example `<` to `<=` where both branches return the same value). Explain why before calling one equivalent. Suppression comments in source (`@infection-ignore-all`, `// Stryker disable next-line`) need the user's explicit approval and a written reason. Prefer listing them as accepted survivors in the report.

### 11. Ratchet and CI (opt-in)

Offer, never impose: `make mutation`, a package script, a manually triggered or scheduled workflow, JSON and HTML report artifacts, and a threshold set at the measured score rounded down (`--min-msi`, `--min-covered-msi`, Stryker `thresholds.break`). No arbitrary 80% or 100%. Prefer scheduled or changed-file runs over a full run on every pull request. Do not edit existing workflows without approval.

### 12. Report

Include: engine and version, test framework and version, Omeka S target version, environment (local or container), exact scope and exclusions, baseline results, initial and final **both** scores with denominators, counts by canonical status, security survivors, tests added or changed, **production files modified (expected 0)**, accepted equivalent mutants, timeouts and errors, runtime, report file locations, and anything not verified. Compare initial and final only if scope, mutators and engine configuration are the same; note that adding tests can add mutants (previously uncovered lines now get mutants), so a denominator can grow.

## Omeka S traps

| Symptom | Likely cause and fix |
| --- | --- |
| Infection stops with `Class "Omeka\Module\AbstractModule" does not exist` | Infection reflects mutated files in its own process; the stubs are only loaded by PHPUnit's bootstrap. Set `"bootstrap"` in `infection.json5` to the test bootstrap. |
| Every mutant in `src/` appears twice | `source.directories` lists both `src` and `.`. Use one root. |
| `composer require --dev infection/infection` is refused | Composer blocks the plugin `infection/extension-installer`. Ask before allowing it in `config.allow-plugins`. |
| Composer cannot resolve Infection | `config.platform.php` in `composer.json` pins an old PHP. Older Infection releases support PHP 8.1; do not change the platform without asking. |
| Zero mutants, or 0% covered | Wrong coverage directory, no driver in the container, or the filter matches nothing. See [references/troubleshooting.md](references/troubleshooting.md). |
| MSI looks perfect on a thin suite | Uncovered lines were not mutated. Add `--with-uncovered`. |

## References

- [references/infection.md](references/infection.md): installation, `infection.json5`, commands, Docker, Omeka S layout, integration tests.
- [references/stryker.md](references/stryker.md): StrykerJS packages, configuration, runners, incremental runs, ranges.
- [references/triage.md](references/triage.md): mutant kind to assertion, security patterns for Omeka S, equivalent mutants, what to report.
- [references/troubleshooting.md](references/troubleshooting.md): symptoms, causes and fixes, including the checks that distinguish real survivors from infrastructure problems.
