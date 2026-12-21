# SentinelAI • Step 5 — Train and evaluate Isolation Forest
Open this extracted directory in VS Code. Use Python 3.10+ on macOS.
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python train.py
python -m unittest -q
open reports/model
```
No database or running API is required. This offline experiment regenerates synthetic observations in memory. LAB4.md describes optional read-only analysis of your own data. LAB3.md covers the separate monitoring app. The monitor still uses its existing rule for one controlled recovery.

## Trace one training run
1. dataset.py simulates healthy runs followed by sessions with faults. prepare() builds six-reading windows within each session. Nine numeric features enter the model. No status, scenario, ID or split is a feature.
2. train.py fits median imputation and 200 randomized isolation trees on 1,770 normal windows. A point isolated with fewer random splits tends to be more unusual. Negating score_samples makes higher scores more unusual. The score is not a probability.
3. Use 885 validation windows to choose the threshold that maximizes F1. Training is unsupervised. Threshold selection uses validation labels. The stricter alternative puts the cutoff just above the 99th percentile of healthy validation scores. This second experiment was added after reviewing the original test results.
4. Test on 885 windows from different sessions. Compare the existing rule (any non-UP response), each forest threshold and their OR combinations. A positive window means the simulator scheduled a fault at its endpoint. A healthy response during an intermittent incident can still be labelled positive. Overlapping windows are correlated. Counts represent windows, not distinct incidents.
5. Recheck frozen settings on new random draws with seed 719. This uses the same fault schedule and generator, so it says little about production performance.

## Inspect results
metrics.json contains scores, thresholds and confusion counts. TP means a caught fault window, FP a false alert, FN a missed fault, TN a correctly quiet window. Precision = TP/(TP+FP). Recall = TP/(TP+FN). F1 is their harmonic mean. predictions.csv and fresh_predictions.csv show each decision. by_scenario.csv groups the initial results. The archive includes example reports. Running train.py refreshes them and generates artifacts/forest.joblib locally. Load only trusted models in compatible environments.

The rule won this benchmark. failed_fraction and missing_fraction were always zero in healthy training, so the forest cannot split on them. Fully absent latency is imputed to ordinary values. The strict threshold can miss nearly all faults. Keep ML in observation mode. For the next experiment, vary incident timing and workload, collect independent labelled runs and evaluate latency changes separately from explicit service outages. Compare false alerts per hour before automating any action.
