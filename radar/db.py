import sqlite3
from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS domains(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  host TEXT UNIQUE NOT NULL,
  first_seen INTEGER NOT NULL,
  last_seen INTEGER NOT NULL,
  last_active INTEGER,
  sources TEXT NOT NULL,
  target_country TEXT,
  brand TEXT,
  attribution TEXT,
  ip TEXT,
  host_country TEXT,
  resolved INTEGER NOT NULL DEFAULT 0,
  resolved_at INTEGER,
  baseline INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_first ON domains(first_seen);
CREATE INDEX IF NOT EXISTS ix_target ON domains(target_country, first_seen);
CREATE TABLE IF NOT EXISTS feed_runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL, ts INTEGER NOT NULL, ok INTEGER NOT NULL,
  total INTEGER, new INTEGER, error TEXT
);
"""


def conn():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init():
    with conn() as c:
        c.executescript(SCHEMA)
        cols = {r[1] for r in c.execute("PRAGMA table_info(domains)")}
        if "kind" not in cols:
            c.execute("ALTER TABLE domains ADD COLUMN kind TEXT NOT NULL DEFAULT 'feed'")
        if "confidence" not in cols:
            c.execute("ALTER TABLE domains ADD COLUMN confidence TEXT")
        c.execute("CREATE TABLE IF NOT EXISTS ct_state(keyword TEXT PRIMARY KEY, last_run INTEGER, ok INTEGER, error TEXT)")
