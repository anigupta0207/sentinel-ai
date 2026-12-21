# SentinelAI • Lab 4 — Understanding your data
Open the extracted sentinel-ai-step4 folder in VS Code. Python 3.10+ is required. The Step 3 app is included. LAB3.md explains how to start it. The experiment runs offline and never writes to the input database.

## First run on macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python dataset.py
open reports/synthetic/overview.png
python -m unittest -q
```
The first run needs no server. The fixed seed produces 12 simulated sessions at two-second intervals. Six healthy runs include legitimate busy periods. Six more contain scheduled delays, intermittent HTTP errors and outages. The scheduled scenario is independent of the monitor rule. A delay below 500 ms can still return UP. This is a teaching dataset with repeated timing patterns. It cannot establish production performance.

## Use your own readings
If the old and new project folders are siblings, run:
```bash
python dataset.py --db "../sentinel-ai-step3/data/sentinel.db"
open reports/local/overview.png
```
Otherwise type python dataset.py --db followed by a space, drag the old sentinel.db from Finder into Terminal and press Return. For data collected using the app inside this folder use python dataset.py --db data/sentinel.db. Do not move the live database or copy your agent key. Each run refreshes only the selected report directory. Run from the project root.

## Read the outputs
- summary.txt counts raw, excluded and retained observations. UP, SLOW, ERROR and DOWN are rule outputs. Local observations carry no independently verified fault labels.
- clean.csv is sorted by UTC time. The cleaner checks ranges, timestamps and probe consistency and keeps the first valid row per sample ID.
- statistics.csv gives count, average, standard deviation, quartiles and extremes. Latency statistics use responses only. A missing response cannot be assigned a duration of zero.
- overview.png shows utilization and response times in the latest run and status counts across all runs. Crosses mark no response. Compare the first two panels around a delay. Does CPU alone explain the latency?
- windows.csv uses the six most recent samples from the same run including the current sample. Six samples two seconds apart span ten seconds. A gap over ten seconds resets the window. Short segments yield no rows. The first five rows per segment serve as history.

## Prepare for ML
Open dataset.py and follow simulate or extract, clean, prepare, then report in plots.py. Each feature row stores CPU average and peak, memory average and change in percentage points, disk average, median and peak response time, fraction of all checks returning HTTP 400 or above, and fraction missing a response. If all six probes fail, both latency fields stay blank. For model training, fit any imputer on training data only and retain missing_fraction.

Use only FEATURES for model inputs. Keep IDs, time, scenario, split and rule outputs out of the feature matrix. Scenario is the state at the window endpoint. Transitions may contain readings from two states. Local splits follow session start order with whole sessions kept together. Fewer than three sessions get explore only. Check split sizes and manually identify healthy training periods. A split name does not guarantee a clean baseline. Avoid overlapping collection runs and freeze the split before comparing models.

## Exercise
Find a synthetic outage in clean.csv. Check how missing_fraction moves from 1/6 to 1 over six consecutive failures in windows.csv. Then locate the first normal reading after the outage. Explain why its window can still look unusual.
