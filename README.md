# Kallubi AI Hub

**v1.0.0** · Apache-2.0

A lightweight, local-first cockpit for self-hosted AI tools. It runs as a single server file (`hub_server.py`) on the Python 3 standard library, so you don't need any pip packages.

## Features

- **Flagship sidebar design** with two themes: **Obsidian Dark** and **Alabaster Light**. The layout adapts to desktop, tablet and phone.
- **10 UI languages:** German, English, Spanish, French, Italian, Portuguese, Dutch, Polish, Turkish and Japanese.
- **Hardware telemetry:** RAM, CPU and GPU load, GPU VRAM, **CPU and GPU temperature** and **power draw in watts**, wherever the system exposes them.
- **Data partition telemetry:** used and free space on the system disk and on additional data partitions.
- **Auto-discovery** of local ports, `systemd` units and Docker containers. Only the tools you have installed are shown.
- **Service launcher:** quick-start tiles, live status and one-click start and stop.
- **GPU mode switcher:** freely configurable work profiles, for example chat or image generation. You can hide the switcher.
- **Settings in the browser:** show, hide, rename and add services (`url`, `systemd`, `docker`), map proxy ports and set up an optional webhook.
- **Diagnostics** with plain-language troubleshooting tips.
- **Installable as a PWA** on Windows, macOS, Linux, Android and tablets.

## Supported auto-discovery

| Area | Tools (default ports) |
|---|---|
| LLM engines | Ollama (11434), llama.cpp / llama-server (8080/8000), vLLM (8000), LM Studio (1234), LocalAI (8080) |
| Chat UIs | Open WebUI (3000), AnythingLLM (3001), LibreChat (3080) |
| Image / audio / automation | ComfyUI (8188), Automatic1111 / Forge (7860), n8n (5678), Flowise (3000), Whisper / TTS (8002/8880) |
| Hardware | NVIDIA (`nvidia-smi`), AMD (`rocm-smi`), Intel (`xpu-smi` / `lspci` / DRM), Apple Silicon (`sysctl`), CPU fallback |

## Quick start

Requirement: **Python 3.9+**

```bash
git clone https://github.com/Kallubi/kallubi-ai-hub.git
cd kallubi-ai-hub
python3 hub_server.py
```

Then open `http://localhost:3090`. On first start the hub creates a local `hub-config.json` from the services it detects. That file is listed in `.gitignore`, and a template ships as `hub-config.example.json`.

```bash
HUB_PORT=8088 HUB_BIND=127.0.0.1 python3 hub_server.py
```

## Security

The hub has no built-in login. Run it in your LAN or behind a reverse proxy with access protection. The frontend never shows webhook tokens; you can supply them through `HUB_WEBHOOK_TOKEN` instead. See [SECURITY.md](SECURITY.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).
