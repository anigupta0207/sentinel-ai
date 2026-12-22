"""Sentinel AI 14.2 — compare fixed cutoffs, then collect an independent local benchmark."""
import argparse
import csv
import json
import math
import socket
import threading
import time
from collections import deque
from datetime import datetime
from fractions import Fraction
from http.server import ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import joblib
from ml.collector import collect_metrics
from ml.scoring import FEATURES, predict
from config import ROOT
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BODY = b"sentinel-lab-2"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        mode = self.server.mode
        if mode == "slow":
            time.sleep(0.8)
        self.send_response(503 if mode == "error" else 200)
        self.end_headers()
        self.wfile.write(BODY)

    def log_message(self, *args):
        pass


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


FAULTS = ("ERROR", "SLOW", "DOWN")


def summarize(groups):
    tp = sum(groups.get(k, {}).get("alerts", 0) for k in FAULTS)
    n = sum(groups.get(k, {}).get("samples", 0) for k in FAULTS)
    fp = groups.get("steady_UP", {}).get("alerts", 0)
    return Fraction(2*tp, n+tp+fp) if n else None


def collect(bundle, dest, interval=2.0):
    # A bound TCP socket without listen() gives a local connection failure.
    # No existing service is stopped, and no monitor commands are sent.
    rows = []
    window = deque(maxlen=6)
    schedule = [("UP",10),("ERROR",8),("UP",8),("SLOW",8),
                ("UP",8),("DOWN",8),("UP",8)]
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server, socket.socket() as offline:
        offline.bind(("127.0.0.1",0))
        server.mode = "normal"
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            deadline = time.monotonic()
            for expected, size in schedule:
                server.mode = {"SLOW":"slow","ERROR":"error"}.get(expected,"normal")
                port = offline.getsockname()[1] if expected=="DOWN" else server.server_port
                print("Testing",expected,"for",size,"probes",flush=True)
                for i in range(size):
                    time.sleep(max(0,deadline-time.monotonic()))
                    start = time.monotonic()
                    deadline = start+interval
                    r = collect_metrics()
                    status,code,ms = probe(port)
                    if status!=expected or (expected=="ERROR" and code!=503):
                        raise RuntimeError(f"Expected {expected}, got {status} HTTP {code}. Retry when the machine is idle.")
                    r.update(run_id=dest.name,sample_id=uuid4().hex,status=status,
                             http_code=code,latency_ms=ms)
                    window.append(r)
                    if len(window)<6:
                        score = None
                    else:
                        score = predict(bundle,list(window))
                        if score is None or not math.isfinite(score):
                            raise RuntimeError("Invalid six-sample window. Check for gaps or sleep.")
                    group = status
                    if status=="UP":
                        group = "steady_UP" if all(w["status"]=="UP" for w in window) else "UP_after_issue"
                    rows.append(dict(**r,group=group,score=score,elapsed=round(time.monotonic()-start,5)))
        finally:
            server.shutdown()
            thread.join()
    with (dest/"benchmark.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def evaluate(rows,cut):
    groups, delay, prior = {}, {}, {}
    previous = False
    for r in rows:
        if r["score"] is None:
            continue
        flag = r["score"]>=cut
        key = r["group"]
        g = groups.setdefault(key,dict(samples=0,alerts=0))
        if key in FAULTS:
            # Exactly one episode per fault in the fixed schedule.
            if not g["samples"]:
                onset = datetime.fromisoformat(r["timestamp"])
                prior[key] = previous
                delay[key] = None
            if flag and delay[key] is None:
                delay[key] = round((datetime.fromisoformat(r["timestamp"])-onset).total_seconds(),2)
        g["samples"] += 1
        g["alerts"] += flag
        previous = flag
    return dict(groups=groups,first_flag_seconds=delay,alert_before_fault=prior)


def show(cut, groups):
    f = summarize(groups)
    counts = "  ".join(f"{k} {g['alerts']}/{g['samples']}" for k,g in groups.items())
    print(f"{cut:.4f}  {counts}  F1 {float(f):.3f}" if f is not None else counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.parse_args()
    bundle = joblib.load(ROOT/"artifacts/step6.joblib")
    if list(bundle["features"])!=list(FEATURES):
        p.error("Feature mismatch. Check Step 6.")
    cuts = sorted({float(bundle["threshold"]),0.35,0.40,0.50})
    dest=ROOT/"reports/step14_2"/uuid4().hex[:12]
    dest.mkdir(parents=True)
    print("Starting isolated benchmark. Allow about two minutes.")
    rows = collect(bundle,dest)
    fresh = {c:evaluate(rows,c) for c in cuts}
    print("\nFresh local benchmark. Counts are flags / scored samples.")
    for c,item in fresh.items():
        show(c,item["groups"])
        print("  First flagged sample in seconds",item["first_flag_seconds"])
        print("  Already alerting before fault",item["alert_before_fault"])
    result=dict(model=bundle["name"],original_threshold=float(bundle["threshold"]),

                benchmark=fresh,notes="UP_after_issue excluded from F1. Null delay means missed. One episode per fault. Times from first affected sample.")
    (dest/"results.json").write_text(json.dumps(result,indent=2))
    print("Saved",dest,"| No live settings changed")


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,RuntimeError,KeyError) as exc:
        raise SystemExit(f"Benchmark stopped: {exc}") from None
