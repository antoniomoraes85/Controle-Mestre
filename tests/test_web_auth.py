"""Testes de autenticação e migração no modo hospedado."""
import json
import os
import sys
import tempfile
import threading
import unittest
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from http.server import ThreadingHTTPServer
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _isolation import isolate
import core
import web_auth
from web_server import AppHandler


class HostedAuthTests(unittest.TestCase):
    def setUp(self):
        isolate(self)
        self.env = patch.dict(os.environ, {
            "CM_REQUIRE_AUTH": "1",
            "CM_AUTH_USERNAME": "tester",
            "CM_AUTH_PASSWORD": "uma-senha-de-teste-com-mais-de-16",
            "CM_COOKIE_SECURE": "0",
            "CM_TRUST_PROXY": "0",
            "CM_ALLOWED_HOSTS": "",
        }, clear=False)
        self.env.start()
        web_auth.reset_for_tests()
        self.tmp = tempfile.TemporaryDirectory()
        self.original_db = core.DB_PATH
        core.DB_PATH = Path(self.tmp.name) / "hosted.sqlite3"
        conn = core.connect()
        conn.close()
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), AppHandler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.http.server_port}"
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies))

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)
        core.DB_PATH = self.original_db
        self.tmp.cleanup()
        web_auth.reset_for_tests()
        self.env.stop()

    def call(self, path, payload=None, csrf=True):
        headers = {}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            headers["Origin"] = self.base
            if csrf:
                token = next((c.value for c in self.cookies if c.name == "cm_csrf"), "")
                if token:
                    headers["X-CM-CSRF"] = token
            data = json.dumps(payload).encode("utf-8")
        request = Request(self.base + path, data=data, headers=headers)
        try:
            with self.opener.open(request, timeout=5) as response:
                raw = response.read()
                try:
                    return response.status, json.loads(raw)
                except ValueError:
                    return response.status, raw
        except HTTPError as exc:
            raw = exc.read()
            try:
                body = json.loads(raw)
            except ValueError:
                body = raw
            return exc.code, body

    def test_login_protects_api_csrf_logout_and_export(self):
        self.assertEqual(self.call("/api/overview")[0], 401)
        self.assertEqual(self.call("/api/admin/database/export")[0], 401)

        code, wrong = self.call("/api/auth/login", {
            "username": "tester", "password": "senha-incorreta"
        }, csrf=False)
        self.assertEqual(code, 401)
        self.assertIn("error", wrong)

        code, login = self.call("/api/auth/login", {
            "username": "tester", "password": "uma-senha-de-teste-com-mais-de-16"
        }, csrf=False)
        self.assertEqual(code, 200)
        self.assertTrue(login["ok"])
        self.assertTrue(any(c.name == "cm_session" for c in self.cookies))
        self.assertTrue(any(c.name == "cm_csrf" for c in self.cookies))

        self.assertEqual(self.call("/api/overview")[0], 200)
        code, denied = self.call("/api/session", {
            "subject": "Direito Tributário", "method": "Teoria",
            "minutes": 25, "kind": "Livre leve"
        }, csrf=False)
        self.assertEqual(code, 403)
        self.assertIn("segurança", denied["error"].lower())

        code, saved = self.call("/api/session", {
            "subject": "Direito Tributário", "method": "Teoria",
            "minutes": 25, "kind": "Livre leve"
        })
        self.assertEqual(code, 200)
        self.assertTrue(saved["ok"])

        code, exported = self.call("/api/admin/database/export")
        self.assertEqual(code, 200)
        self.assertIsInstance(exported, bytes)
        self.assertTrue(exported.startswith(b"SQLite format 3"))

        self.assertEqual(self.call("/api/auth/logout", {})[0], 200)
        self.assertEqual(self.call("/api/overview")[0], 401)

    def test_https_proxy_origin_is_accepted_only_when_configured(self):
        with patch.dict(os.environ, {"CM_TRUST_PROXY": "1"}):
            request = Request(
                self.base + "/api/auth/login",
                data=json.dumps({"username": "tester", "password": "uma-senha-de-teste-com-mais-de-16"}).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://127.0.0.1:" + str(self.http.server_port),
                    "X-Forwarded-Proto": "https",
                },
            )
            try:
                with self.opener.open(request, timeout=5) as response:
                    self.assertEqual(response.status, 200)
            except HTTPError as exc:
                self.fail(f"Origem HTTPS do proxy foi recusada: {exc.code} {exc.read()!r}")


if __name__ == "__main__":
    unittest.main()
