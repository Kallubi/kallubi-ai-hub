# Installation

## Requirements
- Linux (recommended; systemd and Docker discovery), macOS or Windows also start the server
- Python 3.9 or newer – standard library only, no pip packages
- Optional: `nvidia-smi`, `rocm-smi` or `xpu-smi` for GPU telemetry; Docker CLI for container discovery

## 1. Get the code
```bash
git clone https://github.com/<your-user>/kallubi-ai-hub.git
cd kallubi-ai-hub
```

## 2. Optional: virtual environment
No dependencies are needed, but a venv keeps the interpreter isolated:
```bash
python3 -m venv .venv
. .venv/bin/activate
python hub_server.py
```

## 3. Configure
- First start creates `hub-config.json` from detected services. Edit everything later in the **Settings** tab.
- Or copy `hub-config.example.json` to `hub-config.json` and adjust it.
- Environment variables: `HUB_PORT` (default 3090), `HUB_BIND` (default `0.0.0.0`), `HUB_CONFIG_PATH`, `HUB_NO_AUTOSAVE=1`, `HUB_WEBHOOK_TOKEN`.

```bash
HUB_PORT=3090 HUB_BIND=127.0.0.1 python3 hub_server.py
```

## 4. Run as a systemd service (example)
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

## 5. Work-mode profiles
A profile with a `command` runs that script (absolute path, must be executable). The hub first tries `sudo -n` and falls back to running it directly, so either allow the script for the service user via sudoers (that script only) or make it work without root.

## 6. Reverse proxy (example)
The hub has no built-in login – always add access protection when exposing it.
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

## 7. Install as an app
Open the hub in Chrome, Edge or Safari and choose "Install" / "Add to Home Screen".
