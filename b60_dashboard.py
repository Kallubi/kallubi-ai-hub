"""Kallubi AI Hub v1.3.0 - B60 Live-System- & Sicherheits-Dashboard (stdlib only).

Read-only collectors for Intel Arc Pro B60 systems and other local AI workstations, plus ONE state-changing
action: switching the GPU mode through the existing whitelisted helper
/usr/local/bin/b60-mode with a fixed argument allowlist (llm | comfy).

Security rules implemented here:
- No shell=True, no os.system, no string-built commands. Every subprocess call
  uses a fixed argv list and a timeout.
- Mode switch accepts only the two literal values "llm" and "comfy".
- The Kallubi node/explorer tile performs a single read-only HTTPS GET to a
  fixed URL (no user-controlled URL -> no SSRF, no OP_RETURN, no writes).
- Outputs never include secrets, tokens or environment variables.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request

B60_MODE_BIN = "/usr/local/bin/b60-mode"
ALLOWED_MODES = ("llm", "comfy")
WATCHDOG_STATE = "/var/lib/b60-watchdog/state.json"
NODE_STATUS_URL = "https://kallubi-bsv-explorer.de/api/node-status"
ROOT_WARN_PCT = 80
ROOT_CRIT_PCT = 90

# Services shown on the B60 dashboard (fixed list, never taken from request input)
B60_SERVICES = [
    {"id": "xe-serve", "name": "xe-serve (Qwen4-35B)", "unit": "xe-serve.service", "port": 8000},
    {"id": "open-webui", "name": "Open WebUI", "unit": "open-webui.service", "port": 3000},
    {"id": "comfyui", "name": "ComfyUI", "unit": "b60-comfyui.service", "port": 8188},
    {"id": "b60-voice", "name": "b60-voice", "unit": "b60-voice.service", "port": 8002},
    {"id": "tailscale", "name": "Tailscale", "unit": "tailscaled.service", "port": None},
    {"id": "watchdog", "name": "b60-watchdog", "unit": "b60-watchdog.timer", "port": None},
    {"id": "api-proxy", "name": "b60-api-proxy", "unit": "b60-api-proxy.service", "port": 8001},
    {"id": "hub", "name": "Kallubi AI Hub", "unit": "b60-ai-hub.service", "port": 3090},
]

_NODE_CACHE = {"ts": 0.0, "data": None}
_NODE_LOCK = threading.Lock()
_MODE_LOCK = threading.Lock()


def _run(argv, timeout=4.0):
    """Run a fixed argv list without a shell. Returns (rc, stdout, stderr)."""
    if not isinstance(argv, (list, tuple)) or not all(isinstance(a, str) for a in argv):
        return -1, "", "invalid argv"
    kwargs = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x08000000
    try:
        res = subprocess.run(list(argv), capture_output=True, text=True, timeout=timeout,
                             stdin=subprocess.DEVNULL, shell=False, **kwargs)
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except Exception:
        return -1, "", ""


def _read_text(path, limit=65536):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except Exception:
        return None


def _tcp_open(port, host="127.0.0.1", timeout=0.35):
    if not port:
        return False
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def unit_state(unit):
    if not unit or not shutil.which("systemctl"):
        return "unavailable"
    rc, out, _ = _run(["systemctl", "is-active", unit], timeout=2.0)
    if out:
        return out.splitlines()[0].strip()
    return "active" if rc == 0 else "unknown"


def unit_enabled(unit):
    if not unit or not shutil.which("systemctl"):
        return "unavailable"
    _, out, _ = _run(["systemctl", "is-enabled", unit], timeout=2.0)
    return (out.splitlines()[0].strip() if out else "unknown")


# ---------------------------------------------------------------- disks
def data_disk_path():
    """Optional separate data drive. Defaults to /data; override with HUB_DATA_DISK."""
    raw = (os.environ.get("HUB_DATA_DISK") or "").strip()
    return raw if raw.startswith("/") or (len(raw) > 2 and raw[1] == ":") else "/data"


def disk_info(mount, label, small_root=False):
    info = {"mount": mount, "label": label, "available": False}
    try:
        if not os.path.isdir(mount):
            return info
        if mount != "/" and not os.path.ismount(mount):
            info["reason"] = "not_mounted"
            return info
        st = shutil.disk_usage(mount)
        pct = round(st.used * 100.0 / st.total, 1) if st.total else 0.0
        info.update({
            "available": True,
            "total_gb": round(st.total / 1024 ** 3, 1),
            "used_gb": round(st.used / 1024 ** 3, 1),
            "free_gb": round(st.free / 1024 ** 3, 1),
            "pct": pct,
        })
        level = "ok"
        if small_root:
            if pct >= ROOT_CRIT_PCT:
                level = "crit"
            elif pct >= ROOT_WARN_PCT:
                level = "warn"
        else:
            if pct >= 95:
                level = "crit"
            elif pct >= 90:
                level = "warn"
        info["level"] = level
        info["warn_pct"] = ROOT_WARN_PCT if small_root else 90
    except Exception:
        pass
    return info


# ---------------------------------------------------------------- services / mode
def services_status():
    out = []
    for s in B60_SERVICES:
        state = unit_state(s["unit"])
        port_open = _tcp_open(s["port"]) if s["port"] else None
        item = dict(s)
        item["state"] = state
        item["enabled"] = unit_enabled(s["unit"])
        item["port_open"] = port_open
        if state == "active":
            item["health"] = "ok" if (port_open is None or port_open) else "warn"
        elif state in ("inactive", "failed"):
            item["health"] = "off" if state == "inactive" else "crit"
        else:
            item["health"] = "unknown"
        out.append(item)
    return out


def gpu_mode():
    xe = unit_state("xe-serve.service")
    comfy = unit_state("b60-comfyui.service")
    if xe == "active" and comfy == "active":
        mode = "conflict"
    elif xe == "active":
        mode = "llm"
    elif comfy == "active":
        mode = "comfy"
    elif xe == "unavailable":
        mode = "unavailable"
    else:
        mode = "idle"
    return {
        "mode": mode,
        "xe_serve": xe,
        "comfyui": comfy,
        "switch_available": os.path.isfile(B60_MODE_BIN) and os.access(B60_MODE_BIN, os.X_OK),
    }


def switch_gpu_mode(mode):
    """Switch GPU mode via the fixed helper. mode must be exactly 'llm' or 'comfy'."""
    if not isinstance(mode, str) or mode not in ALLOWED_MODES:
        return 400, {"ok": False, "error": "invalid_mode", "allowed": list(ALLOWED_MODES)}
    if not (os.path.isfile(B60_MODE_BIN) and os.access(B60_MODE_BIN, os.X_OK)):
        return 409, {"ok": False, "error": "b60_mode_missing"}
    if not _MODE_LOCK.acquire(blocking=False):
        return 409, {"ok": False, "error": "switch_in_progress"}
    try:
        rc, out, err = _run(["sudo", "-n", B60_MODE_BIN, mode], timeout=180)
        if rc != 0:
            rc2, out2, err2 = _run([B60_MODE_BIN, mode], timeout=180)
            if rc2 == 0:
                rc, out, err = rc2, out2, err2
            else:
                detail = (err or err2 or out or "exit %s" % rc)[:200]
                return 500, {"ok": False, "error": "switch_failed", "detail": detail, "mode": gpu_mode()}
        return 200, {"ok": True, "requested": mode, "mode": gpu_mode(), "output": (out or "")[-400:]}
    finally:
        _MODE_LOCK.release()


# ---------------------------------------------------------------- security tile
def _listening_sockets():
    """Parse /proc/net/tcp{,6} for LISTEN sockets (no shell)."""
    rows = []
    for path, v6 in (("/proc/net/tcp", False), ("/proc/net/tcp6", True)):
        txt = _read_text(path, 2 * 1024 * 1024)
        if not txt:
            continue
        for line in txt.splitlines()[1:]:
            parts = line.split()
            if len(parts) < 4 or parts[3] != "0A":
                continue
            addr, _, port_hex = parts[1].partition(":")
            try:
                port = int(port_hex, 16)
            except ValueError:
                continue
            if v6:
                loop = addr == "00000000000000000000000001000000"
                any_ = addr == "0" * 32
            else:
                loop = addr.startswith("0100007F")
                any_ = addr == "00000000"
            scope = "loopback" if loop else ("all" if any_ else "interface")
            rows.append({"port": port, "scope": scope, "v6": v6})
    # de-duplicate v4/v6 pairs
    seen = {}
    for r in rows:
        key = r["port"]
        prev = seen.get(key)
        if prev is None or (prev["scope"] != "all" and r["scope"] == "all"):
            seen[key] = r
    rows = [seen[k] for k in sorted(seen)]
    # Hide kernel ephemeral ports (default range starts at 32768) - they are transient client sockets.
    try:
        lo = int((_read_text("/proc/sys/net/ipv4/ip_local_port_range") or "32768").split()[0])
    except Exception:
        lo = 32768
    return [r for r in rows if r["port"] < lo]


def _ufw_status():
    txt = _read_text("/etc/ufw/ufw.conf")
    if txt is None:
        if shutil.which("ufw"):
            return {"installed": True, "active": None, "detail": "config_unreadable"}
        return {"installed": False, "active": None, "detail": "not_installed"}
    m = re.search(r"^\s*ENABLED\s*=\s*(yes|no)", txt, re.M | re.I)
    if not m:
        return {"installed": True, "active": None, "detail": "unknown"}
    return {"installed": True, "active": m.group(1).lower() == "yes", "detail": "ufw.conf"}


def _tailscale_status():
    state = unit_state("tailscaled.service")
    info = {"service": state, "backend": None, "ssh": None, "online": None}
    ts = shutil.which("tailscale")
    if ts:
        rc, out, _ = _run([ts, "status", "--json", "--peers=false"], timeout=4.0)
        if rc == 0 and out:
            try:
                j = json.loads(out)
                info["backend"] = j.get("BackendState")
                self_ = j.get("Self") or {}
                info["online"] = self_.get("Online")
            except Exception:
                pass
        rc, out, _ = _run([ts, "debug", "prefs"], timeout=4.0)
        if rc == 0 and out:
            try:
                prefs = json.loads(out)
                if "RunSSH" in prefs:
                    info["ssh"] = bool(prefs.get("RunSSH"))
            except Exception:
                pass
    return info


def _watchdog_last():
    info = {"timer": unit_state("b60-watchdog.timer"), "last_run": None, "problems": [], "state_readable": False}
    txt = _read_text(WATCHDOG_STATE)
    if txt:
        try:
            st = json.loads(txt)
            info["state_readable"] = True
            probs = st.get("problems") or {}
            if isinstance(probs, dict):
                info["problems"] = [str(k)[:40] for k in list(probs.keys())[:10] if not str(k).startswith("_")]
            elif isinstance(probs, list):
                info["problems"] = [str(k)[:40] for k in probs[:10]]
            for key in ("last_run", "last_check", "ts", "updated"):
                if key in st:
                    info["last_run"] = str(st.get(key))[:40]
                    break
        except Exception:
            pass
    try:
        info["state_mtime"] = int(os.path.getmtime(WATCHDOG_STATE))
    except Exception:
        info["state_mtime"] = None
    if shutil.which("systemctl"):
        _, out, _ = _run(["systemctl", "show", "b60-watchdog.service", "-p", "ExecMainExitTimestamp", "--value"], timeout=2.0)
        if out and out != "n/a":
            info["last_run"] = out[:60]
    return info


def security_status(hub_bind=None):
    listeners = _listening_sockets()
    exposed = [l for l in listeners if l["scope"] != "loopback"]
    known_ports = {8000: "xe-serve", 8001: "b60-api-proxy", 8002: "b60-voice", 3000: "Open WebUI",
                   8188: "ComfyUI", 3090: "Kallubi AI Hub", 22: "SSH"}
    for l in listeners:
        l["service"] = known_ports.get(l["port"], "")
    hub = next((l for l in listeners if l["port"] == 3090), None)
    return {
        "tailscale": _tailscale_status(),
        "firewall": _ufw_status(),
        "listeners": listeners[:40],
        "exposed_count": len(exposed),
        "hub_bind": hub_bind,
        "hub_listener_scope": hub["scope"] if hub else None,
        "watchdog": _watchdog_last(),
    }


# ---------------------------------------------------------------- node tile (read-only)
def node_status(force=False):
    now = time.time()
    with _NODE_LOCK:
        if not force and _NODE_CACHE["data"] is not None and now - _NODE_CACHE["ts"] < 30:
            return _NODE_CACHE["data"]
    result = {"reachable": False, "source": "kallubi-bsv-explorer.de", "read_only": True}
    try:
        req = urllib.request.Request(NODE_STATUS_URL, headers={"Accept": "application/json",
                                                                "User-Agent": "Kallubi-AI-Hub/1.3.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = resp.read(65536)
            data = json.loads(raw.decode("utf-8", errors="replace"))
        if isinstance(data, dict):
            def num(k):
                v = data.get(k)
                return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
            result.update({
                "reachable": True,
                "blockheight": num("blockheight"),
                "header_count": num("header_count"),
                "sync_progress": num("sync_progress"),
                "peers": num("peers"),
                "node_ok": bool(data.get("node_ok")) if "node_ok" in data else None,
                "uptime_seconds": num("uptime_seconds"),
                "timestamp": str(data.get("timestamp") or "")[:40],
            })
    except Exception as e:
        result["error"] = type(e).__name__
    result["checked_at"] = int(now)
    with _NODE_LOCK:
        _NODE_CACHE["ts"] = now
        _NODE_CACHE["data"] = result
    return result


def build_b60_dashboard(detect_hardware, system_metrics, read_thermal_and_power, hub_bind=None):
    try:
        hw = detect_hardware() or {}
    except Exception:
        hw = {}
    try:
        metrics = system_metrics() or {}
    except Exception:
        metrics = {}
    try:
        thermal = read_thermal_and_power(hw.get("vendor")) or {}
    except Exception:
        thermal = {}
    gpu = {
        "name": hw.get("name") or hw.get("label") or "",
        "vendor": hw.get("vendor"),
        "vram_used_gb": hw.get("vram_used_gb"),
        "vram_total_gb": hw.get("vram_total_gb"),
        "vram_pct": hw.get("vram_pct"),
        "util_pct": hw.get("gpu_util_pct"),
        "temp_c": thermal.get("gpu_temp_c"),
        "power_w": thermal.get("gpu_power_w"),
    }
    root = disk_info("/", "System /", small_root=True)
    data_mount = data_disk_path()
    data = disk_info(data_mount, data_mount)
    return {
        "ok": True,
        "version": "1.3.0",
        "generated_at": int(time.time()),
        "gpu": gpu,
        "system": {
            "ram_used_gb": metrics.get("ram_used_gb"),
            "ram_total_gb": metrics.get("ram_total_gb"),
            "ram_pct": metrics.get("ram_pct"),
            "cpu_pct": metrics.get("cpu_pct"),
            "cpu_cores": os.cpu_count() or 1,
            "cpu_temp_c": thermal.get("cpu_temp_c"),
            "uptime_s": metrics.get("uptime_s"),
        },
        "disks": {"root": root, "models2": data},
        "services": services_status(),
        "gpu_mode": gpu_mode(),
        "security": security_status(hub_bind=hub_bind),
        "node": node_status(),
    }
