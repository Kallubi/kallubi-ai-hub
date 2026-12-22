# Security Policy (Kallubi AI Hub v1.0.0 Universal)

## Reporting a vulnerability
Please do not open a public issue for security problems. Use the repository's private vulnerability reporting ("Security" tab → "Report a vulnerability") on the hosting platform. Reports are handled on a best-effort basis.

## Deployment notes
- The hub has **no built-in authentication**. Bind it to `127.0.0.1` or your LAN and use a reverse proxy with access control for remote access.
- It can start/stop services and run profile scripts. Grant `sudo` only for the specific profile scripts, never general root access.
- Keep `hub-config.json` and any webhook token (`HUB_WEBHOOK_TOKEN` or an env file) out of version control.
