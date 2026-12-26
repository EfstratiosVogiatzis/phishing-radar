# Öffentlich betreiben (radar.example.com)

Ziel: Der Radar läuft rund um die Uhr auf einem kleinen Linux-Server (Debian/Ubuntu), unabhängig vom Mac.

## 1. Server und DNS
1. Kleinen VPS mieten (1 vCPU, 1 GB RAM reichen). Wichtig für später: grosszügige Traffic-Grenze.
2. DNS der eigenen Domain: A-Record `radar` -> IP des Servers.
3. Login nur per SSH-Key, Passwort-Login abschalten, Firewall `ufw allow OpenSSH`, `ufw allow 80,443/tcp`, `ufw enable`.

## 2. Installation
```
sudo apt update && sudo apt install -y python3-venv unzip nginx certbot python3-certbot-nginx
sudo useradd -r -m -s /usr/sbin/nologin radar
sudo -u radar mkdir -p /home/radar/app && cd /home/radar/app
# phishing-radar.zip hochladen (scp), dann:
sudo -u radar unzip -o /tmp/phishing-radar.zip -d /home/radar
cd /home/radar/phishing-radar
sudo -u radar python3 -m venv .venv
sudo -u radar .venv/bin/pip install -r requirements.txt
sudo -u radar .venv/bin/python -m radar.collector --no-ct   # erster Lauf, lädt auch die GeoIP-Datenbank
```

## 3. Dienste (systemd)
`/etc/systemd/system/radar-api.service`
```
[Unit]
Description=Phishing Radar API
After=network.target
[Service]
User=radar
WorkingDirectory=/home/radar/phishing-radar
ExecStart=/home/radar/phishing-radar/.venv/bin/uvicorn radar.api:app --host 127.0.0.1 --port 8000
Restart=always
[Install]
WantedBy=multi-user.target
```
`/etc/systemd/system/radar-collector.service`
```
[Unit]
Description=Phishing Radar Collector
[Service]
Type=oneshot
User=radar
WorkingDirectory=/home/radar/phishing-radar
ExecStart=/home/radar/phishing-radar/.venv/bin/python -m radar.collector --no-ct
```
`/etc/systemd/system/radar-collector.timer`
```
[Unit]
Description=Collector alle 30 Minuten
[Timer]
OnBootSec=2min
OnUnitActiveSec=30min
[Install]
WantedBy=timers.target
```
```
sudo systemctl daemon-reload
sudo systemctl enable --now radar-api.service radar-collector.timer
```

## 4. HTTPS mit nginx
`/etc/nginx/sites-available/radar`
```
server {
    server_name radar.example.com;
    location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; }
}
```
```
sudo ln -s /etc/nginx/sites-available/radar /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d radar.example.com
```

## 5. Rechtliches vor dem Veröffentlichen
- OpenPhish Community Feed ist nur nicht-kommerziell nutzbar: Seite als Portfolio/Forschung kennzeichnen, keine Werbung, kein Verkauf.
- DB-IP-Attribution (Link) bleibt im Dashboard.
- Hostnamen werden defanged (`[.]`) angezeigt, es werden keine Seiten aufgerufen.
- Impressum/Kontakt auf der Seite ergänzen (Schweizer Anbieterangaben).

## 6. Später: CT-Stream (noch nicht gebaut)
`certstream-server-go` auf demselben Server, lokal auf 127.0.0.1, dazu ein kleiner Client im Radar, der die Domainnamen lokal auf die Markenbegriffe filtert. Erst einbauen, wenn der Server läuft und die Traffic-Grenze des Anbieters geprüft ist.
