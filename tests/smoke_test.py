"""Offline-Test: Stub für DNS/GeoIP, Beispiel-Feed, API-Abfrage. Start: python tests/smoke_test.py"""
import os
import sys
import tempfile
import time

os.environ["RADAR_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
(os.path.join(os.environ["RADAR_DATA"], "x"))
os.makedirs("static", exist_ok=True)

from radar import db
from radar.collector import ingest, parse_line, resolve_pending
from radar.attribution import attribute

LINES = [
    "https://swisspost-paket-demo.xyz/track?mail=opfer@example.org",
    "http://sbb.ticket-demo.ch/login",
    "http://dhl-sendung-demo.de/a",
    "https://laposte-colissimo-demo.top/x",
    "https://zufaellige-seite-demo.ru/login",
    "https://sites.google.com/view/abc",
    "http://raiffeisen-login-demo.at/",
]
items = [p for p in map(parse_line, LINES) if p]
assert len(items) == 6, "Plattform-Domain muss ignoriert werden"
assert attribute(*items[0])[:2] == ("CH", "Post")
assert attribute(*items[1])[:2] == ("CH", "SBB")
assert attribute(*items[2])[:2] == ("DE", "DHL")
assert attribute(*items[3])[:2] == ("FR", "La Poste")
assert attribute(*items[4])[0] is None
assert attribute(*items[5])[:2] == ("AT", "Raiffeisen AT")


class FakeGeo:
    def country(self, ip):
        return {"1.1.1.1": "US", "2.2.2.2": "NL"}.get(ip)


db.init()
now = int(time.time())
feed = {"name": "Test", "active_list": True, "first_run_baseline": False}
with db.conn() as c:
    total, new = ingest(c, feed, items, now)
    assert (total, new) == (6, 6)
    assert ingest(c, feed, items, now + 60)[1] == 0, "keine Duplikate"
    n = resolve_pending(c, FakeGeo(), now, lambda h: "1.1.1.1" if "swisspost" in h else "2.2.2.2")
    assert n == 6
    stored = [r[0] for r in c.execute("SELECT host FROM domains")]
    assert all("/" not in h and "@" not in h for h in stored), "nur Hostnamen speichern"

from fastapi.testclient import TestClient
from radar.api import app

cl = TestClient(app)
s = cl.get("/api/stats").json()
assert s["countries"]["CH"]["today"] == 2, s["countries"]["CH"]
assert s["countries"]["CH"]["origins"] == {"US": 1, "NL": 1}
assert s["unattributed_today"] == 1
f = cl.get("/api/feed?limit=5").json()["items"]
assert f and f[0]["host"].count("[.]") >= 1
assert len(cl.get("/api/meta").json()["countries"]) == 36
print("ALLE TESTS OK")

# ---- CT-Modul ----
from radar.ct import classify, parse_rows, run_ct, split_dom
assert classify("swisspost-paket-login", "swisspost") == "high"
assert classify("swisspost-solutions", "swisspost") == "medium"
assert classify("swisspost", "swisspost") is None, "offizielle Domain"
assert classify("swisspostalservice", "swisspost") is None
assert split_dom("login.shop.example.co.uk") == ("example", "example.co.uk")
rows = [{"entry_timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
         "name_value": "swisspost-paket-login.com\nwww.swisspost.ch\n*.swisspost-paket-login.com"},
        {"entry_timestamp": "2020-01-01T00:00:00", "name_value": "swisspost-alt-login.com"}]
res = parse_rows(rows, "swisspost", int(time.time()), set())
assert list(res) == ["swisspost-paket-login.com"], res
with db.conn() as c:
    out = run_ct(c, int(time.time()), fetch=lambda kw: rows if kw == "swisspost" else [],
                 sleep=lambda s: None, per_run=60)
    print("CT:", out)
cl2 = TestClient(app)
import radar.api as api
api._cache.clear()
s_all = cl2.get("/api/stats?suspects=true").json()
s_feed = cl2.get("/api/stats?suspects=false").json()
assert s_all["countries"]["CH"]["today"] == s_feed["countries"]["CH"]["today"] + 1
kinds = {i["kind"] for i in cl2.get("/api/feed?limit=20&suspects=true").json()["items"]}
assert kinds == {"feed", "suspect"}, kinds
assert any(x["name"] == "CT-Logs (crt.sh)" and x["ok"] for x in s_all["sources"])
print("CT-TESTS OK")

# ---- CT: Wiederholung und Reihenfolge ----
import requests as _rq
calls = {"n": 0}
def flaky(kw):
    if kw == "twint":
        calls["n"] += 1
        if calls["n"] == 1:
            raise _rq.HTTPError("502 Server Error: Bad Gateway")
    if kw == "swisscom":
        raise _rq.Timeout("Read timed out")
    return []
with db.conn() as c:
    c.execute("DELETE FROM ct_state")
    out = run_ct(c, int(time.time()), fetch=flaky, sleep=lambda s: None, per_run=60)
    st = {r["keyword"]: r["ok"] for r in c.execute("SELECT keyword, ok FROM ct_state")}
    assert st["twint"] == 1 and calls["n"] == 2, "502 muss einmal wiederholt werden"
    assert st["swisscom"] == 0, "Timeout bleibt Fehler"
    seen = []
    run_ct(c, int(time.time()), fetch=lambda kw: seen.append(kw) or [], sleep=lambda s: None, per_run=1)
    assert seen == ["swisscom"], seen  # fehlgeschlagener Begriff kommt zuerst
print("CT-RETRY OK")


def test_cdn():
    from radar.cdn import is_cdn
    assert is_cdn("188.114.97.12") and is_cdn("104.21.5.5") and is_cdn("2606:4700::1")
    assert not is_cdn("8.8.8.8") and not is_cdn(None) and not is_cdn("x")
    print("CDN-TEST OK")


test_cdn()
