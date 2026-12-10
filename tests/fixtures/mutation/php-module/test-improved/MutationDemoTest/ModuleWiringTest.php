<?php

declare(strict_types=1);

namespace MutationDemoTest;

use Laminas\EventManager\SharedEventManagerInterface;
use MutationDemo\Module;
use PHPUnit\Framework\TestCase;

/** The listener must be attached to the media adapter's create.pre event, before default listeners. */
class ModuleWiringTest extends TestCase
{
    public function testListenerIsAttachedToMediaCreatePre(): void
    {
        $attached = [];
        $manager = new class ($attached) implements SharedEventManagerInterface {
            public function __construct(private array &$attached)
            {
            }

            public function attach($identifier, $eventName, callable $listener, $priority = 1)
            {
                $this->attached[] = [$identifier, $eventName, $priority];
            }
        };

        (new Module())->attachListeners($manager);

        $this->assertSame([['Omeka\Api\Adapter\MediaAdapter', 'api.create.pre', 100]], $attached);
    }

    public function testDefaultUploadLimitIsFiveMebibytes(): void
    {
        $this->assertSame(5242880, (new Module())->getConfig()['mutation_demo']['max_upload_bytes']);
    }

    public function testUploadListenerExplicitlyKeepsPropagationGoing(): void
    {
        $event = new class {
            public array $calls = [];

            public function stopPropagation(bool $flag): void
            {
                $this->calls[] = $flag;
            }
        };

        (new Module())->checkUpload($event);

        $this->assertSame([false], $event->calls);
    }
}
