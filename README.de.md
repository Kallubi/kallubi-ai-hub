# Kallubi AI Hub v4

Lokal-first PWA-Dashboard für selbst gehostete KI-Stacks (LLM, ComfyUI, Sprache, Workflows). Ein einziger Server (`hub_server.py`), Python 3.9+ mit nur Standardbibliothek – keine pip-Pakete nötig.

## Schnellstart

```bash
git clone https://github.com/<your-user>/kallubi-ai-hub.git
cd kallubi-ai-hub
python3 hub_server.py
```

Dann im Browser öffnen: `http://localhost:3090`

Für den Betrieb wird LAN-Nutzung oder ein Reverse Proxy mit Zugangsschutz empfohlen.

## Konfiguration

Die Konfiguration liegt in `hub-config.json` – wird beim ersten Start automatisch aus erkannten Diensten erstellt und steht in `.gitignore`. Eine Vorlage `hub-config.example.json` ist enthalten.

Umgebungsvariablen:

| Variable | Funktion |
|---|---|
| `HUB_PORT` | Port (Default: 3090) |
| `HUB_BIND` | Bind-Adresse (Default: `0.0.0.0`) |
| `HUB_CONFIG_PATH` | Pfad zur Konfigurationsdatei |
| `HUB_NO_AUTOSAVE=1` | Deaktiviert automatisches Speichern |
| `HUB_WEBHOOK_TOKEN` | Token für Webhooks |

## Automatische Dienste-Erkennung

Kallubi AI Hub erkennt laufende Dienste anhand ihrer Ports, systemd-Units und Docker-Container:

| Dienst | Ports |
|---|---|
| Ollama | 11434 |
| llama.cpp | 8080 / 8000 |
| vLLM | 8000 |
| LM Studio | 1234 |
| LocalAI | 8080 |
| Open WebUI | 3000 |
| AnythingLLM | 3001 |
| LibreChat | 3080 |
| ComfyUI | 8188 |
| Automatic1111 / Forge | 7860 |
| n8n | 5678 |
| Flowise | 3000 |
| Whisper / TTS | 8002 / 8880 |

## Hardware-Telemetrie

Je nach verfügbarer Hardware werden ausgelesen:

- **RAM**, **Disk**, **CPU**-Auslastung
- **GPU-VRAM** via `nvidia-smi` (NVIDIA), `rocm-smi` (AMD), `xpu-smi`/`lspci`/`drm` (Intel), `sysctl` (Apple Silicon), CPU-Fallback
- **CPU/GPU-Temperatur** via hwmon/thermal zones
- **Leistungsaufnahme** in Watt (wenn aus Energiezählern lesbar)

Das Frontend fragt `/api/status` alle 10 Sekunden ab.

## Arbeitsmodi / GPU-Profile

Konfigurierbare Profile, die jeweils einen optionalen Skript-Befehl ausführen oder Dienste starten/stoppen können. Der Profil-Switcher kann ausgeblendet werden.

## Einstellungen im Browser

Im Settings-Tab lassen sich Dienste ein-/ausblenden, umbenennen und hinzufügen (per URL, systemd oder Docker), Proxy-Port-Mapping und optionale Webhooks konfigurieren. Diagnostics liefern Tipps in verständlicher Sprache.

## UI

- **10 Sprachen:** Deutsch, Englisch, Spanisch, Französisch, Italienisch, Portugiesisch, Niederländisch, Polnisch, Türkisch, Japanisch
- **Dark- und Light-Theme** (im Browser gespeichert)
- **Responsive** für Desktop, Tablet und Smartphone
- Als **PWA installierbar** (`manifest.json`, `sw.js`)

## Lizenz

Apache License 2.0 – siehe [LICENSE](LICENSE).

Installation & Betrieb: siehe [INSTALL.de.md](INSTALL.de.md).
