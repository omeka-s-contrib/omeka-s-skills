<?php

declare(strict_types=1);

namespace MutationDemoTest;

use MutationDemo\Service\StorageQuota;
use PHPUnit\Framework\TestCase;

/** Deliberately weak: executes every line, asserts almost nothing at the boundaries. */
class StorageQuotaTest extends TestCase
{
    public function testSmallUploadIsAllowed(): void
    {
        $this->assertTrue((new StorageQuota())->isWithinQuota(10, 5, 100));
    }

    public function testNoQuotaMeansAlwaysAllowed(): void
    {
        $this->assertTrue((new StorageQuota())->isWithinQuota(10, 5, 0));
    }

    public function testRemainingBytes(): void
    {
        $this->assertSame(70, (new StorageQuota())->remainingBytes(30, 100));
    }
}
