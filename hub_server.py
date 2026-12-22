#!/usr/bin/env python3
"""Kallubi AI Hub v1.0.0 (Universal) - Local AI Cockpit for Linux, Windows & macOS (stdlib-only).

Zero external dependencies (Python 3.9+ stdlib only).
Configuration is stored locally in hub-config.json (ignored by git).
On first launch without hub-config.json, the hub runs automatic discovery
for hardware/GPU, local AI services (ports, systemd, Docker), and profiles.
"""
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import glob
import json
import os
import platform
import re
import shlex
import shutil
import socket
import ctypes
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
CONFIG_PATH = os.environ.get("HUB_CONFIG_PATH") or os.path.join(BASE, "hub-config.json")
EXAMPLE_CONFIG_PATH = os.path.join(BASE, "hub-config.example.json")

CFG_LOCK = threading.RLock()
APP_VERSION = "1.0.0"
DEFAULT_SUPPORT_BSV_ADDRESS = "1GfSE7sTKV5Z5h41fDkWTyVrKtwrzLrqsZ"
_SERVER_PORT = 3090
ALLOWED_KINDS = ("url", "systemd", "docker", "windows_service", "launchd")
ALLOWED_CATEGORIES = ("chat", "llm", "image", "automation", "voice", "api", "system", "other")
ALLOWED_ICONS = ("chat", "cpu", "image", "flow", "voice", "api", "shield", "server", "spark", "wrench")

SW_JS = """const CACHE = 'kallubi-hub-v1';
const PRECACHE = ['/static/k-logo.png', '/static/qr.js', '/icon-192.png', '/icon-512.png', '/icon.svg'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).catch(() => {}));
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.pathname.startsWith('/api/')) {
    return;
  }
  e.respondWith(
    fetch(e.request, { cache: 'no-cache' })
      .then((res) => {
        if (res && res.ok) {
          const clone = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(e.request))
  );
});
"""

STATIC_FILES = {
    "/static/flagship-v5.css": ("flagship-v5.css", "text/css; charset=utf-8"),
    "/static/app.css": ("flagship-v5.css", "text/css; charset=utf-8"),
            "/static/v4-theme.css": ("v4-theme.css", "text/css; charset=utf-8"),
    "/static/i18n.js": ("i18n.js", "application/javascript; charset=utf-8"),
    "/static/qr.js": ("qr.js", "application/javascript; charset=utf-8"),
            "/static/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/static/k-logo.png": ("k-logo.png", "image/png"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    "/favicon.png": ("favicon.png", "image/png"),
    "/favicon.ico": ("favicon.png", "image/png"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
}

# Known local AI tools catalog for Auto-Discovery
KNOWN_TOOLS = [
    {
        "id": "ollama",
        "name": "Ollama",
        "description": "Lokale LLM-Engine",
        "category": "llm",
        "ports": [11434],
        "units": ["ollama"],
        "docker_hints": ["ollama"],
        "health_path": "/api/tags",
        "icon": "cpu",
        "show_in_quick": False,
        "is_llm": True,
        "fingerprint": "ollama",
    },
    {
        "id": "xe-serve",
        "name": "xe-serve",
        "description": "Lokale LLM-Engine (OpenAI-API)",
        "category": "llm",
        "ports": [8000],
        "units": ["xe-serve"],
        "docker_hints": ["xe-serve"],
        "health_path": "/v1/models",
        "icon": "cpu",
        "show_in_quick": False,
        "is_llm": True,
        "fingerprint": "openai",
    },
    {
        "id": "vllm",
        "name": "vLLM",
        "description": "High-Throughput LLM-Server",
        "category": "llm",
        "ports": [8000],
        "units": ["vllm"],
        "docker_hints": ["vllm"],
        "health_path": "/v1/models",
        "icon": "cpu",
        "show_in_quick": False,
        "is_llm": True,
        "fingerprint": "openai",
    },
    {
        "id": "llama-cpp",
        "name": "llama.cpp Server",
        "description": "Leichtgewichtiger GGUF LLM-Server",
        "category": "llm",
        "ports": [8080, 8000],
        "units": ["llama-server", "llama-cpp", "llamacpp"],
        "docker_hints": ["llama-server", "llama.cpp", "llamacpp"],
        "health_path": "/v1/models",
        "icon": "cpu",
        "show_in_quick": False,
        "is_llm": True,
        "fingerprint": "openai",
    },
    {
        "id": "lm-studio",
        "name": "LM Studio API",
        "description": "Lokaler LM Studio Server",
        "category": "llm",
        "ports": [1234],
        "units": [],
        "docker_hints": ["lmstudio"],
        "health_path": "/v1/models",
        "icon": "cpu",
        "show_in_quick": False,
        "is_llm": True,
        "fingerprint": "openai",
    },
    {
        "id": "localai",
        "name": "LocalAI",
        "description": "OpenAI-kompatibler lokaler KI-Server",
        "category": "llm",
        "ports": [8080],
        "units": ["localai"],
        "docker_hints": ["localai"],
        "health_path": "/v1/models",
        "icon": "cpu",
        "show_in_quick": False,
        "is_llm": True,
        "fingerprint": "openai",
    },
    {
        "id": "open-webui",
        "name": "Open WebUI",
        "description": "Lokaler KI-Chat & Dokumente",
        "category": "chat",
        "ports": [3000, 3080, 8080],
        "units": ["open-webui", "openwebui"],
        "docker_hints": ["open-webui", "openwebui"],
        "health_path": "/",
        "icon": "chat",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "open-webui",
    },
    {
        "id": "anythingllm",
        "name": "AnythingLLM",
        "description": "Chat & Wissensdatenbank (RAG)",
        "category": "chat",
        "ports": [3001],
        "units": ["anythingllm"],
        "docker_hints": ["anythingllm"],
        "health_path": "/",
        "icon": "chat",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "anythingllm",
    },
    {
        "id": "librechat",
        "name": "LibreChat",
        "description": "Multi-Modell KI-Chat-Oberflaeche",
        "category": "chat",
        "ports": [3080],
        "units": ["librechat"],
        "docker_hints": ["librechat"],
        "health_path": "/",
        "icon": "chat",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "librechat",
    },
    {
        "id": "sillytavern",
        "name": "SillyTavern",
        "description": "Erweiterte Chat-Oberflaeche",
        "category": "chat",
        "ports": [8000],
        "units": ["sillytavern"],
        "docker_hints": ["sillytavern"],
        "health_path": "/",
        "icon": "chat",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "sillytavern",
    },
    {
        "id": "comfyui",
        "name": "ComfyUI Studio",
        "description": "Lokale Bild- & Videogenerierung",
        "category": "image",
        "ports": [8188],
        "units": ["comfyui", "b60-comfyui"],
        "docker_hints": ["comfyui"],
        "health_path": "/",
        "icon": "image",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "comfyui",
    },
    {
        "id": "a1111",
        "name": "Stable Diffusion WebUI",
        "description": "Automatic1111 / Forge Bildgenerator",
        "category": "image",
        "ports": [7860],
        "units": ["stable-diffusion", "sd-webui", "forge"],
        "docker_hints": ["automatic1111", "sd-webui", "forge"],
        "health_path": "/",
        "icon": "image",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "a1111",
    },
    {
        "id": "n8n",
        "name": "n8n Workflows",
        "description": "Lokale Automationen & Flows",
        "category": "automation",
        "ports": [5678],
        "units": ["n8n", "b60-n8n"],
        "docker_hints": ["n8n"],
        "health_path": "/",
        "icon": "flow",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "n8n",
    },
    {
        "id": "flowise",
        "name": "Flowise",
        "description": "Visueller KI-Workflow-Builder",
        "category": "automation",
        "ports": [3000],
        "units": ["flowise"],
        "docker_hints": ["flowise"],
        "health_path": "/",
        "icon": "flow",
        "show_in_quick": True,
        "is_llm": False,
        "fingerprint": "flowise",
    },
    {
        "id": "voice",
        "name": "Voice & Sprachdienst",
        "description": "Lokale Sprachausgabe / Spracherkennung",
        "category": "voice",
        "ports": [8002, 8880],
        "units": ["b60-voice", "whisper", "kokoro", "piper"],
        "docker_hints": ["whisper", "kokoro", "openedai-speech", "piper"],
        "health_path": "/",
        "icon": "voice",
        "show_in_quick": False,
        "is_llm": False,
        "fingerprint": "generic",
    },
    {
        "id": "api-proxy",
        "name": "Lokaler API-Proxy",
        "description": "Geschuetzter lokaler API-Endpunkt",
        "category": "api",
        "ports": [8001],
        "units": ["b60-api-proxy"],
        "docker_hints": [],
        "health_path": "/v1/models",
        "icon": "api",
        "show_in_quick": False,
        "is_llm": False,
        "fingerprint": "generic",
    },
    {
        "id": "watchdog",
        "name": "System-Watchdog",
        "description": "Automatischer Dienst-Waechter",
        "category": "system",
        "ports": [],
        "units": ["b60-watchdog.timer"],
        "docker_hints": [],
        "health_path": "",
        "icon": "shield",
        "show_in_quick": False,
        "is_llm": False,
        "fingerprint": "unit-only",
    },
]


def slugify(text, fallback="item"):
    s = re.sub(r"[^a-z0-9_-]+", "-", str(text or "").strip().lower()).strip("-")
    return s[:40] or fallback


def default_empty_config():
    return {
        "version": 1,
        "title": "Kallubi AI Hub",
        "badge": "",
        "hardware_label": "auto",
        "port": 3090,
        "bind": "0.0.0.0",
        "show_mode_switcher": False,
        "poll_interval_s": 10,
        "host_override": "",
        "proxy_port_map": {},
        "services": [],
        "profiles": [],
        "webhook": {
            "enabled": False,
            "name": "Webhook",
            "subtitle": "Nachrichten & Ereignisse per Webhook senden",
            "mode": "http",
            "url": "",
            "env_file": "",
            "notify_command": "",
        },
    }


def sanitize_config(raw):
    base = default_empty_config()
    if not isinstance(raw, dict):
        return base
    out = dict(base)
    out["version"] = 1
    out["title"] = str(raw.get("title") or "Kallubi AI Hub").strip()[:60] or "Kallubi AI Hub"
    out["badge"] = str(raw.get("badge") or "").strip()[:20]
    out["hardware_label"] = str(raw.get("hardware_label") or "auto").strip()[:90] or "auto"
    try:
        p = int(raw.get("port", 3090))
        out["port"] = p if 1 <= p <= 65535 else 3090
    except Exception:
        out["port"] = 3090
    out["bind"] = str(raw.get("bind") or "0.0.0.0").strip()[:64] or "0.0.0.0"
    out["show_mode_switcher"] = bool(raw.get("show_mode_switcher", False))
    try:
        pi = int(raw.get("poll_interval_s", 10) or 10)
    except Exception:
        pi = 10
    out["poll_interval_s"] = max(3, min(60, pi))
    out["host_override"] = str(raw.get("host_override") or "").strip()[:120]

    pm = {}
    if isinstance(raw.get("proxy_port_map"), dict):
        for k, v in raw["proxy_port_map"].items():
            try:
                ki = int(str(k).strip())
                vi = int(str(v).strip())
                if 1 <= ki <= 65535 and 1 <= vi <= 65535:
                    pm[str(ki)] = vi
            except Exception:
                pass
    out["proxy_port_map"] = pm

    services = []
    seen_ids = set()
    for idx, s in enumerate(raw.get("services") or []):
        if not isinstance(s, dict):
            continue
        sid = slugify(s.get("id") or s.get("name"), f"svc-{idx + 1}")
        while sid in seen_ids:
            sid = f"{sid}-{idx + 1}"
        seen_ids.add(sid)
        kind = str(s.get("kind") or "url").strip().lower()
        if kind not in ALLOWED_KINDS:
            kind = "url"
        cat = str(s.get("category") or "other").strip().lower()
        if cat not in ALLOWED_CATEGORIES:
            cat = "other"
        icon = str(s.get("icon") or "server").strip().lower()
        if icon not in ALLOWED_ICONS:
            icon = "server"
        port_val = None
        if s.get("port") not in (None, "", 0, "0"):
            try:
                pi = int(s["port"])
                if 1 <= pi <= 65535:
                    port_val = pi
            except Exception:
                port_val = None
        services.append({
            "id": sid,
            "name": str(s.get("name") or sid).strip()[:64] or sid,
            "description": str(s.get("description") or "").strip()[:120],
            "category": cat,
            "kind": kind,
            "unit": str(s.get("unit") or "").strip()[:80],
            "container": str(s.get("container") or "").strip()[:80],
            "port": port_val,
            "url": str(s.get("url") or "").strip()[:240],
            "health_path": str(s.get("health_path") or "/").strip()[:120],
            "icon": icon,
            "show_in_quick": bool(s.get("show_in_quick", False)),
            "enabled": bool(s.get("enabled", True)),
            "is_llm": bool(s.get("is_llm", cat == "llm")),
            "profile_id": slugify(s.get("profile_id"), "") if s.get("profile_id") else "",
        })
    out["services"] = services

    profiles = []
    seen_pids = set()
    for idx, pr in enumerate(raw.get("profiles") or []):
        if not isinstance(pr, dict):
            continue
        pid = slugify(pr.get("id") or pr.get("name"), f"profile-{idx + 1}")
        while pid in seen_pids:
            pid = f"{pid}-{idx + 1}"
        seen_pids.add(pid)
        icon = str(pr.get("icon") or "spark").strip().lower()
        if icon not in ALLOWED_ICONS:
            icon = "spark"
        start_s = [slugify(x, "") for x in (pr.get("start_services") or []) if str(x).strip()]
        stop_s = [slugify(x, "") for x in (pr.get("stop_services") or []) if str(x).strip()]
        profiles.append({
            "id": pid,
            "name": str(pr.get("name") or pid).strip()[:48] or pid,
            "icon": icon,
            "description": str(pr.get("description") or "").strip()[:160],
            "start_services": [x for x in start_s if x],
            "stop_services": [x for x in stop_s if x],
            "command": str(pr.get("command") or "").strip()[:200],
        })
    out["profiles"] = profiles

    wh_in = raw.get("webhook") if isinstance(raw.get("webhook"), dict) else {}
    wh_mode = str(wh_in.get("mode") or "http").strip().lower()
    if wh_mode not in ("http", "command"):
        wh_mode = "http"
    out["webhook"] = {
        "enabled": bool(wh_in.get("enabled", False)),
        "name": str(wh_in.get("name") or "Webhook").strip()[:40] or "Webhook",
        "subtitle": str(wh_in.get("subtitle") or "Nachrichten & Ereignisse per Webhook senden").strip()[:140],
        "mode": wh_mode,
        "url": str(wh_in.get("url") or "").strip()[:300],
        "env_file": str(wh_in.get("env_file") or "").strip()[:200],
        "notify_command": str(wh_in.get("notify_command") or "").strip()[:200],
    }
    sup_in = raw.get("support") if isinstance(raw.get("support"), dict) else {}
    addr = str(sup_in.get("bsv_address", DEFAULT_SUPPORT_BSV_ADDRESS) or "").strip()
    if not re.fullmatch(r"1[1-9A-HJ-NP-Za-km-z]{25,34}", addr):
        addr = ""
    out["support"] = {"enabled": bool(sup_in.get("enabled", True)) and bool(addr), "bsv_address": addr}
    return out


def save_config(cfg):
    clean = sanitize_config(cfg)
    parent = os.path.dirname(os.path.abspath(CONFIG_PATH))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{CONFIG_PATH}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(clean, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp_path, CONFIG_PATH)
    return clean


# ==================== HARDWARE / TELEMETRY ====================

def _run_cmd(cmd, timeout=1.2):
    kwargs = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kwargs)
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except Exception:
        return -1, "", ""


def get_platform_info():
    plat = sys.platform
    if plat.startswith("win"):
        os_key, label = "windows", "Windows"
    elif plat == "darwin":
        os_key, label = "macos", "macOS"
    else:
        os_key, label = "linux", "Linux"
    return {
        "os": os_key,
        "label": label,
        "arch": platform.machine() or "unknown",
        "release": platform.release() or "",
    }


def get_lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.35)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except Exception:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return "127.0.0.1"


