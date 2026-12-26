import time
from bisect import bisect_right
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .config import BASE, COUNTRIES, CT_SOURCE, FEEDS, GLOBAL, TZ, brand_count

db.init()
app = FastAPI(title="Phishing Radar Europa")
_cache = {}


def cached(key, ttl, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


def compute_stats(suspects):
    T = "domains" if suspects else "(SELECT * FROM domains WHERE kind='feed')"
    now = datetime.now(ZoneInfo(TZ))
    mid = now.replace(hour=0, minute=0, second=0, microsecond=0)
    t0, now_ts = int(mid.timestamp()), int(now.timestamp())
    bounds = [int((mid - timedelta(days=k)).timestamp()) for k in range(6, 0, -1)] + [t0]
    out = {c: {"today": 0, "week": [0] * 6, "life_h": None, "life_n": 0, "brands": {}, "origins": {}}
           for c in COUNTRIES}
    with db.conn() as c:
        for r in c.execute(f"SELECT target_country tc, first_seen ts FROM {T} WHERE baseline=0 "
                           "AND target_country IS NOT NULL AND first_seen>=?", (bounds[0],)):
            if r["tc"] not in out:
                continue
            i = bisect_right(bounds, r["ts"]) - 1
            if i == 6:
                out[r["tc"]]["today"] += 1
            elif i >= 0:
                out[r["tc"]]["week"][i] += 1
        for r in c.execute(f"SELECT target_country tc, brand b, COUNT(*) n FROM {T} WHERE baseline=0 "
                           "AND first_seen>=? AND target_country IS NOT NULL AND brand IS NOT NULL "
                           "GROUP BY 1,2", (t0,)):
            if r["tc"] in out:
                out[r["tc"]]["brands"][r["b"]] = r["n"]
        for r in c.execute(f"SELECT target_country tc, host_country hc, COUNT(*) n FROM {T} WHERE baseline=0 "
                           "AND first_seen>=? AND target_country IS NOT NULL AND host_country IS NOT NULL "
                           "GROUP BY 1,2", (t0,)):
            if r["tc"] in out:
                out[r["tc"]]["origins"][r["hc"]] = r["n"]
        for r in c.execute("SELECT target_country tc, AVG(last_active-first_seen)/3600.0 h, COUNT(*) n "
                           "FROM domains WHERE baseline=0 AND last_active IS NOT NULL AND last_active<? "
                           "AND first_seen>=? AND target_country IS NOT NULL GROUP BY 1",
                           (now_ts - 86400, now_ts - 30 * 86400)):
            if r["tc"] in out:
                out[r["tc"]]["life_h"], out[r["tc"]]["life_n"] = round(r["h"], 1), r["n"]
        all_today = c.execute(f"SELECT COUNT(*) FROM {T} WHERE baseline=0 AND first_seen>=?", (t0,)).fetchone()[0]
        attributed = c.execute(f"SELECT COUNT(*) FROM {T} WHERE baseline=0 AND first_seen>=? "
                               "AND target_country IS NOT NULL", (t0,)).fetchone()[0]
        sources = []
        for name in [f["name"] for f in FEEDS] + [CT_SOURCE]:
            r = c.execute("SELECT * FROM feed_runs WHERE source=? ORDER BY ts DESC LIMIT 1", (name,)).fetchone()
            sources.append({"name": name, "ts": r["ts"] if r else None, "ok": bool(r["ok"]) if r else None,
                            "total": r["total"] if r else None, "new": r["new"] if r else None})
    return {"generated": now_ts, "countries": out, "total_today_all": all_today,
            "unattributed_today": all_today - attributed, "sources": sources}


@app.get("/api/meta")
def meta():
    return {"countries": [{"code": c, "name": n, "tld": t, "brands": brand_count(c), "global": len(GLOBAL)}
                          for c, (n, t) in COUNTRIES.items()]}


@app.get("/api/stats")
def stats(suspects: bool = False):
    return cached(f"stats{suspects}", 15, lambda: compute_stats(suspects))


@app.get("/api/feed")
def feed(limit: int = Query(60, ge=1, le=200), suspects: bool = False):
    def q():
        extra = "" if suspects else " AND kind='feed'"
        with db.conn() as c:
            rows = c.execute("SELECT id, host, target_country, brand, host_country, sources, first_seen, kind "
                             "FROM domains WHERE baseline=0 AND target_country IS NOT NULL" + extra +
                             " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return {"items": [{"id": r["id"], "host": r["host"].replace(".", "[.]"), "target": r["target_country"],
                           "brand": r["brand"], "host_country": r["host_country"], "kind": r["kind"],
                           "source": r["sources"].split(",")[0], "first_seen": r["first_seen"]} for r in rows]}
    return cached(f"feed{limit}{suspects}", 5, q)


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
