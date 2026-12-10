<?php

declare(strict_types=1);

namespace MutationDemo;

use Laminas\EventManager\SharedEventManagerInterface;
use Omeka\Module\AbstractModule;

class Module extends AbstractModule
{
    public function getConfig(): array
    {
        return ['mutation_demo' => ['max_upload_bytes' => 5242880]];
    }

    public function attachListeners(SharedEventManagerInterface $sharedEventManager): void
    {
        $sharedEventManager->attach(
            'Omeka\Api\Adapter\MediaAdapter',
            'api.create.pre',
            [$this, 'checkUpload'],
            100
        );
    }

    public function checkUpload($event): void
    {
        $event->stopPropagation(false);
    }
}
