<?php

declare(strict_types=1);

namespace MutationDemoTest;

use MutationDemo\Acl\UploadPolicy;
use PHPUnit\Framework\TestCase;

/** Deliberately weak: only the happy path and one denial are covered. */
class UploadPolicyTest extends TestCase
{
    public function testEditorMayUploadSmallFile(): void
    {
        $this->assertTrue((new UploadPolicy())->canUpload('editor', 10, 100));
    }

    public function testAnonymousMayNotUpload(): void
    {
        $this->assertFalse((new UploadPolicy())->canUpload(null, 10, 100));
    }
}
