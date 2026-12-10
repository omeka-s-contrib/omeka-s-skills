# StrykerJS for Omeka S themes and module assets

StrykerJS (<https://stryker-mutator.io/docs/stryker-js/introduction/>, source <https://github.com/stryker-mutator/stryker-js>) mutates JavaScript and TypeScript and runs the project's own test runner. In Omeka S it applies to theme scripts (often `asset/js` or `asset/src`) and to module front-end code. PHP-only modules do not need it.

Verified for this skill on 2026-12-10 with `@stryker-mutator/core` 10.1.1 on Node.js 26 (npm `engines` says `>=22.0.0`), against a small disposable theme fixture (a disposable fixture kept in the skills project's own test suite). "Verified" means it was executed; "documented" means taken from upstream documentation and not run here.

## Packages and test runners

Install only what the detected runner needs, from the project's own package manager, as dev dependencies, with the **same version** for `core` and the runner plugin (the plugin's peer dependency pins `core`). Installing changes `package.json` and the lockfile: ask first.

| Runner | Plugin | Status |
| --- | --- | --- |
| Vitest | `@stryker-mutator/vitest-runner` (peer `vitest >= 2.0.0`) | verified with Vitest 5.1.2 |
| Jest | `@stryker-mutator/jest-runner` | verified with Jest 30.5.2 (CommonJS test) |
| Mocha | `@stryker-mutator/mocha-runner` (peer `mocha >= 7.2 < 13`) | verified with Mocha 11.8.0. **Failed with Mocha 12.0.3** (see below) |
| TypeScript type checking | `@stryker-mutator/typescript-checker` | listed by Stryker, not run here |

Mocha 12.0.3 with `@stryker-mutator/mocha-runner` 10.1.1 fails to load the plugin although 12 is inside the declared peer range:

```text
WARN PluginLoader Error during loading "@stryker-mutator/mocha-runner" plugin:
  Cannot find module '.../node_modules/mocha/lib/cli/run-helpers'
ERROR Stryker ... Cannot find TestRunner plugin "mocha". In fact, no TestRunner plugins were loaded.
```

If you meet it, run `npx stryker run --logLevel debug` to see the real load error, and use Mocha 11 (verified) or a newer Stryker release if one fixes it. Do not change the project's Mocha version without asking.

Package managers: only npm was run here. The configuration is the same with pnpm, Yarn or Bun, but invoke the locally installed binary with the project's manager (`npx`, `pnpm exec`, `yarn`, `bunx`) and keep its lockfile. Do not download a newer Stryker than the project pins just to run it. Plugins named `@stryker-mutator/*` in `node_modules` are loaded automatically (verified with debug logging).

Module format: ESM (`"type": "module"`) with Vitest and CommonJS with Jest and Mocha were verified. Keep the project's format.

## Configuration

Verified `stryker.config.json` for a Vitest theme:

```json
{
  "$schema": "./node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "testRunner": "vitest",
  "mutate": ["asset/js/**/*.js", "!asset/js/**/*.test.js"],
  "ignorePatterns": ["reports", ".stryker-tmp"],
  "coverageAnalysis": "perTest",
  "reporters": ["clear-text", "json", "html"],
  "jsonReporter": { "fileName": "reports/mutation/mutation.json" },
  "htmlReporter": { "fileName": "reports/mutation/mutation.html" },
  "incremental": false,
  "concurrency": 2,
  "timeoutMS": 10000,
  "thresholds": { "high": 80, "low": 60, "break": null }
}
```

What each setting does (documented, and exercised above):

- **`mutate`**: globs of **production** files, with `!` exclusions. Excluding tests, generated bundles (`dist`, minified files), vendored libraries and `node_modules` is your job; the default only guesses `src` and `lib`. A mutation **range** can follow a file name: `asset/js/pagination.js:11-18` (verified).
- **`ignorePatterns`**: files that are **not copied to the sandbox** where tests run. Use it for big or irrelevant directories (images, `reports`, `.stryker-tmp`, fixture overlays), never for files your tests or runner configuration need. `node_modules` and `.git` are always ignored.
- **`coverageAnalysis`**: default `perTest` runs only the tests that cover each mutant and lets Stryker tell **Survived** from **NoCoverage**. It requires tests that can run independently and in random order. `all` and `off` are the other values.
- **`concurrency`**: number of workers. Start with 2. Raise it only when tests do not share files or ports.
- **`timeoutMS`**: how long to wait for a test run. Timeouts count as detected, so keep it realistic and watch the timeout count.
- **`thresholds`**: `high`, `low` and `break`. `break` makes Stryker exit 1 when the score falls below it; `null` never fails. Set it from a measured baseline, in agreement with the user.
- **Reporters**: `json` writes the file the helper script reads; `html` is for people; `clear-text` prints the table. The JSON report stores statuses, not scores.

TypeScript projects keep their `tsconfig.json`; type checking of mutants needs the optional checker plugin, which was not run.

## Commands

| Goal | Command | Status |
| --- | --- | --- |
| Prove the setup without mutating | `npx stryker run --dryRunOnly` | verified |
| Full run | `npx stryker run` | verified |
| Incremental run | `npx stryker run --incremental` (default file `reports/stryker-incremental.json`, `--incrementalFile` to change) | verified |
| Force all mutants again | `npx stryker run --incremental --force` | verified |
| One file or a line range | `npx stryker run --mutate "asset/js/pagination.js:11-18"` | verified |
| Several worker processes | `-c 2` or `--concurrency 2` | from `--help` |
| Debug plugin or sandbox problems | `--logLevel debug` | verified |

Incremental mode (verified, rules documented at <https://stryker-mutator.io/docs/stryker-js/incremental/>): the first run says "No incremental result file found ... a full mutation testing run will be performed". A second run with nothing changed reported "32 of 32 mutant result(s) are reused". Documented reuse rules: a killed mutant is reused while its killing test still exists unchanged; a mutant that was not killed is reused while no new test covers it and no tests changed.

**Limits to respect:** Stryker only diffs the mutated files and the test files. It does not notice changes in other files, updated dependencies, environment variables, snapshots, or configuration, and static mutants get no test-change detection. After changing any of those, or when you need a number you will quote, run with `--force` (verified: it retests every mutant in scope and rewrites the incremental file). Do not compare an incremental run against a full run without saying so.

Sandbox: Stryker copies the project to `.stryker-tmp` and runs the tests there; add `.stryker-tmp/` and `reports/` to `.gitignore`.

## Reading the report

The JSON report (`schemaVersion` 1.0) has `files` (each with `source` and `mutants`), `thresholds`, `testFiles`, `config` and `framework`. Each mutant has `id`, `mutatorName`, `replacement`, `status`, `location`, `coveredBy`, `killedBy` and `static`. Statuses: `Killed`, `Survived`, `NoCoverage`, `Timeout`, `RuntimeError`, `CompileError`, `Ignored`, `Pending`.

Score definitions (documented at <https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/>, and matching the verified runs: 19 killed, 10 survived, 3 no coverage gave 59.38 and 65.52):

```text
detected      = killed + timeout
covered       = detected + survived
valid         = detected + survived + no coverage      (runtime and compile errors are not valid)
mutation score         = detected / valid
score on covered code  = detected / covered
```

Ignored mutants do not count against the score but stay visible.

## Suppressing a mutant (needs the user's approval)

```js
// Stryker disable next-line EqualityOperator: both branches return 1, the mutant is equivalent
```

Syntax (documented): `// Stryker [disable|restore] [next-line] <mutator list or all>[: reason]`. Always give the reason. Prefer listing the survivor as accepted in the report to scattering comments in production files.

## Omeka S notes

- Theme assets are usually built by Gulp or similar from a source directory; mutate the **source** files that the tests import, never the generated bundle in `asset/`.
- Code that needs `Omeka`'s `Common` JavaScript or the DOM of a rendered page is only as testable as your runner's environment (for example Vitest's `jsdom`). If a file cannot be exercised, report it as not testable with the current infrastructure rather than excluding it silently.
- Output-handling code (escaping, URL validation, `href` construction) belongs to the security tier of the triage. The verified fixture's URL helper accepts a protocol-relative `//host` link; a correct test for that exposes a production defect, which is reported, not patched.
