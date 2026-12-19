# API notes

Source: Omeka S v4.2.1, re-checked against v4.3.0 (`application/config/routes.config.php`, `application/src/Controller/ApiController.php`, `application/src/Mvc/MvcListeners.php`, `application/src/Api/Adapter/*`).

## Routes

| Route | Meaning |
|---|---|
| `/api` | Resource index (HTML in browser) |
| `/api/:resource` | Collection: GET search, POST create |
| `/api/:resource/:id` | One record: GET, PUT, PATCH, DELETE |
| `/api-context` | Merged JSON-LD `@context` (fires `api.context`) |

`resource` matches `[a-zA-Z0-9_-]+`. Core resources: `items`, `item_sets`, `media`, `sites`, `site_pages`, `users`, `vocabularies`, `properties`, `resource_classes`, `resource_templates`, `assets`, `jobs`, `modules`, `api_resources`, `value_annotations`. Modules add more.

## Authentication facts

- Credentials are read on routes flagged `__KEYAUTH__` (the API routes) from the `key_identity` and `key_credential` query parameters.
- Since v4.3.0 they can also come from an `Authorization: Basic` header (identity as user, credential as password), read through `PHP_AUTH_USER` / `PHP_AUTH_PW`. The header is used only when neither query parameter is present, and only for a request built from the PHP environment (`Laminas\Http\PhpEnvironment\Request`). v4.2.1 ignores the header.
- Without credentials the request is anonymous (public data only).
- Session authentication (browser login) also works for same-origin requests; scripts should use keys.

## Representations and events

Adapters fire `api.search.query`, `api.hydrate.pre|post`, `api.execute.pre|post` etc. Modules can add JSON-LD context terms with `api.context` and extra output formats with `api.output.formats`. See `omeka-s-module-development`.

## Version caveats

- Filters and fields are version dependent. When a parameter is rejected or ignored, read the adapter's `buildQuery()` in the installed version.
- `develop` may include features not in the latest release; do not rely on them.
