# SentinelAI • Step 3
A local FastAPI telemetry backend for your existing monitor. Python 3.10+ required. Keep your earlier folders and CSV files. This release starts a fresh database.

## Run on macOS
Open the extracted sentinel-ai-step3 folder in VS Code. Stop previous lab processes on ports 8765 and 8000. Run these commands in terminal A.
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Visit http://127.0.0.1:8000/health to check database access. Open http://127.0.0.1:8000/docs for Swagger UI. An empty list at /metrics is normal before the first upload.

Open terminal B in the same folder.
```bash
source .venv/bin/activate
python monitor.py --manage
```
This starts the local demo service on port 8765 and a separate monitor. Enter commands in B even as the output scrolls. Start with slow, then error, normal and crash, leaving 6 seconds between commands. Wait for RECOVERED. A second simulated crash requires manual review. Only exit code 42 of the managed child permits a restart. A DOWN probe alone cannot authorize it. To use a manually managed service, run python server.py separately and omit --manage.

## Follow one reading
1. collector.py reads CPU, memory and disk. monitor.py checks the demo endpoint and adds a run ID, unique sample ID and probe result. It flushes the CSV and places a copy in data/outbox.db.
2. sender.py runs in a background thread. It posts JSON to /metrics with X-Agent-Key from data/agent.key. The API creates that file automatically. Keep it private. Both processes use the same project folder.
3. backend/main.py validates the payload with Pydantic. A DOWN row has null latency and HTTP code. A completed 503 response is ERROR. Invalid data returns 422. Missing or incorrect credentials return 401.
4. backend/storage.py defines the SQLite table and indexes. A primary key makes repeating an identical POST safe. Conflicting data with the same ID returns 409. The sender removes the queue entry after acknowledgement.
5. In Swagger, expand GET /metrics, click Try it out, set limit to 5 and click Execute. Try status DOWN. GET /summary counts samples, not distinct incidents. Both accept run_id. Refresh the browser to see new data. The events.jsonl file remains local.

## Offline exercise
Stop only terminal A with Ctrl+C. Leave B running for 10 seconds and watch the queue warning. Restart Uvicorn in A. Allow 10 seconds for reconnection. Check /summary and /metrics. The monitor retries with delays up to eight seconds. If stopped, queued samples resume on the next monitor launch. To count pending rows from the project folder, use:
```bash
python -c "import sqlite3; print(sqlite3.connect('data/outbox.db').execute('SELECT COUNT(*) FROM pending').fetchone())"
```
A count of zero after syncing means no pending rows. Stop B and then A with Ctrl+C.

## Scope
Local single-user teaching lab. Reads are open to local clients. Keep the API bound to loopback. Use one monitor per project directory. Persistent rejection of a queued row blocks later uploads until investigated. Storage has no automatic retention limit. Do not publish data/, runs/ or credentials. CSV and SQLite are separate writes. An abrupt shutdown between them can leave a CSV-only reading. Model training and automatic diagnosis come later.
