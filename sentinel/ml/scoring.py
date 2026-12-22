import numpy as np
import pandas as pd


PCTS = ["cpu_pct", "mem_pct", "disk_pct"]
FEATURES = ["cpu_mean", "cpu_peak", "mem_mean", "mem_change", "disk_mean",
            "latency_median", "latency_peak", "failed_fraction", "missing_fraction"]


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


def score(model, frame, supervised):
    x = frame[FEATURES]
    return model.predict_proba(x)[:,1] if supervised else -model.score_samples(x)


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
