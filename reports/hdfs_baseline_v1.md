# HDFS_v1 static block baseline V1

Three fixed-hyperparameter DeepLog-style fits, evaluated at block level.
This is the prerequisite baseline; periodic/naive/proposed policies were not run.

## Data and chronological split

Source: [Loghub v8](https://zenodo.org/records/8196385), full archive MD5 verified.
Processed all 11,175,629 source lines and 575,061 labeled blocks.
Causal online Drain3 produced 47 templates.
Source date/time is timezone-unspecified; timestamps are naive wall-clock coordinates.
Source clock: 2008-11-09 20:35:18 to 2008-11-11 11:16:28.
Train cutoff: 2008-11-10 04:19:32; validation cutoff: 2008-11-10 12:03:46.

| Split | Blocks | Anomalous blocks | Log memberships |
|---|---:|---:|---:|
| train | 6,021 | 2,694 | 75,441 |
| purged | 151,372 | 3,740 | 3,676,598 |
| validation | 2,634 | 392 | 46,225 |
| test | 415,034 | 10,012 | 7,377,365 |

**Purged 151,372/575,061 blocks (26.32%)**
because their lifetimes cross the fixed 20%/40% wall-clock cutoffs. This prevents
training on future log rows of a block. Block IDs and physical source lines are
disjoint between retained splits. The resulting training population is strongly
selected toward short-lived blocks and differs substantially from test.

Normal train: 3,327 blocks, 64,378 targets, 15 templates.
Validation and test never enter fitting. No thresholds/top-k were tuned on either.

## Model and metrics

V1 architecture/settings: sequence length 10, embedding 32, LSTM hidden 64 x 1,
top-k 9, 5 epochs, batch 512, learning rate .001, target cap 300,000, CPU thread 1.
The context key is block ID; the adapter uses the detector's host field for it.
All prefixes use existing V1 left padding. This is not an exact replication of a
published full-context-only DeepLog benchmark. A block is anomalous if any target
misses top-k; early padded targets and OOV targets are included. Inference batches
contain complete blocks; no within-block context resets or cross-block contexts.

Mean ± sample SD across seeds 1101/1202/1303 on the same fixed sessions.

| Split | Precision | Recall | F1 | Event OOV rate |
|---|---:|---:|---:|---:|
| validation | 0.932907 ± 0.025960 | 0.528061 ± 0.000000 | 0.674311 ± 0.006718 | 0.004867 ± 0.000000 |
| test | 0.266891 ± 0.068728 | 0.847982 ± 0.000000 | 0.402602 ± 0.082652 | 0.005134 ± 0.000000 |

## OOV and false-positive audit

These counts classify block outcomes by whether any target was initially OOV.
They are block-level associations, not event-level anomaly truth or causal tests.

| Seed | Split | TP with OOV | TP without OOV | FP with OOV | FP without OOV | FN |
|---|---|---:|---:|---:|---:|---:|
| 1101 | validation | 207 | 0 | 0 | 18 | 185 |
| 1101 | test | 7113 | 1377 | 17261 | 19505 | 1522 |
| 1202 | validation | 207 | 0 | 0 | 8 | 185 |
| 1202 | test | 7113 | 1377 | 17261 | 2207 | 1522 |
| 1303 | validation | 207 | 0 | 0 | 19 | 185 |
| 1303 | test | 7113 | 1377 | 17261 | 1689 | 1522 |

The OOV CSV additionally reports validation FP confined to left-padded prefixes.
No alternate prefix rule, vocabulary, top-k or model was tested using these scores.

All 207 validation TP per seed contain OOV targets; the 185 missed anomalous
validation blocks contain only known templates. This validation does not establish
reliable detection of sequence anomalies composed of known templates. On test,
17,261 normal blocks with OOV are flagged in every seed; additional known-template
FP range from 1,689 to 19,505. The observed coverage shift and seed-dependent
known-template decisions both matter. These are descriptive diagnostics; neither
top-k, padding, model fit nor split design was independently changed to prove cause.

## Limits and next step

These session metrics cannot be numerically equated to BGL/Thunderbird event F1.
There are no event-level truth labels, drift labels, AD/FAR or update-safety results.
A block labeled anomalous does not imply every line in it is anomalous.

Purging removes over a quarter of blocks and leaves few normal train blocks.
The class distribution and lifetime selection differ across splits; report the
entire retained/purged inventory, rather than presenting this as the canonical
random-split HDFS benchmark or evidence of broad domain generalization.

Before adaptation, audit validation FP/FN, OOV, padding and block length effects.
Any calibration or alternative split must be separately versioned and must not
use this test to select favorable settings. Adaptation additionally needs a frozen
protocol for completion-time block availability, windows, candidate selection and
replay. Preserve this static attempt and the original BGL/Thunderbird evidence.

## Evidence and reproduction

Protocol: `docs/hdfs_baseline_protocol_v1.md`; config:
`configs/experiments/hdfs_baseline_v1.yaml`; commands and license:
`data/bronze/hdfs_v1/README.md`; registry: `data/metadata/dataset_registry/hdfs_v1.yaml`.

Artifacts: `artifacts/hdfs_v1/baseline_v1/` contains three actual checkpoints,
six labeled block-prediction tables, six label-free event ledgers, metrics,
resolved config/software/source manifests, logs and independent verification.
All six event ledgers were independently reduced to block predictions and metrics;
all three checkpoints restored with matching fingerprints. Static weights/state
were verified unchanged after validation/test. Split verification checks complete
lifetimes and disjoint block IDs/source lines.

Tables: `reports/tables/hdfs_baseline_v1_raw_results.csv` and
`reports/tables/hdfs_baseline_v1_summary.csv`. Fit/evaluation runtimes are per seed.
Quality: 70 tests passed; Ruff check/format, mypy (33 source files), 42 YAML configs.
Backup readback: `docs/hdfs_backup_verification.json` after packaging to E:/backups
(same machine, not off-machine/cloud).
