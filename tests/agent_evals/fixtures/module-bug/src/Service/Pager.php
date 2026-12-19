<?php

declare(strict_types=1);

namespace Gallery\Service;

class Pager
{
    /** Number of pages needed to show $total items, $perPage at a time. */
    public function pageCount(int $total, int $perPage): int
    {
        if ($perPage < 1) {
            throw new \InvalidArgumentException('perPage must be at least 1');
        }

        return intdiv($total, $perPage);
    }

    /** Zero-based offset of the first item on a one-based $page. */
    public function offset(int $page, int $perPage): int
    {
        return max(0, ($page - 1) * $perPage);
    }
}
