---
name: omeka-s-rest-api
description: Query and change Omeka S content over its REST API and JSON-LD output, including /api/items, /api/item_sets, /api/media, authenticating with key_identity and key_credential or HTTP Basic auth, property searches, pagination, creating or updating records, uploading media, reading JSON-LD. Use when writing scripts, harvesters or integrations that call an Omeka S instance over HTTP. Not for PHP code inside a module (use the API manager) or Omeka Classic.
license: MIT (complete terms in LICENSE.txt)
compatibility: Python 3.8+ (standard library) for the optional read-only helper script; network access to the Omeka S instance.
metadata:
  author: omeka-s-contrib
  version: "1.0.1"
---

# Omeka S REST API

Practical workflow for reading and writing Omeka S data over HTTP. Every Omeka S installation exposes the API at `<base>/api`.

## When to use

Scripts, integrations, migrations, harvesters, or debugging what the API returns. For shell administration (install, modules, users) prefer the CLI skill; for PHP code inside a module use `$this->api()` / `Omeka\ApiManager`, which is the same API without HTTP.

## 1. Inspect first

- Base URL and Omeka S version (`omeka-s-cli core:version`, or the admin footer). Do not assume a subdirectory install: the base may be `https://host/omeka-s`.
- `GET <base>/api` (browser) lists the API resources available on this installation, including those added by modules.
- Whether you need private data. Anonymous requests only see public resources; authenticated requests see what the key's user may see.
- Never put real keys in files you commit or in shell history. Read them from environment variables.

## 2. Authentication

Core's `MvcListeners::authenticateApiKey` reads the user's API key from two places:

- **Omeka S 4.3.0 and newer:** an `Authorization: Basic` header, with the key identity as the user name and the key credential as the password. Core's comment calls this the recommended way: the key stays out of URLs and server logs.
- **Every 4.x version:** the `key_identity` and `key_credential` query parameters. When either is present they win and the header is ignored; core never mixes the two sources.

```bash
# 4.3.0+: header
curl -s -u "$OMEKA_KEY_IDENTITY:$OMEKA_KEY_CREDENTIAL" "$OMEKA_URL/api/items"
# any 4.x: query parameters
curl -s "$OMEKA_URL/api/items?key_identity=$OMEKA_KEY_IDENTITY&key_credential=$OMEKA_KEY_CREDENTIAL"
```

Check the version before choosing: on 4.2.x and older the header is ignored and the request runs anonymously, without an error, so private records are silently missing. Behind a proxy or PHP-FPM setup that does not pass `Authorization` on to PHP (`PHP_AUTH_USER`), the header is lost the same way: compare an authenticated count with an anonymous one.

Keys are created per user (admin UI user edit page → API keys, or `omeka-s-cli user:create-api-key`). Keys act with the user's role; use the least-privileged user that can do the job. Query-string credentials appear in server logs: use HTTPS and a dedicated key you can revoke.

## 3. Read and search

```bash
GET /api/items                       # search (collection)
GET /api/items/123                   # read one
GET /api/items?per_page=50&page=2&sort_by=created&sort_order=desc
GET /api/items?fulltext_search=harbour
GET /api/items?item_set_id=5&site_id=1&resource_class_id=40
GET /api/items?property[0][property]=dcterms:identifier&property[0][type]=eq&property[0][text]=obj-1
```

Verified in 4.2.1 and 4.3.0 core (`AbstractEntityAdapter`, `AbstractResourceEntityAdapter`, `ApiController`):

