---
name: omeka-s-cli-extension
description: Add commands to the third-party Omeka-S-Cli from an Omeka S module using the omeka-s-contrib/omeka-s-cli-extension interfaces (implement OSC\Extension\Command, declare a Definition, register commands under the omeka_s_cli key in module.config.php, use Context, Input, Output and Reporter). Use when a module should expose shell commands through omeka-s-cli, or when testing or debugging such commands.
license: MIT (complete terms in LICENSE.txt)
compatibility: Needs PHP and the third-party Omeka-S-Cli to run the commands; the extension interfaces are a community specification.
metadata:
  author: omeka-s-contrib
  version: "0.3.0"
---

# Omeka-S-Cli extension commands

A module can contribute commands to `omeka-s-cli` while it is active. The interface package (<https://github.com/omeka-s-contrib/omeka-s-cli-extension>, v0.2.0 at the time of writing) holds interfaces and two enums, no code. This is a young community API: pin `api` constraints and re-read the README before relying on a detail.

## When to use

Exposing module operations (list/export/import/cleanup/sync) to scripts and CI, without a web UI.

## 1. Inspect first

- The module's `Module.php`, `config/module.config.php`, and `composer.json`.
- Installed `omeka-s-cli` version (`omeka-s-cli --version` prints only that). Omeka-S-Cli 1.0.x bundles extension API 0.2.0 (its `composer.lock`), so declare `'api' => '^0.2'`.
- Existing built-in prefixes you must not reuse (`core:`, `module:`, `item:`, ... see the CLI command list).

## 2. Install the interfaces (development only)

```bash
composer require --dev omeka-s-contrib/omeka-s-cli-extension
```

Do not bundle it in the module release; `omeka-s-cli` brings its own copy.

## 3. Write a command

```php
namespace MyModule\Cli;

use OSC\Extension\{Command, Context, Definition, Input, OutputFormat};

final class ListCommand implements Command
{
    public function configure(Definition $definition): void
    {
        $definition
            ->name('my-module:list')
            ->description('List things')
            ->option('--active-only', 'Only list active things')
            ->outputFormats(OutputFormat::Table, OutputFormat::Json);
    }

    public function execute(Input $input, Context $context): int
    {
        $rows = []; // fetch through Omeka services: $context->omeka()->getServiceManager()->get(...)
        if (!$rows) {
            $context->reporter()->warning('Nothing found.');   // stderr
        }
        $context->output()->formatted($rows, OutputFormat::Table);   // always output data, so --json gives []
        return 0;
    }
}
```

Rules from the interface README:

- The class is instantiated **without constructor arguments**.
- Names are `prefix:name`, lowercase letters/digits in hyphen-joined parts; the prefix must not be one the CLI uses.
- Arguments: `<required>`, `[optional]`, `<files...>` (last only). Options: `-f --force` switch, `--level <n>` value, `--level [n]` optional value; one value per option; global flags (`-b --base-path`, `-q --quiet`, `-v`, `--debug`...) and the format flags (`--json`...) of the formats the command declares are reserved.
- Messages go to the reporter (stderr), data to output (stdout), as for built-in commands.

## 4. Register it

```php
// config/module.config.php
return [
    'omeka_s_cli' => [
        'api' => '^0.2',
        'commands' => [\MyModule\Cli\ListCommand::class],
    ],
];
```

The configuration holds class names only, so command classes are never loaded in the web UI. A disabled or uninstalled module contributes nothing. A command the CLI cannot use is skipped with a warning on stderr; the rest keep working.

## 5. Decision rules

- Keep commands thin: call the module's own services/API, no duplicated business logic.
- Respect authorization: CLI runs with server privileges, so make destructive commands require an explicit flag and support `--dry-run` where sensible.
- Never print secrets; return non-zero on failure.
- Use `--skip-extensions` to isolate whether a failure comes from an extension.

## 6. Verify

```bash
omeka-s-cli module:install MyModule
omeka-s-cli | grep my-module
omeka-s-cli my-module:list --json
omeka-s-cli my-module:list --help
omeka-s-cli --skip-extensions | grep -c my-module     # expect 0
```

## References

- [references/api-notes.md](references/api-notes.md)
- Upstream: <https://github.com/omeka-s-contrib/omeka-s-cli-extension>; CLI docs: <https://ghentcdh.github.io/Omeka-S-Cli/extensions/>
