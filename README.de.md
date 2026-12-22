# Kallubi AI Hub v1.0.0 (Universal)

Ein schnelles, abhängigkeitsfreies lokales KI-Kontrollzentrum für **Linux, Windows und macOS** — inklusive **Handy- & Tablet-PWA** per lokalem QR-Code.

- **100 % lokal & privat:** Keine Cloud, kein Konto, keine externen CDNs, keine Datenübertragung nach außen.
- **Keine Abhängigkeiten:** Läuft mit reinem Python 3.9+ (nur Standardbibliothek). Kein `pip install`, kein Node.js, kein Build-Schritt.
- **Automatische Erkennung:** Erkennt NVIDIA, AMD, Intel Arc und Apple Silicon (M1–M4 Unified Memory) sowie Ollama, LM Studio, MLX Server, llama.cpp, vLLM, Open WebUI, ComfyUI, n8n und Docker-Container.
- **Handy & Tablet (PWA):** Im Hub auf **Handy & Tablet (QR)** klicken, im gleichen WLAN scannen und im Browser *„Zum Startbildschirm hinzufügen“* antippen.
- **Open Source:** Veröffentlicht unter der **Apache-2.0-Lizenz**.

## 1-Klick-Schnellstart

1. **Python 3.9+** bereithalten (unter Linux/macOS meist vorinstalliert, unter Windows über python.org).
2. Passendes Startskript ausführen:
   - **Windows:** Doppelklick auf `start-windows.bat`
   - **macOS:** Doppelklick auf `start-macos.command`
   - **Linux:** `./start-linux.sh` im Terminal ausführen
3. Der Browser öffnet automatisch `http://127.0.0.1:3090`.

## Eigener Port / Bind-Adresse

```bash
HUB_PORT=3090 HUB_BIND=0.0.0.0 python3 hub_server.py
```

## Lizenz

Apache License 2.0 — siehe [LICENSE](LICENSE).
