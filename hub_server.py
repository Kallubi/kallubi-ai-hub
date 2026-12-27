#!/usr/bin/env python3
"""Kallubi AI Hub v1.3.0 (Universal, B60 Flaggschiff) - Secure Local AI Cockpit for Linux, Windows & macOS (stdlib-only).

Zero external dependencies (Python 3.9+ stdlib only).
Configuration is stored locally in hub-config.json (ignored by git).
Authentication hash is stored in hub-auth.json (chmod 600, PBKDF2-HMAC-SHA256).
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import ipaddress
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import argparse
import datetime
import getpass
import glob
import hashlib
import hmac
import http.client
import json
import mimetypes
import os
import platform
import re
import secrets
import select
import shlex
import shutil
import socket
import ctypes
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
CONFIG_PATH = os.environ.get("HUB_CONFIG_PATH") or os.path.join(BASE, "hub-config.json")
AUTH_PATH = os.environ.get("HUB_AUTH_PATH") or os.path.join(os.path.dirname(os.path.abspath(CONFIG_PATH)), "hub-auth.json")
AUDIT_LOG_PATH = os.environ.get("HUB_AUDIT_LOG_PATH") or os.path.join(os.path.dirname(os.path.abspath(CONFIG_PATH)), "hub-audit.log")
EXAMPLE_CONFIG_PATH = os.path.join(BASE, "hub-config.example.json")

CFG_LOCK = threading.RLock()
AUTH_LOCK = threading.RLock()
AUDIT_LOCK = threading.RLock()
APP_VERSION = "1.3.0"

try:
    import b60_dashboard
except Exception:  # dashboard module optional
    b60_dashboard = None
DEFAULT_SUPPORT_BSV_ADDRESS = "1GfSE7sTKV5Z5h41fDkWTyVrKtwrzLrqsZ"
_SERVER_PORT = 3090
_SERVER_BIND = "127.0.0.1"
ALLOWED_KINDS = ("url", "systemd", "docker", "windows_service", "launchd")
ALLOWED_CATEGORIES = ("chat", "llm", "image", "automation", "voice", "api", "system", "other")
ALLOWED_ICONS = ("chat", "cpu", "image", "flow", "voice", "api", "shield", "server", "spark", "wrench")

SW_JS = """const CACHE = 'kallubi-hub-v130';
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
    "/static/theme-init.js": ("theme-init.js", "application/javascript; charset=utf-8"),
    "/static/i18n.js": ("i18n.js", "application/javascript; charset=utf-8"),
    "/static/qr.js": ("qr.js", "application/javascript; charset=utf-8"),
            "/static/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/static/b60-dashboard.js": ("b60-dashboard.js", "application/javascript; charset=utf-8"),
    "/static/flagship-v130.css": ("flagship-v130.css", "text/css; charset=utf-8"),
    "/static/kallubi-mark.svg": ("kallubi-mark.svg", "image/svg+xml"),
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
        "units": ["comfyui"],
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
        "units": ["n8n"],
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
        "units": ["whisper", "kokoro", "piper"],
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
        "units": ["api-proxy"],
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
        "units": ["watchdog.timer"],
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


FORBIDDEN_ROOT_PATHS = frozenset({
    "/", "/etc", "/root", "/proc", "/sys", "/dev", "/boot", "/var/run", "/run",
})


def _is_forbidden_root(abs_path):
    norm = os.path.normpath(abs_path)
    if norm in FORBIDDEN_ROOT_PATHS:
        return True
    if re.fullmatch(r"[A-Za-z]:\\?", norm):
        return True
    home_ssh = os.path.normpath(os.path.join(os.path.expanduser("~"), ".ssh"))
    if norm == home_ssh or norm.startswith(home_ssh + os.sep):
        return True
    parts = [p.lower() for p in norm.replace("\\", "/").split("/") if p]
    if any(p in (".ssh", ".gnupg", ".aws") for p in parts):
        return True
    return False



