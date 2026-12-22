# Installation

## Voraussetzungen
- Linux (empfohlen; systemd- und Docker-Erkennung), macOS oder Windows starten den Server ebenfalls
- Python 3.9 oder neuer – nur Standardbibliothek, keine pip-Pakete
- Optional: `nvidia-smi`, `rocm-smi` oder `xpu-smi` für GPU-Telemetrie; Docker-CLI für die Container-Erkennung

## 1. Code holen
```bash
git clone https://github.com/<your-user>/kallubi-ai-hub.git
cd kallubi-ai-hub
```

## 2. Optional: virtuelle Umgebung
Es gibt keine Abhängigkeiten, eine venv hält den Interpreter aber sauber getrennt:
```bash
python3 -m venv .venv
. .venv/bin/activate
python hub_server.py
```

## 3. Konfigurieren
- Beim ersten Start entsteht `hub-config.json` aus den erkannten Diensten. Alles Weitere geht im Tab **Einstellungen**.
- Alternativ `hub-config.example.json` nach `hub-config.json` kopieren und anpassen.
- Umgebungsvariablen: `HUB_PORT` (Standard 3090), `HUB_BIND` (Standard `0.0.0.0`), `HUB_CONFIG_PATH`, `HUB_NO_AUTOSAVE=1`, `HUB_WEBHOOK_TOKEN`.

```bash
HUB_PORT=3090 HUB_BIND=127.0.0.1 python3 hub_server.py
```

## 4. Als systemd-Dienst (Beispiel)
```ini
# /etc/systemd/system/kallubi-ai-hub.service
[Unit]
Description=Kallubi AI Hub
After=network-online.target

[Service]
User=aihub
WorkingDirectory=/opt/kallubi-ai-hub
Environment=HUB_PORT=3090
Environment=HUB_BIND=127.0.0.1
ExecStart=/usr/bin/python3 /opt/kallubi-ai-hub/hub_server.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now kallubi-ai-hub
```

## 5. Arbeitsmodus-Profile
Ein Profil mit `command` führt dieses Skript aus (absoluter Pfad, ausführbar). Der Hub versucht zuerst `sudo -n` und danach den direkten Aufruf – also entweder nur dieses Skript per sudoers für den Dienstnutzer freigeben oder es ohne Root lauffähig machen.

## 6. Reverse Proxy (Beispiel)
Der Hub hat keinen eigenen Login – beim Freigeben immer einen Zugriffsschutz davorsetzen.
```nginx
server {
    listen 443 ssl;
    server_name ai-hub.example.com;
    ssl_certificate     /etc/ssl/certs/ai-hub.example.com.pem;
    ssl_certificate_key /etc/ssl/private/ai-hub.example.com.key;

    auth_basic "Kallubi AI Hub";
    auth_basic_user_file /etc/nginx/.htpasswd;

    location / {
        proxy_pass http://127.0.0.1:3090;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```caddy
ai-hub.example.com {
    basic_auth {
        admin <BCRYPT_HASH_FROM_caddy_hash-password>
    }
    reverse_proxy 127.0.0.1:3090
}
```

## 7. Als App installieren
Hub in Chrome, Edge oder Safari öffnen und „Installieren" bzw. „Zum Home-Bildschirm" wählen.
