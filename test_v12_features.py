#!/usr/bin/env python3
"""Comprehensive security & feature test suite for Kallubi AI Hub v1.2.0."""
import datetime
import http.client
import json
import os
import shutil
import sys
import socket
import tempfile
import threading
import unittest
from unittest import mock

import hub_server


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _build_multipart(fields, file_field, filename, data_bytes):
    boundary = "----KallubiV12TestBoundary987654"
    chunks = []
    for k, v in fields.items():
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
        )
    chunks.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\n"
        f"Content-Type: application/octet-stream\r\n\r\n".encode("utf-8")
        + data_bytes
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


class TestV12Features(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="kallubi_v12_test_")
        self.ro_dir = os.path.join(self.tmpdir, "readonly_docs")
        self.rw_dir = os.path.join(self.tmpdir, "writable_drop")
        self.gguf_dir = os.path.join(self.tmpdir, "gguf_models")
        os.makedirs(self.ro_dir, exist_ok=True)
        os.makedirs(self.rw_dir, exist_ok=True)
        os.makedirs(self.gguf_dir, exist_ok=True)
        with open(os.path.join(self.ro_dir, "readme.txt"), "w", encoding="utf-8") as f:
            f.write("read only file")
        with open(os.path.join(self.rw_dir, "config.txt"), "w", encoding="utf-8") as f:
            f.write("initial=1\n")
        # Dummy 1 MB GGUF file
        with open(os.path.join(self.gguf_dir, "tiny-7b-q4_k_m.gguf"), "wb") as f:
            f.write(b"GGUF" + b"\x00" * (1024 * 1024))

        self._orig_cfg_path = hub_server.CONFIG_PATH
        self._orig_auth_path = hub_server.AUTH_PATH
        self._orig_audit_path = hub_server.AUDIT_LOG_PATH
        self._orig_cfg = hub_server.CFG
        self._orig_port = hub_server._SERVER_PORT
        self._orig_bind = hub_server._SERVER_BIND

        hub_server.CONFIG_PATH = os.path.join(self.tmpdir, "hub-config.json")
        hub_server.AUTH_PATH = os.path.join(self.tmpdir, "hub-auth.json")
        hub_server.AUDIT_LOG_PATH = os.path.join(self.tmpdir, "hub-audit.log")
        hub_server.SESSIONS.clear()
        hub_server.LOGIN_FAILURES.clear()

        cfg = hub_server.default_empty_config()
        cfg["services"] = [
            {
                "id": "ollama",
                "name": "Ollama",
                "description": "Local LLM",
                "category": "llm",
                "kind": "systemd",
                "unit": "ollama",
                "container": "",
                "port": 11434,
                "url": "",
                "health_path": "/api/tags",
                "icon": "cpu",
                "show_in_quick": False,
                "enabled": True,
                "is_llm": True,
                "profile_id": "",
            }
        ]
        cfg["security"]["allowed_dirs"] = [self.ro_dir]
        cfg["security"]["writable_dirs"] = [self.rw_dir]
        cfg["security"]["allow_writes"] = False
        cfg["security"]["max_upload_mb"] = 1
        cfg["models"]["model_dirs"] = [self.gguf_dir]
        hub_server.CFG = hub_server.save_config(cfg)

        self.port = _free_port()
        hub_server._SERVER_PORT = self.port
        hub_server._SERVER_BIND = "127.0.0.1"
        self.srv = hub_server.ThreadingHTTPServer(("127.0.0.1", self.port), hub_server.HubHandler)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

        # Setup auth & login
        hub_server.set_hub_password("SuperSecureV12Pass!")
        code, hdrs, data = self._req("POST", "/api/auth/login", body={"password": "SuperSecureV12Pass!"})
        self.assertEqual(code, 200)
        self.csrf = data["csrf_token"]
        self.cookie = ""
        for k, v in hdrs:
            if k.lower() == "set-cookie" and hub_server.SESSION_COOKIE_NAME in v:
                self.cookie = v.split(";", 1)[0]
                break
        self.assertTrue(self.cookie)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        hub_server.CONFIG_PATH = self._orig_cfg_path
        hub_server.AUTH_PATH = self._orig_auth_path
        hub_server.AUDIT_LOG_PATH = self._orig_audit_path
        hub_server.CFG = self._orig_cfg
        hub_server._SERVER_PORT = self._orig_port
        hub_server._SERVER_BIND = self._orig_bind
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _req(self, method, path, body=None, raw_bytes=None, content_type="application/json", auth=True, csrf=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Host": f"127.0.0.1:{self.port}", "Origin": f"http://127.0.0.1:{self.port}"}
        if auth and getattr(self, "cookie", ""):
            headers["Cookie"] = self.cookie
        if csrf and method == "POST" and getattr(self, "csrf", ""):
            headers["X-CSRF-Token"] = self.csrf
        payload = None
        if raw_bytes is not None:
            payload = raw_bytes
            headers["Content-Type"] = content_type
        elif body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        hdrs = resp.getheaders()
        conn.close()
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception:
            parsed = raw.decode("utf-8", errors="replace")
        return resp.status, hdrs, parsed

    def _enable_writes(self):
        with hub_server.CFG_LOCK:
            c = json.loads(json.dumps(hub_server.CFG))
            c["security"]["allow_writes"] = True
            hub_server.CFG = hub_server.save_config(c)

    def test_01_writes_disabled_by_default_and_csrf_enforced(self):
        # Default allow_writes=False -> upload & edit blocked with 403
        mp_body, mp_ct = _build_multipart({"root": "1", "path": ""}, "file", "hello.txt", b"hi")
        code, _, data = self._req("POST", "/api/files/upload", raw_bytes=mp_body, content_type=mp_ct)
        self.assertEqual(code, 403)
        code, _, data = self._req("POST", "/api/files/save", body={"root": 1, "path": "config.txt", "content": "x=2"})
        self.assertEqual(code, 403)

        # Missing CSRF -> 403 on upload, save, schedule
        self._enable_writes()
        code, _, _ = self._req("POST", "/api/files/upload", raw_bytes=mp_body, content_type=mp_ct, csrf=False)
        self.assertEqual(code, 403)
        code, _, _ = self._req("POST", "/api/files/save", body={"root": 1, "path": "config.txt", "content": "x=2"}, csrf=False)
        self.assertEqual(code, 403)
        code, _, _ = self._req("POST", "/api/schedule", body={"enabled": False}, csrf=False)
        self.assertEqual(code, 403)

    def test_02_airdrop_upload_and_mini_editor_hardening(self):
        self._enable_writes()
        # Find root IDs
        code, _, listing = self._req("GET", "/api/files")
        self.assertEqual(code, 200)
        self.assertTrue(listing["allow_writes"])
        ro_id = next(r["id"] for r in listing["roots"] if not r["writable"])
        rw_id = next(r["id"] for r in listing["roots"] if r["writable"])

        # Upload into read-only root -> 403
        mp, ct = _build_multipart({"root": str(ro_id), "path": ""}, "file", "note.txt", b"nope")
        code, _, _ = self._req("POST", "/api/files/upload", raw_bytes=mp, content_type=ct)
        self.assertEqual(code, 403)

        # Sensitive / dotfile / executable filenames -> 403
        for bad_name in (".env", "id_rsa", "secret.key", "hub-auth.json", ".bashrc", "run.sh", "evil.exe"):
            mp, ct = _build_multipart({"root": str(rw_id), "path": ""}, "file", bad_name, b"bad")
            code, _, _ = self._req("POST", "/api/files/upload", raw_bytes=mp, content_type=ct)
            self.assertEqual(code, 403, f"Expected 403 for {bad_name}")

        # Path traversal in path -> 403
        mp, ct = _build_multipart({"root": str(rw_id), "path": "../readonly_docs"}, "file", "note.txt", b"bad")
        code, _, _ = self._req("POST", "/api/files/upload", raw_bytes=mp, content_type=ct)
        self.assertEqual(code, 403)

        # Oversized upload (> 1 MB cap in test config) -> 413
        big_mp, big_ct = _build_multipart({"root": str(rw_id), "path": ""}, "file", "big.bin", b"A" * (1024 * 1024 + 200000))
        code, _, _ = self._req("POST", "/api/files/upload", raw_bytes=big_mp, content_type=big_ct)
        self.assertEqual(code, 413)

        # Valid multipart upload -> 200
        ok_mp, ok_ct = _build_multipart({"root": str(rw_id), "path": ""}, "file", "phone-note.md", b"# Hello from phone\n")
        code, _, data = self._req("POST", "/api/files/upload", raw_bytes=ok_mp, content_type=ok_ct)
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])
        self.assertTrue(os.path.isfile(os.path.join(self.rw_dir, "phone-note.md")))

        # Valid inline edit -> 200
        code, _, data = self._req("POST", "/api/files/save", body={"root": rw_id, "path": "config.txt", "content": "initial=2\nupdated=true\n"})
        self.assertEqual(code, 200)
        with open(os.path.join(self.rw_dir, "config.txt"), "r", encoding="utf-8") as f:
            self.assertIn("updated=true", f.read())

        # Edit > 256 KB -> 413; edit binary -> 400; edit read-only -> 403
        code, _, _ = self._req("POST", "/api/files/save", body={"root": rw_id, "path": "config.txt", "content": "X" * (260 * 1024)})
        self.assertEqual(code, 413)
        code, _, _ = self._req("POST", "/api/files/save", body={"root": rw_id, "path": "config.txt", "content": "abc\x00def"})
        self.assertEqual(code, 400)
        code, _, _ = self._req("POST", "/api/files/save", body={"root": ro_id, "path": "readme.txt", "content": "hacked"})
        self.assertEqual(code, 403)

    def test_03_remote_access_detection(self):
        code, _, data = self._req("GET", "/api/remote-access")
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])
        self.assertIn("tailscale", data)
        self.assertIn("wireguard", data)
        self.assertTrue(data["preferred_url"].startswith("http://"))

    def test_04_telemetry_history_ring_buffer(self):
        code, _, data = self._req("GET", "/api/telemetry/history?points=100")
        self.assertEqual(code, 200)
        self.assertEqual(data["max_samples"], 1440)
        self.assertEqual(data["interval_s"], 60)
        self.assertGreaterEqual(len(data["samples"]), 1)
        self.assertIn("ts", data["samples"][0])

        th = hub_server.TelemetryHistory(maxlen=1440)
        for i in range(1500):
            th.record({"ts": i, "gpu_temp": 50, "cpu_temp": 45, "power_w": 30, "ram_pct": 40, "vram_pct": 20})
        self.assertEqual(len(th.get_samples(2000)), 1440)
        self.assertEqual(th.get_samples(1)[0]["ts"], 1499)

    def test_05_local_models_and_vram_estimator(self):
        self.assertEqual(hub_server.classify_vram_fit(10.0, 24.0), "fits")
        self.assertEqual(hub_server.classify_vram_fit(23.0, 24.0), "tight")
        self.assertEqual(hub_server.classify_vram_fit(30.0, 24.0), "too_large")
        self.assertEqual(hub_server.classify_vram_fit(5.0, 0.0), "cpu")
        est = hub_server.estimate_model_vram_gb(0, "qwen-32b-q4_k_m")
        self.assertIsNotNone(est)
        self.assertGreater(est, 15.0)

        code, _, data = self._req("GET", "/api/models")
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])
        names = [m["name"] for m in data["models"]]
        self.assertIn("tiny-7b-q4_k_m.gguf", names)

    def test_06_threshold_alerts_and_ssrf_guard(self):
        fake_metrics = {"disks": [{"mount": "/", "pct": 92.5}]}
        fake_thermal = {"gpu_temp_c": 89.0}
        alerts = hub_server.evaluate_alerts(metrics=fake_metrics, thermal=fake_thermal, dispatch_webhook=False)
        kinds = {a["kind"] for a in alerts}
        self.assertEqual(kinds, {"gpu_temp", "disk"})

        self.assertFalse(hub_server._is_safe_webhook_url("http://169.254.169.254/latest/meta-data/"))
        self.assertFalse(hub_server._is_safe_webhook_url("http://metadata.google.internal/computeMetadata"))
        self.assertFalse(hub_server._is_safe_webhook_url("file:///etc/passwd"))
        self.assertTrue(hub_server._is_safe_webhook_url("https://ntfy.sh/kallubi-alerts"))

        code, _, data = self._req("GET", "/api/alerts")
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])

    def test_07_anonymized_diagnostic_report_redaction(self):
        raw = "Host 10.0.0.55 user /home/alice/work/file.txt Bearer s3cr3tToken999999 0123456789abcdef0123456789abcdef"
        red = hub_server._redact_text(raw)
        self.assertNotIn("10.0.0.55", red)
        self.assertNotIn("/home/alice", red)
        self.assertNotIn("s3cr3tToken999999", red)
        self.assertNotIn("0123456789abcdef0123456789abcdef", red)
        self.assertIn("[REDACTED_IP]", red)
        self.assertIn("[REDACTED_TOKEN]", red)

        code, _, data = self._req("GET", "/api/report")
        self.assertEqual(code, 200)
        self.assertIn("v1.3.0", data["report"])
        self.assertNotIn("127.0.0.1", data["report"])

        code, hdrs, dl_txt = self._req("GET", "/api/report?download=1")
        self.assertEqual(code, 200)
        self.assertIn("# Kallubi AI Hub Diagnostic Report", dl_txt)
        cd = dict((k.lower(), v) for k, v in hdrs).get("content-disposition", "")
        self.assertIn("attachment", cd)

    def test_08_power_saver_schedule_whitelist(self):
        code, _, data = self._req("GET", "/api/schedule")
        self.assertEqual(code, 200)
        self.assertFalse(data["schedule"]["enabled"])

        # Non-whitelisted / malicious service rejected
        code, _, _ = self._req("POST", "/api/schedule", body={"enabled": True, "quiet_start": "23:00", "quiet_end": "07:00", "services": ["ssh; rm -rf /"]})
        self.assertEqual(code, 400)

        # Invalid HH:MM rejected
        code, _, _ = self._req("POST", "/api/schedule", body={"enabled": True, "quiet_start": "25:99", "quiet_end": "07:00", "services": ["ollama"]})
        self.assertEqual(code, 400)

        # Valid whitelisted service accepted
        code, _, data = self._req("POST", "/api/schedule", body={"enabled": True, "quiet_start": "23:00", "quiet_end": "07:00", "services": ["ollama"]})
        self.assertEqual(code, 200)
        self.assertTrue(data["schedule"]["enabled"])
        self.assertEqual(data["schedule"]["services"], ["ollama"])

        # Quiet window overnight logic
        self.assertTrue(hub_server.is_in_quiet_window("23:00", "07:00", datetime.datetime(2026, 12, 22, 23, 30)))
        self.assertTrue(hub_server.is_in_quiet_window("23:00", "07:00", datetime.datetime(2026, 12, 23, 3, 15)))
        self.assertFalse(hub_server.is_in_quiet_window("23:00", "07:00", datetime.datetime(2026, 12, 23, 7, 0)))
        self.assertFalse(hub_server.is_in_quiet_window("23:00", "07:00", datetime.datetime(2026, 12, 23, 14, 0)))


