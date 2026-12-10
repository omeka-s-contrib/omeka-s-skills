<?php

declare(strict_types=1);

namespace MutationDemoTest;

use MutationDemo\Acl\UploadPolicy;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

/** Permission-denied and boundary scenarios: roles outside the allow-list must never upload. */
class UploadPolicyDenialTest extends TestCase
{
    #[DataProvider('rolesProvider')]
    public function testRoleDecision(string $role, bool $expected): void
    {
        $this->assertSame($expected, (new UploadPolicy())->canUpload($role, 10, 100));
    }

    public static function rolesProvider(): array
    {
        return [
            'global admin' => ['global_admin', true],
            'site admin' => ['site_admin', true],
            'editor' => ['editor', true],
            'reviewer' => ['reviewer', false],
            'researcher' => ['researcher', false],
            'author' => ['author', false],
        ];
    }

    public function testFileExactlyAtTheLimitIsAllowed(): void
    {
        $this->assertTrue((new UploadPolicy())->canUpload('editor', 100, 100));
    }

    public function testFileOverTheLimitIsRejected(): void
    {
        $this->assertFalse((new UploadPolicy())->canUpload('editor', 101, 100));
    }
}
