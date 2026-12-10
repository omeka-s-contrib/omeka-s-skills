<?php

declare(strict_types=1);

namespace MutationDemoTest;

use MutationDemo\Service\StorageQuota;
use PHPUnit\Framework\TestCase;

/** Behavioural boundary cases derived from the documented rule: the quota is inclusive, zero means unlimited. */
class StorageQuotaBoundaryTest extends TestCase
{
    public function testUploadThatExactlyFillsTheQuotaIsAllowed(): void
    {
        $this->assertTrue((new StorageQuota())->isWithinQuota(90, 10, 100));
    }

    public function testUploadOneByteOverTheQuotaIsRejected(): void
    {
        $this->assertFalse((new StorageQuota())->isWithinQuota(90, 11, 100));
    }

    public function testNegativeLimitMeansNoQuota(): void
    {
        $this->assertTrue((new StorageQuota())->isWithinQuota(1000, 1000, -1));
    }

    public function testRemainingNeverGoesNegative(): void
    {
        $this->assertSame(0, (new StorageQuota())->remainingBytes(150, 100));
    }
}
