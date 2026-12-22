"""Read reports for one run at a time. No Docker or model access required."""
import csv
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Response, HTTPException
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from config import ROOT, APP

app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost","127.0.0.1","testserver"])


def records(path):
    if not path.is_file():
        return []
    with path.open(newline="") as file:
        return [r for r in csv.DictReader(file) if None not in r.values()]


def number(v):
    if not v:
        return None
    n=float(v)
    return n if math.isfinite(n) else None


def stamp(t):
    return datetime.fromisoformat(t).timestamp()


def audit(path):
    events, incidents, starts = [], [], {}
    for line in path.read_text().splitlines(keepends=True):
        if not line.endswith("\n") or not line.strip():
            continue
        e = json.loads(line)
        t, kind = e["time"], e["event"]
        seconds = stamp(t)
        n = e.get("number")
        detail = e.get("tool", e.get("status", e.get("recommendation","")))
        result = e.get("result") or {}
        if kind == "simulated_crash":
            starts[n] = seconds
            detail = f"Incident {n}"
        elif kind == "incident_outcome":
            elapsed = seconds - starts[n] if n in starts else None
            incidents.append(dict(number=n, outcome=str(e["outcome"]), seconds=elapsed))
            detail = f"#{n} · {e['outcome']}"
        elif kind == "tool_result":
            if result.get("denied"):
                detail += " · denied"
            elif "ExitCode" in result:
                detail += f" · exit {result['ExitCode']}"
            elif result.get("started"):
                detail += " · started"
            elif result.get("terminal"):
                detail += " · " + str(result["terminal"])
        events.append(dict(time=t, event=str(kind), detail=str(detail)))
    return dict(run=path.parent.name, events=events, incidents=incidents,
                incident=max(starts,default=0))


def snapshot(root,run=""):
    logs = [p for version in ("step14_3","step14_4")
            for p in (root/"reports"/version).glob("*/audit.jsonl")
            if re.fullmatch("[a-f0-9]{12}",p.parent.name) and not p.parent.is_symlink()]
    dirs = {p.parent.name:p.parent for p in sorted(logs,key=lambda p:p.stat().st_mtime_ns,reverse=True)}
    if run and run not in dirs:
        raise HTTPException(404,"Unknown run")
    run = run or next(iter(dirs),"")
    data = dict(now=datetime.now(timezone.utc).isoformat(),runs=list(dirs),run=run,samples=[],
                audits=[],warnings=[],ml=None,diagnosis=None,phase="",finished=False)
    if not run:
        return data
    folder=dirs[run]
    data["source"]=folder.parent.name
    try:
        a=audit(folder/"audit.jsonl")
        data["audits"]=[a]
        stages={"initializing":"Building demo","simulated_crash":"Crash simulated","diagnosis":"Diagnosis ready",
                "retrieval":"History retrieved","restart_authorized":"Restart authorized",
                "lab_pass":"Lab passed","lab_failed":"Lab failed","cleanup_failed":"Check Docker cleanup",
                "incident_outcome":"Outcome recorded","manual_review":"Manual review"}
        phase=next((e["event"] for e in reversed(a["events"]) if e["event"] in stages),"")
        data["phase"]=stages.get(phase,"Collecting baseline")
        data["finished"]=phase in ("lab_pass","lab_failed","cleanup_failed")
        for row in records(folder/"metrics.csv")[-180:]:
            if row["run_id"]!=run:
                raise ValueError("Run mismatch")
            data["samples"].append({**{k:row[k] for k in ("timestamp","status","run_id","sample_id")},
                **{k:number(row[k]) for k in ("cpu_pct","mem_pct","disk_pct","latency_ms")}})
        samples=data["samples"]
        scores=records(folder/"scores.csv")
        if scores and samples and scores[-1]["run_id"]==run and scores[-1]["sample_id"]==samples[-1]["sample_id"]:
            data["ml"]=scores[-1]
        n=a["incident"]
        path=folder/f"diagnosis-{n}.json"
        if n and path.exists():
            doc=json.loads(path.read_text())
            d=doc["diagnosis"]
            data["diagnosis"]=dict(run=run,incident=n,summary=d["summary"],action=d["recommendation"],
                severity=d["severity"],cause=d["suspected_cause"],history=[r["id"] for r in doc["historical_incidents"]])
    except (ValueError,KeyError,OSError,TypeError,AttributeError,csv.Error):
        data["warnings"].append("Incomplete report. Retrying on refresh.")
    return data


@app.get("/api/dashboard")
def dashboard(response:Response,run:str=""):
    response.headers["Cache-Control"]="no-store"
    return snapshot(ROOT,run)


app.mount("/",StaticFiles(directory=APP/"frontend/dist",html=True))
