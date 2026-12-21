"""Continuous local probes with optional supervision of one demo child."""
import sender
import argparse
import csv
import json
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPException
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4
from collector import collect_metrics
from server import BODY


def probe(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=2)
    start = time.monotonic()
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        body = response.read(64)
        ms = round((time.monotonic() - start) * 1000, 2)
        if response.status != 200 or body != BODY:
            return "ERROR", response.status, ms
        return ("SLOW" if ms >= 500 else "UP"), response.status, ms
    except (OSError, HTTPException):
        return "DOWN", None, None
    finally:
        conn.close()


def launch(port):
    return subprocess.Popen([sys.executable, str(Path(__file__).with_name("server.py")),
                             "--port", str(port)])


def monitor(port, interval, manage):
    run_id = uuid4().hex[:12]
    folder = Path("runs") / run_id
    folder.mkdir(parents=True)
    print(f"Output: {folder} | Ctrl+C to stop", flush=True)
    child = None
    previous = None
    failures = successes = attempts = 0
    verifying = False
    deadline = time.monotonic()
    stop_upload = sender.start()
    try:
        with (folder / "metrics.csv").open("x", newline="") as metrics, (folder / "events.jsonl").open("x") as events:
            def event(kind):
                record = dict(timestamp=datetime.now(timezone.utc).isoformat(),
                              run_id=run_id, event=kind)
                print(json.dumps(record), file=events, flush=True)
                print(kind, flush=True)

            writer = None
            if manage:
                child = launch(port)
            while True:
                row = collect_metrics()
                state, code, ms = probe(port)
                row.update(sample_id=str(uuid4()), run_id=run_id, status=state, http_code=code, latency_ms=ms)
                if writer is None:
                    writer = csv.DictWriter(metrics, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                metrics.flush()
                sender.enqueue(row)
                print(f"{state} | CPU {row['cpu_pct']}% | HTTP {code} | latency {ms} ms", flush=True)
                if state != previous:
                    event("STATE_" + state)
                    previous = state
                failures = failures + 1 if state == "DOWN" else 0
                successes = successes + 1 if state == "UP" else 0
                if verifying and successes >= 3:
                    event("RECOVERED")
                    verifying = False
                if child and failures == 3:
                    if child.poll() == 42 and attempts == 0:
                        attempts += 1
                        event("RESTART_ONCE")
                        child = launch(port)
                        verifying = True
                        failures = 0
                    else:
                        verifying = False
                        event("MANUAL_REVIEW")
                deadline += interval
                now = time.monotonic()
                if deadline < now:
                    deadline = now + interval
                time.sleep(max(0, deadline - now))
    except KeyboardInterrupt:
        print("Monitoring stopped")
    finally:
        stop_upload.set()
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--interval", type=float, default=2)
    parser.add_argument("--manage", action="store_true", help="Start a private demo child and allow one simulated crash recovery")
    args = parser.parse_args()
    if not 1 <= args.interval <= 3600 or not 1 <= args.port <= 65535:
        parser.error("Choose 1–3600 seconds and a port from 1 to 65535")
    monitor(args.port, args.interval, args.manage)
