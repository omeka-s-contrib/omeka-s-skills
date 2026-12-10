#!/usr/bin/env python3
"""Minimal read-only Omeka S API client (GET only, standard library only).

Environment:
  OMEKA_URL              base URL of the installation, e.g. https://example.org/omeka-s
  OMEKA_KEY_IDENTITY     optional API key identity
  OMEKA_KEY_CREDENTIAL   optional API key credential

Usage:
  omeka_api.py RESOURCE [--id N] [--query k=v ...] [--per-page N] [--max-pages N]

Prints a JSON list (search) or object (read). Credentials are never echoed.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def build_url(base, resource, record_id, params):
    path = "/api/" + resource + ("/" + str(record_id) if record_id is not None else "")
    query = urllib.parse.urlencode(params, doseq=True)
    return base.rstrip("/") + path + ("?" + query if query else "")


def fetch(url):
    request = urllib.request.Request(url, headers={"Accept": "application/ld+json, application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.loads(response.read().decode("utf-8"))
        return body, response.headers


def redact(message, secrets):
    for secret in secrets:
        if secret:
            message = message.replace(secret, "***")
    return message


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("resource")
    parser.add_argument("--id", type=int)
    parser.add_argument("--query", action="append", default=[], metavar="K=V")
    parser.add_argument("--per-page", type=int, default=50)
    parser.add_argument("--max-pages", type=int, default=1)
    args = parser.parse_args()

    base = os.environ.get("OMEKA_URL")
    if not base:
        print("OMEKA_URL is not set", file=sys.stderr)
        return 2
    identity = os.environ.get("OMEKA_KEY_IDENTITY")
    credential = os.environ.get("OMEKA_KEY_CREDENTIAL")
    params = []
    for item in args.query:
        if "=" not in item:
            print("--query expects K=V, got: " + item, file=sys.stderr)
            return 2
        params.append(tuple(item.split("=", 1)))
    if identity and credential:
        params += [("key_identity", identity), ("key_credential", credential)]

    try:
        if args.id is not None:
            body, _ = fetch(build_url(base, args.resource, args.id, params))
            json.dump(body, sys.stdout, indent=2)
            print()
            return 0
        results = []
        for page in range(1, args.max_pages + 1):
            body, _ = fetch(build_url(base, args.resource, None, params + [("page", page), ("per_page", args.per_page)]))
            if not body:
                break
            results.extend(body)
            if len(body) < args.per_page:
                break
        json.dump(results, sys.stdout, indent=2)
        print()
        return 0
    except urllib.error.HTTPError as error:
        print(redact("HTTP %s: %s" % (error.code, error.reason), (identity, credential)), file=sys.stderr)
        return 1
    except (urllib.error.URLError, ValueError) as error:
        print(redact("Request failed: %s" % error, (identity, credential)), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
