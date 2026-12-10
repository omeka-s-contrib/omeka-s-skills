<?php

declare(strict_types=1);

namespace Laminas\EventManager;

interface SharedEventManagerInterface
{
    public function attach($identifier, $eventName, callable $listener, $priority = 1);
}