def default_empty_config():
    return {
        "version": 1,
        "title": "Kallubi AI Hub",
        "badge": "",
        "hardware_label": "auto",
        "port": 3090,
        "bind": "127.0.0.1",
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
        "security": {
            "allowed_dirs": [],
            "allowed_log_units": [],
            "terminal_enabled": False,
            "terminal_idle_timeout_s": 900,
            "session_ttl_s": 86400,
            "allow_writes": False,
            "writable_dirs": [],
            "max_upload_mb": 25,
        },
        "models": {
            "model_dirs": [],
        },
        "alerts": {
            "enabled": True,
            "gpu_temp_c": 82,
            "disk_percent": 85,
            "webhook_url": "",
            "cooldown_s": 300,
        },
        "schedule": {
            "enabled": False,
            "quiet_start": "23:00",
            "quiet_end": "07:00",
            "services": [],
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
    out["bind"] = str(raw.get("bind") or "127.0.0.1").strip()[:64] or "127.0.0.1"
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

    sec_in = raw.get("security") if isinstance(raw.get("security"), dict) else {}
    raw_dirs = sec_in.get("allowed_dirs") if isinstance(sec_in.get("allowed_dirs"), list) else []
    clean_dirs = []
    seen_dirs = set()
    for d in raw_dirs[:30]:
        ds = str(d or "").strip()
        if not ds or "\x00" in ds:
            continue
        expanded = os.path.abspath(os.path.expanduser(ds))
        if _is_forbidden_root(expanded):
            continue
        if expanded not in seen_dirs:
            seen_dirs.add(expanded)
            clean_dirs.append(expanded)
    raw_units = sec_in.get("allowed_log_units") if isinstance(sec_in.get("allowed_log_units"), list) else []
    clean_units = []
    for u in raw_units[:30]:
        us = str(u or "").strip()
        if re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}", us) and us not in clean_units:
            clean_units.append(us)
    try:
        idle_s = int(sec_in.get("terminal_idle_timeout_s", 900) or 900)
    except Exception:
        idle_s = 900
    try:
        ttl_s = int(sec_in.get("session_ttl_s", 86400) or 86400)
    except Exception:
        ttl_s = 86400
    raw_wdirs = sec_in.get("writable_dirs") if isinstance(sec_in.get("writable_dirs"), list) else []
    clean_wdirs = []
    seen_wdirs = set()
    for d in raw_wdirs[:20]:
        ds = str(d or "").strip()
        if not ds or "\x00" in ds:
            continue
        expanded = os.path.abspath(os.path.expanduser(ds))
        if _is_forbidden_root(expanded):
            continue
        if expanded not in seen_wdirs:
            seen_wdirs.add(expanded)
            clean_wdirs.append(expanded)
    try:
        max_up_mb = int(sec_in.get("max_upload_mb", 25) or 25)
    except Exception:
        max_up_mb = 25
    out["security"] = {
        "allowed_dirs": clean_dirs,
        "allowed_log_units": clean_units,
        "terminal_enabled": bool(sec_in.get("terminal_enabled", False)),
        "terminal_idle_timeout_s": max(60, min(7200, idle_s)),
        "session_ttl_s": max(300, min(604800, ttl_s)),
        "allow_writes": bool(sec_in.get("allow_writes", False)),
        "writable_dirs": clean_wdirs,
        "max_upload_mb": max(1, min(100, max_up_mb)),
    }

    mod_in = raw.get("models") if isinstance(raw.get("models"), dict) else {}
    raw_mdirs = mod_in.get("model_dirs") if isinstance(mod_in.get("model_dirs"), list) else []
    clean_mdirs = []
    seen_mdirs = set()
    for d in raw_mdirs[:20]:
        ds = str(d or "").strip()
        if not ds or "\x00" in ds:
            continue
        expanded = os.path.abspath(os.path.expanduser(ds))
        if _is_forbidden_root(expanded):
            continue
        if expanded not in seen_mdirs:
            seen_mdirs.add(expanded)
            clean_mdirs.append(expanded)
    out["models"] = {"model_dirs": clean_mdirs}

    al_in = raw.get("alerts") if isinstance(raw.get("alerts"), dict) else {}
    try:
        al_gpu = int(al_in.get("gpu_temp_c", 82) or 82)
    except Exception:
        al_gpu = 82
    try:
        al_disk = int(al_in.get("disk_percent", 85) or 85)
    except Exception:
        al_disk = 85
    try:
        al_cd = int(al_in.get("cooldown_s", 300) or 300)
    except Exception:
        al_cd = 300
    al_url = str(al_in.get("webhook_url") or "").strip()[:300]
    if al_url and not (al_url.startswith("http://") or al_url.startswith("https://")):
        al_url = ""
    out["alerts"] = {
        "enabled": bool(al_in.get("enabled", True)),
        "gpu_temp_c": max(40, min(115, al_gpu)),
        "disk_percent": max(50, min(99, al_disk)),
        "webhook_url": al_url,
        "cooldown_s": max(60, min(3600, al_cd)),
    }

    sch_in = raw.get("schedule") if isinstance(raw.get("schedule"), dict) else {}
    q_start = str(sch_in.get("quiet_start") or "23:00").strip()
    q_end = str(sch_in.get("quiet_end") or "07:00").strip()
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", q_start):
        q_start = "23:00"
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", q_end):
        q_end = "07:00"
    valid_svc_ids = {s["id"] for s in out["services"] if s.get("kind") in ("systemd", "docker")}
    raw_sch_svcs = sch_in.get("services") if isinstance(sch_in.get("services"), list) else []
    clean_sch_svcs = []
    for sid in raw_sch_svcs[:30]:
        ss = slugify(sid, "")
        if ss and ss in valid_svc_ids and ss not in clean_sch_svcs:
            clean_sch_svcs.append(ss)
    out["schedule"] = {
        "enabled": bool(sch_in.get("enabled", False)),
        "quiet_start": q_start,
        "quiet_end": q_end,
        "services": clean_sch_svcs,
    }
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



def _read_sysfs_int(path):
    """Read an integer from a sysfs file (decimal or 0x-hex). Returns None on any error."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            raw = f.read().strip()
        if not raw:
            return None
        return int(raw, 16) if raw.lower().startswith("0x") else int(raw)
    except Exception:
        return None


def _pci_largest_prefetchable_bar_bytes(resource_path):
    """Largest prefetchable PCI memory BAR from a sysfs 'resource' file (bytes).

    Only the first 6 lines (standard PCI BAR0-BAR5) are considered. Line 7 is the
    expansion ROM BAR and lines 8+ are SR-IOV VF BARs, which can be larger than the
    physical BARs (e.g. a 56 GiB VF BAR on Intel Arc Pro B60) and must be ignored.
    """
    best = 0
    try:
        with open(resource_path, encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f):
                if idx >= 6:
                    break
                parts = line.split()
                if len(parts) < 3:
                    continue
                try:
                    start, end, flags = int(parts[0], 16), int(parts[1], 16), int(parts[2], 16)
                except ValueError:
                    continue
                if end <= start or start == 0:
                    continue
                is_mem = bool(flags & 0x200)          # IORESOURCE_MEM
                is_prefetch = bool(flags & 0x2000)    # IORESOURCE_PREFETCH
                if is_mem and is_prefetch:
                    best = max(best, end - start + 1)
    except Exception:
        return 0
    return best


# Intel discrete GPUs whose physical VRAM is not a power of two. PCIe Resizable BARs
# are always power-of-two apertures, so the BAR is larger than the real VRAM
# (e.g. Arc Pro B60: 24 GiB VRAM behind a 32 GiB BAR2). Keyed by PCI device ID.
_INTEL_ARC_PHYSICAL_VRAM_GIB = {
    0xE211: 24,  # Arc Pro B60 (Battlemage G21)
    0xE20B: 12,  # Arc B580 (16 GiB BAR)
    0xE20C: 10,  # Arc B570 (16 GiB BAR)
    0x56A5: 6,   # Arc A380 (8 GiB BAR)
}

# Name-based fallback for the same GPUs (covers alternate PCI IDs).
_INTEL_ARC_NAME_VRAM_GIB = (
    ("arc pro b60", 32, 24),
    ("arc b580", 16, 12),
    ("arc b570", 16, 10),
    ("arc a380", 8, 6),
)


def _intel_physical_vram_from_bar(dev_dir, bar_bytes):
    """Map a power-of-two BAR size to the physical VRAM of known Intel Arc GPUs (bytes)."""
    dev_id = _read_sysfs_int(os.path.join(dev_dir, "device"))
    gib = 1024 ** 3
    phys = _INTEL_ARC_PHYSICAL_VRAM_GIB.get(dev_id) if dev_id is not None else None
    if phys and phys * gib < bar_bytes:
        return phys * gib
    return bar_bytes


def correct_intel_bar_vram_by_name(intel_vram, gpu_name):
    """Fallback correction when the PCI device ID is unknown: use the GPU name.

    Only applies to BAR-derived sizes (pci_bar / lspci_bar), never to exact sysfs values.
    """
    if not intel_vram or not gpu_name:
        return intel_vram
    if intel_vram.get("source") not in ("pci_bar", "lspci_bar"):
        return intel_vram
    gib = 1024 ** 3
    try:
        bar_gib = int(round(intel_vram["total_bytes"] / gib))
    except Exception:
        return intel_vram
    low = str(gpu_name).lower()
    for needle, expect_bar, phys in _INTEL_ARC_NAME_VRAM_GIB:
        if needle in low and bar_gib == expect_bar:
            out = dict(intel_vram)
            out["total_bytes"] = phys * gib
            return out
    return intel_vram


def _lspci_prefetchable_bar_bytes(dev_dir):
    """Fallback: parse 'Memory at ... [size=24G]' prefetchable lines from lspci -v -s <slot>."""
    if not shutil.which("lspci"):
        return 0
    try:
        slot = os.path.basename(os.path.realpath(dev_dir))
    except Exception:
        return 0
    if not re.match(r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-9a-fA-F]$", slot):
        return 0
    rc, out, _ = _run_cmd(["lspci", "-v", "-s", slot], timeout=1.5)
    if rc != 0 or not out:
        return 0
    best = 0
    for line in out.splitlines():
        low = line.lower()
        if "memory at" not in low or "prefetchable" not in low or "non-prefetchable" in low:
            continue
        m = re.search(r"\[size=(\d+(?:\.\d+)?)\s*([kmgt])\]", low)
        if not m:
            continue
        mult = {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3, "t": 1024 ** 4}[m.group(2)]
        best = max(best, int(float(m.group(1)) * mult))
    return best


def read_intel_vram_sysfs(drm_root="/sys/class/drm"):
    """Detect dedicated VRAM of Intel discrete GPUs (Arc A/B-series, incl. xe / i915 drivers).

    Checks, per DRM card owned by PCI vendor 0x8086 (Intel):
      device/mem_info_vram_total (+ mem_info_vram_used)      - i915 discrete
      device/tileN/vramM/total_bytes (+ used_bytes)          - xe discrete
      device/tileN/physical_vram_size_bytes                  - xe discrete
      device/tileN/memory_size
      device/lmem_total_bytes
      device/resource: largest prefetchable memory BAR       - xe before vram sysfs (needs ReBAR)
      lspci -v prefetchable memory size                      - last resort
    Returns dict(total_bytes, used_bytes, source, card) or None.
    """
    try:
        cards = sorted(c for c in os.listdir(drm_root) if re.match(r"^card\d+$", c))
    except Exception:
        return None
    gib = 1024 ** 3
    for card in cards:
        dev = os.path.join(drm_root, card, "device")
        vendor = None
        try:
            with open(os.path.join(dev, "vendor"), encoding="utf-8") as f:
                vendor = f.read().strip().lower()
        except Exception:
            vendor = None
        if vendor is not None and vendor != "0x8086":
            continue
        total = None
        used = None
        source = None
        t = _read_sysfs_int(os.path.join(dev, "mem_info_vram_total"))
        if t and t > 0:
            total, source = t, "mem_info_vram_total"
            u = _read_sysfs_int(os.path.join(dev, "mem_info_vram_used"))
            if u is not None and u >= 0:
                used = u
        tiles = []
        try:
            tiles = sorted(d for d in os.listdir(dev) if re.match(r"^tile\d+$", d))
        except Exception:
            tiles = []
        if not total:
            s_total, s_used, found_used = 0, 0, False
            for tile in tiles:
                tdir = os.path.join(dev, tile)
                try:
                    vrams = sorted(d for d in os.listdir(tdir) if re.match(r"^vram\d+$", d))
                except Exception:
                    vrams = []
                for vr in vrams:
                    tb = _read_sysfs_int(os.path.join(tdir, vr, "total_bytes"))
                    if tb and tb > 0:
                        s_total += tb
                        ub = _read_sysfs_int(os.path.join(tdir, vr, "used_bytes"))
                        if ub is not None and ub >= 0:
                            s_used += ub
                            found_used = True
            if s_total > 0:
                total, source = s_total, "tile/vram/total_bytes"
                used = s_used if found_used else None
        if not total:
            for fname in ("physical_vram_size_bytes", "memory_size"):
                s_total = 0
                for tile in tiles:
                    tb = _read_sysfs_int(os.path.join(dev, tile, fname))
                    if tb and tb > 0:
                        s_total += tb
                if s_total > 0:
                    total, source = s_total, "tile/" + fname
                    break
        if not total:
            t = _read_sysfs_int(os.path.join(dev, "lmem_total_bytes"))
            if t and t > 0:
                total, source = t, "lmem_total_bytes"
        if not total and vendor == "0x8086":
            # Discrete Intel GPUs expose their full VRAM through a large prefetchable BAR
            # when Resizable BAR is enabled. Integrated GPUs only have small BARs (<= 1 GiB),
            # so require at least 2 GiB and a sane upper bound.
            bar = _pci_largest_prefetchable_bar_bytes(os.path.join(dev, "resource"))
            src = "pci_bar"
            if bar < 2 * gib:
                bar = _lspci_prefetchable_bar_bytes(dev)
                src = "lspci_bar"
            if 2 * gib <= bar <= 256 * gib:
                # Round to the nearest GiB (BARs are powers of two).
                total, source = int(round(bar / gib)) * gib, src
                # Resizable BARs are power-of-two; map known non-power-of-two Arc GPUs
                # back to their physical VRAM via the PCI device ID.
                total = _intel_physical_vram_from_bar(dev, total)
        if total and total > 0:
            return {"total_bytes": int(total), "used_bytes": used, "source": source, "card": card}
    return None


# ---------------------------------------------------------------------------
# Intel "xe" driver live telemetry via DRM fdinfo (Arc Pro B60 and similar).
# The xe driver does not expose mem_info_vram_used / busy sysfs files on every
# kernel, but every DRM client publishes its resident VRAM and engine cycles in
# /proc/<pid>/fdinfo/<fd>.
# ---------------------------------------------------------------------------
_INTEL_XE_PREV = {}
_INTEL_XE_LOCK = threading.Lock()
_INTEL_XE_MARKERS = ("drm-resident-vram0:", "drm-total-vram0:", "drm-cycles-ccs:")
_INTEL_XE_UNITS = {"b": 1, "kb": 1024, "kib": 1024, "mb": 1024 ** 2, "mib": 1024 ** 2,
                   "gb": 1024 ** 3, "gib": 1024 ** 3}


def _intel_xe_parse_value(raw):
    """Parse '19074132 KiB' / '12 MiB' / '1 GiB' / '4096' -> bytes (memory) or plain int."""
    parts = str(raw or "").strip().split()
    if not parts:
        return None
    try:
        val = int(parts[0])
    except Exception:
        try:
            val = int(float(parts[0]))
        except Exception:
            return None
    if len(parts) > 1:
        mult = _INTEL_XE_UNITS.get(parts[1].strip().lower())
        if mult is None:
            return None
        val *= mult
    return val


def _intel_xe_parse_fdinfo(text):
    fields = {}
    for line in text.splitlines():
        if not line.startswith("drm-"):
            continue
        key, sep, val = line.partition(":")
        if sep:
            fields[key.strip()] = val.strip()
    return fields


def _intel_xe_scan_clients(proc_root="/proc", budget_s=0.25, max_fds=20000):
    """Return dict {(pid, client_id): fields} of unique Intel xe DRM clients.

    Never raises on permission / vanished-process errors. Stops early when the
    time budget or fd limit is reached (bounded scan).

    Fast path: when /proc/<pid>/fd exists, only file descriptors whose symlink
    target starts with /dev/dri/ are opened (readlink is cheap; opening every
    fdinfo of every desktop process used to exhaust the old 45 ms budget before
    xe-serve was reached). Mock /proc trees that only provide fdinfo/ (unit
    tests) fall back to scanning fdinfo/ directly.
    """
    clients = {}
    deadline = time.monotonic() + max(0.005, float(budget_s))
    seen_fds = 0
    try:
        pids = [p for p in os.listdir(proc_root) if p.isdigit()]
    except Exception:
        return clients
    for pid in pids:
        if time.monotonic() > deadline or seen_fds >= max_fds:
            break
        pdir = os.path.join(proc_root, pid)
        fdinfo_dir = os.path.join(pdir, "fdinfo")
        fd_dir = os.path.join(pdir, "fd")
        use_links = os.path.isdir(fd_dir)
        try:
            fds = os.listdir(fd_dir if use_links else fdinfo_dir)
        except (PermissionError, FileNotFoundError, OSError):
            if not use_links:
                continue
            # fd/ not readable (other user's process): try fdinfo/ directly.
            use_links = False
            try:
                fds = os.listdir(fdinfo_dir)
            except (PermissionError, FileNotFoundError, OSError):
                continue
        for fd in fds:
            seen_fds += 1
            if seen_fds >= max_fds or (seen_fds % 64 == 0 and time.monotonic() > deadline):
                return clients
            if use_links:
                try:
                    target = os.readlink(os.path.join(fd_dir, fd))
                except (PermissionError, FileNotFoundError, OSError):
                    continue
                if not target.startswith("/dev/dri/"):
                    continue
            try:
                with open(os.path.join(fdinfo_dir, fd), encoding="utf-8", errors="replace") as f:
                    text = f.read(16384)
            except (PermissionError, FileNotFoundError, OSError):
                continue
            if "drm-" not in text or not any(m in text for m in _INTEL_XE_MARKERS):
                continue
            fields = _intel_xe_parse_fdinfo(text)
            drv = fields.get("drm-driver", "").lower()
            if drv and drv != "xe":
                continue
            # Two FDs of the same process referring to the same DRM file share
            # drm-client-id, so (pid, client_id) counts each client exactly once.
            cid = fields.get("drm-client-id") or "default"
            key = (pid, cid)
            if key not in clients:
                clients[key] = fields
    return clients


def read_intel_xe_fdinfo(proc_root="/proc", total_bytes=None, now=None, budget_s=0.25):
    """Live VRAM usage and GPU utilization of Intel xe GPUs from DRM fdinfo.

    Returns dict(clients, used_bytes, vram_used_gb, vram_pct, gpu_util_pct, busy_cycles, total_cycles).
    used_bytes is None when no xe DRM client is visible (callers may then show 0 / total).
    gpu_util_pct is computed from the delta of engine cycles (ccs + rcs) between polls.
    """
    out = {"clients": 0, "used_bytes": None, "vram_used_gb": None, "vram_pct": None,
           "gpu_util_pct": None, "busy_cycles": None, "total_cycles": None}
    try:
        clients = _intel_xe_scan_clients(proc_root, budget_s=budget_s)
    except Exception:
        clients = {}
    out["clients"] = len(clients)
    if not clients:
        return out

    used = 0
    have_used = False
    busy = 0
    have_busy = False
    total_cycles = None
    for fields in clients.values():
        raw = fields.get("drm-resident-vram0")
        if raw is None:
            raw = fields.get("drm-total-vram0")
        v = _intel_xe_parse_value(raw) if raw is not None else None
        if v is not None and v >= 0:
            used += v
            have_used = True
        for ck in ("drm-cycles-ccs", "drm-cycles-rcs"):
            c = _intel_xe_parse_value(fields.get(ck)) if fields.get(ck) is not None else None
            if c is not None and c >= 0:
                busy += c
                have_busy = True
        for tk in ("drm-total-cycles-ccs", "drm-total-cycles-rcs"):
            tc = _intel_xe_parse_value(fields.get(tk)) if fields.get(tk) is not None else None
            if tc is not None and tc > 0:
                total_cycles = tc if total_cycles is None else max(total_cycles, tc)
                break

    if have_used:
        out["used_bytes"] = used
        out["vram_used_gb"] = round(used / (1024 ** 3), 1)
        if total_bytes and total_bytes > 0:
            out["vram_pct"] = min(100, max(0, round((used / float(total_bytes)) * 100)))

    if have_busy and total_cycles:
        out["busy_cycles"] = busy
        out["total_cycles"] = total_cycles
        ts = time.monotonic() if now is None else float(now)
        key = os.path.abspath(proc_root)
        with _INTEL_XE_LOCK:
            prev = _INTEL_XE_PREV.get(key)
            if prev is None:
                # First poll: remember the baseline, show a clean 0 % until the next poll.
                _INTEL_XE_PREV[key] = (ts, busy, total_cycles, 0)
                out["gpu_util_pct"] = 0
            else:
                _p_ts, p_busy, p_total, p_util = prev
                d_busy = busy - p_busy
                d_total = total_cycles - p_total
                if d_busy < 0 or d_total < 0:
                    # Client restarted / counters reset: start a new baseline.
                    _INTEL_XE_PREV[key] = (ts, busy, total_cycles, 0)
                    out["gpu_util_pct"] = 0
                elif d_total > 0:
                    util = min(100, max(0, int(round((d_busy / float(d_total)) * 100))))
                    _INTEL_XE_PREV[key] = (ts, busy, total_cycles, util)
                    out["gpu_util_pct"] = util
                else:
                    # No engine time elapsed since the last poll: keep the last value.
                    out["gpu_util_pct"] = int(p_util)
    else:
        out["gpu_util_pct"] = 0
    return out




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
    intel_vram = None
    try:
        intel_vram = read_intel_vram_sysfs()
    except Exception:
        intel_vram = None
    try:
        intel_vram = correct_intel_bar_vram_by_name(intel_vram, intel_name)
    except Exception:
        pass
    if not intel_name and intel_vram:
        intel_name = "Intel GPU"
    intel_util = None
    if intel_name:
        if intel_vram:
            tot_b = intel_vram["total_bytes"]
            vram_total_gb = round(tot_b / (1024 ** 3), 1)
            use_b = intel_vram.get("used_bytes")
            xe_fd = None
            try:
                xe_fd = read_intel_xe_fdinfo(total_bytes=tot_b)
            except Exception:
                xe_fd = None
            if use_b is None and xe_fd and xe_fd.get("used_bytes") is not None:
                use_b = xe_fd.get("used_bytes")
            if use_b is not None and tot_b > 0:
                vram_used_gb = round(use_b / (1024 ** 3), 1)
                vram_pct = min(100, round((use_b / tot_b) * 100))
            if xe_fd:
                intel_util = xe_fd.get("gpu_util_pct")
                if intel_util is None and not xe_fd.get("clients"):
                    intel_util = 0
        label = f"{intel_name} · {int(round(vram_total_gb))} GB VRAM" if vram_total_gb else intel_name
        return {
            "vendor": "intel",
            "name": intel_name,
            "label": label,
            "vram_used_gb": vram_used_gb,
            "vram_total_gb": vram_total_gb,
            "vram_pct": vram_pct,
            "gpu_util_pct": intel_util,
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
        "label": f"CPU Mode · {cores} Cores",
        "cpu_cores": cores,
        "is_cpu_mode": True,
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
            with open("/proc/uptime", "r", encoding="utf-8") as _uf:
                uptime_s = int(float(_uf.read().split()[0]))
    except Exception:
        pass

    data_disk_mount = "/data"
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

    # Intel Arc / AMD / DRM sysfs hwmon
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

    # Intel xpu-smi fallback for Arc GPUs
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
        "alerts": evaluate_alerts(dispatch_webhook=False),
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
            "title": "CPU Mode detected",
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



# ==================== v1.1.0 SECURITY, AUTH, AUDIT, FILES, LOGS, ACTIONS, TERMINAL ====================

PBKDF2_ITERATIONS = 260_000
SESSION_COOKIE_NAME = "kallubi_hub_session"
LOGIN_WINDOW_S = 900      # 15 minutes
LOGIN_MAX_FAILURES = 5    # 5 failed logins -> HTTP 429
FILE_PREVIEW_MAX_BYTES = 256 * 1024
FILE_DOWNLOAD_MAX_BYTES = 20 * 1024 * 1024

SESSIONS = {}         # token -> {"csrf": str, "created_at": float, "expires_at": float, "ip": str}
LOGIN_FAILURES = {}   # ip -> [timestamps]

DENYLIST_EXACT_NAMES = frozenset({
    ".git", ".ssh", ".gnupg", ".aws", ".kube", ".env",
    "auth.json", "hub-auth.json", "hub_auth.json", "hub-audit.log",
    "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa",
    "authorized_keys", "known_hosts", "shadow", "passwd", "master.key",
})
DENYLIST_PREFIXES = (".env.", "id_rsa", "id_ed25519", "id_ecdsa", "secrets", "secret_")
DENYLIST_SUFFIXES = (".key", ".pem", ".p12", ".pfx", ".kdbx", ".jks", ".keystore", ".ovpn")
DENYLIST_SUBSTRINGS = ("password", "passwd", "secret", "token", "credential", "private_key", "privkey")


def _is_loopback_bind(bind_addr):
    b = str(bind_addr or "").strip().lower()
    return b in ("127.0.0.1", "localhost", "::1")


def _write_private_file(file_path, content_str):
    parent = os.path.dirname(os.path.abspath(file_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{file_path}.tmp.{os.getpid()}.{secrets.token_hex(4)}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    fd = os.open(tmp_path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content_str)
    except Exception:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        raise
    try:
        os.chmod(tmp_path, 0o600)
    except Exception:
        pass
    os.replace(tmp_path, file_path)
    try:
        os.chmod(file_path, 0o600)
    except Exception:
        pass


def audit_log(ip, action, target, result, detail=""):
    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ip": str(ip or "unknown")[:64],
        "action": str(action or "")[:64],
        "target": str(target or "")[:160],
        "result": str(result or "")[:32],
        "detail": str(detail or "")[:240],
    }
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    with AUDIT_LOCK:
        try:
            parent = os.path.dirname(os.path.abspath(AUDIT_LOG_PATH))
            if parent:
                os.makedirs(parent, exist_ok=True)
            fd = os.open(AUDIT_LOG_PATH, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(line)
            try:
                os.chmod(AUDIT_LOG_PATH, 0o600)
            except Exception:
                pass
        except Exception:
            pass


def read_audit_log(limit=100):
    limit = max(1, min(500, int(limit or 100)))
    entries = []
    with AUDIT_LOCK:
        if not os.path.isfile(AUDIT_LOG_PATH):
            return entries
        try:
            with open(AUDIT_LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()[-limit:]
            for ln in lines:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    entries.append(json.loads(ln))
                except Exception:
                    entries.append({"ts": "", "ip": "", "action": "raw", "target": "", "result": "", "detail": ln[:240]})
        except Exception:
            pass
    return entries


# ---------- Authentication ----------

def _load_auth_record():
    with AUTH_LOCK:
        if not os.path.isfile(AUTH_PATH):
            return None
        try:
            with open(AUTH_PATH, "r", encoding="utf-8") as f:
                rec = json.load(f)
            if isinstance(rec, dict) and rec.get("salt") and rec.get("hash"):
                return rec
        except Exception:
            pass
        return None


def auth_is_configured():
    return _load_auth_record() is not None


def set_hub_password(password):
    pw = str(password or "")
    if len(pw) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(pw) > 256:
        raise ValueError("Password is too long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    rec = {
        "version": 1,
        "algorithm": "pbkdf2_hmac_sha256",
        "iterations": PBKDF2_ITERATIONS,
        "salt": salt.hex(),
        "hash": dk.hex(),
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with AUTH_LOCK:
        _write_private_file(AUTH_PATH, json.dumps(rec, indent=2) + "\n")


def verify_hub_password(password):
    rec = _load_auth_record()
    if not rec:
        return False
    try:
        salt = bytes.fromhex(rec["salt"])
        expected = bytes.fromhex(rec["hash"])
        iters = int(rec.get("iterations", PBKDF2_ITERATIONS))
        actual = hashlib.pbkdf2_hmac("sha256", str(password or "").encode("utf-8"), salt, iters)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _prune_login_failures(ip, now):
    arr = [t for t in LOGIN_FAILURES.get(ip, []) if now - t < LOGIN_WINDOW_S]
    if arr:
        LOGIN_FAILURES[ip] = arr
    else:
        LOGIN_FAILURES.pop(ip, None)
    return arr


def check_login_rate_limit(ip):
    now = time.time()
    with AUTH_LOCK:
        arr = _prune_login_failures(ip, now)
        if len(arr) >= LOGIN_MAX_FAILURES:
            oldest = arr[0]
            retry_after = max(1, int(LOGIN_WINDOW_S - (now - oldest)))
            return False, retry_after
        return True, 0


def record_login_failure(ip):
    now = time.time()
    with AUTH_LOCK:
        arr = _prune_login_failures(ip, now)
        arr.append(now)
        LOGIN_FAILURES[ip] = arr


def clear_login_failures(ip):
    with AUTH_LOCK:
        LOGIN_FAILURES.pop(ip, None)


def create_session(ip):
    with CFG_LOCK:
        ttl = int((CFG.get("security") or {}).get("session_ttl_s", 86400) or 86400)
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    now = time.time()
    with AUTH_LOCK:
        if len(SESSIONS) > 100:
            expired = [k for k, v in SESSIONS.items() if v["expires_at"] <= now]
            for k in expired:
                SESSIONS.pop(k, None)
        SESSIONS[token] = {
            "csrf": csrf,
            "created_at": now,
            "expires_at": now + ttl,
            "ip": str(ip or ""),
        }
    return token, csrf, ttl


def get_session(token):
    if not token:
        return None
    now = time.time()
    with AUTH_LOCK:
        sess = SESSIONS.get(token)
        if not sess:
            return None
        if sess["expires_at"] <= now:
            SESSIONS.pop(token, None)
            return None
        return dict(sess)


def delete_session(token):
    if not token:
        return
    with AUTH_LOCK:
        SESSIONS.pop(token, None)


# ---------- Read-Only File Viewer (Stage 2) ----------

def _is_sensitive_component(name):
    low = str(name or "").strip().lower()
    if not low:
        return False
    if low in DENYLIST_EXACT_NAMES:
        return True
    if any(low.startswith(p) for p in DENYLIST_PREFIXES):
        return True
    if any(low.endswith(s) for s in DENYLIST_SUFFIXES):
        return True
    if any(sub in low for sub in DENYLIST_SUBSTRINGS):
        return True
    return False


def _get_writable_dirs():
    with CFG_LOCK:
        sec = CFG.get("security") or {}
        if not sec.get("allow_writes"):
            return []
        wdirs = list(sec.get("writable_dirs") or [])
    out = []
    for d in wdirs:
        if os.path.isdir(d) and not _is_forbidden_root(d):
            rp = os.path.realpath(d)
            if rp not in out:
                out.append(rp)
    return out


def _is_path_in_writable_dirs(abs_real_path):
    for wr in _get_writable_dirs():
        try:
            if os.path.commonpath([wr, abs_real_path]) == wr:
                return True
        except ValueError:
            continue
    return False


def _get_allowed_dirs():
    with CFG_LOCK:
        sec = CFG.get("security") or {}
        dirs = list(sec.get("allowed_dirs") or [])
        wdirs = list(sec.get("writable_dirs") or [])
        allow_w = bool(sec.get("allow_writes", False))
    combined = []
    seen = set()
    for d in dirs + wdirs:
        if os.path.isdir(d) and not _is_forbidden_root(d):
            rp = os.path.realpath(d)
            if rp not in seen:
                seen.add(rp)
                combined.append(rp)
    w_real = set(_get_writable_dirs()) if allow_w else set()
    out = []
    for idx, rp in enumerate(combined):
        is_w = allow_w and any(
            os.path.commonpath([wr, rp]) == wr
            for wr in w_real
            if os.path.splitdrive(wr)[0] == os.path.splitdrive(rp)[0]
        )
        out.append({
            "id": idx,
            "name": os.path.basename(rp.rstrip(os.sep)) or rp,
            "path": rp,
            "writable": bool(is_w),
        })
    return out


def _resolve_safe_file_path(root_idx, rel_path):
    roots = _get_allowed_dirs()
    try:
        idx = int(root_idx)
    except Exception:
        return None, None, "Invalid folder root."
    match = next((r for r in roots if r["id"] == idx), None)
    if not match:
        return None, None, "Folder root is not whitelisted."

    rel = str(rel_path or "").replace("\\", "/").lstrip("/")
    if "\x00" in rel:
        return None, None, "Invalid path."
    raw_parts = [p for p in rel.split("/") if p not in ("", ".")]
    if any(p == ".." for p in raw_parts):
        return None, None, "Path traversal blocked."
    for part in raw_parts:
        if _is_sensitive_component(part):
            return None, None, "Access denied: sensitive file or folder blocked."

    root_real = os.path.realpath(match["path"])
    candidate = os.path.join(root_real, *raw_parts) if raw_parts else root_real
    target_real = os.path.realpath(candidate)

    try:
        common = os.path.commonpath([root_real, target_real])
    except ValueError:
        return None, None, "Path outside whitelisted root."
    if common != root_real:
        return None, None, "Path traversal / symlink escape blocked."

    rel_resolved = os.path.relpath(target_real, root_real)
    if rel_resolved != ".":
        for part in rel_resolved.replace("\\", "/").split("/"):
            if _is_sensitive_component(part):
                return None, None, "Access denied: sensitive symlink target blocked."

    return root_real, target_real, None


def list_safe_directory(root_idx, rel_path=""):
    root_real, target_real, err = _resolve_safe_file_path(root_idx, rel_path)
    if err:
        return None, err
    if not os.path.isdir(target_real):
        return None, "Not a directory."
    entries = []
    try:
        with os.scandir(target_real) as it:
            for entry in it:
                if _is_sensitive_component(entry.name):
                    continue
                try:
                    entry_real = os.path.realpath(entry.path)
                    if os.path.commonpath([root_real, entry_real]) != root_real:
                        continue
                    if _is_sensitive_component(os.path.basename(entry_real)):
                        continue
                    st = entry.stat(follow_symlinks=True)
                    is_dir = entry.is_dir(follow_symlinks=True)
                    rel_child = os.path.relpath(entry.path, root_real).replace("\\", "/")
                    entries.append({
                        "name": entry.name,
                        "path": rel_child,
                        "is_dir": is_dir,
                        "size": 0 if is_dir else st.st_size,
                        "mtime": int(st.st_mtime),
                    })
                except Exception:
                    continue
    except PermissionError:
        return None, "Permission denied."
    entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
    rel_cur = "" if target_real == root_real else os.path.relpath(target_real, root_real).replace("\\", "/")
    return {"root": int(root_idx), "path": rel_cur, "writable": _is_path_in_writable_dirs(target_real), "entries": entries[:500]}, None


def read_safe_file_preview(root_idx, rel_path):
    _, target_real, err = _resolve_safe_file_path(root_idx, rel_path)
    if err:
        return None, err
    if not os.path.isfile(target_real):
        return None, "File not found."
    try:
        size = os.path.getsize(target_real)
        with open(target_real, "rb") as f:
            raw = f.read(FILE_PREVIEW_MAX_BYTES + 1)
        truncated = len(raw) > FILE_PREVIEW_MAX_BYTES
        if truncated:
            raw = raw[:FILE_PREVIEW_MAX_BYTES]
        is_binary = b"\x00" in raw[:8192]
        content = "" if is_binary else raw.decode("utf-8", errors="replace")
        return {
            "name": os.path.basename(target_real),
            "size": size,
            "truncated": truncated,
            "is_binary": is_binary,
            "content": content,
        }, None
    except PermissionError:
        return None, "Permission denied."
    except Exception as e:
        return None, str(e)


# ---------- Service Log Viewer (Stage 2) ----------

def list_whitelisted_log_sources():
    sources = [{"id": "hub-audit", "name": "Hub Audit Log", "kind": "audit", "target": "hub-audit.log"}]
    seen = {"hub-audit"}
    with CFG_LOCK:
        svcs = list(CFG.get("services") or [])
        extra_units = list((CFG.get("security") or {}).get("allowed_log_units") or [])
    for s in svcs:
        kind = s.get("kind")
        if kind == "systemd" and s.get("unit") and re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}", s["unit"]):
            sid = f"systemd:{s['unit']}"
            if sid not in seen:
                seen.add(sid)
                sources.append({"id": sid, "name": f"{s.get('name') or s['unit']} (systemd)", "kind": "systemd", "target": s["unit"]})
        elif kind == "docker" and s.get("container") and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", s["container"]):
            sid = f"docker:{s['container']}"
            if sid not in seen:
                seen.add(sid)
                sources.append({"id": sid, "name": f"{s.get('name') or s['container']} (Docker)", "kind": "docker", "target": s["container"]})
    for u in extra_units:
        sid = f"systemd:{u}"
        if sid not in seen:
            seen.add(sid)
            sources.append({"id": sid, "name": f"{u} (systemd)", "kind": "systemd", "target": u})
    return sources


def read_whitelisted_logs(source_id, lines=100):
    lines = max(10, min(500, int(lines or 100)))
    sources = list_whitelisted_log_sources()
    src = next((s for s in sources if s["id"] == source_id), None)
    if not src:
        return None, "Log source is not whitelisted."

    if src["kind"] == "audit":
        entries = read_audit_log(limit=lines)
        formatted = [
            f"{e.get('ts','')}  [{e.get('result','')}]  {e.get('action','')}  target={e.get('target','')}  ip={e.get('ip','')}  {e.get('detail','')}".strip()
            for e in entries
        ]
        return {"source": src, "lines": len(formatted), "text": "\n".join(formatted) or "(No audit entries yet)"}, None

    if src["kind"] == "systemd":
        if sys.platform != "linux" or not shutil.which("journalctl"):
            return {"source": src, "lines": 0, "text": "journalctl is only available on Linux systems with systemd."}, None
        rc, out, err = _run_cmd(["journalctl", "-u", src["target"], "-n", str(lines), "--no-pager"], timeout=4.0)
        txt = out if out else (err or f"No log output for unit {src['target']} (rc={rc}).")
        return {"source": src, "lines": len(txt.splitlines()), "text": txt}, None

    if src["kind"] == "docker":
        if not shutil.which("docker"):
            return {"source": src, "lines": 0, "text": "Docker CLI is not installed on this system."}, None
        rc, out, err = _run_cmd(["docker", "logs", "--tail", str(lines), src["target"]], timeout=4.0)
        txt = (out + ("\n" + err if err else "")).strip() or f"No log output for container {src['target']} (rc={rc})."
        return {"source": src, "lines": len(txt.splitlines()), "text": txt}, None

    return None, "Unsupported log source."


# ---------- 1-Click Quick Actions (Stage 2) ----------

ALLOWED_QUICK_ACTIONS = frozenset({
    "refresh_hardware",
    "check_diagnostics",
    "service_status",
    "service_restart",
    "view_logs",
})


def list_quick_actions():
    with CFG_LOCK:
        svcs = [
            {
                "id": s["id"],
                "name": s["name"],
                "kind": s["kind"],
                "unit": s.get("unit", ""),
                "container": s.get("container", ""),
                "can_restart": s["kind"] in ("systemd", "docker") and bool(s.get("unit") or s.get("container")),
                "log_source": (f"systemd:{s['unit']}" if s["kind"] == "systemd" and s.get("unit") else (f"docker:{s['container']}" if s["kind"] == "docker" and s.get("container") else "")),
            }
            for s in (CFG.get("services") or [])
            if s.get("enabled", True)
        ]
    return {
        "actions": sorted(ALLOWED_QUICK_ACTIONS),
        "services": svcs,
        "audit": read_audit_log(limit=30),
    }


def execute_quick_action(action, target, client_ip):
    act = str(action or "").strip()
    tgt = str(target or "").strip()
    if act not in ALLOWED_QUICK_ACTIONS:
        audit_log(client_ip, f"quick_action:{act}", tgt, "denied", "Action not whitelisted")
        return 403, {"ok": False, "error": "Action is not whitelisted."}

    if act == "refresh_hardware":
        hw = detect_hardware()
        audit_log(client_ip, "refresh_hardware", "system", "ok", hw.get("label", ""))
        return 200, {"ok": True, "action": act, "hardware": hw}

    if act == "check_diagnostics":
        diag = build_diagnostics()
        ok_cnt = sum(1 for c in diag.get("checks", []) if c.get("ok"))
        total_cnt = len(diag.get("checks", []))
        audit_log(client_ip, "check_diagnostics", "system", "ok", f"{ok_cnt}/{total_cnt} checks ok")
        return 200, {"ok": True, "action": act, "diagnostics": diag}

    if act == "view_logs":
        data, err = read_whitelisted_logs(tgt or "hub-audit", lines=80)
        if err:
            audit_log(client_ip, "view_logs", tgt, "denied", err)
            return 403, {"ok": False, "error": err}
        audit_log(client_ip, "view_logs", tgt or "hub-audit", "ok", f"{data['lines']} lines")
        return 200, {"ok": True, "action": act, "logs": data}

    with CFG_LOCK:
        svc = next((s for s in (CFG.get("services") or []) if s.get("id") == tgt), None)
    if not svc:
        audit_log(client_ip, act, tgt, "denied", "Service not in whitelist")
        return 403, {"ok": False, "error": "Service target is not whitelisted."}

    if act == "service_status":
        st = probe_service_state(svc)
        audit_log(client_ip, "service_status", tgt, "ok", st)
        return 200, {"ok": True, "action": act, "service_id": tgt, "state": st}

    if act == "service_restart":
        kind = svc.get("kind")
        if kind == "systemd" and svc.get("unit") and re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}", svc["unit"]):
            if sys.platform != "linux" or not shutil.which("systemctl"):
                audit_log(client_ip, "service_restart", tgt, "error", "systemctl unavailable")
                return 400, {"ok": False, "error": "systemctl is not available on this system."}
            rc, out, err = _run_cmd(["systemctl", "restart", svc["unit"]], timeout=10.0)
            ok = (rc == 0)
            audit_log(client_ip, "service_restart", tgt, "ok" if ok else "error", (err or out or f"rc={rc}")[:180])
            return (200 if ok else 500), {"ok": ok, "action": act, "service_id": tgt, "detail": (out or err or f"rc={rc}")}
        if kind == "docker" and svc.get("container") and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", svc["container"]):
            if not shutil.which("docker"):
                audit_log(client_ip, "service_restart", tgt, "error", "docker unavailable")
                return 400, {"ok": False, "error": "Docker CLI is not available on this system."}
            rc, out, err = _run_cmd(["docker", "restart", svc["container"]], timeout=15.0)
            ok = (rc == 0)
            audit_log(client_ip, "service_restart", tgt, "ok" if ok else "error", (err or out or f"rc={rc}")[:180])
            return (200 if ok else 500), {"ok": ok, "action": act, "service_id": tgt, "detail": (out or err or f"rc={rc}")}
        audit_log(client_ip, "service_restart", tgt, "denied", "Service kind not restartable")
        return 400, {"ok": False, "error": "Only whitelisted systemd or Docker services can be restarted."}

    return 403, {"ok": False, "error": "Action not allowed."}


# ---------- Opt-In Web Terminal Manager (Stage 3) ----------

class TerminalManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._proc = None
        self._port = None
        self._last_activity = 0.0
        self._started_at = 0.0
        self._watcher = None

    @staticmethod
    def find_ttyd():
        return shutil.which("ttyd")

    @staticmethod
    def install_hint():
        if sys.platform == "darwin":
            return "brew install ttyd"
        if sys.platform.startswith("win"):
            return "Optional on Windows: use WSL with 'sudo apt install ttyd' or install ttyd for Windows."
        return "sudo apt install ttyd"

    @staticmethod
    def _pick_local_port():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def touch(self):
        with self._lock:
            self._last_activity = time.time()

    def is_running(self):
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def get_port(self):
        with self._lock:
            return self._port if self.is_running() else None

    def status(self):
        with CFG_LOCK:
            sec = CFG.get("security") or {}
            enabled = bool(sec.get("terminal_enabled", False))
            idle_timeout_s = int(sec.get("terminal_idle_timeout_s", 900) or 900)
        ttyd_path = self.find_ttyd()
        running = self.is_running()
        return {
            "enabled": enabled,
            "running": running,
            "ttyd_installed": bool(ttyd_path),
            "ttyd_path": ttyd_path or "",
            "bind": "127.0.0.1",
            "port": self._port if running else None,
            "proxy_path": "/terminal/" if running else "",
            "idle_timeout_s": idle_timeout_s,
            "install_hint": self.install_hint(),
        }

    def start(self, client_ip=""):
        with self._lock:
            ttyd_path = self.find_ttyd()
            if not ttyd_path:
                audit_log(client_ip, "terminal_start", "ttyd", "error", "ttyd not installed")
                return False, "ttyd is not installed on this system.", self.status()
            if self.is_running():
                self._last_activity = time.time()
                return True, "", self.status()
            port = self._pick_local_port()
            shell_cmd = os.environ.get("SHELL") or ("/bin/bash" if os.path.exists("/bin/bash") else "/bin/sh")
            cmd = [ttyd_path, "-i", "127.0.0.1", "-p", str(port), "-W", "--max-clients", "1", shell_cmd]
            try:
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception as e:
                self._proc = None
                audit_log(client_ip, "terminal_start", "ttyd", "error", str(e))
                return False, str(e), self.status()
            self._port = port
            now = time.time()
            self._started_at = now
            self._last_activity = now
            for _ in range(15):
                if self._proc.poll() is not None:
                    self._proc = None
                    self._port = None
                    audit_log(client_ip, "terminal_start", "ttyd", "error", "ttyd exited immediately")
                    return False, "ttyd exited immediately on start.", self.status()
                if tcp_open(port, "127.0.0.1", timeout=0.15):
                    break
                time.sleep(0.1)
            with CFG_LOCK:
                CFG.setdefault("security", {})["terminal_enabled"] = True
            audit_log(client_ip, "terminal_start", f"127.0.0.1:{port}", "ok", "single-client opt-in terminal started")
            if not self._watcher or not self._watcher.is_alive():
                self._watcher = threading.Thread(target=self._idle_watch, daemon=True)
                self._watcher.start()
            return True, "", self.status()

    def stop(self, client_ip="", reason="manual"):
        with self._lock:
            proc = self._proc
            self._proc = None
            self._port = None
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            with CFG_LOCK:
                CFG.setdefault("security", {})["terminal_enabled"] = False
            audit_log(client_ip, "terminal_stop", "ttyd", "ok", reason)
            return self.status()

    def _idle_watch(self):
        while True:
            time.sleep(15)
            with self._lock:
                if not self.is_running():
                    return
                with CFG_LOCK:
                    idle_limit = int((CFG.get("security") or {}).get("terminal_idle_timeout_s", 900) or 900)
                if time.time() - self._last_activity > idle_limit:
                    self.stop(client_ip="system", reason="idle_timeout")
                    return


TERMINAL_MGR = TerminalManager()


# ==================== HTTP HANDLER ====================

SECURITY_HEADERS_BASE = (
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Permissions-Policy", "geolocation=(), microphone=(), camera=()"),
)

CSP_DEFAULT = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self' ws: wss:; "
    "frame-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)



# ==============================================================================
# Kallubi AI Hub v1.2.0 Features (Pure Python stdlib, security-hardened)
# ==============================================================================

FILE_EDIT_MAX_BYTES = 256 * 1024
UPLOAD_BLOCKED_SUFFIXES = frozenset({
    ".exe", ".dll", ".so", ".msi", ".bat", ".cmd", ".ps1", ".sh",
    ".com", ".scr", ".vbs", ".appimage", ".deb", ".rpm", ".dmg", ".pkg",
})


def _sanitize_upload_filename(raw_name):
    name = os.path.basename(str(raw_name or "").replace("\\", "/").strip())
    if not name or name in (".", "..") or "\x00" in name:
        return None, "Invalid filename."
    if any(ord(c) < 32 for c in name):
        return None, "Invalid control characters in filename."
    if name.startswith("."):
        return None, "Dotfiles are blocked for uploads."
    if len(name) > 180:
        return None, "Filename too long."
    if _is_sensitive_component(name):
        return None, "Access denied: sensitive filename blocked."
    low = name.lower()
    if any(low.endswith(suf) for suf in UPLOAD_BLOCKED_SUFFIXES):
        return None, "Executable or installer file types are blocked."
    return name, None


def _max_upload_bytes():
    with CFG_LOCK:
        mb = int((CFG.get("security") or {}).get("max_upload_mb", 25) or 25)
    return max(1, min(100, mb)) * 1024 * 1024


def _atomic_write_bytes(target_path, data_bytes, mode=0o644):
    parent = os.path.dirname(target_path)
    tmp_name = f".kallubi_tmp_{secrets.token_hex(8)}"
    tmp_path = os.path.join(parent, tmp_name)
    try:
        with open(tmp_path, "wb") as f:
            f.write(data_bytes)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.chmod(tmp_path, mode)
        except Exception:
            pass
        os.replace(tmp_path, target_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


def save_uploaded_file(root_idx, rel_dir, raw_filename, data_bytes, client_ip):
    with CFG_LOCK:
        allow_w = bool((CFG.get("security") or {}).get("allow_writes", False))
    if not allow_w:
        audit_log(client_ip, "file_upload", str(raw_filename)[:64], "denied", "Writes disabled")
        return 403, {"ok": False, "error": "File uploads are disabled by default (enable in Settings -> Security)."}
    if len(data_bytes) > _max_upload_bytes():
        audit_log(client_ip, "file_upload", str(raw_filename)[:64], "denied", "Size limit exceeded")
        return 413, {"ok": False, "error": f"File exceeds upload limit ({_max_upload_bytes() // (1024*1024)} MB)."}
    fname, ferr = _sanitize_upload_filename(raw_filename)
    if ferr:
        audit_log(client_ip, "file_upload", str(raw_filename)[:64], "denied", ferr)
        return 403, {"ok": False, "error": ferr}

    root_real, dir_real, err = _resolve_safe_file_path(root_idx, rel_dir or "")
    if err:
        audit_log(client_ip, "file_upload", fname, "denied", err)
        return 403, {"ok": False, "error": err}
    if not os.path.isdir(dir_real):
        return 400, {"ok": False, "error": "Target folder does not exist."}
    if not _is_path_in_writable_dirs(dir_real):
        audit_log(client_ip, "file_upload", fname, "denied", "Directory not in writable_dirs")
        return 403, {"ok": False, "error": "Target folder is read-only (not in writable_dirs)."}

    target_candidate = os.path.join(dir_real, fname)
    if os.path.islink(target_candidate):
        audit_log(client_ip, "file_upload", fname, "denied", "Symlink overwrite blocked")
        return 403, {"ok": False, "error": "Overwriting symlinks is blocked."}
    target_real = os.path.realpath(target_candidate)
    if os.path.commonpath([root_real, target_real]) != root_real or not _is_path_in_writable_dirs(os.path.dirname(target_real)):
        audit_log(client_ip, "file_upload", fname, "denied", "Path escape blocked")
        return 403, {"ok": False, "error": "Path traversal blocked."}

    try:
        _atomic_write_bytes(target_real, data_bytes)
        rel_out = os.path.relpath(target_real, root_real).replace("\\", "/")
        audit_log(client_ip, "file_upload", fname, "ok", f"size={len(data_bytes)}B")
        return 200, {"ok": True, "name": fname, "path": rel_out, "size": len(data_bytes)}
    except PermissionError:
        return 403, {"ok": False, "error": "Permission denied on host filesystem."}
    except Exception as e:
        return 500, {"ok": False, "error": str(e)}


def save_edited_file(root_idx, rel_path, content_str, client_ip):
    with CFG_LOCK:
        allow_w = bool((CFG.get("security") or {}).get("allow_writes", False))
    if not allow_w:
        audit_log(client_ip, "file_edit", str(rel_path)[:64], "denied", "Writes disabled")
        return 403, {"ok": False, "error": "File editing is disabled by default (enable in Settings -> Security)."}
    if not isinstance(content_str, str):
        return 400, {"ok": False, "error": "Content must be text."}
    if "\x00" in content_str:
        return 400, {"ok": False, "error": "Binary content not allowed in text editor."}
    data = content_str.encode("utf-8")
    if len(data) > FILE_EDIT_MAX_BYTES:
        return 413, {"ok": False, "error": f"Edited file exceeds {FILE_EDIT_MAX_BYTES // 1024} KB limit."}

    root_real, target_real, err = _resolve_safe_file_path(root_idx, rel_path)
    if err:
        audit_log(client_ip, "file_edit", os.path.basename(str(rel_path)), "denied", err)
        return 403, {"ok": False, "error": err}
    fname = os.path.basename(target_real)
    _, ferr = _sanitize_upload_filename(fname)
    if ferr:
        audit_log(client_ip, "file_edit", fname, "denied", ferr)
        return 403, {"ok": False, "error": ferr}
    if not _is_path_in_writable_dirs(os.path.dirname(target_real)):
        audit_log(client_ip, "file_edit", fname, "denied", "Not in writable_dirs")
        return 403, {"ok": False, "error": "Folder is read-only (not in writable_dirs)."}
    if os.path.isdir(target_real):
        return 400, {"ok": False, "error": "Cannot overwrite a directory."}

    try:
        _atomic_write_bytes(target_real, data)
        audit_log(client_ip, "file_edit", fname, "ok", f"size={len(data)}B")
        return 200, {"ok": True, "name": fname, "size": len(data)}
    except PermissionError:
        return 403, {"ok": False, "error": "Permission denied."}
    except Exception as e:
        return 500, {"ok": False, "error": str(e)}


def _parse_multipart_form(body_bytes, content_type):
    m = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type or "", re.I)
    if not m:
        return {}, None, None
    boundary = (m.group(1) or m.group(2)).encode("latin-1")
    delim = b"--" + boundary
    parts = body_bytes.split(delim)
    fields = {}
    file_name = None
    file_bytes = None
    for part in parts[1:]:
        if part.startswith(b"--"):
            break
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        sep = part.find(b"\r\n\r\n")
        if sep < 0:
            continue
        hdr_raw = part[:sep].decode("utf-8", errors="replace")
        payload = part[sep + 4:]
        cd_m = re.search(r'Content-Disposition:[^\r\n]*name="([^"]+)"', hdr_raw, re.I)
        if not cd_m:
            continue
        field_name = cd_m.group(1)
        fn_m = re.search(r'filename="([^"]*)"', hdr_raw, re.I)
        if fn_m:
            file_name = fn_m.group(1)
            file_bytes = payload
        else:
            fields[field_name] = payload.decode("utf-8", errors="replace")
    return fields, file_name, file_bytes


# ---------- Feature 2: Tailscale / WireGuard Remote-Access Detection ----------

def detect_remote_access(port=None):
    p = port or _SERVER_PORT
    ts = {"installed": False, "active": False, "ip": "", "dns_name": "", "url": ""}
    wg = {"installed": False, "active": False, "interface": "", "ip": "", "url": ""}

    ts_bin = shutil.which("tailscale")
    if ts_bin:
        ts["installed"] = True
        rc, out, _ = _run_cmd([ts_bin, "status", "--json"], timeout=1.5)
        if rc == 0 and out.strip():
            try:
                j = json.loads(out)
                state = str(j.get("BackendState") or "")
                self_node = j.get("Self") or {}
                ips = self_node.get("TailscaleIPs") or []
                ip4 = next((ip for ip in ips if "." in str(ip)), str(ips[0]) if ips else "")
                dns = str(self_node.get("DNSName") or "").rstrip(".")
                if state == "Running" and (ip4 or dns):
                    ts["active"] = True
                    ts["ip"] = ip4
                    ts["dns_name"] = dns
                    host = dns or ip4
                    ts["url"] = f"http://{host}:{p}"
            except Exception:
                pass

    wg_bin = shutil.which("wg")
    wg_ifaces = []
    if wg_bin:
        wg["installed"] = True
        rc, out, _ = _run_cmd([wg_bin, "show", "interfaces"], timeout=1.2)
        if rc == 0 and out.strip():
            wg_ifaces = [x.strip() for x in out.strip().split() if re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", x.strip())]
    if not wg_ifaces and os.path.isdir("/sys/class/net"):
        try:
            wg_ifaces = [n for n in os.listdir("/sys/class/net") if n.startswith("wg") and re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", n)]
            if wg_ifaces:
                wg["installed"] = True
        except Exception:
            pass
    if wg_ifaces:
        iface = wg_ifaces[0]
        ip_bin = shutil.which("ip")
        wg_ip = ""
        if ip_bin:
            rc, out, _ = _run_cmd([ip_bin, "-4", "-o", "addr", "show", "dev", iface], timeout=1.0)
            if rc == 0:
                m = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)/", out)
                if m:
                    wg_ip = m.group(1)
        if wg_ip:
            wg["active"] = True
            wg["interface"] = iface
            wg["ip"] = wg_ip
            wg["url"] = f"http://{wg_ip}:{p}"

    net = get_network_info(p)
    lan_url = net.get("lan_url") or f"http://127.0.0.1:{p}"
    preferred = ts["url"] or wg["url"] or lan_url
    return {
        "ok": True,
        "tailscale": ts,
        "wireguard": wg,
        "lan_url": lan_url,
        "preferred_url": preferred,
        "bind_is_loopback": _is_loopback_bind(_SERVER_BIND),
    }


# ---------- Feature 3: 24h Telemetry History Ring Buffer ----------

class TelemetryHistory:
    def __init__(self, maxlen=1440, interval_s=60):
        self.maxlen = maxlen
        self.interval_s = interval_s
        self._lock = threading.Lock()
        self._buf = deque(maxlen=maxlen)

    def record(self, sample):
        with self._lock:
            self._buf.append(sample)

    def sample_now(self, dispatch_alerts=False):
        try:
            hw = detect_hardware()
            sm = system_metrics()
            th = read_thermal_and_power(hw.get("vendor"))
            ram_pct = None
            if sm.get("ram_total_gb") and sm["ram_total_gb"] > 0:
                ram_pct = round((sm.get("ram_used_gb", 0) / sm["ram_total_gb"]) * 100.0, 1)
            vram_pct = None
            if sm.get("vram_total_gb") and sm["vram_total_gb"] > 0:
                vram_pct = round((sm.get("vram_used_gb", 0) / sm["vram_total_gb"]) * 100.0, 1)
            sample = {
                "ts": int(time.time()),
                "gpu_temp": th.get("gpu_temp_c"),
                "cpu_temp": th.get("cpu_temp_c"),
                "power_w": th.get("gpu_power_w") if th.get("gpu_power_w") is not None else th.get("cpu_power_w"),
                "ram_pct": ram_pct,
                "vram_pct": vram_pct,
            }
            self.record(sample)
            if dispatch_alerts:
                evaluate_alerts(metrics=sm, thermal=th, dispatch_webhook=True)
            return sample
        except Exception:
            return None

    def get_samples(self, limit=1440):
        with self._lock:
            items = list(self._buf)
        if not items:
            s = self.sample_now(dispatch_alerts=False)
            if s:
                items = [s]
        lim = max(1, min(self.maxlen, int(limit or self.maxlen)))
        return items[-lim:]


TELEMETRY_HISTORY = TelemetryHistory(maxlen=1440, interval_s=60)


# ---------- Feature 4: Local Model & VRAM Compatibility Checker ----------

def estimate_model_vram_gb(size_bytes=0, name="", param_str="", quant_str=""):
    if size_bytes and size_bytes > 0:
        return round((float(size_bytes) / (1024 ** 3)) * 1.18 + 0.5, 2)
    src_txt = f"{param_str} {name}".lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", src_txt)
    if not m:
        m = re.search(r"[-_:](\d+(?:\.\d+)?)b(?:[-_.]|$)", src_txt)
    if not m:
        return None
    params_b = float(m.group(1))
    q = f"{quant_str} {name}".lower()
    if any(k in q for k in ("fp16", "f16", "bf16")):
        gb_per_b = 2.05
    elif any(k in q for k in ("q8", "int8", "8bit")):
        gb_per_b = 1.08
    elif any(k in q for k in ("q6",)):
        gb_per_b = 0.85
    elif any(k in q for k in ("q5",)):
        gb_per_b = 0.74
    elif any(k in q for k in ("q2", "q3", "iq2", "iq3")):
        gb_per_b = 0.48
    else:
        gb_per_b = 0.62
    return round(params_b * gb_per_b + 0.5, 2)


def classify_vram_fit(est_vram_gb, gpu_vram_gb):
    if est_vram_gb is None:
        return "unknown"
    if not gpu_vram_gb or gpu_vram_gb <= 0:
        return "cpu"
    if est_vram_gb <= gpu_vram_gb * 0.85:
        return "fits"
    if est_vram_gb <= gpu_vram_gb * 1.05:
        return "tight"
    return "too_large"


def discover_local_models():
    hw = detect_hardware()
    sm = system_metrics()
    gpu_vram_gb = float(hw.get("vram_total_gb") or hw.get("vram_gb") or sm.get("vram_total_gb") or 0)
    total_ram_gb = float(sm.get("ram_total_gb") or 0)
    models = []
    seen = set()

    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=0.8) as resp:
            if resp.status == 200:
                data = json.loads(resp.read(512 * 1024).decode("utf-8", errors="replace"))
                for item in (data.get("models") or [])[:100]:
                    mname = str(item.get("name") or item.get("model") or "").strip()
                    if not mname or ("ollama", mname) in seen:
                        continue
                    seen.add(("ollama", mname))
                    size_b = int(item.get("size") or 0)
                    det = item.get("details") or {}
                    pstr = str(det.get("parameter_size") or "")
                    qstr = str(det.get("quantization_level") or "")
                    est = estimate_model_vram_gb(size_b, mname, pstr, qstr)
                    models.append({
                        "name": mname,
                        "source": "ollama",
                        "size_gb": round(size_b / (1024 ** 3), 2) if size_b else None,
                        "params": pstr,
                        "quant": qstr,
                        "est_vram_gb": est,
                        "fit": classify_vram_fit(est, gpu_vram_gb),
                    })
    except Exception:
        pass

    with CFG_LOCK:
        svcs = list(CFG.get("services") or [])
        mdirs = list((CFG.get("models") or {}).get("model_dirs") or [])
    checked_ports = set()
    for s in svcs:
        if not s.get("enabled") or not s.get("is_llm"):
            continue
        port = s.get("port")
        if not port or port in checked_ports or port == 11434:
            continue
        checked_ports.add(port)
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{int(port)}/v1/models", method="GET")
            with urllib.request.urlopen(req, timeout=0.8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read(512 * 1024).decode("utf-8", errors="replace"))
                    for item in (data.get("data") or [])[:50]:
                        mid = str(item.get("id") or "").strip()
                        if not mid or ("openai", mid) in seen:
                            continue
                        seen.add(("openai", mid))
                        est = estimate_model_vram_gb(0, mid)
                        models.append({
                            "name": mid,
                            "source": s.get("name") or "openai-api",
                            "size_gb": None,
                            "params": "",
                            "quant": "",
                            "est_vram_gb": est,
                            "fit": classify_vram_fit(est, gpu_vram_gb),
                        })
        except Exception:
            pass

    for d in mdirs[:10]:
        if not os.path.isdir(d) or _is_forbidden_root(d):
            continue
        root_real = os.path.realpath(d)
        try:
            for dirpath, dirnames, filenames in os.walk(root_real):
                rel = os.path.relpath(dirpath, root_real)
                depth = 0 if rel == "." else rel.count(os.sep) + 1
                if depth >= 2:
                    dirnames[:] = []
                for fn in filenames:
                    if not fn.lower().endswith(".gguf"):
                        continue
                    fp = os.path.join(dirpath, fn)
                    rp = os.path.realpath(fp)
                    try:
                        if os.path.commonpath([root_real, rp]) != root_real:
                            continue
                        st = os.stat(rp)
                    except Exception:
                        continue
                    if ("gguf", fn) in seen:
                        continue
                    seen.add(("gguf", fn))
                    est = estimate_model_vram_gb(st.st_size, fn)
                    models.append({
                        "name": fn,
                        "source": "gguf",
                        "size_gb": round(st.st_size / (1024 ** 3), 2),
                        "params": "",
                        "quant": "",
                        "est_vram_gb": est,
                        "fit": classify_vram_fit(est, gpu_vram_gb),
                    })
                    if len(models) >= 150:
                        break
        except Exception:
            continue

    return {
        "ok": True,
        "gpu_name": hw.get("gpu") or hw.get("label") or "CPU",
        "gpu_vram_gb": round(gpu_vram_gb, 1),
        "total_ram_gb": round(total_ram_gb, 1),
        "models": models,
    }


# ---------- Feature 5: Threshold Alerts (GPU Temp & Disk Usage) ----------

ALERT_LAST_SENT = {}
ALERT_LOCK = threading.Lock()


def _is_safe_webhook_url(url):
    try:
        u = urllib.parse.urlparse(str(url or "").strip())
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        host = u.hostname.lower().strip(".")
        if host in ("metadata.google.internal", "metadata", "0.0.0.0"):
            return False
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
                return False
        except ValueError:
            pass
        return True
    except Exception:
        return False


def evaluate_alerts(metrics=None, thermal=None, dispatch_webhook=False):
    with CFG_LOCK:
        al_cfg = dict(CFG.get("alerts") or {})
    if not al_cfg.get("enabled", True):
        return []
    gpu_thresh = int(al_cfg.get("gpu_temp_c", 82) or 82)
    disk_thresh = int(al_cfg.get("disk_percent", 85) or 85)
    wh_url = str(al_cfg.get("webhook_url") or "").strip()
    cooldown_s = int(al_cfg.get("cooldown_s", 300) or 300)

    sm = metrics if metrics is not None else system_metrics()
    th = thermal if thermal is not None else read_thermal_and_power()
    now = int(time.time())
    alerts = []

    gpu_t = th.get("gpu_temp_c")
    if gpu_t is not None and float(gpu_t) >= gpu_thresh:
        sev = "critical" if float(gpu_t) >= gpu_thresh + 8 else "warning"
        alerts.append({
            "id": "gpu_temp",
            "kind": "gpu_temp",
            "severity": sev,
            "title": f"GPU Temperature High ({gpu_t} °C)",
            "detail": f"GPU temperature reached {gpu_t} °C (threshold: {gpu_thresh} °C).",
            "value": float(gpu_t),
            "threshold": gpu_thresh,
            "ts": now,
        })

    for d in (sm.get("disks") or []):
        pct = d.get("pct")
        if pct is not None and float(pct) >= disk_thresh:
            mount = str(d.get("mount") or d.get("label") or "/")
            sev = "critical" if float(pct) >= min(98, disk_thresh + 8) else "warning"
            alerts.append({
                "id": f"disk:{mount}",
                "kind": "disk",
                "severity": sev,
                "title": f"Disk Space High on {mount} ({pct}%)",
                "detail": f"Volume {mount} is {pct}% full (threshold: {disk_thresh}%).",
                "value": float(pct),
                "threshold": disk_thresh,
                "ts": now,
            })

    if dispatch_webhook and alerts and wh_url and _is_safe_webhook_url(wh_url):
        to_send = []
        with ALERT_LOCK:
            for a in alerts:
                last = ALERT_LAST_SENT.get(a["id"], 0)
                if now - last >= cooldown_s:
                    ALERT_LAST_SENT[a["id"]] = now
                    to_send.append(a)
        if to_send:
            try:
                summary = "; ".join(f"{a['title']}" for a in to_send)
                payload = json.dumps({"source": "kallubi-ai-hub", "alerts": to_send, "content": summary, "text": summary}).encode("utf-8")
                req = urllib.request.Request(wh_url, data=payload, headers={"Content-Type": "application/json", "User-Agent": f"Kallubi-AI-Hub/{APP_VERSION}"}, method="POST")
                with urllib.request.urlopen(req, timeout=3.0):
                    pass
                audit_log("system", "alert_webhook", "alerts", "ok", summary[:160])
            except Exception as e:
                audit_log("system", "alert_webhook", "alerts", "error", str(e)[:120])

    return alerts


# ---------- Feature 6: 1-Click Anonymized Diagnostic Report ----------


def _is_redactable_ipv6(token):
    """True for real IPv6 text. Clock times such as 12:00:07 or 13:07:45 are not IPv6."""
    tok = str(token or "").strip()
    if ":" not in tok:
        return False
    try:
        ipaddress.IPv6Address(tok)
    except ValueError:
        return False
    if "::" in tok:
        return True
    groups = tok.split(":")
    if len(groups) < 3 or any(g == "" for g in groups):
        return False
    if len(groups) >= 4:
        return True
    # Exactly 3 groups: require at least two groups that contain a hex letter or are 4 digits.
    strong = 0
    for g in groups:
        if re.search(r"[A-Fa-f]", g) or len(g) == 4:
            strong += 1
    return strong >= 2


def _redact_ipv6(text):
    pattern = re.compile(
        r"(?<![0-9A-Fa-f:.])"
        r"(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}"
        r"(?![0-9A-Fa-f:.])"
    )
    def repl(m):
        tok = m.group(0)
        return "[REDACTED_IP6]" if _is_redactable_ipv6(tok) else tok
    return pattern.sub(repl, text)


def _redact_text(text):
    s = str(text or "")
    home = os.path.expanduser("~")
    if home and len(home) > 2:
        s = s.replace(home, "<HOME>")
    s = re.sub(r"/(?:home|Users)/[A-Za-z0-9._-]+", "<HOME>", s)
    s = re.sub(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+", "<HOME>", s)
    try:
        user = getpass.getuser()
        if user and len(user) >= 3:
            s = re.sub(r"\b" + re.escape(user) + r"\b", "<USER>", s)
    except Exception:
        pass
    try:
        host = socket.gethostname()
        if host and len(host) >= 3:
            s = re.sub(r"\b" + re.escape(host) + r"\b", "<HOST>", s, flags=re.I)
    except Exception:
        pass
    s = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[REDACTED_IP]", s)
    s = _redact_ipv6(s)
    s = re.sub(r"(?i)(bearer\s+|token[=:]\s*|api[_-]?key[=:]\s*|secret[=:]\s*)([A-Za-z0-9._~+/=-]{8,})", r"\1[REDACTED_TOKEN]", s)
    s = re.sub(r"\b[0-9a-fA-F]{32,}\b", "[REDACTED_TOKEN]", s)
    s = re.sub(r"(?<![A-Za-z0-9_])/(?:[A-Za-z0-9._-]+/)+([A-Za-z0-9._-]+)", r"<PATH>/\1", s)
    return s



def _fmt_sensor(value, unit):
    if value is None or value == "":
        return "n/a"
    return f"{value} {unit}"


def _report_disk_lines(sm):
    """Disk rows for the diagnostic report from real telemetry."""
    sm = sm or {}
    lines = []
    seen = set()

    def add(mount, used, total, pct):
        m = str(mount or "").strip() or "/"
        if m in seen:
            return
        if total in (None, "") and used in (None, ""):
            return
        seen.add(m)
        u = "?" if used is None else used
        t = "?" if total is None else total
        p = "?" if pct is None else pct
        lines.append(f"- {m}: {u}/{t} GB ({p}%)")

    if isinstance(sm.get("disks"), list):
        for d in sm.get("disks") or []:
            if isinstance(d, dict):
                add(d.get("mount") or d.get("label"), d.get("used_gb"), d.get("total_gb"), d.get("pct"))
    if sm.get("disk_total_gb") not in (None, "", 0, 0.0):
        add(sm.get("disk_mount") or "/", sm.get("disk_used_gb"), sm.get("disk_total_gb"), sm.get("disk_pct"))
    if sm.get("data_disk_available"):
        add(sm.get("data_disk_mount") or "/data", sm.get("data_disk_used_gb"), sm.get("data_disk_total_gb"), sm.get("data_disk_pct"))
    extra_data = (os.environ.get("HUB_DATA_DISK") or "").strip()
    for extra in ([extra_data] if extra_data else []):
        try:
            if extra not in seen and os.path.isdir(extra) and os.path.ismount(extra):
                st = shutil.disk_usage(extra)
                if st.total > 0:
                    add(
                        extra,
                        round(st.used / (1024 ** 3), 1),
                        round(st.total / (1024 ** 3), 1),
                        round(st.used * 100.0 / st.total, 1),
                    )
        except Exception:
            pass
    if not lines:
        lines.append("- None detected")
    return lines


def build_anonymized_report():
    hw = detect_hardware()
    sm = system_metrics()
    th = read_thermal_and_power(hw.get("vendor"))
    alerts = evaluate_alerts(metrics=sm, thermal=th, dispatch_webhook=False)
    with CFG_LOCK:
        svcs = list(CFG.get("services") or [])
        sch = dict(CFG.get("schedule") or {})
        sec = dict(CFG.get("security") or {})

    svc_lines = []
    for s in svcs:
        st = probe_service_state(s) if s.get("enabled") else "disabled"
        svc_lines.append(f"- {s.get('id')} ({s.get('kind')}): **{st}**")
    if not svc_lines:
        svc_lines.append("- None configured")

    disk_lines = _report_disk_lines(sm)

    alert_lines = [f"- [{a['severity'].upper()}] {a['title']}" for a in alerts] or ["- None active"]

    audit_entries = read_audit_log(limit=15)
    audit_lines = []
    for e in audit_entries:
        tgt = os.path.basename(str(e.get("target") or ""))
        det = _redact_text(e.get("detail") or "")
        audit_lines.append(f"- {e.get('ts', '')} | {e.get('action', '')} | {tgt} | {e.get('result', '')} | {det}")
    if not audit_lines:
        audit_lines.append("- No recent audit entries")

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "# Kallubi AI Hub Diagnostic Report (Anonymized)",
        "",
        f"- **Hub Version:** v{APP_VERSION} (Universal)",
        f"- **Generated:** {now_iso}",
        f"- **OS / Arch:** {platform.system()} {platform.release()} ({platform.machine()})",
        f"- **Python:** {platform.python_version()}",
        f"- **Hardware:** {_redact_text(hw.get('label') or hw.get('gpu') or 'Unknown')} (Vendor: {hw.get('vendor', 'unknown')}, VRAM: {hw.get('vram_total_gb') or hw.get('vram_gb') or 0} GB)",
        f"- **RAM:** {sm.get('ram_used_gb', '?')} / {sm.get('ram_total_gb', '?')} GB",
        f"- **Thermals / Power:** GPU {_fmt_sensor(th.get('gpu_temp_c'), '°C')}, CPU {_fmt_sensor(th.get('cpu_temp_c'), '°C')}, Power {_fmt_sensor(th.get('gpu_power_w') if th.get('gpu_power_w') is not None else th.get('cpu_power_w'), 'W')}",
        f"- **Security Posture:** Auth=configured | Writes={'enabled' if sec.get('allow_writes') else 'disabled'} | Terminal={'enabled' if sec.get('terminal_enabled') else 'disabled'} | Night Schedule={'enabled' if sch.get('enabled') else 'disabled'}",
        "",
        "## Disks",
        *disk_lines,
        "",
        "## Services",
        *svc_lines,
        "",
        "## Active Alerts",
        *alert_lines,
        "",
        "## Recent Audit Events (Redacted)",
        *audit_lines,
        "",
    ]
    report_md = _redact_text("\n".join(lines))
    return {
        "ok": True,
        "generated_at": int(time.time()),
        "filename": "kallubi-ai-hub-diagnostic-report.md",
        "report": report_md,
    }


# ---------- Feature 7: Power-Saver / Night-Mode Schedule ----------

SCHEDULER_LOCK = threading.Lock()
SCHEDULER_STATE = {"in_quiet_window": False, "last_run": 0, "last_action": ""}


def _hhmm_to_min(hhmm):
    parts = str(hhmm or "00:00").split(":")
    return int(parts[0]) * 60 + int(parts[1])


def is_in_quiet_window(start_hhmm, end_hhmm, now_dt=None):
    dt = now_dt or datetime.datetime.now()
    cur = dt.hour * 60 + dt.minute
    s = _hhmm_to_min(start_hhmm)
    e = _hhmm_to_min(end_hhmm)
    if s == e:
        return False
    if s < e:
        return s <= cur < e
    return cur >= s or cur < e


def get_schedule_status():
    with CFG_LOCK:
        sch = dict(CFG.get("schedule") or {"enabled": False, "quiet_start": "23:00", "quiet_end": "07:00", "services": []})
        eligible = [
            {"id": s["id"], "name": s["name"], "kind": s["kind"]}
            for s in (CFG.get("services") or [])
            if s.get("kind") in ("systemd", "docker")
        ]
    in_q = bool(sch.get("enabled")) and is_in_quiet_window(sch.get("quiet_start", "23:00"), sch.get("quiet_end", "07:00"))
    with SCHEDULER_LOCK:
        st = dict(SCHEDULER_STATE)
    return {
        "ok": True,
        "schedule": sch,
        "eligible_services": eligible,
        "in_quiet_window": in_q,
        "last_run": st["last_run"],
        "last_action": st["last_action"],
    }


def update_schedule(payload, client_ip):
    global CFG
    if not isinstance(payload, dict):
        return 400, {"ok": False, "error": "Invalid schedule payload."}
    enabled = bool(payload.get("enabled", False))
    q_start = str(payload.get("quiet_start") or "23:00").strip()
    q_end = str(payload.get("quiet_end") or "07:00").strip()
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", q_start) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", q_end):
        return 400, {"ok": False, "error": "Times must be in HH:MM (24h) format."}
    req_svcs = payload.get("services") if isinstance(payload.get("services"), list) else []
    with CFG_LOCK:
        eligible_ids = {s["id"] for s in (CFG.get("services") or []) if s.get("kind") in ("systemd", "docker")}
    clean_svcs = []
    for sid in req_svcs:
        ss = str(sid or "").strip()
        if ss not in eligible_ids:
            audit_log(client_ip, "schedule_save", ss[:40], "denied", "Non-whitelisted service")
            return 400, {"ok": False, "error": f"Service '{ss}' is not a whitelisted controllable service."}
        if ss not in clean_svcs:
            clean_svcs.append(ss)

    with CFG_LOCK:
        new_cfg = json.loads(json.dumps(CFG))
        new_cfg["schedule"] = {
            "enabled": enabled,
            "quiet_start": q_start,
            "quiet_end": q_end,
            "services": clean_svcs,
        }
        saved = save_config(new_cfg)
        CFG = saved
    audit_log(client_ip, "schedule_save", "schedule", "ok", f"enabled={enabled} {q_start}-{q_end} svcs={len(clean_svcs)}")
    return 200, get_schedule_status()


def _scheduler_tick():
    with CFG_LOCK:
        sch = dict(CFG.get("schedule") or {})
        svcs_by_id = {s["id"]: s for s in (CFG.get("services") or [])}
    if not sch.get("enabled") or not sch.get("services"):
        with SCHEDULER_LOCK:
            SCHEDULER_STATE["in_quiet_window"] = False
        return
    now_in = is_in_quiet_window(sch.get("quiet_start", "23:00"), sch.get("quiet_end", "07:00"))
    with SCHEDULER_LOCK:
        prev_in = SCHEDULER_STATE["in_quiet_window"]
        if now_in == prev_in:
            return
        SCHEDULER_STATE["in_quiet_window"] = now_in
        SCHEDULER_STATE["last_run"] = int(time.time())
        SCHEDULER_STATE["last_action"] = "pause" if now_in else "resume"

    action = "stop" if now_in else "start"
    for sid in sch.get("services") or []:
        s = svcs_by_id.get(sid)
        if not s:
            continue
        if s.get("kind") == "systemd" and s.get("unit") and shutil.which("systemctl"):
            rc, _, _ = _run_cmd(["systemctl", action, s["unit"]], timeout=10.0)
            audit_log("scheduler", f"schedule_{action}", sid, "ok" if rc == 0 else "error", s["unit"])
        elif s.get("kind") == "docker" and s.get("container") and shutil.which("docker"):
            rc, _, _ = _run_cmd(["docker", action, s["container"]], timeout=10.0)
            audit_log("scheduler", f"schedule_{action}", sid, "ok" if rc == 0 else "error", s["container"])


_BG_STOP = threading.Event()


def _background_worker_loop():
    TELEMETRY_HISTORY.sample_now(dispatch_alerts=False)
    while not _BG_STOP.wait(60.0):
        try:
            TELEMETRY_HISTORY.sample_now(dispatch_alerts=True)
            _scheduler_tick()
        except Exception:
            pass

class HubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _client_ip(self):
        return (self.client_address[0] if self.client_address else "unknown")

    def _is_https(self):
        proto = (self.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
        return proto == "https"

    def _get_cookie(self, name):
        raw = self.headers.get("Cookie")
        if not raw:
            return ""
        c = SimpleCookie()
        try:
            c.load(raw)
        except Exception:
            return ""
        return c[name].value if name in c else ""

    def _current_session(self):
        tok = self._get_cookie(SESSION_COOKIE_NAME)
        return get_session(tok)

    def _validate_origin_host(self):
        host = (self.headers.get("Host") or "").strip().lower()
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True
        try:
            u = urllib.parse.urlparse(origin)
            origin_host = (u.netloc or "").strip().lower()
            if not origin_host:
                return False
            if origin_host == host:
                return True
            h_only, _, h_port = host.partition(":")
            o_only, _, o_port = origin_host.partition(":")
            if h_port == o_port and h_only in ("localhost", "127.0.0.1") and o_only in ("localhost", "127.0.0.1"):
                return True
            return False
        except Exception:
            return False

    def _send_security_headers(self, allow_same_origin_frame=False):
        for k, v in SECURITY_HEADERS_BASE:
            self.send_header(k, v)
        if allow_same_origin_frame:
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.send_header("Content-Security-Policy", CSP_DEFAULT.replace("frame-ancestors 'none'", "frame-ancestors 'self'"))
        else:
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", CSP_DEFAULT)

    def _send_bytes(self, code, data, ctype, cache="no-store", extra_headers=None, allow_same_origin_frame=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self._send_security_headers(allow_same_origin_frame=allow_same_origin_frame)
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, code, obj, extra_headers=None):
        self._send_bytes(
            code,
            json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            cache="no-store",
            extra_headers=extra_headers,
        )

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

    def _session_cookie_header(self, token, max_age):
        parts = [
            f"{SESSION_COOKIE_NAME}={token}",
            "Path=/",
            "HttpOnly",
            "SameSite=Strict",
            f"Max-Age={int(max_age)}",
        ]
        if self._is_https():
            parts.append("Secure")
        return ("Set-Cookie", "; ".join(parts))

    def _require_auth(self):
        sess = self._current_session()
        if not sess:
            self._send_json(401, {
                "ok": False,
                "error": "Authentication required.",
                "setup_required": not auth_is_configured(),
            })
            return None
        return sess

    def _require_auth_and_csrf(self):
        if not self._validate_origin_host():
            audit_log(self._client_ip(), "origin_check", self.path, "denied", self.headers.get("Origin", ""))
            self._send_json(403, {"ok": False, "error": "Origin validation failed."})
            return None
        sess = self._require_auth()
        if not sess:
            return None
        csrf_hdr = (self.headers.get("X-CSRF-Token") or "").strip()
        if not csrf_hdr or not hmac.compare_digest(csrf_hdr, sess["csrf"]):
            audit_log(self._client_ip(), "csrf_check", self.path, "denied", "Missing or invalid CSRF token")
            self._send_json(403, {"ok": False, "error": "Invalid or missing CSRF token."})
            return None
        return sess

    def _proxy_terminal(self):
        sess = self._require_auth()
        if not sess:
            return
        tport = TERMINAL_MGR.get_port()
        if not tport:
            self._send_bytes(503, b"Opt-in terminal is disabled or not running.", "text/plain; charset=utf-8", allow_same_origin_frame=True)
            return
        TERMINAL_MGR.touch()
        sub_path = self.path[len("/terminal"):] or "/"
        if not sub_path.startswith("/"):
            sub_path = "/" + sub_path

        upgrade = (self.headers.get("Upgrade") or "").strip().lower()
        if upgrade == "websocket":
            try:
                upstream = socket.create_connection(("127.0.0.1", tport), timeout=5.0)
            except Exception:
                self._send_bytes(502, b"Terminal backend unavailable.", "text/plain; charset=utf-8")
                return
            try:
                req_lines = [f"{self.command} {sub_path} HTTP/1.1"]
                for k, v in self.headers.items():
                    kl = k.lower()
                    if kl == "host":
                        req_lines.append(f"Host: 127.0.0.1:{tport}")
                    elif kl == "origin":
                        req_lines.append(f"Origin: http://127.0.0.1:{tport}")
                    elif kl != "cookie":
                        req_lines.append(f"{k}: {v}")
                raw_req = ("\r\n".join(req_lines) + "\r\n\r\n").encode("latin-1", errors="ignore")
                upstream.sendall(raw_req)
                client_sock = self.connection
                client_sock.setblocking(False)
                upstream.setblocking(False)
                while True:
                    rlist, _, _ = select.select([client_sock, upstream], [], [], 30.0)
                    if not rlist:
                        if not TERMINAL_MGR.is_running():
                            break
                        continue
                    for s in rlist:
                        try:
                            chunk = s.recv(16384)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            return
                        TERMINAL_MGR.touch()
                        target = upstream if s is client_sock else client_sock
                        target.sendall(chunk)
            except Exception:
                pass
            finally:
                try:
                    upstream.close()
                except Exception:
                    pass
                self.close_connection = True
            return

        conn = http.client.HTTPConnection("127.0.0.1", tport, timeout=5.0)
        try:
            fwd_headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "cookie", "connection")}
            conn.request("GET", sub_path, headers=fwd_headers)
            resp = conn.getresponse()
            body = resp.read()
            ctype = resp.getheader("Content-Type") or "application/octet-stream"
            self._send_bytes(resp.status, body, ctype, cache="no-store", allow_same_origin_frame=True)
        except Exception:
            self._send_bytes(502, b"Terminal backend unavailable.", "text/plain; charset=utf-8", allow_same_origin_frame=True)
        finally:
            conn.close()

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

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
                "description": "Universal local cockpit for AI tools and workstation management",
                "start_url": "/",
                "scope": "/",
                "display": "standalone",
                "theme_color": "#09090D",
                "background_color": "#09090D",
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
            sw_data = SW_JS.encode("utf-8")
            if os.path.exists(sw_fp):
                with open(sw_fp, "rb") as _swf:
                    sw_data = _swf.read()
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

        if path == "/api/health":
            sess = self._current_session()
            self._send_json(200, {
                "ok": True,
                "version": APP_VERSION,
                "auth_required": True,
                "setup_required": not auth_is_configured(),
                "authenticated": bool(sess),
            })
            return

        if path == "/api/auth/status":
            sess = self._current_session()
            self._send_json(200, {
                "version": APP_VERSION,
                "auth_required": True,
                "setup_required": not auth_is_configured(),
                "authenticated": bool(sess),
                "csrf_token": sess["csrf"] if sess else None,
                "bind_is_lan": not _is_loopback_bind(_SERVER_BIND),
            })
            return

        if path == "/terminal" or path.startswith("/terminal/"):
            self._proxy_terminal()
            return

        if path.startswith("/api/"):
            sess = self._require_auth()
            if not sess:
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

            if path == "/api/files":
                root_param = (qs.get("root") or [""])[0].strip()
                rel_param = (qs.get("path") or [""])[0]
                if root_param == "":
                    with CFG_LOCK:
                        allow_w = bool((CFG.get("security") or {}).get("allow_writes", False))
                        max_mb = int((CFG.get("security") or {}).get("max_upload_mb", 25) or 25)
                    self._send_json(200, {"ok": True, "roots": _get_allowed_dirs(), "allow_writes": allow_w, "max_upload_mb": max_mb})
                    return
                data, err = list_safe_directory(root_param, rel_param)
                if err:
                    code = 403 if ("denied" in err.lower() or "blocked" in err.lower() or "traversal" in err.lower() or "whitelisted" in err.lower() or "outside" in err.lower()) else 400
                    audit_log(self._client_ip(), "file_list", f"root={root_param}:{rel_param}", "denied" if code == 403 else "error", err)
                    self._send_json(code, {"ok": False, "error": err})
                    return
                self._send_json(200, {"ok": True, **data})
                return

            if path == "/api/files/content":
                root_param = (qs.get("root") or [""])[0].strip()
                rel_param = (qs.get("path") or [""])[0]
                data, err = read_safe_file_preview(root_param, rel_param)
                if err:
                    code = 403 if ("denied" in err.lower() or "blocked" in err.lower() or "traversal" in err.lower() or "whitelisted" in err.lower() or "outside" in err.lower()) else 404
                    audit_log(self._client_ip(), "file_read", f"root={root_param}:{rel_param}", "denied" if code == 403 else "error", err)
                    self._send_json(code, {"ok": False, "error": err})
                    return
                self._send_json(200, {"ok": True, **data})
                return

            if path == "/api/files/download":
                root_param = (qs.get("root") or [""])[0].strip()
                rel_param = (qs.get("path") or [""])[0]
                _, target_real, err = _resolve_safe_file_path(root_param, rel_param)
                if err:
                    audit_log(self._client_ip(), "file_download", f"root={root_param}:{rel_param}", "denied", err)
                    self._send_json(403, {"ok": False, "error": err})
                    return
                if not os.path.isfile(target_real):
                    self._send_json(404, {"ok": False, "error": "File not found."})
                    return
                if os.path.getsize(target_real) > FILE_DOWNLOAD_MAX_BYTES:
                    self._send_json(413, {"ok": False, "error": "File exceeds 20 MB download limit."})
                    return
                fname = re.sub(r'[^A-Za-z0-9._-]', '_', os.path.basename(target_real))
                ctype = mimetypes.guess_type(target_real)[0] or "application/octet-stream"
                with open(target_real, "rb") as f:
                    data = f.read()
                audit_log(self._client_ip(), "file_download", rel_param, "ok", f"{len(data)} bytes")
                self._send_bytes(200, data, ctype, cache="no-store", extra_headers=[("Content-Disposition", f'attachment; filename="{fname}"')])
                return

            if path == "/api/logs":
                src_param = (qs.get("source") or [""])[0].strip()
                lines_param = (qs.get("lines") or ["100"])[0]
                if not src_param:
                    self._send_json(200, {"ok": True, "sources": list_whitelisted_log_sources()})
                    return
                data, err = read_whitelisted_logs(src_param, lines=lines_param)
                if err:
                    audit_log(self._client_ip(), "logs_read", src_param, "denied", err)
                    self._send_json(403, {"ok": False, "error": err})
                    return
                self._send_json(200, {"ok": True, **data})
                return

            if path == "/api/actions":
                self._send_json(200, {"ok": True, **list_quick_actions()})
                return

            if path == "/api/audit":
                limit_param = (qs.get("limit") or ["100"])[0]
                self._send_json(200, {"ok": True, "entries": read_audit_log(limit=limit_param)})
                return

            if path == "/api/terminal/status":
                self._send_json(200, {"ok": True, **TERMINAL_MGR.status()})
                return
            if path == "/api/remote-access":
                try:
                    payload = detect_remote_access(_SERVER_PORT)
                    if not isinstance(payload, dict):
                        raise RuntimeError("invalid remote-access payload")
                    self._send_json(200, payload)
                except Exception:
                    self._send_json(200, {
                        "ok": False,
                        "error": "Remote access detection failed.",
                        "tailscale": {"installed": False, "active": False, "ip": "", "dns_name": "", "url": ""},
                        "wireguard": {"installed": False, "active": False, "interface": "", "ip": "", "url": ""},
                        "lan_url": "",
                        "preferred_url": "",
                    })
                return
            if path == "/api/telemetry/history":
                pts = int((qs.get("points") or ["1440"])[0] or 1440)
                samples = TELEMETRY_HISTORY.get_samples(limit=pts)
                self._send_json(200, {"ok": True, "interval_s": TELEMETRY_HISTORY.interval_s, "max_samples": TELEMETRY_HISTORY.maxlen, "count": len(samples), "samples": samples})
                return
            if path == "/api/models":
                self._send_json(200, discover_local_models())
                return
            if path == "/api/alerts":
                with CFG_LOCK:
                    al_cfg = dict(CFG.get("alerts") or {})
                self._send_json(200, {
                    "ok": True,
                    "enabled": bool(al_cfg.get("enabled", True)),
                    "thresholds": {"gpu_temp_c": al_cfg.get("gpu_temp_c", 82), "disk_percent": al_cfg.get("disk_percent", 85)},
                    "alerts": evaluate_alerts(dispatch_webhook=False),
                })
                return
            if path == "/api/report":
                rep = build_anonymized_report()
                if (qs.get("download") or ["0"])[0] in ("1", "true", "yes"):
                    self._send_bytes(
                        200,
                        rep["report"].encode("utf-8"),
                        "text/markdown; charset=utf-8",
                        extra_headers=[("Content-Disposition", f'attachment; filename="{rep["filename"]}"')],
                    )
                    return
                self._send_json(200, rep)
                return
            if path == "/api/b60/dashboard":
                if b60_dashboard is None:
                    self._send_json(503, {"ok": False, "error": "b60_dashboard_unavailable"})
                    return
                dash = b60_dashboard.build_b60_dashboard(
                    detect_hardware, system_metrics, read_thermal_and_power, hub_bind=_SERVER_BIND)
                try:
                    with CFG_LOCK:
                        pi = int(CFG.get("poll_interval_s", 10) or 10)
                except Exception:
                    pi = 10
                dash["poll_interval_s"] = max(3, min(60, pi))
                try:
                    with CFG_LOCK:
                        dash["proxy_port_map"] = dict(CFG.get("proxy_port_map") or {})
                        dash["host_override"] = str(CFG.get("host_override") or "")
                except Exception:
                    dash["proxy_port_map"] = {}
                    dash["host_override"] = ""
                self._send_json(200, dash)
                return

            if path == "/api/schedule":
                self._send_json(200, get_schedule_status())
                return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        global CFG
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        client_ip = self._client_ip()

        if path == "/api/files/upload":
            sess = self._require_auth_and_csrf()
            if not sess:
                return
            try:
                clen = int(self.headers.get("Content-Length", "0"))
            except Exception:
                clen = 0
            cap = _max_upload_bytes()
            if clen <= 0:
                self._send_json(400, {"ok": False, "error": "Empty upload body."})
                return
            if clen > cap + 65536:
                audit_log(client_ip, "file_upload", "upload", "denied", f"Content-Length {clen} > cap {cap}")
                self._send_json(413, {"ok": False, "error": f"Upload exceeds maximum size ({cap // (1024*1024)} MB)."})
                return
            raw_body = self.rfile.read(clen)
            ctype = self.headers.get("Content-Type") or ""
            if "multipart/form-data" in ctype.lower():
                fields, fname, fbytes = _parse_multipart_form(raw_body, ctype)
                if fbytes is None or not fname:
                    self._send_json(400, {"ok": False, "error": "Missing file field in multipart upload."})
                    return
                root_id = fields.get("root", (qs.get("root") or ["0"])[0])
                rel_dir = fields.get("path", (qs.get("path") or [""])[0])
                code, payload = save_uploaded_file(root_id, rel_dir, fname, fbytes, client_ip)
                self._send_json(code, payload)
                return
            if "application/json" in ctype.lower():
                try:
                    j = json.loads(raw_body.decode("utf-8"))
                except Exception:
                    self._send_json(400, {"ok": False, "error": "Invalid JSON upload."})
                    return
                import base64
                fname = j.get("filename") or ""
                if "content_base64" in j:
                    try:
                        fbytes = base64.b64decode(str(j["content_base64"]))
                    except Exception:
                        self._send_json(400, {"ok": False, "error": "Invalid base64 data."})
                        return
                else:
                    fbytes = str(j.get("content") or "").encode("utf-8")
                code, payload = save_uploaded_file(j.get("root", 0), j.get("path", ""), fname, fbytes, client_ip)
                self._send_json(code, payload)
                return
            fname = (qs.get("filename") or [""])[0]
            root_id = (qs.get("root") or ["0"])[0]
            rel_dir = (qs.get("path") or [""])[0]
            code, payload = save_uploaded_file(root_id, rel_dir, fname, raw_body, client_ip)
            self._send_json(code, payload)
            return

        body = self._read_json()

        if path == "/api/auth/setup":
            if not self._validate_origin_host():
                self._send_json(403, {"ok": False, "error": "Origin validation failed."})
                return
            if auth_is_configured():
                self._send_json(409, {"ok": False, "error": "Hub password is already configured."})
                return
            pw = str(body.get("password") or "")
            try:
                set_hub_password(pw)
            except ValueError as e:
                self._send_json(400, {"ok": False, "error": str(e)})
                return
            token, csrf, ttl = create_session(client_ip)
            audit_log(client_ip, "auth_setup", "hub-auth", "ok", "Initial password configured")
            self._send_json(200, {"ok": True, "csrf_token": csrf}, extra_headers=[self._session_cookie_header(token, ttl)])
            return

        if path == "/api/auth/login":
            if not self._validate_origin_host():
                self._send_json(403, {"ok": False, "error": "Origin validation failed."})
                return
            if not auth_is_configured():
                self._send_json(400, {"ok": False, "error": "Initial password setup required.", "setup_required": True})
                return
            allowed, retry_after = check_login_rate_limit(client_ip)
            if not allowed:
                audit_log(client_ip, "auth_login", "hub-auth", "denied", f"Rate limited ({retry_after}s)")
                self._send_json(
                    429,
                    {"ok": False, "error": "Too many failed login attempts.", "retry_after_s": retry_after},
                    extra_headers=[("Retry-After", str(retry_after))],
                )
                return
            pw = str(body.get("password") or "")
            if not verify_hub_password(pw):
                record_login_failure(client_ip)
                allowed_after, retry_after2 = check_login_rate_limit(client_ip)
                audit_log(client_ip, "auth_login", "hub-auth", "denied", "Invalid password")
                if not allowed_after:
                    self._send_json(
                        429,
                        {"ok": False, "error": "Too many failed login attempts.", "retry_after_s": retry_after2},
                        extra_headers=[("Retry-After", str(retry_after2))],
                    )
                    return
                self._send_json(401, {"ok": False, "error": "Invalid password."})
                return
            clear_login_failures(client_ip)
            token, csrf, ttl = create_session(client_ip)
            audit_log(client_ip, "auth_login", "hub-auth", "ok", "Session created")
            self._send_json(200, {"ok": True, "csrf_token": csrf}, extra_headers=[self._session_cookie_header(token, ttl)])
            return

        sess = self._require_auth_and_csrf()
        if not sess:
            return

        if path == "/api/auth/logout":
            tok = self._get_cookie(SESSION_COOKIE_NAME)
            delete_session(tok)
            audit_log(client_ip, "auth_logout", "hub-auth", "ok", "Session cleared")
            self._send_json(200, {"ok": True}, extra_headers=[self._session_cookie_header("", 0)])
            return

        if path == "/api/auth/password":
            cur_pw = str(body.get("current_password") or "")
            new_pw = str(body.get("new_password") or "")
            if not verify_hub_password(cur_pw):
                audit_log(client_ip, "auth_password_change", "hub-auth", "denied", "Current password mismatch")
                self._send_json(401, {"ok": False, "error": "Current password is incorrect."})
                return
            try:
                set_hub_password(new_pw)
            except ValueError as e:
                self._send_json(400, {"ok": False, "error": str(e)})
                return
            audit_log(client_ip, "auth_password_change", "hub-auth", "ok", "Password updated")
            self._send_json(200, {"ok": True})
            return

        if path == "/api/config":
            try:
                incoming = body.get("config") if isinstance(body.get("config"), dict) else body
                saved = save_config(incoming)
                with CFG_LOCK:
                    CFG = saved
                audit_log(client_ip, "config_save", os.path.basename(CONFIG_PATH), "ok", "Config updated")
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
                audit_log(client_ip, "discover_apply", f"merge={merge}", "ok", f"{len(saved.get('services', []))} services")
                self._send_json(200, {"ok": True, "config": saved})
            except Exception as e:
                self._send_json(400, {"ok": False, "error": str(e)})
            return

        if path in ("/api/profile/switch", "/api/mode"):
            pid = str(body.get("id") or body.get("mode") or "").strip()
            if not pid:
                self._send_json(400, {"ok": False, "error": "Profile ID missing."})
                return
            ok, err, out = switch_profile(pid)
            audit_log(client_ip, "profile_switch", pid, "ok" if ok else "error", (err or out or "")[:180])
            self._send_json(200 if ok else 500, {"ok": ok, "active_profile_id": pid if ok else None, "error": err, "output": out})
            return

        if path in ("/api/webhook/send", "/api/notify"):
            ok, code, detail = send_webhook_message(
                body.get("title"),
                body.get("message") or body.get("text"),
                body.get("event") or "manual",
            )
            audit_log(client_ip, "webhook_send", str(body.get("event") or "manual"), "ok" if ok else "error", str(detail)[:180])
            self._send_json(200 if ok else code, {"ok": ok, "detail": detail})
            return

        if path == "/api/actions/run":
            code, payload = execute_quick_action(body.get("action"), body.get("target"), client_ip)
            self._send_json(code, payload)
            return

        if path == "/api/terminal/start":
            ok, err, st = TERMINAL_MGR.start(client_ip=client_ip)
            self._send_json(200 if ok else 400, {"ok": ok, "error": err, **st})
            return

        if path == "/api/terminal/stop":
            st = TERMINAL_MGR.stop(client_ip=client_ip, reason="manual")
            self._send_json(200, {"ok": True, **st})
            return

        if path == "/api/files/save":
            code, payload = save_edited_file(body.get("root", 0), body.get("path", ""), body.get("content", ""), client_ip)
            self._send_json(code, payload)
            return

        if path == "/api/b60/mode":
            sess = self._require_auth_and_csrf()
            if not sess:
                return
            if not self._validate_origin_host():
                self._send_json(403, {"ok": False, "error": "Origin validation failed."})
                return
            if b60_dashboard is None:
                self._send_json(503, {"ok": False, "error": "b60_dashboard_unavailable"})
                return
            mode = body.get("mode") if isinstance(body, dict) else None
            if not isinstance(mode, str) or mode not in b60_dashboard.ALLOWED_MODES:
                audit_log(client_ip, "b60_mode", str(mode)[:20], "denied", "invalid mode")
                self._send_json(400, {"ok": False, "error": "invalid_mode", "allowed": ["llm", "comfy"]})
                return
            code, payload = b60_dashboard.switch_gpu_mode(mode)
            audit_log(client_ip, "b60_mode", mode, "ok" if payload.get("ok") else "error", str(payload.get("error") or "")[:120])
            self._send_json(code, payload)
            return

        if path == "/api/schedule":
            code, payload = update_schedule(body, client_ip)
            self._send_json(code, payload)
            return

        self._send_json(404, {"error": "Not found"})

    def do_PUT(self):
        sess = self._require_auth_and_csrf()
        if not sess:
            return
        self._send_json(405, {"ok": False, "error": "Method not allowed."})

    def do_DELETE(self):
        sess = self._require_auth_and_csrf()
        if not sess:
            return
        self._send_json(405, {"ok": False, "error": "Method not allowed."})


def main():
    parser = argparse.ArgumentParser(description=f"Kallubi AI Hub v{APP_VERSION} (Universal)")
    parser.add_argument("--host", dest="host", default="", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", dest="port", type=int, default=0, help="Listen port (default: 3090)")
    parser.add_argument("--set-password", action="store_true", help="Interactively set or reset the Hub password and exit")
    args, _ = parser.parse_known_args()

    if args.set_password:
        pw1 = getpass.getpass("New Hub password (min 8 chars): ")
        pw2 = getpass.getpass("Confirm Hub password: ")
        if pw1 != pw2:
            print("Passwords do not match.", file=sys.stderr)
            sys.exit(1)
        try:
            set_hub_password(pw1)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        print(f"Hub password saved securely to {AUTH_PATH} (chmod 600).")
        return

    port = args.port or int(os.environ.get("HUB_PORT", CFG.get("port", 3090)))
    bind = args.host or os.environ.get("HUB_BIND", CFG.get("bind", "127.0.0.1"))
    global _SERVER_PORT, _SERVER_BIND
    _SERVER_PORT = port
    _SERVER_BIND = bind
    bg_thread = threading.Thread(target=_background_worker_loop, daemon=True, name="kallubi-bg")
    bg_thread.start()
    srv = ThreadingHTTPServer((bind, port), HubHandler)
    lan_note = f"  |  LAN: {get_network_info(port)['lan_url']}" if not _is_loopback_bind(bind) else "  |  Local-only (safe default)"
    print(f"Kallubi AI Hub v{APP_VERSION} (Universal) listening on http://{bind}:{port}{lan_note}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        _BG_STOP.set()
        TERMINAL_MGR.stop(client_ip="system", reason="shutdown")
        srv.server_close()


if __name__ == "__main__":
    main()
