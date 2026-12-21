"""Offline feature preparation. Run python dataset.py or pass --db PATH."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd

PCTS = ["cpu_pct", "mem_pct", "disk_pct"]
FEATURES = ["cpu_mean", "cpu_peak", "mem_mean", "mem_change", "disk_mean",
            "latency_median", "latency_peak", "failed_fraction", "missing_fraction"]


def simulate(seed=42):
    """12 independent synthetic sessions. Each tick represents two seconds."""
    rng = np.random.default_rng(seed)
    rows = []
    for run in range(12):
        start = pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(hours=run)
        for tick in range(300):
            # Schedule faults before generating observations. Early runs stay clean.
            fault = "normal"
            if run >= 6:
                for onset, kind in [(65, "delay"), (145, "errors"), (235, "outage")]:
                    if onset <= tick < onset + 20:
                        fault = kind
            load = np.sin(tick / 23) * 12 + (25 if 15 <= tick < 45 else 0)
            cpu = np.clip(32 + load + rng.normal(0, 4), 0, 100)
            mem = 50 + run % 3 + rng.normal(0, 1.2)
            latency = max(1, 38 + load * 0.7 + rng.normal(0, 7))
            code = 200
            if fault == "delay":
                latency += rng.uniform(350, 950)
            if fault == "errors" and rng.random() < 0.8:
                code = 503
            if fault == "outage":
                code = latency = None
            state = ("DOWN" if code is None else "ERROR" if code != 200
                     else "SLOW" if latency >= 500 else "UP")
            rows.append(dict(sample_id=f"{run}-{tick}", run_id=f"demo-{run:02}",
                             timestamp=start + pd.Timedelta(seconds=tick * 2),
                             cpu_pct=cpu, mem_pct=mem, disk_pct=55 + (run % 3) / 10,
                             http_code=code, latency_ms=latency, status=state, scenario=fault))
    return pd.DataFrame(rows)


def extract(path):
    path = Path(path).expanduser().resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        df = pd.read_sql_query("SELECT * FROM metrics", db)
    df["scenario"] = "unlabelled"
    return df


def clean(raw):
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df.timestamp, utc=True, errors="coerce", format="mixed")
    good = df[["sample_id", "run_id", "timestamp"]].notna().all(axis=1)
    for col in PCTS + ["http_code", "latency_ms"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in PCTS:
        good &= df[col].between(0, 100)
    down = df.status.eq("DOWN")
    valid = (df.http_code.between(100, 599) & df.http_code.mod(1).eq(0)
             & df.latency_ms.ge(0) & np.isfinite(df.latency_ms))
    good &= ((down & raw.http_code.isna() & raw.latency_ms.isna()) |
             (valid & (df.status.eq("ERROR") |
                       (df.http_code.eq(200) & ((df.status.eq("UP") & df.latency_ms.lt(500)) |
                                               (df.status.eq("SLOW") & df.latency_ms.ge(500)))))))
    df = df.loc[good].drop_duplicates("sample_id").sort_values("timestamp")
    return df.reset_index(drop=True)


def prepare(df):
    # Split whole sessions before rolling. Never use an observation from another run.
    ids = df.run_id.unique()
    n = len(ids)
    a, b = min(n - 2, max(1, n // 2)), min(n - 1, max(2, 3 * n // 4))
    parts = []
    for i, rid in enumerate(ids):
        run = df[df.run_id == rid].copy()
        run["split"] = "explore" if n < 3 else "train" if i < a else "validation" if i < b else "test"
        # Reset after a long gap. Each full window uses six observations including now.
        for _, g in run.groupby(run.timestamp.diff().dt.total_seconds().gt(10).cumsum()):
            if len(g) < 6:
                continue
            out = g[["timestamp", "run_id", "split", "scenario"]].copy()
            out["cpu_mean"] = g.cpu_pct.rolling(6).mean()
            out["cpu_peak"] = g.cpu_pct.rolling(6).max()
            out["mem_mean"] = g.mem_pct.rolling(6).mean()
            out["mem_change"] = g.mem_pct.diff(5)
            out["disk_mean"] = g.disk_pct.rolling(6).mean()
            latency = g.latency_ms.rolling(6, min_periods=1)
            out["latency_median"] = latency.median()
            out["latency_peak"] = latency.max()
            out["failed_fraction"] = g.http_code.ge(400).rolling(6).mean()
            out["missing_fraction"] = g.latency_ms.isna().rolling(6).mean()
            parts.append(out.iloc[5:])
    if not parts:
        return pd.DataFrame(columns=["timestamp","run_id","split","scenario"] + FEATURES)
    return pd.concat(parts, ignore_index=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, help="Read Step 3 database instead of generating demo data")
    args = parser.parse_args()
    raw = extract(args.db) if args.db else simulate()
    source = "local" if args.db else "synthetic"
    df = clean(raw)
    if df.empty:
        raise SystemExit("No valid readings. Start the monitor and check /summary.")
    out = Path("reports") / source
    out.mkdir(parents=True, exist_ok=True)
    windows = prepare(df)
    df.to_csv(out / "clean.csv", index=False)
    windows.to_csv(out / "windows.csv", index=False)
    df[PCTS + ["latency_ms"]].describe().T.to_csv(out / "statistics.csv")
    summary = (f"Source: {source}\nRaw: {len(raw)} | Removed: {len(raw)-len(df)} | Clean: {len(df)}\n"
               f"Sessions: {df.run_id.nunique()} | Missing latency: {df.latency_ms.isna().sum()}\n"
               f"Windows: {len(windows)}\n{windows.split.value_counts().to_string()}\n"
               f"{df.status.value_counts().to_string()}\n")
    if df.run_id.nunique() < 3:
        summary += "Exploration only. Collect at least three separate sessions for splitting.\n"
    if windows.empty:
        summary += "Need six readings in a session without gaps over ten seconds.\n"
    (out / "summary.txt").write_text(summary)
    print(summary, out)
    from plots import report
    report(df, source, out)


if __name__ == "__main__":
    main()