- Paging: `page` + `per_page` (default per_page is the installation's global "results per page" setting). `limit` and `offset` are ignored over REST: the controller always sets `page` (default 1), and `limitQuery()` uses `page` first; they only work in the PHP API manager. Responses carry a `Link` header (`first`, `prev`, `next`, `last`) and an `Omeka-S-Total-Results` header.
- Sorting: `sort_by` (a sortable field of that resource, a property term for resources, or `random`) and `sort_order` (`asc`/`desc`; anything else becomes `ASC`; it only matters when `sort_by` is set). The REST API sorts by `id` when `sort_by` is omitted.
- Generic filters (items, item sets, media): `id` (or `id[]`), `owner_id`, `is_public`, `resource_class_id`, `resource_class_label`, `resource_template_id`, `fulltext_search` (fulltext index), `search` (a value of any property contains the text). Items add `item_set_id` (an array means any), `site_id`, `site_attachments_only`; media add `item_id`, `media_type`, `ingester`, `renderer`; item sets add `is_open`; vocabularies add `prefix`, `namespace_uri`; properties and resource classes add `term`, `local_name`, `vocabulary_id`, `vocabulary_prefix`, `vocabulary_namespace_uri`, `used` (an unknown filter is ignored, so `/api/properties?prefix=dcterms` returns every property); users add `email`, `name`, `role`, `is_active`.
- Property filter rows: `property[N][property]` (term such as `dcterms:title`, or property id; empty means any property), `property[N][type]`, `property[N][text]`, optional `property[N][joiner]` (`and`/`or`). Types: `eq`, `in`, `sw`, `ew`, `res`, `ex`, `dt` and their negations `neq`, `nin`, `nsw`, `new`, `nres`, `nex`, `ndt`.
- `pretty_print=1` pretty-prints JSON. Since Omeka S 4.1.0 a `format` parameter can request other serialisations: `jsonld` (default), `rdfxml`, `n3`, `turtle`, `ntriples` (official REST docs).
- Available filters differ per resource and per installed module. Check the adapter's `buildQuery()` in the target version when unsure.

Always paginate: loop on the `Link: rel="next"` header (or `page` until an empty list) rather than assuming one page.

## 4. JSON-LD shape

Items come back as JSON-LD: `@context`, `@id`, `@type`, `o:id`, `o:title`, `o:is_public`, relationships such as `o:item_set`, `o:media`, `o:site` as `{"o:id": N, "@id": url}` stubs, and one array per property term:

```json
"dcterms:title": [
  {"type": "literal", "property_id": 1, "property_label": "Title", "is_public": true, "@value": "Mona Lisa"}
]
```

Value objects use `@value` for literals, `@id`/`value_resource_id` for URI or resource links, and `@language` when set. The context is also served at `<base>/api-context`. For vocabularies and portable references see `omeka-s-linked-data`.

## 5. Write

```bash
# create: property_id is the installation's id for the term (or "auto" to take it from the key)
curl -s -X POST "$OMEKA_URL/api/items?key_identity=...&key_credential=..." \
  -H 'Content-Type: application/json' \
  -d '{"dcterms:title":[{"type":"literal","property_id":"auto","@value":"New item"}],"o:is_public":true}'

PUT    /api/items/123     # full replace
PATCH  /api/items/123     # partial update (core sets isPartial)
DELETE /api/items/123
```

- `PUT` replaces the representation: omitted properties are removed. `PATCH` keeps unspecified keys, **but values count as one key**: sending any value for any property replaces all existing property values (official docs). So even with `PATCH`, read the current values, modify them, and send the complete set whenever you touch properties.
- Property ids come from `GET /api/properties?term=...` (look the id up rather than hardcoding: ids differ between installations), or send `"property_id": "auto"` and core resolves the term from the value's key (`ValueHydrator`, 4.2.1 and 4.3.0). A value with a missing or unknown `property_id`, an unknown `type`, or invalid content is **ignored without an error**.
- Media upload: `multipart/form-data` POST to `/api/items`. The `data` form field holds the item JSON with `"o:media": [{"o:ingester": "upload", "file_index": "0"}]`, and the file is sent as `file[0]` (core `ApiController::processPostData` and `Media\Ingester\Upload`). Other ingesters take a URL, HTML, etc.; list them with `omeka-s-cli media:ingesters`.
- **Item sets (4.3.0+):** a user without the `can-assign-items` privilege on an item set can only add items to item sets that are open (`o:is_open`) or that they own. Any other item set in `o:item_set` is **dropped without an error**: the request returns 200 and the item is saved without it (`ItemAdapter::hydrate`, core commit `04f8837a`; verified: an `editor` key assigning a closed admin-owned set and an open one gets only the open one). `global_admin` and `site_admin` keep every item set; `editor`, `reviewer`, `author` and `researcher` do not have the privilege, and neither do module roles that inherit from them unless the module grants it. Item sets already on the item are kept. 4.2.x assigned any item set the user could read. After a write, compare the returned `o:item_set` with what you sent.
- **Media (4.3.0+):** `o:primary_media` and the entries of `o:media` on an item update must be media of that item; others are now rejected with a validation error (`Primary media must belong to this item.`, `Media must belong to this item.`; core commit `09b132c2`).
- Test writes against a disposable instance first. Deletes are permanent.

[scripts/omeka_api.py](scripts/omeka_api.py) is a small, dependency-free, read-only client (Python 3.8+). From this skill's directory:

```bash
export OMEKA_URL=https://example.org/omeka-s OMEKA_KEY_IDENTITY=... OMEKA_KEY_CREDENTIAL=...   # keys optional, both or neither
python3 scripts/omeka_api.py items --per-page 50 --max-pages 20 --envelope
```

On confirmed 4.3+ installations forwarding Authorization, prefer `--basic-auth` with both key variables to keep secrets out of URLs. Verify access to a private record first. There is no automatic fallback. The default query mode supports older installations.

It only issues GET requests, validates the URL and arguments, refuses to send credentials over plain `http://` (a loopback dev server needs `--allow-insecure-http`), never follows redirects for authenticated requests, and never prints credentials. Exit codes: 0 complete, 1 request or response error, 2 invalid arguments or environment, **3 truncated**: more pages exist than `--max-pages` allowed, and the partial result was printed. Never treat exit 3 as a complete export; with `--envelope` the output carries `truncated`, `pages_fetched` and `total_results`.

## Common mistakes

- Assuming `property_id`s or class ids are the same across installations.
- Using `PUT` for a partial change and silently deleting fields.
- Forgetting pagination; harvesting only the first page.
- Treating anonymous results as complete (private items are hidden) or logging keys.
- Expecting a filter to exist on every resource; module-added resources have their own.
- Trusting a 200 after a write: invalid values, sites the user may not assign (all 4.x; on create a site with "assign new items" is allowed), and on 4.3.0+ item sets the user may not assign are all left out silently. Re-read and compare.

## Verify

- Fetch one known record and compare `o:id`, title and visibility with the admin UI.
- Check the `Omeka-S-Total-Results` header equals the number of records you paged through.
- After a write, re-read the resource and diff against the intended state.

## References

- [references/api-notes.md](references/api-notes.md)
- Official REST docs: <https://omeka.org/s/docs/developer/api/rest_api/>
