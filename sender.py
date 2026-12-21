"""Local durable queue. Only remove samples after backend acknowledgement."""
import json
from threading import Event, Thread
import httpx
from backend import storage

QUEUE = "outbox.db"


def enqueue(row):
    with storage.connect(QUEUE) as db:
        db.execute("CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY, body TEXT)")
        db.execute("INSERT INTO pending VALUES (?,?)", (row["sample_id"], json.dumps(row)))


def deliver(client):
    with storage.connect(QUEUE) as db:
        db.execute("CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY, body TEXT)")
        item = db.execute("SELECT * FROM pending ORDER BY rowid LIMIT 1").fetchone()
    if item is None:
        return False
    key = (storage.DATA / "agent.key").read_text().strip()
    response = client.post("/metrics", json=json.loads(item["body"]), headers={"X-Agent-Key": key})
    response.raise_for_status()
    if response.json().get("sample_id") != item["id"]:
        raise ValueError("Unexpected acknowledgement")
    with storage.connect(QUEUE) as db:
        db.execute("DELETE FROM pending WHERE id=?", (item["id"],))
    return True


def worker(stop):
    delay = 1
    online = None
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=2, trust_env=False) as client:
        while not stop.is_set():
            try:
                if not deliver(client):
                    stop.wait(0.25)
                    continue
                if not online:
                    print("API connected • sample saved", flush=True)
                online, delay = True, 1
            except (httpx.HTTPError, OSError, ValueError) as error:
                if online is not False:
                    print("Upload paused. Saved in outbox.", error, flush=True)
                online = False
                stop.wait(delay)
                delay = min(8, delay * 2)


def start():
    stop = Event()
    thread = Thread(target=worker, args=(stop,), daemon=True)
    thread.start()
    return stop
