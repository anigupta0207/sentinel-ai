# Sentinel AI

A local Docker recovery lab that combines a Random Forest detector, retrieval over earlier incident reports, and a tool-calling language model. The demo crashes a disposable service twice. The first incident tests recovery. The second tests whether the system can refuse another restart and record an escalation.

![Dashboard showing a recovered incident and an escalated incident in a simulated test](docs/dashboard.png)

*The screenshot uses simulated test data. Its timings are for UI testing only.*

## Try it locally

Use Python 3.12 on macOS or Linux. From the repository root, create an isolated environment, train the model, and run the self-test.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r sentinel/requirements.txt
python sentinel/train.py
python sentinel/run.py --self-test
```

Training generates a local model from seeded synthetic sessions. Load only artifacts you trained yourself. The self-test uses the trained model and simulated Docker and Ollama responses. The compiled React interface is included.

### Run the recovery exercise

Start Docker with a local context and start Ollama. The initial downloads require internet access and several gigabytes of local storage.

```bash
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
python sentinel/run.py --demo
```

Open [the dashboard](http://127.0.0.1:8014). The exercise builds a temporary image and signals only its own disposable container. Allow time for inference. Look for `lab_pass` and the two incident outcomes. Press Ctrl+C when finished. Use `python sentinel/run.py` to review reports later.

A clean first run uses current evidence only. Run the exercise again to retrieve prior successful lab history. The final HTTP status can remain DOWN because the second incident should escalate. An escalation is a local audit entry. No on-call notification is sent.

## How decisions work

1. The collector combines host CPU, memory and disk measurements with HTTP observations from the demo container. A six-sample window produces nine features.
2. A DOWN probe and a score of at least 0.35 open the agent workflow. Missing or insufficient evidence leads to review.
3. Nomic embeddings rank earlier audit summaries by cosine similarity. Qwen receives up to three retrieved summaries and current evidence. Pydantic checks the diagnosis and evidence references.
4. The agent can request inspection, health checks, a restart or escalation. Python validates the container ID and ownership label. A restart requires inspection, three DOWN probes, an exited process with simulated code 42, no recorded OOM kill and an unused restart budget.
5. Three UP probes and a running container verify recovery. The one-restart budget covers both incidents in the exercise. Metrics, scores, diagnoses and the audit timeline stay under `reports/step14_4/`.

## Evaluation

Run `python sentinel/benchmark.py` for a roughly two-minute local comparison using HTTP 503 responses, slow responses and refused connections. The script writes CSV and JSON under `reports/step14_2/`. It leaves the configured threshold unchanged.

| Experiment | Result | Interpretation |
|---|---|---|
| Synthetic held-out test | Random Forest F1 0.849, HTTP rule F1 0.822 | 1,175 scored windows across five held-out sessions using synthetic scenario labels |
| Local threshold trial | F1 0.828 at 0.2277 and 0.957 at 0.35 | One controlled Mac run with 38 scored windows after excluding recovery windows |

The experiments use different labels and datasets. The local trial helped select the threshold. Its result is exploratory and needs independent validation. See [evaluation details](docs/evaluation.md).

## Repository guide

| Path | Responsibility |
|---|---|
| [sentinel/run.py](sentinel/run.py) | Start the dashboard, tests or integrated lab |
| [sentinel/ml](sentinel/ml) | Collect measurements and score rolling windows |
| [sentinel/agent](sentinel/agent) | Retrieve evidence, call tools and enforce policy |
| [sentinel/backend](sentinel/backend) | Read-only FastAPI endpoints |
| [sentinel/frontend](sentinel/frontend) | React dashboard and compiled assets |
| [sentinel/tests](sentinel/tests) | Recovery policy, sampling and run isolation |
| [Operations guide](sentinel/README.md) | Docker Compose dashboard, configuration and troubleshooting |

## Limits

This project models a known, injected process exit. It does not predict future crashes or repair arbitrary production servers. The agent runs on the host with access to Docker. Keep Docker local and the unauthenticated dashboard on loopback. The optional Compose service mounts report folders read-only and has no Docker socket. The lab has no external alerting, multi-host coordination or persistent restart budget across executions.
