# Architecture

## Overview
```
Browser (PWA: index.html, app.js, i18n.js, CSS)
   │  fetch /api/*  (poll /api/status every 10 s)
   ▼
hub_server.py  (ThreadingHTTPServer, Python stdlib)
   ├─ discovery: TCP/HTTP probes, systemctl, docker ps
   ├─ telemetry: /proc, hwmon, thermal zones, energy counters, vendor CLIs
   ├─ profiles: script command or service start/stop
   └─ hub-config.json (local, sanitized on load/save)
```

## Backend routes
| Method | Path | Purpose |
|---|---|---|
| GET | `/`, static files | UI and assets from `static/` |
| GET | `/manifest.json` | PWA manifest (generated, `display: standalone`) |
| GET | `/sw.js` | Service worker |
| GET | `/api/status` | Service states, active model/profile, telemetry |
| GET | `/api/config` | Current configuration (no secrets) |
| POST | `/api/config` | Save configuration (sanitized) |
| GET | `/api/discover` | Run a system scan |
| POST | `/api/discover/apply` | Merge scan results into the config |
| GET | `/api/diagnostics` | Interface checks with plain-language tips |
| POST | `/api/profile/switch`, `/api/mode` | Switch work mode / GPU profile |
| POST | `/api/webhook/send`, `/api/notify` | Send an optional webhook message |

## Telemetry
`system_metrics()` reads RAM, disk and CPU; `detect_hardware()` identifies the GPU via `nvidia-smi`, `rocm-smi`, `xpu-smi`/`lspci`/DRM or `sysctl`. `read_thermal_and_power()` reads CPU/GPU temperatures from hwmon and thermal zones and derives watts from microjoule energy counters using the delta between two samples (non-blocking; values outside 0–2000 W are discarded). Missing sensors simply show no value.

## Work modes / GPU switcher
Profiles live in `hub-config.json`. `switch_profile()` either runs the profile's script (must be an executable absolute path; tried with `sudo -n`, then directly) or stops/starts the services assigned to the profile. `detect_active_profile()` derives the active mode from service states. The switcher is hidden unless `show_mode_switcher` is enabled.

## Services
Each service has a `kind` (`url`, `systemd`, `docker`), port, optional URL override and health path. Discovery fingerprints known tools by port and HTTP response. `proxy_port_map` maps internal ports to the ports used in links when the hub sits behind a proxy.

## i18n
`static/i18n.js` contains language packs for de, en, es, fr, it, pt, nl, pl, tr, ja. Language and theme are stored in the browser's `localStorage`.

## Offline-first assets
All assets (CSS, JS, icons, logo) are served locally from `static/` – no CDN or external fonts. CSS/JS are sent with `no-cache`, images with a one-day cache.
