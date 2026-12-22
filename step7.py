"""Live advisory scoring. Run alongside monitor.py from the same project folder."""
import argparse
import csv
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from uuid import uuid4
import joblib
import pandas as pd
from dataset import FEATURES, prepare, clean
from step6 import score


def predict(bundle, readings):
    frame = pd.DataFrame(readings).replace({"http_code":{"":None}, "latency_ms":{"":None}})
    frame["scenario"] = "unlabelled"
    frame = clean(frame)
    if len(frame) != 6 or frame.run_id.nunique() != 1:
        return None
    windows = prepare(frame)
    if windows.empty:
        return None
    return float(score(bundle["model"], windows, bundle["supervised"])[0])


def follow(path, bundle, replay):
    output = Path("reports/step7")
    output.mkdir(exist_ok=True, parents=True)
    target = output / f"{path.parent.name}-{uuid4().hex[:8]}.csv"
    print("Reading", path, "| Saving", target, flush=True)
    history = deque(maxlen=6)
    with path.open(newline="") as src, target.open("x",newline="") as dst:
        writer = csv.writer(dst)
        writer.writerow(["timestamp","run_id","sample_id","status","model","score","threshold","prediction"])
        fields = None
        stale = False
        while True:
            pos = src.tell()
            line = src.readline()
            if not line.endswith("\n"):
                src.seek(pos)
                if replay:
                    return
                if not stale and datetime.now().timestamp()-path.stat().st_mtime > 10:
                    print("STALE: no new readings. Restart Step 7 for a new monitor session.", flush=True)
                    stale = True
                sleep(.25)
                continue
            values = next(csv.reader([line]))
            if fields is None:
                fields = values
                continue
            stale = False
            row = dict(zip(fields,values))
            stamp = datetime.fromisoformat(row["timestamp"])
            if history and not 0 < (stamp - datetime.fromisoformat(history[-1]["timestamp"])).total_seconds() <= 10:
                history.clear()
            history.append(row)
            if not replay and (datetime.now(timezone.utc)-stamp).total_seconds() > 10:
                continue
            if len(history) < 6:
                print(f"Collecting {len(history)}/6",flush=True)
                continue
            value = predict(bundle, list(history))
            if value is None:
                print("Insufficient valid readings", flush=True)
                continue
            alert = "ANOMALY" if value >= bundle["threshold"] else "NORMAL"
            writer.writerow([row["timestamp"],row["run_id"],row["sample_id"],row["status"],
                             bundle["name"], value, bundle["threshold"], alert])
            dst.flush()
            print(f"{stamp:%H:%M:%S} UTC | HTTP {row['status']} | ML {alert} | score {value:.3f}",flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path, help="Score a completed monitor metrics.csv and exit")
    args = parser.parse_args()
    artifact = Path("artifacts/step6.joblib")
    if not artifact.is_file():
        raise SystemExit("Run python step6.py in this folder first.")
    # Only load the artifact produced locally by your own Step 6 script.
    bundle = joblib.load(artifact)
    if list(bundle["features"]) != list(FEATURES):
        raise SystemExit("Feature mismatch. Retrain using python step6.py.")
    print(f"{bundle['name']} | threshold {bundle['threshold']:.3f} | advisory only",flush=True)
    if args.replay:
        return follow(args.replay, bundle, True)
    print("Waiting for a recent runs/*/metrics.csv from monitor.py ...",flush=True)
    while True:
        files = list(Path("runs").glob("*/metrics.csv"))
        if files:
            path = max(files, key=lambda f:f.stat().st_mtime)
            if datetime.now().timestamp()-path.stat().st_mtime < 10:
                return follow(path, bundle, False)
        sleep(.5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Scoring stopped.")
