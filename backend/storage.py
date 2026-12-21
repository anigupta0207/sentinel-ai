from contextlib import contextmanager
from pathlib import Path
import os
import sqlite3

DATA = Path(os.getenv("SENTINEL_DATA", Path(__file__).resolve().parents[1] / "data"))


@contextmanager
def connect(name="sentinel.db"):
    DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / name, timeout=3)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS metrics(
            sample_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, timestamp TEXT NOT NULL,
            cpu_pct REAL NOT NULL, mem_pct REAL NOT NULL, disk_pct REAL NOT NULL,
            status TEXT NOT NULL, http_code INTEGER, latency_ms REAL
        );
        CREATE INDEX IF NOT EXISTS by_time ON metrics(timestamp);
        CREATE INDEX IF NOT EXISTS by_run ON metrics(run_id, timestamp);
        """)
