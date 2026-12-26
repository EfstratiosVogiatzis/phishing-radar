"""Collector: Feeds abrufen, Zielland/Marke zuordnen, Hosting-Land per DNS + GeoIP bestimmen.

Rein passiv: Es werden nur öffentliche Listen gelesen und DNS-Abfragen gemacht.
Webseiten werden nie aufgerufen. Gespeichert wird nur der Hostname, nie die volle URL.
"""
import argparse
import ipaddress
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import dns.resolver
import requests

from . import db, geo as geomod
from .cdn import is_cdn
from .attribution import attribute
from .config import FEEDS, GEO_PATH, IGNORE_SUFFIXES, MAX_RESOLVE_PER_RUN, USER_AGENT

_HOST = re.compile(r"[a-z0-9._-]+")
_res = dns.resolver.Resolver()
_res.lifetime, _res.timeout = 4, 2


def parse_line(line):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if "://" not in line:
        line = "http://" + line
    try:
        host = (urlsplit(line).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    if "." not in host or not _HOST.fullmatch(host):
        return None
    if host.endswith(IGNORE_SUFFIXES):
        return None
    return host, line


def fetch_feed(feed):
    r = requests.get(feed["url"], timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    out, seen = [], set()
    for line in r.text.splitlines():
        p = parse_line(line)
        if p and p[0] not in seen:
            seen.add(p[0])
            out.append(p)
    return out


def resolve(host):
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    for rt in ("A", "AAAA"):
        try:
            return _res.resolve(host, rt)[0].to_text()
        except Exception:
            continue
    return None


def ingest(c, feed, items, now):
    name, active = feed["name"], feed.get("active_list", False)
    first_run = feed.get("first_run_baseline", False) and c.execute(
        "SELECT COUNT(*) FROM feed_runs WHERE source=? AND ok=1", (name,)).fetchone()[0] == 0
    new = 0
    for host, url in items:
        row = c.execute("SELECT id, sources FROM domains WHERE host=?", (host,)).fetchone()
        if row:
            srcs = ",".join(sorted(set(row["sources"].split(",")) | {name}))
            c.execute("UPDATE domains SET sources=?, last_seen=?, "
                      "last_active=CASE WHEN ?=1 THEN ? ELSE last_active END WHERE id=?",
                      (srcs, now, int(active), now, row["id"]))
        else:
            cc, brand, how = attribute(host, url)
            c.execute("INSERT INTO domains(host, first_seen, last_seen, last_active, sources,"
                      " target_country, brand, attribution, baseline) VALUES(?,?,?,?,?,?,?,?,?)",
                      (host, now, now, now if active else None, name, cc, brand, how, int(first_run)))
            new += 1
    c.execute("INSERT INTO feed_runs(source, ts, ok, total, new) VALUES(?,?,1,?,?)",
              (name, now, len(items), new))
    c.commit()
    return len(items), new


def resolve_pending(c, geo, now, resolve_fn=resolve):
    rows = c.execute(
        "SELECT id, host FROM domains WHERE resolved=0 AND baseline=0 AND first_seen>? "
        "AND (resolved_at IS NULL OR resolved_at<?) ORDER BY id DESC LIMIT ?",
        (now - 3 * 86400, now - 6 * 3600, MAX_RESOLVE_PER_RUN)).fetchall()
    with ThreadPoolExecutor(40) as ex:
        ips = list(ex.map(lambda r: resolve_fn(r["host"]), rows))
    for r, ip in zip(rows, ips):
        cc = 'CDN' if ip and is_cdn(ip) else (geo.country(ip) if ip and geo else None)
        c.execute("UPDATE domains SET ip=?, host_country=?, resolved=?, resolved_at=? WHERE id=?",
                  (ip, cc, 1 if ip else 0, now, r["id"]))
    c.commit()
    return len(rows)


def fix_cdn(c):
    """Korrigiert bereits gespeicherte Cloudflare-IPs (einmalig, billig)."""
    n = 0
    for r in c.execute("SELECT id, ip FROM domains WHERE ip IS NOT NULL AND (host_country IS NULL OR host_country!='CDN')").fetchall():
        if is_cdn(r["ip"]):
            c.execute("UPDATE domains SET host_country='CDN' WHERE id=?", (r["id"],))
            n += 1
    c.commit()
    return n


def dry():
    for feed in FEEDS:
        try:
            items = fetch_feed(feed)
        except Exception as e:
            print(f"{feed['name']}: FEHLER {e}")
            continue
        cc, br = Counter(), Counter()
        for host, url in items:
            t, b, _ = attribute(host, url)
            if t:
                cc[t] += 1
                if b:
                    br[f"{b} ({t})"] += 1
        print(f"{feed['name']}: {len(items)} Domains, {sum(cc.values())} einem Land zugeordnet")
        print("  Länder:", cc.most_common(8))
        print("  Marken:", br.most_common(8))


def main():
    ap = argparse.ArgumentParser(description="Phishing Radar Europa Collector")
    ap.add_argument("--dry", action="store_true", help="nur Feeds laden und Zuordnung anzeigen")
    ap.add_argument("--no-resolve", action="store_true", help="DNS und GeoIP überspringen")
    ap.add_argument("--no-ct", action="store_true", help="Zertifikats-Logs (CT) überspringen")
    args = ap.parse_args()
    if args.dry:
        return dry()
    db.init()
    now = int(time.time())
    g = None
    if not args.no_resolve:
        try:
            geomod.ensure(GEO_PATH)
            g = geomod.Geo(GEO_PATH)
        except Exception as e:
            print("GeoIP nicht verfügbar:", e)
    with db.conn() as c:
        for feed in FEEDS:
            try:
                total, new = ingest(c, feed, fetch_feed(feed), now)
                print(f"{feed['name']}: {total} Domains, {new} neu")
            except Exception as e:
                c.execute("INSERT INTO feed_runs(source, ts, ok, error) VALUES(?,?,0,?)",
                          (feed["name"], now, str(e)[:200]))
                c.commit()
                print(f"{feed['name']}: FEHLER {e}")
        if not args.no_ct:
            try:
                from .ct import run_ct
                print("CT:", run_ct(c, now))
            except Exception as e:
                print("CT-Fehler:", e)
        if g and not args.no_resolve:
            print("DNS/GeoIP aufgelöst:", resolve_pending(c, g, now))
            print("Cloudflare-IPs korrigiert:", fix_cdn(c))


if __name__ == "__main__":
    main()
