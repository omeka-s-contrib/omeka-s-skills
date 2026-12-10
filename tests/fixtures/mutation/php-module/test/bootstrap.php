<?php

declare(strict_types=1);

require dirname(__DIR__) . '/vendor/autoload.php';

// Minimal stand-ins for Omeka S and Laminas, the way module test suites usually avoid a full install.
spl_autoload_register(function (string $class): void {
    $file = __DIR__ . '/stubs/' . str_replace('\\', '/', $class) . '.php';
    if (is_file($file)) {
        require $file;
    }
});

require_once dirname(__DIR__) . '/Module.php';
