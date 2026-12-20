# SentinelAI • Lab 1
Learn to distinguish a healthy machine from a healthy service. This exercise runs locally with Python 3.10+ and psutil. Tested on Linux with Python 3.12.16.

## Run from this folder
On macOS or Linux use these commands.
```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python collector.py
python -m unittest -v
python demo.py
```
On Windows PowerShell, create the environment with `py -m venv .venv`. Skip activation and replace `python` in the remaining commands with `.venv\Scripts\python.exe`.

## Read the code in this order
1. collector.py measures CPU over half a second. Memory and disk percentages are snapshots. Disk refers to the volume containing your home folder. These are machine-level readings. The UTC timestamp lets us align them with service events.
2. demo.py launches an HTTP server in a disposable child process. The OS chooses a free loopback port. The monitor runs in the parent so it can survive a child crash. The /health check requires HTTP 200 and the expected body.
3. run() first records two healthy samples. The test deliberately terminates its own child to simulate a crash. Three consecutive failures plus a confirmed exit allow a single restart. A live process with a slow response fails this policy. The demo verifies three successful responses on the original port and stops the child on exit. A failed recovery ends the experiment for manual review.
4. test_demo.py checks the readings, eligibility rules and actual up/down probes. Try changing the required failure count to four in can_restart alone and run the tests. Explain the failure, then restore three.
5. Open the new metrics CSV. Expect 1,1,0,0,0,1,1,1 in healthy. Compare the CPU readings during the zeroes with the baseline. examples/run.csv comes from a real sandbox run with a simulated outage. No data leaves the machine during the demo.

## Interpretation
Elapsed time starts immediately before stopping the service and ends after three successful probes. Sampling is accelerated for teaching. This measures one controlled scenario. It does not measure production reliability or fix the cause of a crash. No AI is involved yet. For ML, collect independent runs under varied workloads, keep phase and healthy as evaluation metadata, and split by run before building features. Eight rows cannot establish model quality.

## Troubleshooting
If psutil is missing, use the same Python interpreter for installation and execution. If a port bind fails, close the demo and rerun to select a fresh port. Run from a terminal that permits local loopback connections and child processes. No administrator privileges are needed.