def get_network_info(port=None):
    p = int(port or _SERVER_PORT or 3090)
    lan_ip = get_lan_ip()
    return {
        "lan_ip": lan_ip,
        "port": p,
        "lan_url": f"http://{lan_ip}:{p}",
        "local_url": f"http://127.0.0.1:{p}",
    }


def _powershell_run(script, timeout=1.5):
    return _run_cmd(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        timeout=timeout,
    )


def _detect_hardware_windows():
    if shutil.which("nvidia-smi"):
        rc, out, _ = _run_cmd(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
            timeout=1.2,
        )
        if rc == 0 and out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if len(parts) >= 3:
                name = parts[0]
                try:
                    used_gb = round(float(parts[1]) / 1024.0, 1)
                    total_gb = round(float(parts[2]) / 1024.0, 1)
                    pct = round((used_gb / total_gb) * 100) if total_gb > 0 else None
                    util = int(float(parts[3])) if len(parts) >= 4 and parts[3].replace(".", "", 1).isdigit() else None
                except Exception:
                    used_gb = total_gb = pct = util = None
                label = f"{name} · {int(round(total_gb))} GB VRAM" if total_gb else name
                return {
                    "vendor": "nvidia",
                    "name": name,
                    "label": label,
                    "vram_used_gb": used_gb,
                    "vram_total_gb": total_gb,
                    "vram_pct": pct,
                    "gpu_util_pct": util,
                }

    rc, out, _ = _powershell_run(
        "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM | ConvertTo-Json -Compress",
        timeout=1.5,
    )
    if rc == 0 and out:
        try:
            raw = json.loads(out)
            items = raw if isinstance(raw, list) else [raw]
            best = None
            for it in items:
                if not isinstance(it, dict) or not it.get("Name"):
                    continue
                nm = str(it.get("Name")).strip()
                if "basic display" in nm.lower() or "virtual" in nm.lower():
                    continue
                best = it
                if any(k in nm.lower() for k in ("nvidia", "radeon", "arc", "rtx", "rx ")):
                    break
            if best:
                name = str(best.get("Name")).strip()
                ram_b = int(best.get("AdapterRAM") or 0)
                total_gb = round(ram_b / (1024 ** 3), 1) if ram_b > 0 else None
                low = name.lower()
                vendor = "nvidia" if "nvidia" in low else ("amd" if ("amd" in low or "radeon" in low) else ("intel" if "intel" in low else "cpu"))
                label = f"{name} · {int(round(total_gb))} GB VRAM" if total_gb else name
                return {
                    "vendor": vendor,
                    "name": name,
                    "label": label,
                    "vram_used_gb": None,
                    "vram_total_gb": total_gb,
                    "vram_pct": None,
                    "gpu_util_pct": None,
                }
        except Exception:
            pass

    cpu_name = platform.processor() or "Windows Workstation"
    cpus = os.cpu_count() or 1
    return {
        "vendor": "cpu",
        "name": cpu_name,
        "label": f"{cpu_name} · {cpus} Threads",
        "vram_used_gb": None,
        "vram_total_gb": None,
        "vram_pct": None,
        "gpu_util_pct": None,
    }


