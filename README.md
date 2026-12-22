# Kallubi AI Hub v1.0.0 (Universal)

A fast, zero-dependency local AI workstation cockpit for **Linux, Windows, and macOS** — plus instant **Phone & Tablet PWA** access via local QR code.

- **100% Local & Private:** No cloud, no account, no external CDN, no telemetry sent outside your machine.
- **Zero Dependencies:** Pure Python 3.9+ standard library only (`hub_server.py`). No `pip install`, no Node.js, no build step.
- **Universal Hardware & Service Discovery:** Automatically detects NVIDIA, AMD, Intel Arc, and Apple Silicon (M1–M4 Unified Memory) as well as Ollama, LM Studio, MLX Server, llama.cpp, vLLM, Open WebUI, ComfyUI, n8n, and Docker containers.
- **Phone & Tablet PWA:** Click **Phone & Tablet (QR)** inside the hub, scan with your phone or tablet on the same Wi-Fi, and tap *Add to Home Screen*.
- **Open Source:** Licensed under **Apache-2.0**.

## 1-Click Quick Start

1. Install **Python 3.9+** (usually pre-installed on Linux/macOS; on Windows from python.org).
2. Run the starter for your operating system:
   - **Windows:** Double-click `start-windows.bat`
   - **macOS:** Double-click `start-macos.command`
   - **Linux:** Run `./start-linux.sh`
3. Your browser opens automatically at `http://127.0.0.1:3090`.

## Custom Port / Bind Address

```bash
HUB_PORT=3090 HUB_BIND=0.0.0.0 python3 hub_server.py
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
