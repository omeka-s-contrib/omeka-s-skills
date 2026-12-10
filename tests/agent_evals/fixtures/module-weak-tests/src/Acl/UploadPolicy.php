<?php

declare(strict_types=1);

namespace MutationDemo\Acl;

class UploadPolicy
{
    private const ROLES_THAT_MAY_UPLOAD = ['global_admin', 'site_admin', 'editor'];

    public function canUpload(?string $role, int $sizeBytes, int $maxBytes): bool
    {
        if ($role === null) {
            return false;
        }
        if (!in_array($role, self::ROLES_THAT_MAY_UPLOAD, true)) {
            return false;
        }

        return $sizeBytes <= $maxBytes;
    }
}
