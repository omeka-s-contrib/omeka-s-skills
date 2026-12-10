<?php

declare(strict_types=1);

namespace MutationDemoTest;

use Laminas\EventManager\SharedEventManagerInterface;
use MutationDemo\Module;
use PHPUnit\Framework\TestCase;

/** Deliberately weak: proves attachListeners() runs, not what it wires. */
class ModuleTest extends TestCase
{
    public function testAttachListenersAttachesSomething(): void
    {
        $manager = new class implements SharedEventManagerInterface {
            public int $calls = 0;

            public function attach($identifier, $eventName, callable $listener, $priority = 1)
            {
                $this->calls++;
            }
        };

        (new Module())->attachListeners($manager);

        $this->assertSame(1, $manager->calls);
    }

    public function testConfigHasASection(): void
    {
        $this->assertArrayHasKey('mutation_demo', (new Module())->getConfig());
    }
}