def _detect_hardware_macos():
    rc_cpu, brand, _ = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"], timeout=1.0)
    cpu_name = brand if (rc_cpu == 0 and brand) else (platform.processor() or "Apple Mac")

    rc_mem, mem_out, _ = _run_cmd(["sysctl", "-n", "hw.memsize"], timeout=1.0)
    total_mem_gb = None
    try:
        if rc_mem == 0 and mem_out.isdigit():
            total_mem_gb = round(int(mem_out) / (1024 ** 3), 1)
    except Exception:
        pass

    gpu_name = None
    vram_gb = None
    rc_sp, sp_out, _ = _run_cmd(["system_profiler", "SPDisplaysDataType", "-json"], timeout=1.5)
    if rc_sp == 0 and sp_out:
        try:
            sp = json.loads(sp_out)
            displays = sp.get("SPDisplaysDataType") or []
            if displays and isinstance(displays[0], dict):
                d0 = displays[0]
                gpu_name = d0.get("sppci_model") or d0.get("_name")
                vram_str = str(d0.get("spdisplays_vram") or d0.get("spdisplays_vram_shared") or "")
                m = re.search(r"(\d+(?:\.\d+)?)\s*(GB|MB)", vram_str, re.I)
                if m:
                    val = float(m.group(1))
                    vram_gb = round(val / 1024.0, 1) if m.group(2).upper() == "MB" else round(val, 1)
        except Exception:
            pass

    low = ((gpu_name or "") + " " + cpu_name).lower()
    if "apple" in low or re.search(r"\bm[1-5]\b", low):
        name = gpu_name or cpu_name
        unified_gb = vram_gb or total_mem_gb
        label = f"{name} · {int(round(unified_gb))} GB Unified" if unified_gb else name
        return {
            "vendor": "apple",
            "name": name,
            "label": label,
            "vram_used_gb": None,
            "vram_total_gb": unified_gb,
            "vram_pct": None,
            "gpu_util_pct": None,
        }

    if gpu_name:
        vendor = "amd" if ("amd" in low or "radeon" in low) else ("intel" if "intel" in low else "cpu")
        label = f"{gpu_name} · {int(round(vram_gb))} GB VRAM" if vram_gb else gpu_name
        return {
            "vendor": vendor,
            "name": gpu_name,
            "label": label,
            "vram_used_gb": None,
            "vram_total_gb": vram_gb,
            "vram_pct": None,
            "gpu_util_pct": None,
        }

    cpus = os.cpu_count() or 1
    return {
        "vendor": "cpu",
        "name": cpu_name,
        "label": f"{cpu_name} · {cpus} Threads",
        "vram_used_gb": None,
        "vram_total_gb": None,
        "vram_pct": None,
        "gpu_util_pct": None,
    }


def detect_hardware():
    if sys.platform.startswith("win"):
        return _detect_hardware_windows()
    if sys.platform == "darwin":
        return _detect_hardware_macos()
    # 1. NVIDIA GPU
    if shutil.which("nvidia-smi"):
        rc, out, _ = _run_cmd(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
            timeout=1.2,
        )
        if rc == 0 and out:
            line = out.splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                name = parts[0]
                try:
                    used_gb = round(float(parts[1]) / 1024.0, 1)
                    total_gb = round(float(parts[2]) / 1024.0, 1)
                    pct = round((used_gb / total_gb) * 100) if total_gb > 0 else None
                    util = int(float(parts[3])) if len(parts) >= 4 and parts[3].replace(".", "", 1).isdigit() else None
                except Exception:
                    used_gb = total_gb = pct = util = None
                label = f"{name} · {int(round(total_gb))} GB VRAM" if total_gb else name
                return {
                    "vendor": "nvidia",
                    "name": name,
                    "label": label,
                    "vram_used_gb": used_gb,
                    "vram_total_gb": total_gb,
                    "vram_pct": pct,
                    "gpu_util_pct": util,
                }

    # 2. AMD GPU (rocm-smi)
    if shutil.which("rocm-smi"):
        rc, out, _ = _run_cmd(["rocm-smi", "--showproductname", "--showmeminfo", "vram", "--json"], timeout=1.5)
        if rc == 0 and out:
            try:
                data = json.loads(out)
                first = next(iter(data.values())) if isinstance(data, dict) and data else {}
                name = first.get("Card series") or first.get("Card model") or "AMD Radeon GPU"
                total_b = int(first.get("VRAM Total Memory (B)", 0) or 0)
                used_b = int(first.get("VRAM Total Used Memory (B)", 0) or 0)
                total_gb = round(total_b / (1024 ** 3), 1) if total_b > 0 else None
                used_gb = round(used_b / (1024 ** 3), 1) if total_b > 0 else None
                pct = round((used_b / total_b) * 100) if total_b > 0 else None
                label = f"{name} · {int(round(total_gb))} GB VRAM" if total_gb else name
                return {
                    "vendor": "amd",
                    "name": name,
                    "label": label,
                    "vram_used_gb": used_gb,
                    "vram_total_gb": total_gb,
                    "vram_pct": pct,
                    "gpu_util_pct": None,
                }
            except Exception:
                pass

    # 3. Intel GPU (xpu-smi / lspci + sysfs drm)
    intel_name = None
    vram_used_gb = None
    vram_total_gb = None
    vram_pct = None
    if shutil.which("xpu-smi"):
        rc, out, _ = _run_cmd(["xpu-smi", "discovery", "-j"], timeout=1.5)
        if rc == 0 and out:
            try:
                d = json.loads(out)
                devs = d.get("device_list") or []
                if devs:
                    intel_name = devs[0].get("device_name") or "Intel GPU"
            except Exception:
                pass
    if not intel_name and shutil.which("lspci"):
        rc, out, _ = _run_cmd(["lspci"], timeout=1.0)
        if rc == 0 and out:
            for line in out.splitlines():
                low = line.lower()
                if any(k in low for k in ("vga compatible", "3d controller", "display controller")):
                    if "intel" in low and any(k in low for k in ("arc", "battlemage", "b60", "b580", "a770", "a750", "data center", "xe")):
                        m = re.search(r":\s*(Intel.+?)(?:\s*\(rev|\s*$)", line)
                        intel_name = m.group(1).strip() if m else "Intel Arc GPU"
                        break
    if intel_name:
        try:
            for card in sorted(os.listdir("/sys/class/drm")):
                if not re.match(r"^card\d+$", card):
                    continue
                tot_p = f"/sys/class/drm/{card}/device/mem_info_vram_total"
                use_p = f"/sys/class/drm/{card}/device/mem_info_vram_used"
                if os.path.exists(tot_p):
                    tot_b = int(open(tot_p).read().strip())
                    if tot_b > 0:
                        vram_total_gb = round(tot_b / (1024 ** 3), 1)
                        if os.path.exists(use_p):
                            use_b = int(open(use_p).read().strip())
                            vram_used_gb = round(use_b / (1024 ** 3), 1)
                            vram_pct = round((use_b / tot_b) * 100)
                        break
        except Exception:
            pass
        label = f"{intel_name} · {int(round(vram_total_gb))} GB VRAM" if vram_total_gb else intel_name
        return {
            "vendor": "intel",
            "name": intel_name,
            "label": label,
            "vram_used_gb": vram_used_gb,
            "vram_total_gb": vram_total_gb,
            "vram_pct": vram_pct,
            "gpu_util_pct": None,
        }

    # 4. Apple Silicon (macOS)
    if platform.system().lower() == "darwin":
        rc, out, _ = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"], timeout=0.8)
        name = out or "Apple Silicon"
        return {
            "vendor": "apple",
            "name": name,
            "label": f"{name} · Unified Memory",
            "vram_used_gb": None,
            "vram_total_gb": None,
            "vram_pct": None,
            "gpu_util_pct": None,
        }

    # 5. CPU Fallback
    cpu_name = "CPU"
    try:
        if os.path.exists("/proc/cpuinfo"):
            with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.lower().startswith("model name"):
                        cpu_name = line.split(":", 1)[1].strip()
                        cpu_name = re.sub(r"\s+", " ", cpu_name)
                        break
    except Exception:
        pass
    cores = os.cpu_count() or 1
    short_cpu = cpu_name[:42]
    return {
        "vendor": "cpu",
        "name": short_cpu,
        "label": f"CPU-Modus · {cores} Kerne",
        "vram_used_gb": None,
        "vram_total_gb": None,
        "vram_pct": None,
        "gpu_util_pct": None,
    }


