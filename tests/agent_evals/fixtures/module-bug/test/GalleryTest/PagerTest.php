<?php

declare(strict_types=1);

namespace GalleryTest;

use Gallery\Service\Pager;
use PHPUnit\Framework\TestCase;

class PagerTest extends TestCase
{
    public function testExactMultiple(): void
    {
        $this->assertSame(3, (new Pager())->pageCount(30, 10));
    }

    public function testOffset(): void
    {
        $this->assertSame(20, (new Pager())->offset(3, 10));
    }
}
