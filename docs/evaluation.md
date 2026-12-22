# Evaluation notes

## Model selection

The training script generates 20 sessions with 240 two-second ticks each. Splitting whole sessions before computing six-observation windows prevents adjacent windows from crossing split boundaries. Training, validation and test contain 2,350, 1,175 and 1,175 windows. Windows within a session overlap.

The positive label is the injected scenario at the current tick. This evaluates recognition of an ongoing issue. A simple HTTP rule flags every non-UP state. Anomaly detectors fit a clean subset. The supervised models learn from all training labels. Each detector gets a validation cutoff selected for F1.

| Detector | Test precision | Test recall | Test F1 |
|---|---:|---:|---:|
| HTTP rule | 0.900 | 0.755 | 0.822 |
| Isolation Forest | 0.425 | 0.582 | 0.492 |
| One-class SVM | 0.767 | 0.570 | 0.654 |
| Local Outlier Factor | 0.865 | 0.554 | 0.675 |
| Random Forest | 0.798 | 0.907 | 0.849 |
| Gradient Boosting | 0.856 | 0.864 | 0.860 |

Random Forest won on validation. Gradient Boosting achieved the highest test F1. Selecting a new winner on the test set would leak evaluation information into model selection. The lab explicitly exports Random Forest to preserve compatibility with the local cutoff. Recheck results after dependency or training changes.

## Local monitoring trial

One Mac run contained 58 probes. The first five warmed up the feature window. The next 53 produced scores. Fifteen UP windows still contained earlier faults. Those windows are reported separately. HTTP status is a proxy label, and features include HTTP failures and latency.

| Threshold | Steady UP flagged | ERROR flagged | SLOW flagged | DOWN flagged | Recovery UP flagged | F1 excluding recovery |
|---|---:|---:|---:|---:|---:|---:|
| 0.2277 | 10/14 | 8/8 | 8/8 | 8/8 | 13/15 | 0.828 |
| 0.35 | 0/14 | 8/8 | 6/8 | 8/8 | 13/15 | 0.957 |
| 0.40 | 0/14 | 7/8 | 6/8 | 8/8 | 13/15 | 0.933 |
| 0.50 | 0/14 | 7/8 | 6/8 | 8/8 | 12/15 | 0.933 |

At 0.35 there were 22 true positives, 14 true negatives, two misses and zero false positives on this subset. F1 was 44/46. Slow detection took about four seconds from the first affected sample. ERROR and DOWN were flagged on their first affected samples. The original cutoff already flagged the baseline immediately before the ERROR and SLOW phases.

The run includes one episode per fault. Eight probes from one outage do not establish reliability across eight independent outages. The next evaluation should freeze the cutoff, vary the machine and workload, repeat each fault and report time to detection, alerts per healthy hour and recovery alert duration. An HTTP-only baseline on the same data is essential when judging the model's added value.
