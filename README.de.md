# Kallubi AI Hub

**v1.0.0** · Apache-2.0

Ein schlankes Local-First-Cockpit für selbst gehostete KI-Werkzeuge. Es läuft als einzelne Serverdatei (`hub_server.py`) auf der Python-3-Standardbibliothek, pip-Pakete braucht man also keine.

## Funktionen

- **Flaggschiff-Sidebar-Design** mit zwei Themes: **Obsidian Dunkel** und **Alabaster Hell**. Das Layout passt sich an Desktop, Tablet und Smartphone an.
- **10 Oberflächensprachen:** Deutsch, Englisch, Spanisch, Französisch, Italienisch, Portugiesisch, Niederländisch, Polnisch, Türkisch und Japanisch.
- **Hardware-Telemetrie:** RAM, CPU- und GPU-Last, GPU-VRAM, **CPU- und GPU-Temperatur** sowie **Leistungsaufnahme in Watt**, soweit das System sie bereitstellt.
- **Datenpartition-Telemetrie:** belegter und freier Speicher auf der Systemplatte und auf weiteren Datenpartitionen.
- **Automatische Erkennung** lokaler Ports, `systemd`-Dienste und Docker-Container. Angezeigt wird nur, was wirklich installiert ist.
- **Dienst-Starter:** Schnellstart-Kacheln, Live-Status sowie Start und Stopp per Klick.
- **GPU-Modus-Umschalter:** frei konfigurierbare Arbeitsprofile, zum Beispiel Chat oder Bildgenerierung. Der Umschalter lässt sich ausblenden.
- **Einstellungen im Browser:** Dienste ein- und ausblenden, umbenennen und hinzufügen (`url`, `systemd`, `docker`), Proxy-Ports zuordnen und einen optionalen Webhook einrichten.
- **Diagnose** mit verständlichen Lösungstipps.
- **Als PWA installierbar** auf Windows, macOS, Linux, Android und Tablets.

## Schnellstart

Voraussetzung: **Python 3.9+**

```bash
git clone https://github.com/Kallubi/kallubi-ai-hub.git
cd kallubi-ai-hub
python3 hub_server.py
```

Danach `http://localhost:3090` im Browser öffnen. Beim ersten Start legt der Hub aus den erkannten Diensten eine lokale `hub-config.json` an. Diese Datei steht in `.gitignore`, eine Vorlage liegt als `hub-config.example.json` bei.

## Sicherheit

Der Hub hat keinen eingebauten Login. Betreibe ihn im LAN oder hinter einem Reverse Proxy mit Zugriffsschutz. Webhook-Tokens zeigt das Frontend nie an, du kannst sie stattdessen über `HUB_WEBHOOK_TOKEN` hinterlegen. Siehe [SECURITY.md](SECURITY.md).

## Lizenz

Apache License 2.0. Siehe [LICENSE](LICENSE).
