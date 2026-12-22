# Sentinel AI • Step 14.4

Keep this folder at sentinel-ai-release/sentinel, alongside the existing artifacts and reports directories. Use your original Python 3.12 environment so the model matches its training libraries. Do not load untrusted joblib files. Run the following from the repository root after training.

    source .venv/bin/activate
    python sentinel/run.py --self-test
    python sentinel/run.py

Open http://127.0.0.1:8014 to inspect Step 14.3 and 14.4 runs. The default mode is read-only. Select a run to see its metrics and latest incident diagnosis. The terminal shows the report folder. Stop with Ctrl+C before switching modes.

## Integrated local deployment

Start Docker Desktop and Ollama with qwen2.5:7b and nomic-embed-text installed. Use a local Docker context. Keep artifacts/step6.joblib and the reports from earlier runs if available. In the same environment run

    python sentinel/run.py --demo

This starts the dashboard and runs the controlled two-crash exercise. Use --port 8015 if needed. Open the URL displayed in the terminal. The test builds a disposable image, targets only its own loopback container and removes the lab resources in cleanup. It may need network access for the Python base image. Allow several minutes for local inference. After lab_pass, the dashboard stays available until Ctrl+C. A final DOWN reading is expected because the second crash consumes no new restart. Escalation is local and sends no messages. If a model request fails, inspect the terminal and audit before retrying. A failed experiment may finish without keeping the dashboard open. Use the default command to reopen it.

## Architecture

- run.py starts the application. config.py defines model, cutoff and local port.
- agent/lab.py controls Docker and writes per-run reports to reports/step14_4. The controller checks ownership, inspection, three failed probes, exit code 42, OOM status and the one-restart limit. The alert cutoff is 0.35 for this lab only. The dashboard cannot issue commands.
- agent/rag.py validates local model responses. agent/tools.py permits four named tools. History retrieval ranks prior successful local audit summaries by embedding cosine similarity.
- agent/sampling.py runs model calls on a worker while collecting additional telemetry at an approximate two-second cadence. Sampling is best effort during model calls. Explicit tool checks remain separate. Host CPU, memory and disk come from the Python host. HTTP health comes from the demo container. This is a bounded exercise, not an always-on production monitor.
- ml/ contains the six-sample scoring functions. Tests use the real local scoring artifact with simulated model and Docker responses. Temporary fixtures never enter live history.
- backend/api.py serves GET /api/dashboard and the compiled frontend. It excludes earlier unrelated monitoring sessions. The displayed diagnosis belongs to the latest incident in the selected run. Both diagnoses, when generated, remain on disk.
- frontend/ includes editable React source and the compiled UI. For development run npm ci and npm run build inside frontend. Node is unnecessary for normal use.

## Optional container deployment for viewing reports

Stop the host dashboard first. From the project root run

    mkdir -p reports/step14_3 reports/step14_4
    docker compose -f sentinel/compose.yaml up --build

Visit http://127.0.0.1:8014. Stop with Ctrl+C and run docker compose -f sentinel/compose.yaml down. The container gets read-only report mounts without the Docker socket, model or API key. The recovery agent stays on the Mac. Use the integrated command above for the full exercise. Keep this local-only UI off public networks. It has no login.

## Troubleshooting

Use the same .venv as Step 14.3. requirements.txt lists dependencies for reference. Preserve the exact scikit-learn version used for training. If a run is interrupted, check Docker Desktop for the matching sentinel-lab144 image and container. Do not clean up unrelated resources.
