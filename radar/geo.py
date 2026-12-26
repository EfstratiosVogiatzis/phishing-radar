import datetime
import gzip
import ipaddress
import shutil
import time

import maxminddb
import requests

from .config import USER_AGENT

URL = "https://download.db-ip.com/free/dbip-country-lite-{y}-{m:02d}.mmdb.gz"


def ensure(path, max_age_days=32):
    """Lädt die kostenlose DB-IP-Länderdatenbank (kein Account nötig), falls alt oder fehlend."""
    if path.exists() and time.time() - path.stat().st_mtime < max_age_days * 86400:
        return
    t = datetime.date.today()
    y, m = t.year, t.month
    for _ in range(3):
        try:
            r = requests.get(URL.format(y=y, m=m), stream=True, timeout=120,
                             headers={"User-Agent": USER_AGENT})
            r.raise_for_status()
            gz, tmp = path.with_suffix(".gz"), path.with_suffix(".tmp")
            with open(gz, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            with gzip.open(gz, "rb") as g, open(tmp, "wb") as o:
                shutil.copyfileobj(g, o)
            tmp.replace(path)
            gz.unlink()
            return
        except Exception:
            m -= 1
            if m == 0:
                y, m = y - 1, 12
    if not path.exists():
        raise RuntimeError("DB-IP-Datenbank konnte nicht geladen werden")


class Geo:
    def __init__(self, path):
        self.r = maxminddb.open_database(str(path))

    def country(self, ip):
        try:
            if not ipaddress.ip_address(ip).is_global:
                return None
            rec = self.r.get(ip)
            return rec["country"]["iso_code"] if rec and "country" in rec else None
        except Exception:
            return None