class TestIntelXeVramDetection(unittest.TestCase):
    """Intel Arc (xe / i915) dedicated VRAM detection for the Local Models & VRAM check."""

    GIB = 1024 ** 3

    def _card(self, root, name="card0", vendor="0x8086", files=None, resource=None):
        dev = os.path.join(root, name, "device")
        os.makedirs(dev, exist_ok=True)
        if vendor is not None:
            with open(os.path.join(dev, "vendor"), "w") as f:
                f.write(vendor + "\n")
        for rel, val in (files or {}).items():
            fp = os.path.join(dev, rel)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "w") as f:
                f.write(str(val) + "\n")
        if resource is not None:
            with open(os.path.join(dev, "resource"), "w") as f:
                f.write(resource)
        return dev

    def _root(self):
        d = tempfile.mkdtemp(prefix="drm-fake-")
        self.addCleanup(shutil.rmtree, d, True)
        return d

    @staticmethod
    def _bar_resource(bar2_gb):
        end = bar2_gb * (1024 ** 3) - 1
        return (
            "0x00000000dc000000 0x00000000dcffffff 0x0000000000140200\n"
            "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
            "0x0000004000000000 0x%016x 0x000000000014220c\n" % (0x4000000000 + end)
        )

    def test_xe_bar_fallback_arc_pro_b60_24gb(self):
        root = self._root()
        self._card(root, resource=self._bar_resource(24))
        info = hub_server.read_intel_vram_sysfs(root)
        self.assertIsNotNone(info)
        self.assertEqual(info["source"], "pci_bar")
        self.assertEqual(round(info["total_bytes"] / self.GIB, 1), 24.0)

    def test_xe_tile_vram_total_bytes(self):
        root = self._root()
        self._card(root, files={"tile0/vram0/total_bytes": 24 * self.GIB, "tile0/vram0/used_bytes": 6 * self.GIB})
        info = hub_server.read_intel_vram_sysfs(root)
        self.assertEqual(info["source"], "tile/vram/total_bytes")
        self.assertEqual(info["total_bytes"], 24 * self.GIB)
        self.assertEqual(info["used_bytes"], 6 * self.GIB)

    def test_xe_tile_physical_vram_memory_size_and_lmem(self):
        root = self._root()
        self._card(root, files={"tile0/physical_vram_size_bytes": 12 * self.GIB})
        self.assertEqual(hub_server.read_intel_vram_sysfs(root)["total_bytes"], 12 * self.GIB)
        root2 = self._root()
        self._card(root2, files={"tile0/memory_size": 16 * self.GIB})
        self.assertEqual(hub_server.read_intel_vram_sysfs(root2)["total_bytes"], 16 * self.GIB)
        root3 = self._root()
        self._card(root3, files={"lmem_total_bytes": 8 * self.GIB})
        self.assertEqual(hub_server.read_intel_vram_sysfs(root3)["total_bytes"], 8 * self.GIB)

    def test_i915_mem_info_vram_total(self):
        root = self._root()
        self._card(root, files={"mem_info_vram_total": 16 * self.GIB, "mem_info_vram_used": 2 * self.GIB})
        info = hub_server.read_intel_vram_sysfs(root)
        self.assertEqual(info["source"], "mem_info_vram_total")
        self.assertEqual(info["total_bytes"], 16 * self.GIB)
        self.assertEqual(info["used_bytes"], 2 * self.GIB)

    def test_integrated_intel_gpu_reports_no_dedicated_vram(self):
        root = self._root()
        self._card(root, resource="0x0000000060000000 0x000000006fffffff 0x000000000014220c\n")  # 256 MiB
        self.assertIsNone(hub_server.read_intel_vram_sysfs(root))

    def test_non_intel_vendor_is_ignored(self):
        root = self._root()
        self._card(root, vendor="0x1002", resource=self._bar_resource(24))
        self.assertIsNone(hub_server.read_intel_vram_sysfs(root))

    def test_missing_drm_root_is_safe(self):
        self.assertIsNone(hub_server.read_intel_vram_sysfs("/nonexistent/drm/root"))

    def test_model_checker_uses_intel_24gb_and_qwen35b_fits(self):
        intel_hw = {"vendor": "intel", "name": "Intel Arc Pro B60", "label": "Intel Arc Pro B60 · 24 GB VRAM",
                    "vram_used_gb": None, "vram_total_gb": 24.0, "vram_pct": None, "gpu_util_pct": None}
        with mock.patch.object(hub_server, "detect_hardware", return_value=intel_hw), \
             mock.patch.object(hub_server, "system_metrics", return_value={"ram_total_gb": 30.3, "ram_used_gb": 10.0}):
            res = hub_server.discover_local_models()
        self.assertEqual(res["gpu_vram_gb"], 24.0)
        est = 22.2  # Qwen4-35B-A3B-XeBit4.3 (~22.2 GB)
        self.assertIn(hub_server.classify_vram_fit(est, res["gpu_vram_gb"]), ("fits", "tight"))
        self.assertEqual(hub_server.classify_vram_fit(est, 0), "cpu")

    def test_detect_hardware_linux_intel_b60_label(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("Linux only")
        root = self._root()
        self._card(root, resource=self._bar_resource(24))
        real = hub_server.read_intel_vram_sysfs
        blocked = ("nvidia-smi", "rocm-smi", "xpu-smi", "lspci")
        with mock.patch.object(hub_server, "read_intel_vram_sysfs", side_effect=lambda drm_root=root: real(root)), \
             mock.patch.object(hub_server.shutil, "which", side_effect=lambda x: None if x in blocked else shutil.which(x)):
            hw = hub_server.detect_hardware()
        self.assertEqual(hw["vendor"], "intel")
        self.assertEqual(hw["vram_total_gb"], 24.0)
        self.assertIn("24 GB VRAM", hw["label"])

    SAMPLE_INTEL_ARC_RESOURCE = (
        "0x0000002600000000 0x0000002600ffffff 0x000000000014220c\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x0000001000000000 0x00000017ffffffff 0x000000000014220c\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x00000000fc600000 0x00000000fc7fffff 0x0000000000046200\n"
        "0x0000002601000000 0x0000002607ffffff 0x000000000014220c\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x0000001800000000 0x00000025ffffffff 0x000000000014220c\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
        "0x0000000000000000 0x0000000000000000 0x0000000000000000\n"
    )

    def test_intel_arc_b60_sriov_resource_reports_24gb_never_56gb(self):
        # Sample Intel Arc Pro B60 layout: BAR2 = 32 GiB, SR-IOV VF BAR (line 10) = 56 GiB.
        root = self._root()
        dev = self._card(root, resource=self.SAMPLE_INTEL_ARC_RESOURCE, files={"device": "0xe211"})
        self.assertEqual(
            hub_server._pci_largest_prefetchable_bar_bytes(os.path.join(dev, "resource")),
            32 * self.GIB,
        )
        info = hub_server.read_intel_vram_sysfs(root)
        self.assertIsNotNone(info)
        self.assertEqual(info["source"], "pci_bar")
        self.assertEqual(round(info["total_bytes"] / self.GIB, 1), 24.0)
        self.assertNotEqual(round(info["total_bytes"] / self.GIB, 1), 56.0)

    def test_intel_arc_b60_name_fallback_when_pci_id_unknown(self):
        root = self._root()
        self._card(root, resource=self.SAMPLE_INTEL_ARC_RESOURCE, files={"device": "0xeeee"})
        info = hub_server.read_intel_vram_sysfs(root)
        self.assertEqual(round(info["total_bytes"] / self.GIB, 1), 32.0)
        fixed = hub_server.correct_intel_bar_vram_by_name(
            info, "Intel Corporation Battlemage G21 [Arc Pro B60]"
        )
        self.assertEqual(round(fixed["total_bytes"] / self.GIB, 1), 24.0)
        # Exact sysfs values must not be overridden by the name fallback.
        exact = {"total_bytes": 32 * self.GIB, "used_bytes": None, "source": "tile/vram/total_bytes", "card": "card0"}
        self.assertEqual(
            hub_server.correct_intel_bar_vram_by_name(exact, "Arc Pro B60")["total_bytes"],
            32 * self.GIB,
        )

    def test_other_non_power_of_two_arc_gpus_from_bar(self):
        for dev_id, bar_gb, phys_gb in (("0xe20b", 16, 12), ("0xe20c", 16, 10), ("0x56a5", 8, 6)):
            root = self._root()
            self._card(root, resource=self._bar_resource(bar_gb), files={"device": dev_id})
            info = hub_server.read_intel_vram_sysfs(root)
            self.assertEqual(round(info["total_bytes"] / self.GIB, 1), float(phys_gb), dev_id)



if __name__ == "__main__":
    unittest.main(verbosity=2)