def _system_metrics_windows():
    ram_used_gb = ram_total_gb = 0.0
    ram_pct = 0
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if hasattr(ctypes, "windll") and ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            tot = ms.ullTotalPhys
            avail = ms.ullAvailPhys
            used = max(0, tot - avail)
            ram_total_gb = round(tot / (1024 ** 3), 1)
            ram_used_gb = round(used / (1024 ** 3), 1)
            ram_pct = int(ms.dwMemoryLoad) if ms.dwMemoryLoad else (round((used / tot) * 100) if tot > 0 else 0)
    except Exception:
        pass

    drive = os.path.splitdrive(os.getcwd())[0] or "C:"
    disk_mount = drive + "\\"
    disk_used_gb = disk_total_gb = 0.0
    disk_pct = 0
    try:
        st = shutil.disk_usage(disk_mount)
        disk_total_gb = round(st.total / (1024 ** 3), 1)
        disk_used_gb = round(st.used / (1024 ** 3), 1)
        disk_pct = round((st.used / st.total) * 100) if st.total > 0 else 0
    except Exception:
        pass

    cpus = os.cpu_count() or 1
    cpu_pct = 0
    rc, out, _ = _powershell_run("(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average", timeout=1.3)
    if rc == 0 and out:
        try:
            cpu_pct = max(0, min(100, int(round(float(out.replace(",", "."))))))
        except Exception:
            pass

    uptime_s = 0
    try:
        if hasattr(ctypes, "windll"):
            uptime_s = int(ctypes.windll.kernel32.GetTickCount64() // 1000)
    except Exception:
        pass

    return {
        "ram_used_gb": ram_used_gb,
        "ram_total_gb": ram_total_gb,
        "ram_pct": ram_pct,
        "disk_mount": drive,
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_pct": disk_pct,
        "data_disk_available": False,
        "data_disk_mount": "",
        "data_disk_used_gb": None,
        "data_disk_total_gb": None,
        "data_disk_pct": None,
        "load_1m": 0.0,
        "cpus": cpus,
        "cpu_pct": cpu_pct,
        "uptime_s": uptime_s,
    }


def _system_metrics_macos():
    ram_used_gb = ram_total_gb = 0.0
    ram_pct = 0
    try:
        rc_m, mem_out, _ = _run_cmd(["sysctl", "-n", "hw.memsize"], timeout=1.0)
        tot_b = int(mem_out) if (rc_m == 0 and mem_out.isdigit()) else 0
        rc_v, vm_out, _ = _run_cmd(["vm_stat"], timeout=1.0)
        if tot_b > 0:
            ram_total_gb = round(tot_b / (1024 ** 3), 1)
        if tot_b > 0 and rc_v == 0 and vm_out:
            pg = 4096
            m_pg = re.search(r"page size of (\d+) bytes", vm_out)
            if m_pg:
                pg = int(m_pg.group(1))
            def _pages(label):
                m = re.search(rf"{re.escape(label)}:\s+(\d+)", vm_out)
                return int(m.group(1)) if m else 0
            used_pages = _pages("Pages active") + _pages("Pages wired down") + _pages("Pages occupied by compressor")
            used_b = min(tot_b, used_pages * pg)
            ram_used_gb = round(used_b / (1024 ** 3), 1)
            ram_pct = round((used_b / tot_b) * 100)
    except Exception:
        pass

    disk_used_gb = disk_total_gb = 0.0
    disk_pct = 0
    try:
        st = shutil.disk_usage("/")
        disk_total_gb = round(st.total / (1024 ** 3), 1)
        disk_used_gb = round(st.used / (1024 ** 3), 1)
        disk_pct = round((st.used / st.total) * 100) if st.total > 0 else 0
    except Exception:
        pass

    cpus = os.cpu_count() or 1
    load_1m = 0.0
    cpu_pct = 0
    try:
        load_1m = round(os.getloadavg()[0], 2)
        cpu_pct = min(100, round((load_1m / cpus) * 100))
    except Exception:
        pass

    uptime_s = 0
    try:
        rc_b, boot_out, _ = _run_cmd(["sysctl", "-n", "kern.boottime"], timeout=1.0)
        m_sec = re.search(r"sec\s*=\s*(\d+)", boot_out or "")
        if rc_b == 0 and m_sec:
            uptime_s = max(0, int(time.time()) - int(m_sec.group(1)))
    except Exception:
        pass

    return {
        "ram_used_gb": ram_used_gb,
        "ram_total_gb": ram_total_gb,
        "ram_pct": ram_pct,
        "disk_mount": "/",
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_pct": disk_pct,
        "data_disk_available": False,
        "data_disk_mount": "",
        "data_disk_used_gb": None,
        "data_disk_total_gb": None,
        "data_disk_pct": None,
        "load_1m": load_1m,
        "cpus": cpus,
        "cpu_pct": cpu_pct,
        "uptime_s": uptime_s,
    }


def system_metrics():
    if sys.platform.startswith("win"):
        return _system_metrics_windows()
    if sys.platform == "darwin":
        return _system_metrics_macos()
    ram_used_gb = 0.0
    ram_total_gb = 0.0
    ram_pct = 0
    try:
        if os.path.exists("/proc/meminfo"):
            info = {}
            with open("/proc/meminfo", encoding="utf-8") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        info[parts[0].rstrip(":")] = int(parts[1])
            tot_kb = info.get("MemTotal", 0)
            avail_kb = info.get("MemAvailable", info.get("MemFree", 0))
            used_kb = max(0, tot_kb - avail_kb)
            if tot_kb > 0:
                ram_total_gb = round(tot_kb / (1024 * 1024), 1)
                ram_used_gb = round(used_kb / (1024 * 1024), 1)
                ram_pct = round((used_kb / tot_kb) * 100)
    except Exception:
        pass

    disk_used_gb = 0.0
    disk_total_gb = 0.0
    disk_pct = 0
    try:
        st = shutil.disk_usage("/")
        disk_total_gb = round(st.total / (1024 ** 3), 1)
        disk_used_gb = round(st.used / (1024 ** 3), 1)
        disk_pct = round((st.used / st.total) * 100) if st.total > 0 else 0
    except Exception:
        pass

    cpus = os.cpu_count() or 1
    load_1m = 0.0
    cpu_pct = 0
    try:
        load_1m = round(os.getloadavg()[0], 2)
        cpu_pct = min(100, round((load_1m / cpus) * 100))
    except Exception:
        pass

    uptime_s = 0
    try:
        if os.path.exists("/proc/uptime"):
            uptime_s = int(float(open("/proc/uptime").read().split()[0]))
    except Exception:
        pass

    data_disk_mount = "/var/models2"
    data_disk_available = False
    data_disk_used_gb = None
    data_disk_total_gb = None
    data_disk_pct = None
    try:
        if os.path.isdir(data_disk_mount):
            st2 = shutil.disk_usage(data_disk_mount)
            if st2.total > 0:
                data_disk_available = True
                data_disk_total_gb = round(st2.total / (1024 ** 3), 1)
                data_disk_used_gb = round(st2.used / (1024 ** 3), 1)
                data_disk_pct = round((st2.used / st2.total) * 100)
    except Exception:
        pass

    return {
        "ram_used_gb": ram_used_gb,
        "ram_total_gb": ram_total_gb,
        "ram_pct": ram_pct,
        "disk_mount": "/",
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_pct": disk_pct,
        "data_disk_available": data_disk_available,
        "data_disk_mount": data_disk_mount,
        "data_disk_used_gb": data_disk_used_gb,
        "data_disk_total_gb": data_disk_total_gb,
        "data_disk_pct": data_disk_pct,
        "load_1m": load_1m,
        "cpus": cpus,
        "cpu_pct": cpu_pct,
        "uptime_s": uptime_s,
    }




_ENERGY_LOCK = threading.Lock()
_ENERGY_PREV = {}


def _read_first_float(path):
    try:
        with open(path, encoding="utf-8") as f:
            return float(f.read().strip())
    except Exception:
        return None


def _sample_energy_watts(key, path):
    """Compute watts from a microjoule counter using previous sample delta (non-blocking)."""
    val = _read_first_float(path)
    if val is None:
        return None
    now = time.monotonic()
    with _ENERGY_LOCK:
        prev = _ENERGY_PREV.get(key)
        _ENERGY_PREV[key] = (now, val)
    if not prev:
        # Take one short 120ms delta on first call so first page load gets a real reading if supported
        time.sleep(0.12)
        val2 = _read_first_float(path)
        now2 = time.monotonic()
        if val2 is None:
            return None
        with _ENERGY_LOCK:
            _ENERGY_PREV[key] = (now2, val2)
        dt = now2 - now
        duj = val2 - val
    else:
        dt = now - prev[0]
        duj = val - prev[1]
    if dt <= 0.05 or duj < 0:
        return None
    watts = (duj / 1_000_000.0) / dt
    if 0.0 <= watts <= 2000.0:
        return round(watts, 1)
    return None


def _read_thermal_windows():
    gpu_temp_c = None
    gpu_power_w = None
    if shutil.which("nvidia-smi"):
        rc, out, _ = _run_cmd(
            ["nvidia-smi", "--query-gpu=temperature.gpu,power.draw", "--format=csv,noheader,nounits"],
            timeout=1.2,
        )
        if rc == 0 and out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            try:
                if len(parts) >= 1 and parts[0].replace(".", "", 1).isdigit():
                    gpu_temp_c = round(float(parts[0]), 1)
                if len(parts) >= 2 and parts[1].replace(".", "", 1).isdigit():
                    gpu_power_w = round(float(parts[1]), 1)
            except Exception:
                pass
    return {
        "cpu_temp_c": None,
        "gpu_temp_c": gpu_temp_c,
        "cpu_power_w": None,
        "gpu_power_w": gpu_power_w,
        "total_power_w": gpu_power_w,
        "power_label": "GPU" if gpu_power_w is not None else None,
        "fan_rpm": None,
    }


def read_thermal_and_power(hw_vendor=None):
    if sys.platform.startswith("win"):
        return _read_thermal_windows()
    if sys.platform == "darwin":
        return {
            "cpu_temp_c": None,
            "gpu_temp_c": None,
            "cpu_power_w": None,
            "gpu_power_w": None,
            "total_power_w": None,
            "power_label": None,
            "fan_rpm": None,
        }
    cpu_temp_c = None
    cpu_power_w = None
    gpu_temp_c = None
    gpu_power_w = None

    # --- CPU Temperature: hwmon preferred ---
    cpu_hwmon_names = ("k10temp", "coretemp", "zenpower", "cpu_thermal", "x86_pkg_temp", "acpitz")
    for hdir in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            name_p = os.path.join(hdir, "name")
            if not os.path.exists(name_p):
                continue
            hname = open(name_p, encoding="utf-8").read().strip().lower()
            if any(k in hname for k in cpu_hwmon_names):
                for tp in sorted(glob.glob(os.path.join(hdir, "temp*_input"))):
                    raw = _read_first_float(tp)
                    if raw is not None and 5000.0 <= raw <= 130000.0:
                        cpu_temp_c = round(raw / 1000.0, 1)
                        break
            if cpu_temp_c is not None:
                break
        except Exception:
            pass

    # Fallback: /sys/class/thermal/thermal_zone*
    if cpu_temp_c is None:
        preferred = ("x86_pkg_temp", "cpu", "tctl", "k10temp", "coretemp", "acpitz")
        fallback_val = None
        for tz in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
            try:
                tpath = os.path.join(tz, "temp")
                typath = os.path.join(tz, "type")
                raw = _read_first_float(tpath)
                if raw is None or not (5000.0 <= raw <= 130000.0):
                    continue
                deg = round(raw / 1000.0, 1)
                tname = open(typath, encoding="utf-8").read().strip().lower() if os.path.exists(typath) else ""
                if any(k in tname for k in preferred):
                    cpu_temp_c = deg
                    break
                if fallback_val is None:
                    fallback_val = deg
            except Exception:
                pass
        if cpu_temp_c is None and fallback_val is not None:
            cpu_temp_c = fallback_val

    # --- CPU Power: Intel RAPL / AMD energy / hwmon ---
    for rapl_p in sorted(glob.glob("/sys/class/powercap/intel-rapl:*/energy_uj")):
        if os.path.isfile(rapl_p):
            w = _sample_energy_watts("cpu_rapl", rapl_p)
            if w is not None:
                cpu_power_w = w
                break

    if cpu_power_w is None:
        for hdir in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
            try:
                name_p = os.path.join(hdir, "name")
                hname = open(name_p, encoding="utf-8").read().strip().lower() if os.path.exists(name_p) else ""
                if any(k in hname for k in ("k10temp", "zenpower", "amd_energy", "coretemp", "dell_smm", "thinkpad")):
                    for pp in sorted(glob.glob(os.path.join(hdir, "power*_average")) + glob.glob(os.path.join(hdir, "power*_input"))):
                        raw = _read_first_float(pp)
                        if raw is not None and 100000.0 <= raw <= 1500000000.0:
                            cpu_power_w = round(raw / 1_000_000.0, 1)
                            break
                if cpu_power_w is not None:
                    break
            except Exception:
                pass

    # --- GPU Temperature & Power ---
    if hw_vendor == "nvidia" and shutil.which("nvidia-smi"):
        rc, out, _ = _run_cmd(
            ["nvidia-smi", "--query-gpu=temperature.gpu,power.draw", "--format=csv,noheader,nounits"],
            timeout=1.2,
        )
        if rc == 0 and out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if len(parts) >= 1:
                try:
                    gpu_temp_c = round(float(parts[0]), 1)
                except Exception:
                    pass
            if len(parts) >= 2:
                try:
                    gpu_power_w = round(float(parts[1]), 1)
                except Exception:
                    pass

    # Intel Arc Pro B60 / AMD / DRM sysfs hwmon
    if gpu_temp_c is None or gpu_power_w is None:
        for hdir in sorted(glob.glob("/sys/class/drm/card*/device/hwmon/hwmon*")):
            try:
                if gpu_temp_c is None:
                    for tp in sorted(glob.glob(os.path.join(hdir, "temp*_input"))):
                        raw = _read_first_float(tp)
                        if raw is not None and 5000.0 <= raw <= 130000.0:
                            gpu_temp_c = round(raw / 1000.0, 1)
                            break
                if gpu_power_w is None:
                    for pp in sorted(glob.glob(os.path.join(hdir, "power*_average")) + glob.glob(os.path.join(hdir, "power*_input"))):
                        raw = _read_first_float(pp)
                        if raw is not None and 100000.0 <= raw <= 1500000000.0:
                            gpu_power_w = round(raw / 1_000_000.0, 1)
                            break
                if gpu_power_w is None:
                    for ep in sorted(glob.glob(os.path.join(hdir, "energy*_input"))):
                        w = _sample_energy_watts("gpu_drm_" + ep, ep)
                        if w is not None:
                            gpu_power_w = w
                            break
            except Exception:
                pass

    # Intel xpu-smi fallback for Arc Pro B60
    if (gpu_temp_c is None or gpu_power_w is None) and hw_vendor == "intel" and shutil.which("xpu-smi"):
        rc, out, _ = _run_cmd(["xpu-smi", "stats", "-d", "0", "-j"], timeout=1.5)
        if rc == 0 and out:
            try:
                d = json.loads(out)
                for m in (d.get("device_level") or []):
                    mtype = str(m.get("metrics_type") or "").upper()
                    val = m.get("value")
                    if val is None:
                        continue
                    if gpu_temp_c is None and "TEMPERATURE" in mtype and "GPU" in mtype:
                        gpu_temp_c = round(float(val), 1)
                    elif gpu_power_w is None and "POWER" in mtype:
                        gpu_power_w = round(float(val), 1)
            except Exception:
                pass

    # Optional lm-sensors JSON fallback for missing CPU/GPU readings
    if (cpu_temp_c is None or gpu_temp_c is None) and shutil.which("sensors"):
        rc, out, _ = _run_cmd(["sensors", "-j"], timeout=1.2)
        if rc == 0 and out:
            try:
                sdata = json.loads(out)
                for chip, vals in sdata.items():
                    clow = chip.lower()
                    if not isinstance(vals, dict):
                        continue
                    for feat, fvals in vals.items():
                        if not isinstance(fvals, dict):
                            continue
                        for k, v in fvals.items():
                            if not isinstance(v, (int, float)):
                                continue
                            if k.endswith("_input") and "temp" in k and 5 <= v <= 130:
                                if cpu_temp_c is None and any(x in clow for x in ("k10temp", "coretemp", "zenpower", "acpitz")):
                                    cpu_temp_c = round(float(v), 1)
                                elif gpu_temp_c is None and any(x in clow for x in ("xe", "i915", "amdgpu", "nouveau", "radeon")):
                                    gpu_temp_c = round(float(v), 1)
                            elif (k.endswith("_average") or k.endswith("_input")) and "power" in k and 0.5 <= v <= 1500:
                                if gpu_power_w is None and any(x in clow for x in ("xe", "i915", "amdgpu", "radeon")):
                                    gpu_power_w = round(float(v), 1)
                                elif cpu_power_w is None and any(x in clow for x in ("k10temp", "zenpower", "amd_energy", "coretemp")):
                                    cpu_power_w = round(float(v), 1)
            except Exception:
                pass

    return {
        "cpu_temp_c": cpu_temp_c,
        "cpu_power_w": cpu_power_w,
        "gpu_temp_c": gpu_temp_c,
        "gpu_power_w": gpu_power_w,
    }


def _count_established_connections(port):
    if not port:
        return 0
    hex_port = f"{int(port):04X}"
    count = 0
    for proc_file in ("/proc/net/tcp", "/proc/net/tcp6"):
        if not os.path.exists(proc_file):
            continue
        try:
            with open(proc_file, encoding="utf-8") as f:
                next(f, None)
                for line in f:
                    cols = line.split()
                    if len(cols) < 4:
                        continue
                    local = cols[1]
                    state = cols[3]
                    if state == "01" and local.endswith(":" + hex_port):
                        count += 1
        except Exception:
            pass
    return count


def detect_llm_activity(cfg, states_by_id, hardware, active_model, active_profile):
    services = [s for s in (cfg.get("services") or []) if s.get("enabled", True)]
    llm_svcs = [s for s in services if s.get("is_llm")]
    comfy_svcs = [s for s in services if s.get("category") == "image" or "comfy" in (s.get("id") or "").lower()]

    comfy_active = any(states_by_id.get(s["id"]) == "active" for s in comfy_svcs)
    active_llm = next((s for s in llm_svcs if states_by_id.get(s["id"]) == "active"), None)

    active_requests = 0
    busy = False
    mode = "idle"
    state = "offline"

    if comfy_active and not active_llm:
        mode = "comfyui"
        state = "comfyui"
    elif active_llm:
        mode = "llm"
        port = active_llm.get("port")
        # Check llama.cpp / xe-serve /slots if available
        if port:
            ok, st, body, _ = http_probe(port, "/slots", timeout=0.35)
            if ok and st == 200 and body:
                try:
                    slots = json.loads(body)
                    if isinstance(slots, list):
                        active_requests = sum(1 for sl in slots if isinstance(sl, dict) and sl.get("is_processing"))
                except Exception:
                    pass
            if active_requests == 0:
                conns = _count_established_connections(port)
                if conns >= 2:
                    active_requests = conns - 1
        gpu_util = hardware.get("gpu_util_pct")
        if active_requests > 0 or (isinstance(gpu_util, (int, float)) and gpu_util >= 25):
            busy = True
            state = "active"
        else:
            state = "idle"

    return {
        "mode": mode,
        "state": state,
        "busy": busy,
        "model": active_model,
        "active_requests": active_requests,
        "vram_used_gb": hardware.get("vram_used_gb"),
        "vram_total_gb": hardware.get("vram_total_gb"),
        "vram_pct": hardware.get("vram_pct"),
    }


# ==================== SERVICE / PORT / DOCKER PROBING ====================

def unit_state(unit):
    if not unit or not shutil.which("systemctl"):
        return "unknown"
    target = unit if "." in unit else f"{unit}.service"
    rc, out, _ = _run_cmd(["systemctl", "is-active", target], timeout=1.2)
    return out if out else ("active" if rc == 0 else "unknown")


def list_systemd_units():
    units = {}
    if not shutil.which("systemctl"):
        return units
    rc, out, _ = _run_cmd(
        ["systemctl", "list-unit-files", "--no-legend", "--no-pager", "--type=service,timer"],
        timeout=1.8,
    )
    if rc == 0 and out:
        for line in out.splitlines():
            parts = line.split()
            if parts:
                uname = parts[0]
                short = uname[:-8] if uname.endswith(".service") else uname
                units[uname] = True
                units[short] = True
    return units


def list_docker_containers():
    containers = []
    if not shutil.which("docker"):
        return containers
    rc, out, _ = _run_cmd(
        ["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Image}}\t{{.State}}\t{{.Ports}}"],
        timeout=1.8,
    )
    if rc == 0 and out:
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                containers.append({
                    "name": parts[0].strip(),
                    "image": parts[1].strip().lower(),
                    "state": parts[2].strip().lower(),
                    "ports": parts[3].strip() if len(parts) >= 4 else "",
                })
    return containers


def docker_state(container_name):
    if not container_name or not shutil.which("docker"):
        return "unknown"
    rc, out, _ = _run_cmd(["docker", "inspect", "-f", "{{.State.Status}}", container_name], timeout=1.2)
    if rc != 0 or not out:
        return "unknown"
    st = out.strip().lower()
    if st == "running":
        return "active"
    if st in ("exited", "created", "paused"):
        return "inactive"
    return "failed"


def tcp_open(port, host="127.0.0.1", timeout=0.35):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def http_probe(port, path="/", timeout=0.55, url_override=""):
    t0 = time.monotonic()
    target = url_override if url_override else f"http://127.0.0.1:{int(port)}{path if path.startswith('/') else '/' + path}"
    try:
        req = urllib.request.Request(target, method="GET", headers={"User-Agent": "KallubiAIHub/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(8192).decode("utf-8", errors="replace")
            ms = round((time.monotonic() - t0) * 1000)
            return True, resp.status, body, ms
    except urllib.error.HTTPError as e:
        ms = round((time.monotonic() - t0) * 1000)
        alive = e.code in (401, 403, 404, 405)
        return alive, e.code, "", ms
    except Exception:
        if port and not url_override and tcp_open(port, timeout=0.3):
            ms = round((time.monotonic() - t0) * 1000)
            return True, 0, "", ms
        ms = round((time.monotonic() - t0) * 1000)
        return False, None, "", ms


def windows_service_state(name):
    if not name or not sys.platform.startswith("win"):
        return "unknown"
    rc, out, _ = _run_cmd(["sc", "query", name], timeout=1.2)
    if rc != 0 or not out:
        return "unknown"
    low = out.lower()
    if "running" in low:
        return "active"
    if "stopped" in low or "paused" in low:
        return "inactive"
    return "unknown"


def launchd_service_state(label):
    if not label or sys.platform != "darwin" or not shutil.which("launchctl"):
        return "unknown"
    rc, out, _ = _run_cmd(["launchctl", "list", label], timeout=1.2)
    if rc == 0 and out:
        return "active" if ('"PID"' in out or re.search(r"^\d+\s+", out, re.M)) else "inactive"
    return "unknown"


def probe_service_state(svc):
    kind = svc.get("kind") or "url"
    if kind == "windows_service" and svc.get("unit"):
        st = windows_service_state(svc["unit"])
        if st != "unknown":
            return st
    if kind == "launchd" and svc.get("unit"):
        st = launchd_service_state(svc["unit"])
        if st != "unknown":
            return st
    if kind == "systemd" and svc.get("unit"):
        st = unit_state(svc["unit"])
        if st in ("active", "activating", "reloading"):
            return "active"
        if st in ("failed",):
            return "failed"
        if st in ("inactive", "deactivating"):
            return "inactive"
        # Fallback to port check if systemctl unavailable
    elif kind == "docker" and svc.get("container"):
        st = docker_state(svc["container"])
        if st != "unknown":
            return st

    # URL / port probe
    port = svc.get("port")
    url = svc.get("url") or ""
    path = svc.get("health_path") or "/"
    if url:
        ok, _, _, _ = http_probe(port or 80, path, timeout=0.5, url_override=url)
        return "active" if ok else "inactive"
    if port:
        ok = tcp_open(port, timeout=0.3)
        return "active" if ok else "inactive"
    return "unknown"


def extract_model_from_service(svc):
    port = svc.get("port")
    if not port:
        return None
    # Try Ollama /api/tags or OpenAI /v1/models
    paths = [svc.get("health_path") or "/v1/models"]
    if "/api/tags" not in paths:
        paths.append("/api/tags")
    if "/v1/models" not in paths:
        paths.append("/v1/models")
    for p in paths:
        ok, status, body, _ = http_probe(port, p, timeout=0.45)
        if ok and status == 200 and body:
            try:
                data = json.loads(body)
                if isinstance(data, dict):
                    # OpenAI format
                    if isinstance(data.get("data"), list) and data["data"]:
                        m0 = data["data"][0]
                        if isinstance(m0, dict) and m0.get("id"):
                            return str(m0["id"])
                    # Ollama format
                    if isinstance(data.get("models"), list) and data["models"]:
                        m0 = data["models"][0]
                        if isinstance(m0, dict) and m0.get("name"):
                            return str(m0["name"])
            except Exception:
                pass
    return None


# ==================== AUTO-DISCOVERY ENGINE ====================

def _fingerprint_matches(tool, status, body):
    fp = tool.get("fingerprint", "generic")
    low = (body or "").lower()
    if fp == "ollama":
        return status == 200 and ('"models"' in low or "ollama" in low)
    if fp == "openai":
        return status == 200 and ('"data"' in low and '"object"' in low)
    if fp == "open-webui":
        return "open webui" in low or "open-webui" in low
    if fp == "anythingllm":
        return "anythingllm" in low
    if fp == "librechat":
        return "librechat" in low
    if fp == "sillytavern":
        return "sillytavern" in low
    if fp == "comfyui":
        return "comfyui" in low or "comfy" in low
    if fp == "a1111":
        return "stable diffusion" in low or "gradio" in low or "forge" in low
    if fp == "n8n":
        return "n8n" in low
    if fp == "flowise":
        return "flowise" in low
    return status is not None


def _parse_docker_port(ports_str, preferred_ports):
    if not ports_str:
        return preferred_ports[0] if preferred_ports else None
    found = re.findall(r":(\d+)->", ports_str)
    for p in found:
        pi = int(p)
        if pi in preferred_ports:
            return pi
    if found:
        return int(found[0])
    return preferred_ports[0] if preferred_ports else None


def discover_system():
    hardware = detect_hardware()
    systemd_units = list_systemd_units()
    containers = list_docker_containers()

    found_services = []
    claimed_ports = set()
    seen_ids = set()

    # Pass 1: Match installed systemd units & docker containers (highest precision)
    for tool in KNOWN_TOOLS:
        matched_unit = None
        for u in tool.get("units") or []:
            if u in systemd_units or f"{u}.service" in systemd_units:
                matched_unit = u
                break
        if matched_unit:
            port = tool["ports"][0] if tool["ports"] else None
            if port:
                claimed_ports.add(port)
            seen_ids.add(tool["id"])
            svc = {
                "id": tool["id"],
                "name": tool["name"],
                "description": tool["description"],
                "category": tool["category"],
                "kind": "systemd",
                "unit": matched_unit,
                "container": "",
                "port": port,
                "url": "",
                "health_path": tool["health_path"],
                "icon": tool["icon"],
                "show_in_quick": tool["show_in_quick"],
                "enabled": True,
                "is_llm": tool["is_llm"],
                "profile_id": "",
                "detected_via": f"systemd ({matched_unit})",
            }
            found_services.append(svc)
            continue

        matched_container = None
        for c in containers:
            hay = f"{c['name'].lower()} {c['image']}"
            if any(h in hay for h in (tool.get("docker_hints") or [])):
                matched_container = c
                break
        if matched_container:
            port = _parse_docker_port(matched_container["ports"], tool["ports"])
            if port:
                claimed_ports.add(port)
            seen_ids.add(tool["id"])
            svc = {
                "id": tool["id"],
                "name": tool["name"],
                "description": tool["description"],
                "category": tool["category"],
                "kind": "docker",
                "unit": "",
                "container": matched_container["name"],
                "port": port,
                "url": "",
                "health_path": tool["health_path"],
                "icon": tool["icon"],
                "show_in_quick": tool["show_in_quick"],
                "enabled": True,
                "is_llm": tool["is_llm"],
                "profile_id": "",
                "detected_via": f"docker ({matched_container['name']})",
            }
            found_services.append(svc)

    # Pass 2: Probe open local ports for tools not managed by systemd/docker
    candidates = []
    for tool in KNOWN_TOOLS:
        if tool["id"] in seen_ids or tool.get("fingerprint") == "unit-only":
            continue
        for p in tool.get("ports") or []:
            if p not in claimed_ports:
                candidates.append((tool, p))

    unique_ports = sorted({p for _, p in candidates})
    open_ports = {}
    if unique_ports:
        with ThreadPoolExecutor(max_workers=min(12, len(unique_ports))) as ex:
            futs = {p: ex.submit(tcp_open, p, "127.0.0.1", 0.25) for p in unique_ports}
            for p, f in futs.items():
                if f.result():
                    open_ports[p] = True

    for tool, p in candidates:
        if tool["id"] in seen_ids or p in claimed_ports or not open_ports.get(p):
            continue
        ok, status, body, _ = http_probe(p, tool.get("health_path") or "/", timeout=0.45)
        if not ok:
            continue
        if _fingerprint_matches(tool, status, body):
            claimed_ports.add(p)
            seen_ids.add(tool["id"])
            found_services.append({
                "id": tool["id"],
                "name": tool["name"],
                "description": tool["description"],
                "category": tool["category"],
                "kind": "url",
                "unit": "",
                "container": "",
                "port": p,
                "url": "",
                "health_path": tool["health_path"],
                "icon": tool["icon"],
                "show_in_quick": tool["show_in_quick"],
                "enabled": True,
                "is_llm": tool["is_llm"],
                "profile_id": "",
                "detected_via": f"port :{p}",
            })

    # Attach live states to discovered services
    if found_services:
        with ThreadPoolExecutor(max_workers=min(10, len(found_services))) as ex:
            futs = [ex.submit(probe_service_state, s) for s in found_services]
            for s, f in zip(found_services, futs):
                s["state"] = f.result()

    # Pass 3: Propose GPU / Work Profiles automatically if appropriate
    profiles = []
    show_switcher = False
    llm_svcs = [s for s in found_services if s.get("category") == "llm" and s.get("kind") in ("systemd", "docker")]
    img_svcs = [s for s in found_services if s.get("category") == "image" and s.get("kind") in ("systemd", "docker")]

    if os.path.isfile("/usr/local/bin/hub-gpu-mode") and os.access("/usr/local/bin/hub-gpu-mode", os.X_OK):
        profiles = [
            {
                "id": "llm",
                "name": "LLM-Modus",
                "icon": "chat",
                "description": "Sprachmodell & Chat nutzen die GPU; Bildgenerierung pausiert.",
                "start_services": [s["id"] for s in llm_svcs],
                "stop_services": [s["id"] for s in img_svcs],
                "command": "/usr/local/bin/hub-gpu-mode llm",
            },
            {
                "id": "comfy",
                "name": "ComfyUI-Modus",
                "icon": "image",
                "description": "Voller VRAM für Bild- & Videogenerierung; Sprachmodell pausiert.",
                "start_services": [s["id"] for s in img_svcs],
                "stop_services": [s["id"] for s in llm_svcs],
                "command": "/usr/local/bin/hub-gpu-mode comfy",
            },
        ]
        for s in img_svcs:
            s["profile_id"] = "comfy"
        for s in llm_svcs:
            s["profile_id"] = "llm"
        show_switcher = True
    elif llm_svcs and img_svcs:
        profiles = [
            {
                "id": "llm",
                "name": "Chat & LLM",
                "icon": "chat",
                "description": "Sprachmodell aktiv, Bildgenerator pausiert für freien VRAM.",
                "start_services": [s["id"] for s in llm_svcs],
                "stop_services": [s["id"] for s in img_svcs],
                "command": "",
            },
            {
                "id": "image",
                "name": "Bildgenerierung",
                "icon": "image",
                "description": "Bildgenerator aktiv, Sprachmodell pausiert für freien VRAM.",
                "start_services": [s["id"] for s in img_svcs],
                "stop_services": [s["id"] for s in llm_svcs],
                "command": "",
            },
        ]
        for s in img_svcs:
            s["profile_id"] = "image"
        for s in llm_svcs:
            s["profile_id"] = "llm"
        show_switcher = True

    # Pass 4: Optional local notify webhook detection (never enabled by default unless present)
    webhook = default_empty_config()["webhook"]
    if os.path.exists("/etc/hub-webhook.env") and os.path.isfile("/usr/local/bin/hub-notify") and os.access("/usr/local/bin/hub-notify", os.X_OK):
        webhook = {
            "enabled": True,
            "name": "Webhook",
            "subtitle": "Nachrichten & Aufgaben direkt per Webhook senden",
            "mode": "command",
            "url": "",
            "env_file": "/etc/hub-webhook.env",
            "notify_command": "/usr/local/bin/hub-notify",
        }

    return {
        "hardware": hardware,
        "services": found_services,
        "profiles": profiles,
        "show_mode_switcher": show_switcher,
        "webhook": webhook,
        "summary": {
            "services_found": len(found_services),
            "profiles_found": len(profiles),
            "has_docker": bool(shutil.which("docker")),
            "has_systemd": bool(shutil.which("systemctl")),
        },
    }


def load_or_bootstrap_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                return sanitize_config(json.load(f))
        except Exception:
            pass

    # First launch without hub-config.json -> run automatic discovery
    disc = discover_system()
    cfg = default_empty_config()
    cfg["services"] = [{k: v for k, v in s.items() if k not in ("state", "detected_via")} for s in disc["services"]]
    cfg["profiles"] = disc["profiles"]
    cfg["show_mode_switcher"] = disc["show_mode_switcher"]
    cfg["webhook"] = disc["webhook"]

    if os.environ.get("HUB_NO_AUTOSAVE") != "1":
        try:
            cfg = save_config(cfg)
        except Exception:
            pass
    return sanitize_config(cfg)


CFG = load_or_bootstrap_config()


# ==================== PROFILES & STATUS ====================

def _parse_gpu_mode_line(out):
    """Parse 'MODE=<mode>' or a 'Modus: <mode>' headline from a GPU mode script."""
    lines = (out or "").splitlines()
    for line in lines:
        s = line.strip()
        if s.upper().startswith("MODE="):
            m = s.split("=", 1)[1].strip().lower()
            if m in ("allinone", "all-in-one"):
                return "allinone"
            if m in ("comfy", "comfyui"):
                return "comfy"
            if m in ("cydonia", "llm"):
                return m
            return None
    for line in lines:
        low = line.strip().lower()
        if "modus:" not in low:
            continue
        val = low.split("modus:", 1)[1]
        if "beide" in val or "kein" in val or "konflikt" in val:
            return None
        if "allinone" in val or "all-in-one" in val:
            return "allinone"
        if "cydonia" in val:
            return "cydonia"
        if "comfy" in val:
            return "comfy"
        if "llm" in val:
            return "llm"
        return None
    return None


def detect_active_profile(cfg, states_by_id):
    profiles = cfg.get("profiles") or []
    if not profiles:
        return None
    services = cfg.get("services") or []

    # 1) Generic detection from live service states (works for any number of profiles)
    best_id, best_score = None, -1
    for p in profiles:
        starts = list(p.get("start_services") or [])
        for s in services:
            if s.get("profile_id") == p["id"] and s["id"] not in starts:
                starts.append(s["id"])
        if not starts:
            continue
        if not all(states_by_id.get(sid) == "active" for sid in starts):
            continue
        stops = p.get("stop_services") or []
        score = 2 * len(starts) + sum(1 for sid in stops if states_by_id.get(sid) != "active")
        if score > best_score:
            best_score, best_id = score, p["id"]
    if best_id:
        return best_id

    # 2) Fallback: generic GPU-mode script status headline (only for profiles without known services)
    mode_script = None
    for p in profiles:
        tokens = shlex.split((p.get("command") or "").strip()) if (p.get("command") or "").strip() else []
        for tok in tokens:
            if tok.startswith("/") and os.path.isfile(tok):
                mode_script = tok
                break
        if mode_script:
            break
    if mode_script:
        for cmd in (["sudo", "-n", mode_script, "status"], [mode_script, "status"]):
            rc, out, _ = _run_cmd(cmd, timeout=1.5)
            if rc == 0 and out:
                mode = _parse_gpu_mode_line(out)
                if not mode:
                    return None
                for p in profiles:
                    if (p.get("command") or "").strip().endswith(" " + mode):
                        if not (p.get("start_services") or []):
                            return p["id"]
                return None
    return None


def switch_profile(profile_id):
    with CFG_LOCK:
        cfg = json.loads(json.dumps(CFG))
    profiles = cfg.get("profiles") or []
    target = next((p for p in profiles if p["id"] == profile_id), None)
    if not target:
        return False, "Profil nicht gefunden.", ""

    cmd_str = (target.get("command") or "").strip()
    if cmd_str:
        parts = shlex.split(cmd_str)
        if not parts or not os.path.isfile(parts[0]) or not os.access(parts[0], os.X_OK):
            return False, f"Skript nicht gefunden oder nicht ausführbar: {parts[0] if parts else ''}", ""
        rc, out, err = _run_cmd(["sudo", "-n"] + parts, timeout=180)
        if rc != 0:
            rc2, out2, err2 = _run_cmd(parts, timeout=180)
            if rc2 == 0:
                return True, "", out2
            return False, (err or err2 or f"Beendet mit Code {rc}"), out
        return True, "", out

    svc_map = {s["id"]: s for s in (cfg.get("services") or [])}
    logs = []
    errors = []

    def _control(sid, action):
        s = svc_map.get(sid)
        if not s:
            return
        if s["kind"] == "systemd" and s.get("unit") and shutil.which("systemctl"):
            u = s["unit"] if "." in s["unit"] else f"{s['unit']}.service"
            rc, out, err = _run_cmd(["sudo", "-n", "systemctl", action, u], timeout=25)
            if rc != 0:
                rc, out, err = _run_cmd(["systemctl", action, u], timeout=25)
            if rc == 0:
                logs.append(f"{u}: {action} OK")
            else:
                errors.append(f"{u}: {err or 'Fehler'}")
        elif s["kind"] == "docker" and s.get("container") and shutil.which("docker"):
            rc, out, err = _run_cmd(["docker", action, s["container"]], timeout=25)
            if rc == 0:
                logs.append(f"{s['container']}: {action} OK")
            else:
                errors.append(f"{s['container']}: {err or 'Fehler'}")

    for sid in target.get("stop_services") or []:
        _control(sid, "stop")
    for sid in target.get("start_services") or []:
        _control(sid, "start")

    if errors:
        return False, "; ".join(errors), "; ".join(logs)
    return True, "", "; ".join(logs) or f"Profil '{target['name']}' aktiviert."


def build_status(port=None):
    with CFG_LOCK:
        cfg = json.loads(json.dumps(CFG))

    hardware = detect_hardware()
    custom_hw = (cfg.get("hardware_label") or "auto").strip()
    hardware["display_label"] = hardware["label"] if (not custom_hw or custom_hw.lower() == "auto") else custom_hw

    enabled_services = [s for s in (cfg.get("services") or []) if s.get("enabled", True)]
    states_by_id = {}
    if enabled_services:
        with ThreadPoolExecutor(max_workers=min(10, len(enabled_services))) as ex:
            futs = {s["id"]: ex.submit(probe_service_state, s) for s in enabled_services}
            for sid, f in futs.items():
                states_by_id[sid] = f.result()

    active_profile_id = detect_active_profile(cfg, states_by_id)
    active_profile = next((p for p in (cfg.get("profiles") or []) if p["id"] == active_profile_id), None)
    stopped_by_active = set(active_profile.get("stop_services") or []) if active_profile else set()

    active_model = None
    for s in enabled_services:
        if s.get("is_llm") and states_by_id.get(s["id"]) == "active":
            active_model = extract_model_from_service(s)
            if active_model:
                break

    svc_out = []
    active_count = 0
    for s in enabled_services:
        st = states_by_id.get(s["id"], "unknown")
        if st == "active":
            active_count += 1
        paused = (st == "inactive") and (
            s["id"] in stopped_by_active
            or (bool(s.get("profile_id")) and bool(active_profile_id) and s["profile_id"] != active_profile_id)
        )
        svc_out.append({
            **s,
            "state": st,
            "paused_by_profile": paused,
        })

    wh = cfg.get("webhook") or {}
    return {
        "version": APP_VERSION,
        "platform": get_platform_info(),
        "network": get_network_info(port or _SERVER_PORT),
        "title": cfg.get("title") or "Kallubi AI Hub",
        "badge": cfg.get("badge") or "",
        "host": socket.gethostname(),
        "timestamp": int(time.time()),
        "hardware": hardware,
        "active_model": active_model,
        "services": svc_out,
        "active_count": active_count,
        "total_count": len(svc_out),
        "show_mode_switcher": bool(cfg.get("show_mode_switcher")) and len(cfg.get("profiles") or []) > 0,
        "profiles": [
            {
                "id": p["id"],
                "name": p["name"],
                "icon": p.get("icon", "spark"),
                "description": p.get("description", ""),
                "start_services": p.get("start_services", []),
                "stop_services": p.get("stop_services", []),
            }
            for p in (cfg.get("profiles") or [])
        ],
        "active_profile_id": active_profile_id,
        "proxy_port_map": cfg.get("proxy_port_map") or {},
        "webhook": {
            "enabled": bool(wh.get("enabled")),
            "name": wh.get("name") or "Webhook",
            "subtitle": wh.get("subtitle") or "",
            "mode": wh.get("mode") or "http",
        },
        "system": {**system_metrics(), **read_thermal_and_power(hardware.get("vendor"))},
        "llm_activity": detect_llm_activity(cfg, states_by_id, hardware, active_model, active_profile),
        "support": cfg.get("support") or {"enabled": False, "bsv_address": ""},
        "poll_interval_s": int(cfg.get("poll_interval_s", 10) or 10),
        "host_override": cfg.get("host_override") or "",
    }


def build_diagnostics():
    with CFG_LOCK:
        cfg = json.loads(json.dumps(CFG))

    hardware = detect_hardware()
    enabled_services = [s for s in (cfg.get("services") or []) if s.get("enabled", True)]
    checks = []
    tips = []

    def _check_one(s):
        port = s.get("port")
        url = s.get("url") or ""
        path = s.get("health_path") or "/"
        state = probe_service_state(s)
        if not port and not url:
            ok = state == "active"
            return {
                "id": s["id"],
                "name": s["name"],
                "kind": s["kind"],
                "port": None,
                "ok": ok,
                "ms": 0,
                "detail": "Dienst aktiv" if ok else f"Status: {state}",
                "tip": "" if ok else (f"Pruefe mit: systemctl status {s['unit']}" if s["kind"] == "systemd" and s.get("unit") else ""),
            }
        ok, status, body, ms = http_probe(port or 80, path, timeout=0.65, url_override=url)
        detail = f"HTTP {status}" if status else ("Port erreichbar (TCP)" if ok else "Nicht erreichbar / pausiert")
        if ok and status in (401, 403):
            detail = f"Aktiv (HTTP {status}, geschuetzt)"
        if ok and s.get("is_llm") and status == 200 and body:
            model = extract_model_from_service(s)
            if model:
                detail = f"Modell: {model}"
        tip = ""
        if not ok:
            if s.get("profile_id"):
                tip = "Moeglicherweise durch ein anderes GPU-Profil pausiert – oben im Cockpit umschalten."
            elif s["kind"] == "systemd" and s.get("unit"):
                tip = f"Dienst laeuft nicht. Pruefe im Terminal: systemctl status {s['unit']}"
            elif s["kind"] == "docker" and s.get("container"):
                tip = f"Container laeuft nicht. Pruefe im Terminal: docker logs --tail 30 {s['container']}"
            elif port:
                tip = f"Auf Port :{port} antwortet nichts. Ist die Anwendung gestartet?"
        return {
            "id": s["id"],
            "name": s["name"],
            "kind": s["kind"],
            "port": port,
            "ok": ok,
            "ms": ms,
            "detail": detail,
            "tip": tip,
        }

    if enabled_services:
        with ThreadPoolExecutor(max_workers=min(10, len(enabled_services))) as ex:
            checks = list(ex.map(_check_one, enabled_services))

    # Smart beginner-pitfall tips
    if not enabled_services:
        tips.append({
            "title": "Noch keine Dienste eingerichtet",
            "text": "Klicke in den Einstellungen auf 'System jetzt neu scannen', um lokale KI-Tools automatisch zu finden, oder fuege deinen ersten Dienst manuell hinzu.",
        })
    has_owui_docker = any(s["id"] == "open-webui" and s["kind"] == "docker" for s in enabled_services)
    has_ollama = any(s["id"] == "ollama" for s in enabled_services)
    if has_owui_docker and has_ollama:
        tips.append({
            "title": "Tipp fuer Open WebUI (Docker) + Ollama",
            "text": "Falls Open WebUI Ollama nicht findet: 'localhost' zeigt im Docker-Container auf sich selbst. Nutze in Open WebUI 'http://host.docker.internal:11434' und starte Ollama mit OLLAMA_HOST=0.0.0.0.",
        })
    if hardware.get("vendor") == "cpu":
        tips.append({
            "title": "CPU-Modus erkannt",
            "text": "Es wurde keine dedizierte GPU ueber nvidia-smi, rocm-smi oder Intel-Treiber erkannt. Kleinere quantisierte Modelle (3B–8B) laufen trotzdem fluessig auf der CPU.",
        })

    return {
        "checked_at": int(time.time()),
        "hardware": hardware,
        "checks": checks,
        "tips": tips,
    }


def _read_env_token(env_file):
    if env_file and os.path.isfile(env_file):
        try:
            with open(env_file, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    if k.strip() in ("HUB_WEBHOOK_TOKEN", "WEBHOOK_TOKEN", "BEARER_TOKEN"):
                        return v.strip().strip('"').strip("'")
        except Exception:
            pass
    return os.environ.get("HUB_WEBHOOK_TOKEN", "")


def send_webhook_message(title, message, event="manual"):
    with CFG_LOCK:
        wh = dict(CFG.get("webhook") or {})
    if not wh.get("enabled"):
        return False, 400, "Webhook-Plugin ist in den Einstellungen deaktiviert."

    title = str(title or "Nachricht vom Kallubi AI Hub").strip()[:120]
    message = str(message or "").strip()[:2000]
    if not message:
        return False, 400, "Bitte eine Nachricht eingeben."

    if wh.get("mode") == "command":
        cmd_str = (wh.get("notify_command") or "").strip()
        parts = shlex.split(cmd_str) if cmd_str else []
        if not parts or not os.path.isfile(parts[0]) or not os.access(parts[0], os.X_OK):
            return False, 400, "Notify-Skript nicht gefunden oder nicht ausführbar."
        args = parts + [event, title, message]
        rc, out, err = _run_cmd(["sudo", "-n"] + args, timeout=15)
        if rc != 0:
            rc2, out2, err2 = _run_cmd(args, timeout=15)
            if rc2 == 0:
                return True, 200, out2 or "Gesendet."
            return False, 502, err or err2 or f"Skript-Fehler (Code {rc})"
        return True, 200, out or "Gesendet."

    # HTTP Webhook mode
    url = (wh.get("url") or "").strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        return False, 400, "Bitte zuerst eine gueltige Webhook-URL in den Einstellungen hinterlegen."

    payload = json.dumps({
        "event": event,
        "title": title,
        "message": message,
        "host": socket.gethostname(),
        "timestamp": int(time.time()),
    }).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": "KallubiAIHub/1.0"}
    token = _read_env_token(wh.get("env_file") or "")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return True, resp.status, f"HTTP {resp.status} OK"
    except urllib.error.HTTPError as e:
        return False, 502, f"Webhook antwortete mit HTTP {e.code}"
    except Exception as e:
        return False, 502, f"Verbindungsfehler: {e}"


# ==================== HTTP HANDLER ====================

class HubHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send_bytes(self, code, data, ctype, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, code, obj):
        self._send_bytes(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _read_json(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except Exception:
            n = 0
        if n <= 0 or n > 512 * 1024:
            return {}
        raw = self.rfile.read(n).decode("utf-8", errors="replace")
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path in ("/", "/index.html"):
            fp = os.path.join(STATIC, "index.html")
            if os.path.exists(fp):
                with open(fp, "rb") as f:
                    self._send_bytes(200, f.read(), "text/html; charset=utf-8", cache="no-cache")
                return
            self._send_bytes(404, b"index.html missing", "text/plain")
            return

        if path == "/manifest.json":
            with CFG_LOCK:
                title = CFG.get("title") or "Kallubi AI Hub"
            manifest = {
                "name": title,
                "short_name": title[:20],
                "description": "Universelles lokales Kontrollzentrum fuer KI-Werkzeuge",
                "start_url": "/",
                "scope": "/",
                "display": "standalone",
                "theme_color": "#08080a",
                "background_color": "#08080a",
                "icons": [
                    {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                    {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                    {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"},
                ],
            }
            self._send_json(200, manifest)
            return

        if path == "/sw.js":
            sw_fp = os.path.join(STATIC, "sw.js")
            sw_data = open(sw_fp, "rb").read() if os.path.exists(sw_fp) else SW_JS.encode("utf-8")
            self._send_bytes(200, sw_data, "application/javascript; charset=utf-8", cache="no-store, no-cache, must-revalidate")
            return

        if path in STATIC_FILES:
            fname, ctype = STATIC_FILES[path]
            fp = os.path.join(STATIC, fname)
            if os.path.exists(fp):
                with open(fp, "rb") as f:
                    cache = "no-cache" if fname.endswith((".css", ".js")) else "public, max-age=86400"
                    self._send_bytes(200, f.read(), ctype, cache=cache)
                return
            self._send_bytes(404, b"Not found", "text/plain")
            return

        if path == "/api/status":
            self._send_json(200, build_status(port=self.server.server_port))
            return

        if path == "/api/config":
            with CFG_LOCK:
                cfg_copy = json.loads(json.dumps(CFG))
            self._send_json(200, {
                "config": cfg_copy,
                "config_file": os.path.basename(CONFIG_PATH),
                "has_local_config": os.path.exists(CONFIG_PATH),
            })
            return

        if path == "/api/discover":
            self._send_json(200, discover_system())
            return

        if path == "/api/network":
            self._send_json(200, get_network_info(self.server.server_port))
            return
        if path == "/api/diagnostics":
            self._send_json(200, build_diagnostics())
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        global CFG
        path = self.path.split("?", 1)[0]
        body = self._read_json()

        if path == "/api/config":
            try:
                incoming = body.get("config") if isinstance(body.get("config"), dict) else body
                saved = save_config(incoming)
                with CFG_LOCK:
                    CFG = saved
                self._send_json(200, {"ok": True, "config": saved})
            except Exception as e:
                self._send_json(400, {"ok": False, "error": str(e)})
            return

        if path == "/api/discover/apply":
            try:
                merge = bool(body.get("merge", False))
                with CFG_LOCK:
                    current = json.loads(json.dumps(CFG))
                disc = body if ("services" in body and isinstance(body.get("services"), list)) else discover_system()
                new_svcs = [
                    {k: v for k, v in s.items() if k not in ("state", "detected_via")}
                    for s in (disc.get("services") or [])
                ]
                if merge:
                    existing_ids = {s["id"] for s in current.get("services") or []}
                    merged = list(current.get("services") or [])
                    for s in new_svcs:
                        if s["id"] not in existing_ids:
                            merged.append(s)
                    current["services"] = merged
                else:
                    current["services"] = new_svcs

                if isinstance(disc.get("profiles"), list) and (not merge or not current.get("profiles")):
                    current["profiles"] = disc["profiles"]
                    current["show_mode_switcher"] = bool(disc.get("show_mode_switcher", len(disc["profiles"]) > 0))
                if isinstance(disc.get("webhook"), dict) and not current.get("webhook", {}).get("enabled"):
                    if disc["webhook"].get("enabled"):
                        current["webhook"] = disc["webhook"]

                saved = save_config(current)
                with CFG_LOCK:
                    CFG = saved
                self._send_json(200, {"ok": True, "config": saved})
            except Exception as e:
                self._send_json(400, {"ok": False, "error": str(e)})
            return

        if path in ("/api/profile/switch", "/api/mode"):
            pid = str(body.get("id") or body.get("mode") or "").strip()
            if not pid:
                self._send_json(400, {"ok": False, "error": "Profil-ID fehlt."})
                return
            ok, err, out = switch_profile(pid)
            self._send_json(200 if ok else 500, {"ok": ok, "active_profile_id": pid if ok else None, "error": err, "output": out})
            return

        if path in ("/api/webhook/send", "/api/notify"):
            ok, code, detail = send_webhook_message(
                body.get("title"),
                body.get("message") or body.get("text"),
                body.get("event") or "manual",
            )
            self._send_json(200 if ok else code, {"ok": ok, "detail": detail})
            return

        self._send_json(404, {"error": "Not found"})


def main():
    port = int(os.environ.get("HUB_PORT", CFG.get("port", 3090)))
    bind = os.environ.get("HUB_BIND", CFG.get("bind", "0.0.0.0"))
    global _SERVER_PORT
    _SERVER_PORT = port
    srv = ThreadingHTTPServer((bind, port), HubHandler)
    print(f"Kallubi AI Hub v{APP_VERSION} (Universal) listening on http://{bind}:{port}  |  LAN: {get_network_info(port)['lan_url']}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
