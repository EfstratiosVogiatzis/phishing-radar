"""CT-Modul: sucht in den Zertifikats-Transparenz-Logs (über crt.sh) nach neuen Domains,
deren Name einen Markenbegriff enthält. Das sind Verdachtsfälle, keine bestätigten Phishing-Seiten.
Offizielle Domains (z. B. swisspost.ch) werden übersprungen, weitere Ausnahmen in data/allowlist.txt.
"""
import argparse
import calendar
import json
import re
import time

import requests

from .attribution import host_cc
from .config import (BRANDS, CT_EXCLUDE, CT_MAX_BYTES, CT_MAX_SECONDS, CT_PER_RUN, CT_SOURCE,
                     DATA, PHISHY, USER_AGENT)

MAX_AGE = 72 * 3600
_NAME = re.compile(r"[a-z0-9.-]+")   # nur gültige Hostnamen übernehmen
_SECOND = {"co", "com", "org", "net", "gov", "ac"}


def _keywords():
    m = {}
    for cc, name, strong, _ in BRANDS:
        for k in strong:
            if (len(k) >= 6 or k == "twint") and k not in CT_EXCLUDE:
                m.setdefault(k, []).append((cc, name))
    return m


KW = _keywords()


def split_dom(name):
    p = name.split(".")
    if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in _SECOND:
        return p[-3], ".".join(p[-3:])
    return (p[-2] if len(p) >= 2 else p[0]), ".".join(p[-2:])


def classify(sld, kw):
    if sld == kw or kw not in sld:
        return None
    toks = sld.split("-")
    rest = sld.replace(kw, "").strip("-")
    if kw in toks:
        if set(toks) & PHISHY or any(t.isdigit() for t in toks):
            return "high"
        if len(toks) > 1:
            return "medium"
    elif (sld.startswith(kw) or sld.endswith(kw)) and rest in PHISHY:
        return "high"
    return None


def allowlist():
    p = DATA / "allowlist.txt"
    if not p.exists():
        return set()
    return {l.strip().lower() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")}


def parse_rows(rows, kw, now, allow):
    out = {}
    for r in rows:
        try:
            ts = calendar.timegm(time.strptime(r["entry_timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))
        except Exception:
            continue
        if now - ts > MAX_AGE:
            continue
        for name in r.get("name_value", "").split("\n"):
            n = name.strip().lower().lstrip("*.")
            if not _NAME.fullmatch(n) or kw not in n:
                continue
            s, dom = split_dom(n)
            if dom in allow:
                continue
            conf = classify(s, kw)
            if conf and (dom not in out or ts < out[dom][1]):
                out[dom] = (conf, ts)
    return out


def fetch_crtsh(kw):
    r = requests.get("https://crt.sh/", timeout=30, stream=True, headers={"User-Agent": USER_AGENT},
                     params={"q": "%" + kw + "%", "output": "json", "exclude": "expired", "deduplicate": "Y"})
    r.raise_for_status()
    buf = b""
    for chunk in r.iter_content(1 << 20):
        buf += chunk
        if len(buf) > CT_MAX_BYTES:
            raise RuntimeError("Antwort zu gross")
    return json.loads(buf)


def _pick(kw, dom):
    cands, tcc = KW[kw], host_cc(dom)
    return next((x for x in cands if x[0] == tcc), cands[0])


def run_ct(c, now, fetch=fetch_crtsh, sleep=time.sleep, per_run=None):
    per_run = per_run or CT_PER_RUN
    state = {r["keyword"]: (r["ok"], r["last_run"] or 0)
             for r in c.execute("SELECT keyword, ok, last_run FROM ct_state")}
    allow, t0 = allowlist(), time.time()
    asked = ok = found = new = 0
    err = None
    # fehlgeschlagene Begriffe zuerst, danach die am längsten nicht abgefragten
    for kw in sorted(KW, key=lambda k: state.get(k, (1, 0)))[:per_run]:
        if time.time() - t0 > CT_MAX_SECONDS:
            break
        asked += 1
        rows, good = [], False
        for attempt in (1, 2):
            try:
                rows, good = fetch(kw), True
                break
            except (requests.HTTPError, requests.ConnectionError) as e:
                err = str(e)[:150]          # schneller Fehler (404/502): einmal nach Pause wiederholen
                if attempt == 1:
                    sleep(10)
            except Exception as e:
                err = str(e)[:150]          # Timeout o. ä.: nicht wiederholen
                break
        c.execute("INSERT OR REPLACE INTO ct_state(keyword, last_run, ok, error) VALUES(?,?,?,?)",
                  (kw, now, int(good), None if good else err))
        if good:
            ok += 1
            for dom, (conf, ts) in parse_rows(rows, kw, now, allow).items():
                found += 1
                cc, brand = _pick(kw, dom)
                row = c.execute("SELECT id, sources FROM domains WHERE host=?", (dom,)).fetchone()
                if row:
                    srcs = ",".join(sorted(set(row["sources"].split(",")) | {CT_SOURCE}))
                    c.execute("UPDATE domains SET sources=?, last_seen=? WHERE id=?", (srcs, now, row["id"]))
                else:
                    c.execute("INSERT INTO domains(host, first_seen, last_seen, sources, target_country, brand,"
                              " attribution, kind, confidence, baseline) VALUES(?,?,?,?,?,?,?,?,?,0)",
                              (dom, ts, now, CT_SOURCE, cc, brand, "ct-brand", "suspect", conf))
                    new += 1
        c.commit()
        sleep(6)
    c.execute("INSERT INTO feed_runs(source, ts, ok, total, new, error) VALUES(?,?,?,?,?,?)",
              (CT_SOURCE, now, 1 if ok else 0, found, new, None if ok else err))
    c.commit()
    return f"{ok}/{asked} Abfragen, {found} Treffer, {new} neu"


def main():
    ap = argparse.ArgumentParser(description="CT-Test: eine Abfrage ohne zu speichern")
    ap.add_argument("keyword", nargs="?", default="swisspost")
    kw = ap.parse_args().keyword
    rows = fetch_crtsh(kw)
    res = parse_rows(rows, kw, int(time.time()), allowlist())
    print(f"{kw}: {len(rows)} Zertifikate, {len(res)} Verdachtsfälle in den letzten 72 h")
    for d, (conf, ts) in sorted(res.items(), key=lambda x: -x[1][1])[:15]:
        print(" ", conf, d)


if __name__ == "__main__":
    main()
