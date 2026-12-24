# Security Policy

## Reporting a vulnerability
Please do not open a public issue for security problems. Use the repository's private vulnerability reporting ("Security" tab → "Report a vulnerability") on the hosting platform. Reports are handled on a best-effort basis.

## Built-in Security Architecture (v1.2.0)
- **Mandatory Authentication:** Passwords are stored as salted `PBKDF2-HMAC-SHA256` (260,000 iterations) hashes in `hub-auth.json` (`chmod 600`). Never stored in plaintext.
- **Sessions & CSRF:** Server-side random `secrets.token_urlsafe(32)` sessions with `HttpOnly; SameSite=Strict` cookies (`Secure` behind HTTPS), per-session `X-CSRF-Token` verification on all state-changing requests, and strict `Origin`/`Host` validation.
- **Brute-Force Protection:** Per-IP login rate limiting (max 5 failed attempts per 15 minutes → HTTP 429 with `Retry-After`).
- **Safe Default Binding:** Defaults to `127.0.0.1:3090`. Never open router ports directly; use Tailscale or WireGuard for remote access.
- **Read-Only File Viewer:** Strictly limited to user-whitelisted directories with `os.path.realpath` / `os.path.commonpath` traversal & symlink protection and a hardcoded sensitive-file denylist (`.env`, `*.key`, `*.pem`, `.ssh`, `.git`, `hub-auth.json`, etc.).
- **Whitelisted Quick Actions & Audit Log:** No arbitrary shell execution. All actions are logged in `hub-audit.log` (`chmod 600`).
- **Opt-In Web Terminal:** Disabled by default. When enabled with `ttyd`, binds strictly to `127.0.0.1` with single-client mode, idle timeout, and authenticated Hub proxying.
- **Opt-In Writes & Upload Hardening (v1.2.0):** File uploads (`POST /api/files/upload`) and inline text edits (`POST /api/files/save`) are disabled by default (`security.allow_writes: false`), restricted to a dedicated `security.writable_dirs` whitelist, capped by size (25 MB upload / 256 KB edit), written atomically, and guarded against dotfiles, sensitive names, executable suffixes, symlinks, and path traversal.
- **SSRF-Validated Alert Webhooks & Auto-Redacted Reports (v1.2.0):** Optional alert webhooks block cloud metadata and link-local addresses; 1-click diagnostic reports automatically redact IPv4/IPv6 addresses, usernames, hostnames, home paths, and bearer/hex tokens.
- **Whitelisted Night-Mode Scheduler (v1.2.0):** Opt-in and disabled by default; executes only `shell=False` start/stop calls on explicitly whitelisted configured `systemd` or Docker services.
