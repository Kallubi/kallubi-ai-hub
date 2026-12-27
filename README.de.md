# Kallubi AI Hub v1.3.0 (Universal)

Ein schnelles, sicheres und abhängigkeitsfreies lokales Kontrollzentrum für **Linux, Windows und macOS** — inklusive **Handy- & Tablet-PWA** per lokalem QR-Code.

- **100 % lokal & privat:** Keine Cloud, kein Konto, kein externes CDN, keine Telemetrie nach außen.
- **Keine Fremdpakete:** Reine Python-3.9+-Standardbibliothek (`hub_server.py`). Kein `pip install`, kein Node.js, kein Build-Schritt.
- **Integrierter Sicherheits-Layer (Neu in v1.1.0):** Pflicht-Passwort beim ersten Start mit PBKDF2-HMAC-SHA256 (`hub-auth.json`, `chmod 600`), `HttpOnly; SameSite=Strict`-Sitzungen, CSRF-Token-Schutz, Brute-Force-Sperre pro IP (HTTP 429), strenge `Origin`/`Host`-Prüfung sowie Schutzheader (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`).
- **Sicherer Standard-Bind:** Lauscht standardmäßig nur auf `127.0.0.1:3090` — im Netzwerk ist nichts sichtbar, bis du den LAN- oder VPN-Zugriff ausdrücklich aktivierst.
- **Datei- & Log-Viewer (Nur Lesen):** Durchsuche gezielt freigegebene Ordner direkt in der App inkl. Vorschau und Download. Sensible Dateien (`.env`, `*.key`, `*.pem`, `.ssh`, `.git`, `hub-auth.json`) sowie Pfad-/Symlink-Ausbrüche werden immer blockiert. Dienst- und Audit-Logs lassen sich ohne Terminal-Befehle direkt lesen.
- **1-Klick-Quick-Actions & Audit-Log:** Nur fest freigegebene Aktionen (Hardware neu erkennen, System-Check, Dienststatus, Logs öffnen, freigegebenen Dienst neu starten) — jeder Schritt wird in `hub-audit.log` protokolliert.
- **Opt-In Web-Terminal (`ttyd`):** Standardmäßig deaktiviert. Falls `ttyd` optional installiert ist und du es nach dem Login aktivierst, startet es streng auf `127.0.0.1` mit Einzel-Sitzung, Leerlauf-Timeout und geschütztem Hub-Proxy.
- **Universelle Hardware- & Dienst-Erkennung:** Erkennt NVIDIA, AMD, Intel Arc und Apple Silicon (M1–M4 Unified Memory) sowie Ollama, LM Studio, MLX Server, llama.cpp, vLLM, Open WebUI, ComfyUI, n8n und Docker-Container.
- **10 Sprachen & Handy/Tablet-PWA:** DE, EN, ES, FR, IT, PT, NL, PL, TR, JA.
- **Open Source:** Lizenziert unter **Apache-2.0**.

## Neu in v1.3.0

- **Eine Cockpit-Startseite:** Systemübersicht und Hardware-Dashboard teilen sich jetzt eine gemeinsame Startseite mit 24-Stunden-Verlauf, KI-Diensten, lokalen Modellen und Sicherheitsstatus nebeneinander. Auf einer Intel Arc Pro B60 heißt sie „B60 Cockpit“, auf anderen Rechnern einfach „Cockpit“.
- **Live-Telemetrie im eigenen Takt:** Das Live-Abzeichen und die Dashboard-Aktualisierung folgen dem eingestellten Abfrageintervall (`poll_interval_s`); das gewählte Intervall bleibt auch nach einem Neuladen erhalten.
- **Intel-Xe-VRAM und GPU-Auslastung unter Linux:** Liest die aktuelle VRAM-Belegung und GPU-Auslastung von Intel-Arc-GPUs über den Linux-Treiber `xe` aus, sodass das Cockpit den tatsächlich belegten Speicher zeigt (zum Beispiel 18,2 / 24,0 GB bei einer Arc Pro B60).
- **Zuverlässige Fernzugriffskarte:** Die Erkennung von Tailscale und WireGuard funktioniert wieder, und die Fernzugriffskarte zeigt bei einem Fehler einen klaren Hinweis statt eines leeren QR-Codes.
- **Dienst-Links hinter einem Reverse-Proxy:** Die „Öffnen“-Links im Cockpit berücksichtigen `host_override` und `proxy_port_map`, sodass Dienste unter der Adresse und dem Port öffnen, die dein Proxy tatsächlich bereitstellt.
- **Klarerer Diagnosebericht:** Uhrzeiten bleiben lesbar, nur echte IPv6-Adressen werden geschwärzt, fehlende Sensoren zeigen `n/a`, und der Laufwerksbereich listet die vom System gemeldeten Laufwerke.
- **Separates Datenlaufwerk:** Die Speicherkarte zeigt neben dem Systemlaufwerk ein optionales Datenlaufwerk (`/data` als Standard oder den Pfad aus `HUB_DATA_DISK`).
- **Flaggschiff-Design in Dunkel & Hell:** Obsidian und Gold im Dunkelmodus, warmes Porzellan und Champagnergold im Hellmodus, mit dem offiziellen Kallubi-Zeichen.
- **Windows, macOS und Linux:** Ein Paket für alle drei Desktop-Systeme, dazu Handy- und Tablet-Zugriff als PWA.

## Neu in v1.2.0 (Universal)

- **Privates Handy-AirDrop & Sicherer Mini-Editor (Opt-in):** Dateien bis 25 MB direkt vom Handy oder Desktop hochladen (`POST /api/files/upload`) und kleine Text-/Konfigurationsdateien bis 256 KB direkt im Browser bearbeiten (`POST /api/files/save`). Standardmäßig deaktiviert (`security.allow_writes: false`), strikt auf `security.writable_dirs` begrenzt und durch CSRF-Tokens, atomare Schreibvorgänge, Pfad-/Symlink-Prüfung sowie Sperrliste für sensible und ausführbare Dateien geschützt.
- **Tailscale- / WireGuard-Fernzugriffskarte + 1-Klick-QR-Code:** Erkennt aktive Tailscale- oder WireGuard-Tunnel passiv (`GET /api/remote-access`) und zeigt direkt einen lokalen SVG-QR-Code (ohne externes CDN) für den Zugriff vom Handy ohne offene Router-Ports.
- **24h-Telemetrie-Verlaufskurve:** Ein Hintergrund-Sampler hält bis zu 1.440 Messpunkte im 60-Sekunden-Takt im Speicher (`GET /api/telemetry/history`) und zeichnet GPU-/CPU-Temperatur, Leistung, RAM % und VRAM % als schlanke Inline-SVG-Kurve direkt im Cockpit.
- **Lokaler Modell- & VRAM-Check:** Erkennt lokale Modelle über Ollama, konfigurierte OpenAI-API-Endpunkte sowie optionale GGUF-Ordner (`GET /api/models`), schätzt den VRAM-Bedarf und zeigt direkt farbige Status-Badges (`Fits GPU`, `Tight / Partial` oder `CPU / Too Large`). Liest den dedizierten VRAM für NVIDIA-, AMD- und Intel-Arc-GPUs (auch mit den Linux-Treibern `xe` / `i915`) aus, damit große lokale Modelle gegen den echten Grafikspeicher bewertet werden.
- **Schwellenwert-Warnungen (GPU-Temp & SSD-Füllstand):** Zeigt ein klares Live-Warnbanner im Cockpit (`GET /api/alerts`), sobald GPU-Temperatur oder Datenträger-Belegung konfigurierte Grenzen überschreiten — optional mit SSRF-geprüftem Webhook und Cooldown.
- **1-Klick-Diagnosebericht (anonymisiert):** Erstellt direkt in der App eine lesbare Markdown-Übersicht (`GET /api/report`, Kopieren oder `.md`-Download) und schwärzt IPs, Nutzernamen, Hostnamen, Home-Pfade und Tokens automatisch.
- **Stromspar- / Nachtmodus-Zeitplan (Opt-in):** Standardmäßig deaktiviert (`schedule.enabled: false`). Pausiert und startet ausschließlich freigegebene `systemd`- oder Docker-Dienste zu festen Ruhezeiten (`GET/POST /api/schedule`).

## 1-Klick-Schnellstart

1. **Python 3.9+** installieren (unter Linux/macOS meist vorinstalliert; unter Windows über python.org).
2. Starter für dein Betriebssystem ausführen:
   - **Windows:** Doppelklick auf `start-windows.bat`
   - **macOS:** Doppelklick auf `start-macos.command`
   - **Linux:** `./start-linux.sh` starten
3. Der Browser öffnet automatisch `http://127.0.0.1:3090`.
4. Beim ersten Start legst du direkt im Browser dein Hub-Passwort (mind. 8 Zeichen) fest — oder per CLI:
   ```bash
   python3 hub_server.py --set-password
   ```

## LAN & sicherer Fernzugriff (ohne offene Router-Ports)

Für den Zugriff im eigenen WLAN (Handy/Tablet) starte den Hub gezielt für das Netzwerk:

```bash
python3 hub_server.py --host 0.0.0.0 --port 3090
```
Öffne danach `http://IP-des-PCs:3090` (oder scanne den QR-Code im Hub). Der Login bleibt dabei immer aktiv.

Für den Zugriff von unterwegs **keine Ports im Router öffnen**, sondern ein privates VPN nutzen:
1. Installiere **Tailscale** oder **WireGuard** auf dem PC und auf Handy/Tablet.
2. Starte den Hub mit passendem Bind:
   ```bash
   HUB_BIND=0.0.0.0 HUB_PORT=3090 python3 hub_server.py
   ```
3. Öffne `http://IP-des-PCs:3090` über deinen VPN-Tunnel.

## Optionales Web-Terminal (`ttyd`)

Der Terminal-Tab ist **standardmäßig aus** und benötigt keine Zusatzinstallation, wenn du ihn nicht nutzt. Optional:
- **Linux (Debian/Ubuntu):** `sudo apt install ttyd`
- **macOS (Homebrew):** `brew install ttyd`

## Lizenz

Apache License 2.0 — siehe [LICENSE](LICENSE).
