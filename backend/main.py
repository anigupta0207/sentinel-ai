import secrets
from contextlib import asynccontextmanager
from datetime import timezone
from typing import Literal, Annotated
from uuid import UUID
from fastapi import FastAPI, HTTPException, Query, Security
from fastapi.security import APIKeyHeader
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from backend import storage

Percent = Annotated[float, Field(ge=0, le=100)]
Status = Literal["UP", "SLOW", "ERROR", "DOWN"]


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sample_id: UUID
    run_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    timestamp: AwareDatetime
    cpu_pct: Percent
    mem_pct: Percent
    disk_pct: Percent
    status: Status
    http_code: int | None = Field(ge=100, le=599)
    latency_ms: float | None = Field(ge=0)

    @model_validator(mode="after")
    def check_probe(self):
        if self.status == "DOWN":
            if self.http_code is not None or self.latency_ms is not None:
                raise ValueError("DOWN requires null code and latency")
        elif self.http_code is None or self.latency_ms is None:
            raise ValueError("A completed probe requires code and latency")
        elif self.status in ("UP", "SLOW"):
            if self.http_code != 200 or (self.latency_ms >= 500) != (self.status == "SLOW"):
                raise ValueError("Check HTTP status and 500 ms threshold")
        return self


@asynccontextmanager
async def lifespan(app):
    storage.initialize()
    path = storage.DATA / "agent.key"
    if not path.exists():
        path.touch(mode=0o600, exist_ok=False)
        path.write_text(secrets.token_hex(32))
    app.state.key = path.read_text().strip()
    if not app.state.key:
        raise RuntimeError("Empty agent.key")
    yield


app = FastAPI(title="SentinelAI local telemetry", lifespan=lifespan)
key_header = APIKeyHeader(name="X-Agent-Key", auto_error=False)


@app.get("/health")
def health():
    with storage.connect() as db:
        db.execute("SELECT 1 FROM metrics LIMIT 1")
    return {"backend": "ready"}


@app.post("/metrics")
def ingest(sample: Sample, key: str = Security(key_header)):
    if not key or not secrets.compare_digest(key.encode(), app.state.key.encode()):
        raise HTTPException(401, "Invalid agent key")
    row = sample.model_dump(mode="json")
    row["timestamp"] = sample.timestamp.astimezone(timezone.utc).isoformat(timespec="microseconds")
    with storage.connect() as db:
        inserted = db.execute("""
            INSERT INTO metrics VALUES (:sample_id,:run_id,:timestamp,:cpu_pct,
            :mem_pct,:disk_pct,:status,:http_code,:latency_ms)
            ON CONFLICT(sample_id) DO NOTHING""", row).rowcount
        if not inserted:
            old = db.execute("SELECT * FROM metrics WHERE sample_id=?", (row["sample_id"],)).fetchone()
            if dict(old) != row:
                raise HTTPException(409, "Sample ID already used with different data")
    return {"sample_id": row["sample_id"], "result": "stored" if inserted else "duplicate"}


@app.get("/metrics")
def recent(limit: int = Query(20, ge=1, le=500), run_id: str | None = None,
           status: Status | None = None):
    with storage.connect() as db:
        rows = db.execute("""SELECT * FROM metrics WHERE (? IS NULL OR run_id=?)
            AND (? IS NULL OR status=?) ORDER BY timestamp DESC, rowid DESC LIMIT ?""",
            (run_id, run_id, status, status, limit))
        return [dict(row) for row in rows]


@app.get("/summary")
def summary(run_id: str | None = None):
    with storage.connect() as db:
        counts = dict(db.execute("""SELECT status, COUNT(*) FROM metrics
            WHERE (? IS NULL OR run_id=?) GROUP BY status""", (run_id, run_id)))
    return {"total": sum(counts.values()), "by_status": counts}
