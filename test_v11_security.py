#!/usr/bin/env python3
"""Comprehensive security & feature test suite for Kallubi AI Hub v1.1.0 Universal."""
import http.client
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub_server


class TestV11SecurityAndFeatures(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.cfg_path = os.path.join(self.td.name, "hub-config.json")
        self.auth_path = os.path.join(self.td.name, "hub-auth.json")
        self.audit_path = os.path.join(self.td.name, "hub-audit.log")
        self.allowed_dir = os.path.join(self.td.name, "workspace_ro")
        self.outside_dir = os.path.join(self.td.name, "outside_secret")
        os.makedirs(os.path.join(self.allowed_dir, "sub"), exist_ok=True)
        os.makedirs(os.path.join(self.allowed_dir, ".git"), exist_ok=True)
        os.makedirs(os.path.join(self.allowed_dir, ".ssh"), exist_ok=True)
        os.makedirs(self.outside_dir, exist_ok=True)

        # Safe files
        with open(os.path.join(self.allowed_dir, "hello.txt"), "w", encoding="utf-8") as f:
            f.write("Hello Kallubi AI Hub v1.1.0!\n")
        with open(os.path.join(self.allowed_dir, "sub", "notes.md"), "w", encoding="utf-8") as f:
            f.write("# Notes\nAll good.\n")

        # Sensitive files inside allowed root (MUST be blocked by denylist)
        with open(os.path.join(self.allowed_dir, ".env"), "w", encoding="utf-8") as f:
            f.write("API_SECRET=supersecret\n")
        with open(os.path.join(self.allowed_dir, ".env.production"), "w", encoding="utf-8") as f:
            f.write("DB_PASS=1234\n")
        with open(os.path.join(self.allowed_dir, "server.key"), "w", encoding="utf-8") as f:
            f.write("PRIVATE KEY\n")
        with open(os.path.join(self.allowed_dir, ".git", "config"), "w", encoding="utf-8") as f:
            f.write("[core]\n")
        with open(os.path.join(self.allowed_dir, ".ssh", "id_rsa"), "w", encoding="utf-8") as f:
            f.write("SSH PRIVATE KEY\n")

        # Outside file + symlink escape attempt
        outside_file = os.path.join(self.outside_dir, "secret.txt")
        with open(outside_file, "w", encoding="utf-8") as f:
            f.write("OUTSIDE SECRET\n")
        try:
            os.symlink(outside_file, os.path.join(self.allowed_dir, "escape_link.txt"))
        except OSError:
            pass

        self.patchers = [
            mock.patch.object(hub_server, "CONFIG_PATH", self.cfg_path),
            mock.patch.object(hub_server, "AUTH_PATH", self.auth_path),
            mock.patch.object(hub_server, "AUDIT_LOG_PATH", self.audit_path),
        ]
        for p in self.patchers:
            p.start()

        hub_server.SESSIONS.clear()
        hub_server.LOGIN_FAILURES.clear()
        self.orig_cfg = json.loads(json.dumps(hub_server.CFG))
        cfg = hub_server.default_empty_config()
        cfg["security"]["allowed_dirs"] = [self.allowed_dir]
        cfg["services"] = [
            {
                "id": "demo-svc",
                "name": "Demo Service",
                "description": "Test",
                "category": "api",
                "kind": "url",
                "unit": "",
                "container": "",
                "port": 1,
                "url": "",
                "health_path": "/",
                "icon": "server",
                "show_in_quick": True,
                "enabled": True,
                "is_llm": False,
                "profile_id": "",
            }
        ]
        hub_server.CFG = hub_server.sanitize_config(cfg)

        self.srv = hub_server.ThreadingHTTPServer(("127.0.0.1", 0), hub_server.HubHandler)
        self.port = self.srv.server_port
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def tearDown(self):
        hub_server.TERMINAL_MGR.stop(client_ip="test", reason="teardown")
        self.srv.shutdown()
        self.srv.server_close()
        hub_server.CFG = self.orig_cfg
        for p in self.patchers:
            p.stop()
        self.td.cleanup()

    def _req(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        hdrs = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            data = raw
        return resp.status, resp_headers, data

    def _setup_and_auth(self, password="StrongHubPassword!2026"):
        st, hdrs, data = self._req("POST", "/api/auth/setup", {"password": password})
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])
        cookie = hdrs.get("set-cookie", "")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        cookie_pair = cookie.split(";", 1)[0]
        return cookie_pair, data["csrf_token"], cookie

    def test_01_default_bind_and_security_headers(self):
        cfg = hub_server.default_empty_config()
        self.assertEqual(cfg["bind"], "127.0.0.1")
        st, hdrs, data = self._req("GET", "/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(data["version"], "1.2.0")
        self.assertTrue(data["auth_required"])
        self.assertTrue(data["setup_required"])
        self.assertNotIn("hostname", data)
        # Verify mandatory security headers
        self.assertIn("content-security-policy", hdrs)
        self.assertIn("script-src 'self'", hdrs["content-security-policy"])
        self.assertEqual(hdrs.get("x-frame-options"), "DENY")
        self.assertEqual(hdrs.get("x-content-type-options"), "nosniff")
        self.assertEqual(hdrs.get("referrer-policy"), "no-referrer")

    def test_02_unauthenticated_access_blocked(self):
        for ep in ("/api/status", "/api/config", "/api/files", "/api/logs", "/api/actions", "/api/terminal/status", "/terminal/"):
            st, _, _ = self._req("GET", ep)
            self.assertEqual(st, 401, f"Expected 401 on GET {ep}, got {st}")
        for ep in ("/api/config", "/api/actions/run", "/api/terminal/start", "/api/profile/switch"):
            st, _, _ = self._req("POST", ep, {"action": "refresh_hardware"})
            self.assertEqual(st, 401, f"Expected 401 on POST {ep}, got {st}")

    def test_03_setup_pbkdf2_chmod600_login_logout(self):
        cookie, csrf, full_cookie = self._setup_and_auth("MySecurePass#99")
        # Verify auth file exists, chmod 600, no plaintext password
        st_mode = stat.S_IMODE(os.stat(self.auth_path).st_mode)
        self.assertEqual(st_mode, 0o600)
        raw_auth = open(self.auth_path, "r", encoding="utf-8").read()
        self.assertNotIn("MySecurePass#99", raw_auth)
        self.assertIn("pbkdf2_hmac_sha256", raw_auth)

        # Duplicate setup rejected with 409
        st, _, _ = self._req("POST", "/api/auth/setup", {"password": "AnotherPassword123"})
        self.assertEqual(st, 409)

        # Authenticated GET succeeds
        st, _, _ = self._req("GET", "/api/status", headers={"Cookie": cookie})
        self.assertEqual(st, 200)

        # Logout invalidates session
        st, hdrs, data = self._req("POST", "/api/auth/logout", {}, headers={"Cookie": cookie, "X-CSRF-Token": csrf})
        self.assertEqual(st, 200)
        self.assertIn("Max-Age=0", hdrs.get("set-cookie", ""))
        st, _, _ = self._req("GET", "/api/status", headers={"Cookie": cookie})
        self.assertEqual(st, 401)

        # Login with correct password works
        st, hdrs, data = self._req("POST", "/api/auth/login", {"password": "MySecurePass#99"})
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])
        self.assertIn("HttpOnly", hdrs.get("set-cookie", ""))
        self.assertIn("SameSite=Strict", hdrs.get("set-cookie", ""))

    def test_04_bruteforce_lockout_429(self):
        self._setup_and_auth("CorrectPass1234!")
        for i in range(4):
            st, _, _ = self._req("POST", "/api/auth/login", {"password": f"WrongPass{i}"})
            self.assertEqual(st, 401)
        # 5th failure triggers 429 + Retry-After
        st, hdrs, data = self._req("POST", "/api/auth/login", {"password": "WrongPass5"})
        self.assertEqual(st, 429)
        self.assertIn("retry-after", hdrs)
        # Subsequent attempt even with right password remains locked out (429)
        st, _, _ = self._req("POST", "/api/auth/login", {"password": "CorrectPass1234!"})
        self.assertEqual(st, 429)

    def test_05_csrf_and_origin_protection(self):
        cookie, csrf, _ = self._setup_and_auth()
        # Missing CSRF token -> 403
        st, _, _ = self._req("POST", "/api/actions/run", {"action": "refresh_hardware"}, headers={"Cookie": cookie})
        self.assertEqual(st, 403)
        # Wrong CSRF token -> 403
        st, _, _ = self._req("POST", "/api/actions/run", {"action": "refresh_hardware"}, headers={"Cookie": cookie, "X-CSRF-Token": "wrong-token"})
        self.assertEqual(st, 403)
        # Cross-origin Origin header -> 403
        st, _, _ = self._req(
            "POST",
            "/api/actions/run",
            {"action": "refresh_hardware"},
            headers={"Cookie": cookie, "X-CSRF-Token": csrf, "Origin": "https://evil.example.com"},
        )
        self.assertEqual(st, 403)
        # Valid CSRF + same-origin -> 200
        st, _, data = self._req(
            "POST",
            "/api/actions/run",
            {"action": "refresh_hardware"},
            headers={"Cookie": cookie, "X-CSRF-Token": csrf, "Origin": f"http://127.0.0.1:{self.port}"},
        )
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])

    def test_06_file_viewer_whitelist_traversal_and_denylist(self):
        cookie, _, _ = self._setup_and_auth()
        hdrs = {"Cookie": cookie}

        # List roots & entries
        st, _, data = self._req("GET", "/api/files", headers=hdrs)
        self.assertEqual(st, 200)
        self.assertEqual(len(data["roots"]), 1)

        st, _, data = self._req("GET", "/api/files?root=0", headers=hdrs)
        self.assertEqual(st, 200)
        names = [e["name"] for e in data["entries"]]
        self.assertIn("hello.txt", names)
        self.assertIn("sub", names)
        # Sensitive files & symlink escape must NOT appear in listing
        for bad in (".env", ".env.production", "server.key", ".git", ".ssh", "escape_link.txt"):
            self.assertNotIn(bad, names, f"{bad} leaked in directory listing!")

        # Safe file preview works
        st, _, data = self._req("GET", "/api/files/content?root=0&path=hello.txt", headers=hdrs)
        self.assertEqual(st, 200)
        self.assertIn("Hello Kallubi AI Hub v1.1.0!", data["content"])

        # Path traversal, symlink escape, and denylist direct access ALL blocked with 403
        blocked_paths = [
            "../../etc/passwd",
            "../outside_secret/secret.txt",
            "escape_link.txt",
            ".env",
            ".env.production",
            "server.key",
            ".git/config",
            ".ssh/id_rsa",
        ]
        for bp in blocked_paths:
            q = hub_server.urllib.parse.quote(bp)
            st, _, _ = self._req("GET", f"/api/files/content?root=0&path={q}", headers=hdrs)
            self.assertEqual(st, 403, f"Expected 403 for blocked path {bp}, got {st}")

    def test_07_logs_and_quick_actions_whitelist(self):
        cookie, csrf, _ = self._setup_and_auth()
        hdrs = {"Cookie": cookie, "X-CSRF-Token": csrf}

        # Audit log source works
        st, _, data = self._req("GET", "/api/logs?source=hub-audit&lines=50", headers={"Cookie": cookie})
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])
        self.assertIn("auth_setup", data["text"])

        # Non-whitelisted log source rejected with 403
        st, _, _ = self._req("GET", "/api/logs?source=systemd:sshd", headers={"Cookie": cookie})
        self.assertEqual(st, 403)

        # Arbitrary quick action rejected with 403
        st, _, _ = self._req("POST", "/api/actions/run", {"action": "shell_exec", "target": "id"}, headers=hdrs)
        self.assertEqual(st, 403)

        # Non-whitelisted service rejected with 403
        st, _, _ = self._req("POST", "/api/actions/run", {"action": "service_status", "target": "nonexistent"}, headers=hdrs)
        self.assertEqual(st, 403)

        # Whitelisted service_status works
        st, _, data = self._req("POST", "/api/actions/run", {"action": "service_status", "target": "demo-svc"}, headers=hdrs)
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])

    def test_08_terminal_disabled_by_default_and_graceful_missing_ttyd(self):
        cookie, csrf, _ = self._setup_and_auth()
        hdrs = {"Cookie": cookie, "X-CSRF-Token": csrf}

        st, _, data = self._req("GET", "/api/terminal/status", headers={"Cookie": cookie})
        self.assertEqual(st, 200)
        self.assertFalse(data["enabled"])
        self.assertFalse(data["running"])
        self.assertEqual(data["bind"], "127.0.0.1")

        # When ttyd is absent, start fails gracefully with clean message & install hint
        with mock.patch.object(hub_server.shutil, "which", return_value=None):
            st, _, data = self._req("POST", "/api/terminal/start", {}, headers=hdrs)
            self.assertEqual(st, 400)
            self.assertFalse(data["ok"])
            self.assertFalse(data["ttyd_installed"])
            self.assertIn("install_hint", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
