# Kallubi AI Hub v1.3.0 (Universal)

A fast, secure, zero-dependency local AI & workstation cockpit for **Linux, Windows, and macOS** — plus instant **Phone & Tablet PWA** access via local QR code.

- **100% Local & Private:** No cloud, no account, no external CDN, no telemetry sent outside your machine.
- **Zero Dependencies:** Pure Python 3.9+ standard library only (`hub_server.py`). No `pip install`, no Node.js, no build step.
- **Built-In Security Layer (New in v1.1.0):** Mandatory first-run password setup with PBKDF2-HMAC-SHA256 (`hub-auth.json`, `chmod 600`), `HttpOnly; SameSite=Strict` sessions, CSRF token protection, per-IP brute-force rate limiting (HTTP 429), strict `Origin`/`Host` checks, and hardened security headers (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`).
- **Safe Default Binding:** Listens on `127.0.0.1:3090` by default — nothing is exposed on your network unless you explicitly enable LAN or VPN binding.
- **Read-Only File & Log Viewer:** Browse explicitly whitelisted folders and view inline previews/downloads directly in the app. Sensitive paths (`.env`, `*.key`, `*.pem`, `.ssh`, `.git`, `hub-auth.json`) and symlink/path traversals are always blocked. Inspect whitelisted systemd/Docker/audit logs inline without terminal commands.
- **1-Click Quick Actions & Audit Log:** Strictly whitelisted actions (Refresh Hardware, System Check, Service Status, View Logs, Restart Whitelisted Service) — every action is logged in `hub-audit.log`.
- **Opt-In Web Terminal (`ttyd`):** Disabled by default. When `ttyd` is optionally installed on your system and you explicitly enable it after login, it binds strictly to `127.0.0.1` with single-client mode, idle timeout, and authenticated Hub proxying.
- **Universal Hardware & Service Discovery:** Automatically detects NVIDIA, AMD, Intel Arc, and Apple Silicon (M1–M4 Unified Memory) as well as Ollama, LM Studio, MLX Server, llama.cpp, vLLM, Open WebUI, ComfyUI, n8n, and Docker containers.
- **10 Languages & Phone/Tablet PWA:** DE, EN, ES, FR, IT, PT, NL, PL, TR, JA.
- **Open Source:** Licensed under **Apache-2.0**.

## What's New in v1.3.0

- **One Cockpit Start Page:** The system overview and the hardware dashboard now share a single start page with the 24-hour history, AI services, local models and the security status side by side. On an Intel Arc Pro B60 it is labelled "B60 Cockpit"; on other machines it is simply "Cockpit".
- **Live Telemetry at Your Own Pace:** The Live badge and the dashboard refresh follow the configured polling interval (`poll_interval_s`), and the chosen interval stays in place after a reload.
- **Intel Xe VRAM and GPU Usage on Linux:** Reads live VRAM usage and GPU utilisation for Intel Arc GPUs from the Linux `xe` driver, so the cockpit shows the real memory in use (for example 18.2 / 24.0 GB on an Arc Pro B60).
- **Reliable Remote-Access Card:** Tailscale and WireGuard detection works again, and the remote-access card shows a clear message instead of an empty QR code if detection fails.
- **Service Links Behind a Reverse Proxy:** "Open" links on the cockpit respect `host_override` and `proxy_port_map`, so services open on the address and port your proxy actually serves.
- **Clearer Diagnostic Report:** Clock times stay readable, only real IPv6 addresses are redacted, missing sensors show `n/a`, and the disk section lists the drives reported by the system.
- **Separate Data Drive:** The storage card shows an optional data drive (`/data` by default, or the path set in `HUB_DATA_DISK`) next to the system drive.
- **Flagship Dark & Light Design:** Obsidian and gold in dark mode, warm porcelain and champagne gold in light mode, with the official Kallubi mark.
- **Windows, macOS and Linux:** One package for all three desktop systems, plus phone and tablet access as a PWA.

## What's New in v1.2.0

- **Private Mobile AirDrop & Safe Mini-Editor (Opt-In):** Upload files up to 25 MB from your phone or desktop (`POST /api/files/upload`) and edit small text/config files inline up to 256 KB (`POST /api/files/save`). Strictly disabled by default (`security.allow_writes: false`), limited to `security.writable_dirs`, and protected by CSRF tokens, atomic writes, path/symlink checks, and a sensitive-file/executable denylist.
- **Tailscale / WireGuard Remote-Access Card + 1-Click QR Code:** Passively detects active Tailscale or WireGuard tunnels (`GET /api/remote-access`) and renders a local zero-CDN SVG QR code so you can scan once from your phone without open router ports.
- **24h GPU & System Telemetry History Chart:** Background sampler keeps a 24-hour ring buffer (1,440 samples at 60 s resolution, `GET /api/telemetry/history`) and renders an inline responsive SVG chart for GPU/CPU temperature, power draw, RAM %, and VRAM %.
- **Local Model & VRAM Compatibility Checker:** Discovers local models from Ollama, configured OpenAI-compatible endpoints, and optional GGUF folders (`GET /api/models`), estimates VRAM requirements, and displays inline badges (`Fits GPU`, `Tight / Partial`, or `CPU / Too Large`). Reads dedicated VRAM for NVIDIA, AMD and Intel Arc GPUs (including the Linux `xe` / `i915` drivers) so large local models are classified against the real GPU memory.
- **Threshold Alerts (GPU Temp & Disk Usage):** Live warning banner in the Cockpit (`GET /api/alerts`) whenever GPU temperature or disk usage exceeds configurable thresholds, with optional SSRF-validated, cooldown-protected webhook notifications.
- **1-Click Anonymized Diagnostic Report:** Generates a human-readable Markdown diagnostic snapshot inline (`GET /api/report`, copy or download `.md`) that automatically redacts IPv4/IPv6 addresses, usernames, hostnames, home paths, and tokens.
- **Power-Saver / Night-Mode Schedule (Opt-In):** Disabled by default (`schedule.enabled: false`). Automatically pauses and resumes strictly whitelisted `systemd` or Docker services during configurable quiet hours (`GET/POST /api/schedule`).

## 1-Click Quick Start

1. Install **Python 3.9+** (usually pre-installed on Linux/macOS; on Windows from python.org).
2. Run the starter for your operating system:
   - **Windows:** Double-click `start-windows.bat`
   - **macOS:** Double-click `start-macos.command`
   - **Linux:** Run `./start-linux.sh`
3. Your browser opens automatically at `http://127.0.0.1:3090`.
4. On first launch, choose your Hub password (minimum 8 characters) right in the browser — or set/reset it via CLI:
   ```bash
   python3 hub_server.py --set-password
   ```

## LAN & Safe Remote Access (Zero Open Router Ports)

To reach the Hub from your phone or tablet on the same Wi-Fi, start it with an explicit bind address:

```bash
python3 hub_server.py --host 0.0.0.0 --port 3090
```
Then open `http://YOUR-PC-IP:3090` (or scan the QR code inside the Hub). Authentication is always enforced.

For safe access on the go, **do not open router ports**. Use a private VPN tunnel instead:
1. Install **Tailscale** or **WireGuard** on your PC and on your phone/tablet.
2. Start the Hub bound to your VPN interface or `0.0.0.0`:
   ```bash
   HUB_BIND=0.0.0.0 HUB_PORT=3090 python3 hub_server.py
   ```
3. Open `http://YOUR-PC-IP:3090` over your private VPN tunnel.

## Optional Web Terminal (`ttyd`)

The built-in Terminal tab is **disabled by default** and requires no extra install if you do not need it. If you want an opt-in shell inside the authenticated Hub:
- **Linux (Debian/Ubuntu):** `sudo apt install ttyd`
- **macOS (Homebrew):** `brew install ttyd`

## License

Apache License 2.0 — see [LICENSE](LICENSE).
