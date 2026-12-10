<?php

declare(strict_types=1);

namespace MutationDemo\Service;

class StorageQuota
{
    /** A limit of zero or less means "no quota". */
    public function isWithinQuota(int $usedBytes, int $incomingBytes, int $limitBytes): bool
    {
        if ($limitBytes <= 0) {
            return true;
        }

        return $usedBytes + $incomingBytes <= $limitBytes;
    }

    public function remainingBytes(int $usedBytes, int $limitBytes): int
    {
        return max(0, $limitBytes - $usedBytes);
    }
}
