"""Behavioural tests for skills/omeka-s-rest-api/scripts/omeka_api.py using a local HTTP server."""

import contextlib
import importlib.util
import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import helpers

spec = importlib.util.spec_from_file_location(
    "omeka_api", str(helpers.ROOT / "skills/omeka-s-rest-api/scripts/omeka_api.py")
)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

TOTAL = 5


class Handler(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def _send(self, status, body, headers=None):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        Handler.auth.append(self.headers.get("Authorization"))
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        Handler.seen.append((parts.path, query))
        if parts.path == "/redirect/api/items":
            self.send_response(302)
            self.send_header("Location", "http://example.invalid/api/items")
            self.end_headers()
        elif parts.path == "/same/api/items":
            self.send_response(302)
            self.send_header("Location", "/api/items?page=1&per_page=50")
            self.end_headers()
        elif parts.path == "/api/items/7":
            self._send(200, {"o:id": 7})
        elif parts.path == "/api/items/8":
            self._send(200, [1, 2])
        elif parts.path == "/api/items/9":
            self._send(404, {"errors": "not found"})
        elif parts.path == "/api/wrong":
            self._send(200, {"not": "a list"})
        elif parts.path == "/api/items":
            page, per_page = int(query.get("page", ["1"])[0]), int(query.get("per_page", ["50"])[0])
            start = (page - 1) * per_page
            rows = [{"o:id": i} for i in range(1, TOTAL + 1)][start : start + per_page]
            headers = {"Omeka-S-Total-Results": str(TOTAL)}
            if start + per_page < TOTAL:
                headers["Link"] = '<http://x/api/items?page=%d>; rel="next"' % (page + 1)
            self._send(200, rows, headers)
        else:
            self._send(404, {})


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.base = "http://127.0.0.1:%d" % cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_cli(self, argv, env=None):
        out, err = io.StringIO(), io.StringIO()
        environ = {"OMEKA_URL": self.base}
        environ.update(env or {})
        Handler.seen = []
        Handler.auth = []
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = api.main(argv, environ)
        return code, out.getvalue(), err.getvalue()

    def test_basic_auth_never_adds_keys_to_url(self):
        for options in (["--id", "7"], ["--per-page", "2", "--max-pages", "5"]):
            code, _, err = self.run_cli(
                ["items", "--basic-auth", "--allow-insecure-http"] + options,
                {"OMEKA_KEY_IDENTITY": "foo", "OMEKA_KEY_CREDENTIAL": "bar"},
            )
            self.assertEqual(code, 0, err)
            self.assertTrue(Handler.seen)
            self.assertEqual(Handler.auth, ["Basic Zm9vOmJhcg=="] * len(Handler.seen))
            for _, query in Handler.seen:
                self.assertNotIn("key_identity", query)
                self.assertNotIn("key_credential", query)

    def test_basic_auth_requires_keys(self):
        self.assertEqual(self.run_cli(["items", "--basic-auth"])[0], 2)
        self.assertEqual(Handler.seen, [])

    def test_single_record(self):
        code, out, _ = self.run_cli(["items", "--id", "7"])
        self.assertEqual((code, json.loads(out)), (0, {"o:id": 7}))

    def test_complete_pagination(self):
        code, out, err = self.run_cli(["items", "--per-page", "2", "--max-pages", "5"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(json.loads(out)), TOTAL)

    def test_truncation_is_explicit(self):
        code, out, err = self.run_cli(["items", "--per-page", "2", "--max-pages", "2"])
        self.assertEqual(code, 3)
        self.assertEqual(len(json.loads(out)), 4)
        self.assertIn("truncated", err)

    def test_envelope(self):
        code, out, _ = self.run_cli(["items", "--per-page", "2", "--max-pages", "2", "--envelope"])
        data = json.loads(out)
        self.assertEqual((code, data["truncated"], data["pages_fetched"], data["total_results"]), (3, True, 2, TOTAL))

    def test_exact_page_boundary_is_not_truncated(self):
        code, out, _ = self.run_cli(["items", "--per-page", "5", "--max-pages", "1", "--envelope"])
        self.assertEqual((code, json.loads(out)["truncated"]), (0, False))

    def test_credentials_refused_over_plain_http(self):
        code, _, err = self.run_cli(["items"], {"OMEKA_KEY_IDENTITY": "ident", "OMEKA_KEY_CREDENTIAL": "secretcred"})
        self.assertEqual(code, 2)
        self.assertIn("plain http", err)
        self.assertNotIn("secretcred", err)
        self.assertEqual(Handler.seen, [])

    def test_credentials_allowed_on_loopback_with_flag_and_redacted(self):
        code, out, err = self.run_cli(
            ["items", "--allow-insecure-http", "--id", "9"],
            {"OMEKA_KEY_IDENTITY": "ident", "OMEKA_KEY_CREDENTIAL": "secretcred"},
        )
        self.assertEqual(code, 1)
        self.assertNotIn("secretcred", out + err)
        self.assertEqual(Handler.seen[0][1]["key_credential"], ["secretcred"])

    def test_insecure_flag_does_not_allow_remote_http(self):
        code, _, err = self.run_cli(
            ["items", "--allow-insecure-http"],
            {"OMEKA_URL": "http://example.org", "OMEKA_KEY_IDENTITY": "a", "OMEKA_KEY_CREDENTIAL": "b"},
        )
        self.assertEqual(code, 2)

    def test_half_credential_pair_rejected(self):
        for env in ({"OMEKA_KEY_IDENTITY": "a"}, {"OMEKA_KEY_CREDENTIAL": "b"}):
            self.assertEqual(self.run_cli(["items"], env)[0], 2)

    def test_authenticated_redirect_not_followed(self):
        code, _, err = self.run_cli(
            ["items", "--allow-insecure-http"],
            {"OMEKA_URL": self.base + "/same", "OMEKA_KEY_IDENTITY": "a", "OMEKA_KEY_CREDENTIAL": "b"},
        )
        self.assertEqual(code, 1)
        self.assertIn("redirect", err)

    def test_cross_origin_redirect_refused_for_anonymous(self):
        code, _, err = self.run_cli(["items"], {"OMEKA_URL": self.base + "/redirect"})
        self.assertEqual(code, 1)
        self.assertIn("cross-origin", err)

    def test_same_origin_redirect_followed_for_anonymous(self):
        code, out, _ = self.run_cli(["items"], {"OMEKA_URL": self.base + "/same"})
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)), TOTAL)

    def test_wrong_response_types(self):
        self.assertEqual(self.run_cli(["items", "--id", "8"])[0], 1)
        self.assertEqual(self.run_cli(["wrong"])[0], 1)

    def test_http_error(self):
        code, _, err = self.run_cli(["items", "--id", "9"])
        self.assertEqual(code, 1)
        self.assertIn("404", err)

    def test_argument_validation(self):
        for argv in (
            ["items", "--per-page", "0"],
            ["items", "--per-page", "101"],
            ["items", "--max-pages", "0"],
            ["items", "--id", "0"],
            ["Items/../x"],
            ["items", "--query", "novalue"],
            ["items", "--query", "key_credential=x"],
            ["items", "--query", "page=2"],
            ["items", "--timeout", "0"],
        ):
            with self.subTest(argv):
                self.assertEqual(self.run_cli(argv)[0], 2)

    def test_url_validation(self):
        for url in (
            "",
            "ftp://x",
            "example.org",
            "https://user:pw@example.org",
            "https://example.org/?a=1",
            "https:///path",
        ):
            with self.subTest(url):
                with self.assertRaises(api.UsageError):
                    api.validate_base_url(url, False, False)
        self.assertEqual(
            api.validate_base_url("https://example.org/omeka-s/", True, False), "https://example.org/omeka-s"
        )

    def test_loopback_detection(self):
        for host in ("localhost", "127.0.0.1", "::1", "omeka.localhost"):
            self.assertTrue(api.is_loopback(host), host)
        for host in ("example.org", "10.0.0.1", "localhost.example.org", ""):
            self.assertFalse(api.is_loopback(host), host)

    def test_redact_handles_url_encoding(self):
        self.assertEqual(api.redact("bad a%2Fb here", ("a/b",)), "bad *** here")


if __name__ == "__main__":
    unittest.main()
