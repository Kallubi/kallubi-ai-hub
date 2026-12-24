#!/usr/bin/env python3
"""Comprehensive unit & integration tests for Kallubi AI Hub v1.1.0 Universal."""
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub_server


class TestUniversalAdapters(unittest.TestCase):
    def test_platform_info_all_os(self):
        for plat, expected_os, expected_label in [
            ("linux", "linux", "Linux"),
            ("win32", "windows", "Windows"),
            ("darwin", "macos", "macOS"),
        ]:
            with mock.patch.object(sys, "platform", plat):
                info = hub_server.get_platform_info()
                self.assertEqual(info["os"], expected_os)
                self.assertEqual(info["label"], expected_label)

    def test_lan_ip_and_network_info(self):
        net = hub_server.get_network_info(3095)
        self.assertEqual(net["port"], 3095)
        self.assertTrue(net["lan_url"].startswith("http://"))
        self.assertTrue(net["lan_url"].endswith(":3095"))
        self.assertEqual(net["local_url"], "http://127.0.0.1:3095")

    def test_windows_hardware_nvidia(self):
        with mock.patch.object(sys, "platform", "win32"),              mock.patch.object(hub_server.shutil, "which", return_value="C:\\nvidia-smi.exe"),              mock.patch.object(hub_server, "_run_cmd", return_value=(0, "NVIDIA GeForce RTX 4090, 4096, 24576, 35", "")):
            hw = hub_server.detect_hardware()
            self.assertEqual(hw["vendor"], "nvidia")
            self.assertIn("RTX 4090", hw["name"])
            self.assertEqual(hw["vram_total_gb"], 24.0)
            self.assertEqual(hw["gpu_util_pct"], 35)

    def test_windows_hardware_powershell_fallback(self):
        ps_json = json.dumps([{"Name": "AMD Radeon RX 7900 XTX", "AdapterRAM": 24 * 1024**3}])
        with mock.patch.object(sys, "platform", "win32"),              mock.patch.object(hub_server.shutil, "which", return_value=None),              mock.patch.object(hub_server, "_powershell_run", return_value=(0, ps_json, "")):
            hw = hub_server.detect_hardware()
            self.assertEqual(hw["vendor"], "amd")
            self.assertIn("7900 XTX", hw["name"])

    def test_windows_metrics_and_thermal(self):
        with mock.patch.object(sys, "platform", "win32"),              mock.patch.object(hub_server, "_powershell_run", return_value=(0, "42", "")),              mock.patch.object(hub_server.shutil, "which", return_value="nvidia-smi"),              mock.patch.object(hub_server, "_run_cmd", return_value=(0, "61, 185.4", "")):
            m = hub_server.system_metrics()
            self.assertIn("ram_pct", m)
            self.assertEqual(m["cpu_pct"], 42)
            t = hub_server.read_thermal_and_power("nvidia")
            self.assertEqual(t["gpu_temp_c"], 61.0)
            self.assertEqual(t["gpu_power_w"], 185.4)

    def test_windows_service_state(self):
        with mock.patch.object(sys, "platform", "win32"),              mock.patch.object(hub_server, "_run_cmd", return_value=(0, "STATE : 4  RUNNING", "")):
            self.assertEqual(hub_server.windows_service_state("OllamaService"), "active")

    def test_macos_apple_silicon_hardware(self):
        sp_json = json.dumps({"SPDisplaysDataType": [{"sppci_model": "Apple M3 Max", "spdisplays_vram_shared": "64 GB"}]})
        def fake_cmd(cmd, timeout=1.2):
            if cmd == ["sysctl", "-n", "machdep.cpu.brand_string"]:
                return 0, "Apple M3 Max", ""
            if cmd == ["sysctl", "-n", "hw.memsize"]:
                return 0, str(64 * 1024**3), ""
            if cmd[0] == "system_profiler":
                return 0, sp_json, ""
            return 1, "", ""
        with mock.patch.object(sys, "platform", "darwin"),              mock.patch.object(hub_server, "_run_cmd", side_effect=fake_cmd):
            hw = hub_server.detect_hardware()
            self.assertEqual(hw["vendor"], "apple")
            self.assertIn("M3 Max", hw["label"])
            self.assertIn("Unified", hw["label"])

    def test_macos_metrics_and_thermal(self):
        vm_out = (
            "Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
            "Pages active:                        500000.\n"
            "Pages wired down:                    200000.\n"
            "Pages occupied by compressor:        100000.\n"
        )
        def fake_cmd(cmd, timeout=1.2):
            if cmd == ["sysctl", "-n", "hw.memsize"]:
                return 0, str(32 * 1024**3), ""
            if cmd == ["vm_stat"]:
                return 0, vm_out, ""
            if cmd == ["sysctl", "-n", "kern.boottime"]:
                return 0, "{ sec = 1700000000, usec = 0 }", ""
            return 1, "", ""
        with mock.patch.object(sys, "platform", "darwin"),              mock.patch.object(hub_server, "_run_cmd", side_effect=fake_cmd):
            m = hub_server.system_metrics()
            self.assertEqual(m["ram_total_gb"], 32.0)
            self.assertGreater(m["ram_used_gb"], 0.0)
            self.assertGreater(m["uptime_s"], 0)
            t = hub_server.read_thermal_and_power("apple")
            self.assertIsNone(t["cpu_temp_c"])
            self.assertIsNone(t["gpu_temp_c"])

    def test_linux_metrics_and_slots_4tuple(self):
        # Spin up a mock /slots server to verify 4-tuple http_probe unpacking in detect_llm_activity
        class SlotHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps([{"id": 0, "is_processing": True}]).encode())
            def log_message(self, *args):
                pass

        slot_srv = http.server.HTTPServer(("127.0.0.1", 0), SlotHandler)
        slot_port = slot_srv.server_port
        t = threading.Thread(target=slot_srv.serve_forever, daemon=True)
        t.start()
        try:
            cfg = {"services": [{"id": "llm1", "name": "MockLLM", "port": slot_port, "is_llm": True, "enabled": True}]}
            act = hub_server.detect_llm_activity(cfg, {"llm1": "active"}, {}, "TestModel", None)
            self.assertEqual(act["state"], "active")
        finally:
            slot_srv.shutdown()
            slot_srv.server_close()

    def test_live_http_endpoints(self):
        with tempfile.TemporaryDirectory() as td:
            auth_fp = os.path.join(td, "hub-auth.json")
            audit_fp = os.path.join(td, "hub-audit.log")
            with mock.patch.object(hub_server, "AUTH_PATH", auth_fp), \
                 mock.patch.object(hub_server, "AUDIT_LOG_PATH", audit_fp):
                hub_server.SESSIONS.clear()
                hub_server.LOGIN_FAILURES.clear()
                srv = hub_server.ThreadingHTTPServer(("127.0.0.1", 0), hub_server.HubHandler)
                port = srv.server_port
                t = threading.Thread(target=srv.serve_forever, daemon=True)
                t.start()
                try:
                    # Public health check
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as r:
                        self.assertEqual(r.status, 200)
                        h = json.loads(r.read().decode("utf-8"))
                        self.assertEqual(h["version"], "1.2.0")
                        self.assertTrue(h["auth_required"])
                    # First-run password setup
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/auth/setup",
                        data=json.dumps({"password": "UniversalTestPass!1"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=5) as r:
                        cookie = r.headers.get("Set-Cookie", "").split(";", 1)[0]
                    # Authenticated API endpoints
                    for ep in ["/api/status", "/api/network", "/api/config", "/api/discover"]:
                        req = urllib.request.Request(f"http://127.0.0.1:{port}{ep}", headers={"Cookie": cookie})
                        with urllib.request.urlopen(req, timeout=5) as r:
                            self.assertEqual(r.status, 200)
                            data = json.loads(r.read().decode("utf-8"))
                            if ep == "/api/status":
                                self.assertEqual(data["version"], "1.2.0")
                                self.assertIn("platform", data)
                                self.assertIn("network", data)
                                self.assertEqual(data["network"]["port"], port)
                                self.assertIn("support", data)
                    # Static PWA assets
                    for asset in ["/", "/sw.js", "/static/k-logo.png", "/static/qr.js", "/static/theme-init.js"]:
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}{asset}", timeout=5) as r:
                            self.assertEqual(r.status, 200)
                            body = r.read().decode("utf-8", errors="replace")
                            if asset == "/sw.js":
                                self.assertIn("kallubi-hub-v120r2", body)
                finally:
                    srv.shutdown()
                    srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
