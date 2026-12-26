# Phishing Radar Europa

Dashboard für neue Phishing-Domains in Europa: welche Länder und Marken angegriffen werden, wo die Seiten gehostet sind und wie lange sie ungefähr aktiv bleiben. Alle Daten stammen aus öffentlichen Quellen.

![Dashboard mit Europakarte](docs/dashboard-beispieldaten.png)

*Bild mit erfundenen Beispieldaten.*

**Status:** in Entwicklung, läuft lokal. Der Collector holt alle 30 Minuten neue Daten.

## Was der Radar kann

- 36 europäische Länder auf einer anklickbaren Karte
- Zuordnung von Domains zu Marken wie Post, TWINT, Sparkasse oder Royal Mail
- Hosting-Land per DNS und GeoIP, mit Pfeilen auf der Karte
- Suche nach verdächtigen neuen Zertifikaten in den Certificate-Transparency-Logs
- Klare Trennung zwischen Funden aus Phishing-Listen und reinen Verdachtsfällen

## Ablauf

```
OpenPhish, Phishing.Database ─┐
                              ├─> Collector ─> SQLite ─> API (FastAPI) ─> Dashboard
crt.sh (Zertifikate) ─────────┘       │
                                      └─ Marke, Zielland, DNS, GeoIP
```

| Datei | Aufgabe |
| --- | --- |
| `radar/collector.py` | Listen laden, Domains bereinigen und speichern |
| `radar/attribution.py` | Zielland und Marke zuordnen |
| `radar/ct.py` | Zertifikats-Logs nach Verdachtsfällen durchsuchen |
| `radar/geo.py`, `radar/cdn.py` | Hosting-Land bestimmen, Cloudflare erkennen |
| `radar/api.py` | API und Auslieferung des Dashboards |
| `static/` | Dashboard und Europakarte |
| `tests/smoke_test.py` | Offline-Test mit simuliertem DNS und GeoIP |

## Rein passiv

- Es werden nur öffentliche Listen gelesen und DNS-Abfragen gemacht. Phishing-Seiten werden nie aufgerufen.
- Gespeichert wird nur der Hostname, nie die volle URL. Darin könnten Daten von Opfern stehen.
- Domains erscheinen entschärft, zum Beispiel `beispiel[.]com`, damit niemand sie versehentlich anklickt.

## Installation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m radar.collector --dry   # Test ohne Speichern
python -m radar.collector         # erster Lauf, legt die Ausgangsbasis an
uvicorn radar.api:app --host 127.0.0.1 --port 8000
```

Dashboard: http://127.0.0.1:8000. Die GeoIP-Datenbank lädt der erste Lauf automatisch.

Alle 30 Minuten per Cron:

```
*/30 * * * * cd /pfad/phishing-radar && .venv/bin/python -m radar.collector >> data/collector.log 2>&1
```

Test: `python tests/smoke_test.py`. Betrieb auf einem Server: siehe [DEPLOY.md](DEPLOY.md).

### Einstellungen

| Option | Wirkung |
| --- | --- |
| `--no-ct` | Zertifikats-Logs überspringen |
| `RADAR_CT_PER_RUN=15` | mehr Markenbegriffe pro Lauf, Standard ist 8 |
| `RADAR_EXTRA_FEEDS="Name=https://url/liste.txt"` | weitere Listen einbinden |
| `data/allowlist.txt` | legitime Domains ausnehmen, eine pro Zeile |

## Grenzen

- Gezählt werden neu entdeckte Domains, nicht E-Mails oder Opfer.
- Das Zielland ist eine Schätzung aus Markenname und Länderendung. Nicht zuordenbare Domains werden separat ausgewiesen.
- Das Hosting-Land ist der Standort des Servers, nicht der Täter.
- Die Lebensdauer ist eine Näherung und erscheint erst ab 10 Messwerten.
- Treffer aus Zertifikats-Logs sind Verdachtsfälle, keine bestätigten Phishing-Seiten.
- crt.sh ist manchmal überlastet, dann entstehen Lücken.

## Mein Beitrag

Idee, Konzept, Auswahl der Funktionen und Vorgaben für das Dashboard stammen von mir. Bei der technischen Umsetzung habe ich KI-Werkzeuge zur Unterstützung genutzt.

## Quellen und Lizenzen

- OpenPhish Community Feed: nur für nicht kommerzielle Nutzung ([Bedingungen](https://openphish.com/terms.html))
- Phishing.Database: MIT
- [IP Geolocation by DB-IP](https://db-ip.com), CC BY 4.0. Der Link im Dashboard muss bleiben.
- Zertifikatsdaten: [crt.sh](https://crt.sh)

Phishing in der Schweiz melden: [antiphishing.ch](https://www.antiphishing.ch)

## Autor

Efstratios Vogiatzis · [Lebenslauf-Website](https://efstratiosvogiatzis.github.io)
