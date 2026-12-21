# SentinelAI • Step 2
Keep your old project intact. This folder includes Lab 1. Open the extracted sentinel-ai-step2 folder in VS Code. Python 3.10+ recommended. macOS commands below.

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
```
On each additional terminal activate the same virtual environment from this folder.

## Experiment 1 • Observe independently
In terminal A run `python server.py`. In terminal B run `python monitor.py`. Visit http://127.0.0.1:8765/health to see the response. Type each command into the running server in A and press Enter. Wait for two readings between changes.

- normal returns HTTP 200 and the expected body.
- slow delays the response by 800 ms. The monitor labels successful responses taking 500 ms or longer SLOW.
- error returns HTTP 503. The process is alive and the service reports an error.
- crash ends the disposable process with exit code 42. Watch B continue to record DOWN. Start server.py again in A and watch B return to UP.

Stop both with Ctrl+C before the next experiment. If port 8765 is busy, pass --port 8877 to both programs. The server only listens on loopback.

## Experiment 2 • Controlled recovery
Run `python monitor.py --manage` in one terminal, with no separate server running. The child shares terminal input. Once UP appears, type crash and press Enter even while the monitor prints messages. After three consecutive DOWN readings, the supervisor confirms the simulated exit code, restarts the child once and requires three consecutive UP readings to report RECOVERED. A second crash leads to MANUAL_REVIEW. Stop with Ctrl+C. The restart budget resets on a new run. Only the child launched by this monitor can be restarted. Other exits, timeouts on a live child and HTTP errors do not trigger a restart.

## Read your evidence
Each monitoring session creates runs/<run_id>/metrics.csv and events.jsonl. Rows are flushed on each sample. Each JSON line records a state change or recovery event with UTC time. Missing HTTP code and latency mean the monitor failed to complete the request. DOWN can also mean a timeout or network problem. A probe checks one endpoint, not every application function.

Read collector.py first. It measures machine-wide CPU over half a second plus RAM and disk usage. Then follow probe() in monitor.py. It uses a monotonic clock for elapsed time and a two-second socket timeout. The monitor loop targets a two-second start interval. Use --interval 5 for five seconds. Slow cycles may skip samples. The CSV timestamp is taken just before the probe. server.py handles HTTP on a thread while the main thread accepts local commands. The main guard prevents launching the service when the monitor imports BODY.

## ML exercise
Compare CPU at UP and DOWN. Compare latency at UP and SLOW. If predicting status, exclude status and avoid trivial label leakage from the same rules used to generate it. In later labs, record independent fault timings, split by run, and compute rolling features using past samples only. These exercises use fixed rules. No trained model is included.
