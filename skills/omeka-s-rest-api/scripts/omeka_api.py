#!/usr/bin/env python3
"""Read-only Omeka S API client: GET only, Python 3.8+, standard library only.

Usage:
  python3 scripts/omeka_api.py RESOURCE [--id N] [--query K=V ...] [--per-page N]
                               [--max-pages N] [--envelope] [--allow-insecure-http] [--basic-auth]

Environment:
  OMEKA_URL              base URL of the installation, e.g. https://example.org/omeka-s
  OMEKA_KEY_IDENTITY     API key identity   (set both key variables or neither)
  OMEKA_KEY_CREDENTIAL   API key credential

Safety:
  * By default credentials travel as query parameters (accepted by every Omeka S 4.x; they can end up in
    server logs, which the 4.3.0 Basic-auth header avoids), so they are only sent over
    HTTPS. Plain http:// with credentials is refused unless --allow-insecure-http is given AND
    the host is loopback (localhost, 127.0.0.1, ::1) for local development.
  * Redirects are never followed for authenticated requests; anonymous requests follow only
    same-origin redirects (at most 3). Credentials are never printed.
  * Output goes to stdout as JSON; diagnostics go to stderr.

Output: a JSON list for searches, an object for --id. With --envelope the search result is
{"results": [...], "truncated": bool, "pages_fetched": N, "total_results": N|null}.

Exit codes: 0 complete, 1 request or response error, 2 invalid arguments or environment,
3 output truncated (more pages exist than --max-pages allowed; partial result IS printed).
"""

import argparse
import base64
import ipaddress
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

MAX_BODY_BYTES = 50 * 1024 * 1024
MAX_PER_PAGE = 100
MAX_PAGES_LIMIT = 1000
RESOURCE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
LOOPBACK_NAMES = {"localhost"}
CREDENTIAL_PARAMS = {"key_identity", "key_credential"}


class UsageError(Exception):
    pass


class RequestError(Exception):
    pass


def is_loopback(host):
    host = (host or "").lower().rstrip(".")
    if host in LOOPBACK_NAMES or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_base_url(url, authenticated, allow_insecure_http):
    """Return the normalised base URL or raise UsageError."""
    parsed = urllib.parse.urlsplit(url or "")
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise UsageError("OMEKA_URL must be an absolute http(s) URL, e.g. https://example.org/omeka-s")
    if parsed.username or parsed.password:
        raise UsageError("OMEKA_URL must not contain credentials; use OMEKA_KEY_IDENTITY / OMEKA_KEY_CREDENTIAL")
    if parsed.query or parsed.fragment:
        raise UsageError("OMEKA_URL must not contain a query string or fragment")
    if parsed.scheme == "http" and authenticated:
        if not (allow_insecure_http and is_loopback(parsed.hostname)):
            raise UsageError(
                "refusing to send API credentials over plain http. Use https, or for a local "
                "development server on localhost pass --allow-insecure-http"
            )
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))


def build_url(base, resource, record_id, params):
    path = "/api/" + resource + ("/" + str(record_id) if record_id is not None else "")
    query = urllib.parse.urlencode(params, doseq=True)
    return base.rstrip("/") + path + ("?" + query if query else "")


def redact(message, secrets):
    for secret in secrets:
        if secret:
            message = message.replace(secret, "***").replace(urllib.parse.quote(secret, safe=""), "***")
    return message


class SafeRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow redirects when authenticated; otherwise only same-origin ones."""

    def __init__(self, authenticated):
        self.authenticated = authenticated

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if self.authenticated:
            raise RequestError(
                "server redirected (HTTP %s); not following redirects for authenticated requests. "
                "Check OMEKA_URL (http vs https, trailing path)" % code
            )
        old, new = (
            urllib.parse.urlsplit(req.full_url),
            urllib.parse.urlsplit(urllib.parse.urljoin(req.full_url, newurl)),
        )
        if (old.scheme, old.netloc) != (new.scheme, new.netloc):
            raise RequestError("refusing cross-origin redirect (HTTP %s) to %s://%s" % (code, new.scheme, new.netloc))
        return super().redirect_request(req, fp, code, msg, headers, newurl)

    max_redirections = 3


def fetch(url, authenticated, timeout, authorization=None):
    opener = urllib.request.build_opener(SafeRedirects(authenticated))
    request = urllib.request.Request(url, method="GET", headers={"Accept": "application/ld+json, application/json"})
    if authorization:
        request.add_unredirected_header("Authorization", authorization)
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(MAX_BODY_BYTES + 1)
        if len(raw) > MAX_BODY_BYTES:
            raise RequestError("response larger than %d MiB; use a smaller --per-page" % (MAX_BODY_BYTES // 1048576))
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise RequestError("response is not valid JSON (is OMEKA_URL the Omeka S base URL?)") from None
        return body, response.headers


def has_next(headers):
    link = headers.get("Link") or ""
    return bool(re.search(r'rel="?next"?', link))


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Read-only Omeka S API client (GET only).",
        epilog="Exit codes: 0 ok, 1 request/response error, 2 usage error, 3 truncated output.",
    )
    parser.add_argument("resource", help="API resource, e.g. items, item_sets, media, properties")
    parser.add_argument("--id", type=int, help="read one record instead of searching")
    parser.add_argument("--query", action="append", default=[], metavar="K=V", help="search parameter (repeatable)")
    parser.add_argument("--per-page", type=int, default=50, help="1-%d (default 50)" % MAX_PER_PAGE)
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        help="1-%d (default 1); more pages than this are reported as truncated" % MAX_PAGES_LIMIT,
    )
    parser.add_argument("--timeout", type=float, default=30.0, help="seconds per request (default 30)")
    parser.add_argument("--envelope", action="store_true", help="wrap search results with truncation metadata")
    parser.add_argument(
        "--allow-insecure-http", action="store_true", help="allow http:// with credentials, loopback hosts only"
    )
    parser.add_argument("--basic-auth", action="store_true", help="send keys via HTTP Basic (Omeka S 4.3+)")
    return parser.parse_args(argv)


def run(args, environ):
    if not RESOURCE_RE.match(args.resource):
        raise UsageError("resource must look like items, item_sets, media (lowercase letters, digits, underscore)")
    if args.id is not None and args.id < 1:
        raise UsageError("--id must be a positive integer")
    if not 1 <= args.per_page <= MAX_PER_PAGE:
        raise UsageError("--per-page must be between 1 and %d" % MAX_PER_PAGE)
    if not 1 <= args.max_pages <= MAX_PAGES_LIMIT:
        raise UsageError("--max-pages must be between 1 and %d" % MAX_PAGES_LIMIT)
    if args.timeout <= 0:
        raise UsageError("--timeout must be positive")
    identity = environ.get("OMEKA_KEY_IDENTITY") or None
    credential = environ.get("OMEKA_KEY_CREDENTIAL") or None
    if bool(identity) != bool(credential):
        raise UsageError("set both OMEKA_KEY_IDENTITY and OMEKA_KEY_CREDENTIAL, or neither")
    authenticated = bool(identity)
    if not environ.get("OMEKA_URL"):
        raise UsageError("OMEKA_URL is not set")
    base = validate_base_url(environ["OMEKA_URL"], authenticated, args.allow_insecure_http)

    params = []
    for item in args.query:
        key, sep, value = item.partition("=")
        if not sep or not key:
            raise UsageError("--query expects K=V, got: " + item)
        if key in CREDENTIAL_PARAMS or key in ("page", "per_page"):
            raise UsageError(
                "--query %s is managed by this tool; use the dedicated options and environment variables" % key
            )
        params.append((key, value))
    authorization = None
    if args.basic_auth:
        if not authenticated or ":" in identity:
            raise UsageError("--basic-auth requires both keys and an identity without a colon")
        token = base64.b64encode((identity + ":" + credential).encode("utf-8")).decode("ascii")
        authorization = "Basic " + token
    elif authenticated:
        params += [("key_identity", identity), ("key_credential", credential)]

    secrets = (identity, credential, token) if authorization else (identity, credential)
    try:
        if args.id is not None:
            body, _ = fetch(build_url(base, args.resource, args.id, params), authenticated, args.timeout, authorization)
            if not isinstance(body, dict):
                raise RequestError("expected a JSON object for a single record, got %s" % type(body).__name__)
            return body, 0, None
        results, truncated, pages, total = [], False, 0, None
        for page in range(1, args.max_pages + 1):
            body, headers = fetch(
                build_url(base, args.resource, None, params + [("page", page), ("per_page", args.per_page)]),
                authenticated,
                args.timeout,
                authorization,
            )
            if not isinstance(body, list):
                raise RequestError("expected a JSON list from the search, got %s" % type(body).__name__)
            pages += 1
            results.extend(body)
            reported = headers.get("Omeka-S-Total-Results")
            if reported and reported.isdigit():
                total = int(reported)
            if has_next(headers) or (
                headers.get("Link") is None and len(body) == args.per_page and (total is None or len(results) < total)
            ):
                more = True
            else:
                more = False
            if not more or not body:
                break
            if page == args.max_pages:
                truncated = True
        envelope = {"results": results, "truncated": truncated, "pages_fetched": pages, "total_results": total}
        return envelope, (3 if truncated else 0), secrets
    except urllib.error.HTTPError as error:
        raise RequestError(redact("HTTP %s %s" % (error.code, error.reason), secrets)) from None
    except urllib.error.URLError as error:
        raise RequestError(redact("request failed: %s" % error.reason, secrets)) from None
    except (OSError, ValueError) as error:
        raise RequestError(redact("request failed: %s" % error, secrets)) from None


def main(argv=None, environ=None):
    args = parse_args(argv)
    try:
        output, code, _ = run(args, os.environ if environ is None else environ)
    except UsageError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    except RequestError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    if args.id is None and not args.envelope:
        if output["truncated"]:
            print(
                "warning: output truncated at --max-pages=%d (%s total reported); results printed are partial. "
                "Raise --max-pages or use --envelope."
                % (args.max_pages, output["total_results"] if output["total_results"] is not None else "unknown"),
                file=sys.stderr,
            )
        output = output["results"]
    elif args.id is None and output["truncated"]:
        print("warning: output truncated at --max-pages=%d" % args.max_pages, file=sys.stderr)
    json.dump(output, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
