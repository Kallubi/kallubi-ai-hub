# Kallubi AI Hub v4

A local-first PWA dashboard for self-hosted AI stacks (LLM, ComfyUI, voice, workflows). One server file (`hub_server.py`), Python 3.9+ standard library only – no pip packages required.

## Features

- **Auto-discovery** of local ports, `systemd` units and Docker containers – only installed tools are shown.
- **Live dashboard:** quick-start tiles, service status, active model and hardware telemetry.
- **Real hardware telemetry:** RAM, disk, CPU, GPU VRAM, CPU/GPU temperature (hwmon / thermal zones) and power draw in watts (energy counters), where readable.
- **Safe work modes / GPU profiles:** each profile runs an optional script or starts/stops services; the switcher can be hidden.
- **Settings tab in the browser:** show/hide, rename and add services (`url`, `systemd`, `docker`), proxy port mapping, optional webhook.
- **Diagnostics** with plain-language troubleshooting tips.
- **10 UI languages:** German, English, Spanish, French, Italian, Portuguese, Dutch, Polish, Turkish, Japanese.
- **Dark and light theme**, responsive layout for desktop, tablet and phone, installable as a **PWA**.

## Supported auto-discovery

| Area | Tools (default ports) |
|---|---|
| LLM engines | Ollama (11434), llama.cpp / llama-server (8080/8000), vLLM (8000), LM Studio (1234), LocalAI (8080) |
| Chat UIs | Open WebUI (3000), AnythingLLM (3001), LibreChat (3080) |
| Image / audio / automation | ComfyUI (8188), Automatic1111 / Forge (7860), n8n (5678), Flowise (3000), Whisper / TTS (8002/8880) |
| Hardware | NVIDIA (`nvidia-smi`), AMD (`rocm-smi`), Intel (`xpu-smi` / `lspci` / DRM), Apple Silicon (`sysctl`), CPU fallback |

## Quick start

```bash
git clone https://github.com/<your-user>/kallubi-ai-hub.git
cd kallubi-ai-hub
python3 hub_server.py
```

Open `http://localhost:3090`. On first start the hub creates a local `hub-config.json` from the detected services (listed in `.gitignore`). A template is provided as `hub-config.example.json`.

## Configuration

| Variable | Purpose |
|---|---|
| `HUB_PORT` | Listen port (default 3090) |
| `HUB_BIND` | Bind address (default `0.0.0.0`) |
| `HUB_CONFIG_PATH` | Path to the config file |
| `HUB_NO_AUTOSAVE=1` | Do not write the auto-generated config on first start |
| `HUB_WEBHOOK_TOKEN` | Optional webhook token (never shown in the frontend) |

See [INSTALL.md](INSTALL.md) for a systemd unit and reverse-proxy examples, and [ARCHITECTURE.md](ARCHITECTURE.md) for internals.

## Security

The hub has no built-in login. Run it in your LAN or behind a reverse proxy with access protection. See [SECURITY.md](SECURITY.md).

## License

Apache License 2.0 – see [LICENSE](LICENSE).
