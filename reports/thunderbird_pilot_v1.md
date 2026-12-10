# Thunderbird pilot V1 — natural chronology

Exploratory external dataset evaluation; frozen V1 policy, refitted DeepLog.
Proposed F1 was lower than static in 3/3 paired model seeds.
The frozen settings produce many false positives on this prefix; execution success
does not establish useful anomaly-detection performance.

## Data and execution

- Source: [Loghub v8](https://zenodo.org/records/8196385), full archive MD5 verified.
- First 2,000,000 physical source lines; stable sort by Unix epoch.
- Range: 2005-11-09T08:05:01+00:00 to 2005-11-12T01:14:25+00:00.
- Alerts: 6,590; templates: 982.
- Source-order backward epoch transitions: 0.
- Fit only on normal train events; validation reserved and unused for tuning.
- Train/validation/test: 20/20/60% of 10,000-event windows.
- 12 runs: 4 methods x 3 paired seeds (1101/1202/1303). CPU, one Torch thread/worker.
- Parser: causal online Drain3 0.9.11; no retrospective reparsing or future vocab fit.
- Detector, policy and characterization settings unchanged from V1; no test tuning.

| Split | Events | Alerts | Windows |
|---|---:|---:|---|
| train | 400,000 | 0 | 0–39 |
| validation | 400,000 | 0 | 40–79 |
| test | 1,200,000 | 6,590 | 80–199 |

Initial normal-train vocabulary: 871 templates.
Initial test OOV: 228,618 events (19.05%), including 222,028 normal and 6,590 alert events.
All test alerts are initially OOV in this prefix; this affects the interpretation
of recall and does not establish performance on anomalies using known templates.
Fit uses the unchanged 300,000-target cap, five epochs and one shared initial
fit per seed; timing and vocabulary details are in the coverage CSV.

## Results

Mean ± sample SD across model seeds on the same fixed prefix (not independent domains).
No point adjustment, label dilation or best-seed selection.

| Method | Precision | Recall | F1 | Successful updates | Runtime/run (s) |
|---|---:|---:|---:|---:|---:|
| static | 0.0127 ± 0.0002 | 1.0000 ± 0.0000 | 0.0251 ± 0.0004 | 0.0000 ± 0.0000 | 22.5339 ± 0.4427 |
| periodic | 0.0105 ± 0.0054 | 0.2622 ± 0.1373 | 0.0201 ± 0.0104 | 24.0000 ± 0.0000 | 222.0038 ± 0.8626 |
| naive | 0.0021 ± 0.0000 | 0.0829 ± 0.0005 | 0.0040 ± 0.0000 | 11.0000 ± 0.0000 | 111.1142 ± 1.4538 |
| proposed | 0.0094 ± 0.0004 | 1.0000 ± 0.0000 | 0.0187 ± 0.0007 | 1.0000 ± 0.0000 | 29.2168 ± 1.9797 |

## Findings from this frozen attempt

Static mean F1: 0.025096; proposed mean F1: 0.018666. Proposed mean FP: 693,609, versus static 512,086 (same test labels/stream).
Proposed retains alert recall but increases the false-positive burden after its
single update. Its selected candidates contain zero source-labeled alerts in all
three seeds. Clean selected candidates alone do not guarantee a useful model update;
the causal mechanism was not isolated by this pilot.

Periodic and naive reduce FP but lose substantial alert recall. More frequent
updating did not yield a reliable detection improvement. Neither update necessity
nor safety can be established from native alert labels alone.

| Method | Mean selected alert exposure rate (offline) |
|---|---:|
| static | N/A (no selection) |
| periodic | 0.5033% |
| naive | 1.0544% |
| proposed | 0.0000% |

The next experiment should use a separately frozen validation design with alert
coverage, audit known-template FP and the before/after update distribution, and
separate detector fit/calibration from policy/selection/operator effects. Keep this
V1 attempt immutable; do not tune on these test scores or expand to the full dataset
as though the fixed policy has already transferred successfully.

## Adaptation and interpretation limits

AD, FAR, missed adaptations and false-update counts are **N/A**: native alert labels
do not identify drift or when adaptation is required. Update counts are descriptive.
The unchanged legacy evaluator's empty-episode placeholders were suppressed.

Selection contamination is an offline audit after the label-free decision/selection.
Its denominator is selected event exposures across actions, including any repeat
selections. It does not measure the exact incoming/replay training mixture.

Only a fixed file prefix was tested, not all Thunderbird days. This is another HPC
dataset with the same detector family, not broad cross-domain/detector validation.
Train and validation have zero alert support. Validation anomaly metrics cannot
guide domain tuning here. Count windows cover very different amounts of wall time.
No controlled emergence or long-anomaly scenarios were run in this pilot; the BGL
failure modes remain unresolved. HDFS scope and historical BGL gaps remain open.

## Reproduction and evidence

See `docs/thunderbird_pilot_protocol_v1.md`,
`configs/experiments/thunderbird_pilot_v1.yaml`,
`data/metadata/dataset_registry/thunderbird.yaml`, and the source-data README.
Worker manifests snapshot resolved configs, source hashes, seeds, versions and runtime.
Per-seed predictions/features/actions, offline selection audit and actual initial/final
checkpoint states are in `artifacts/thunderbird/pilot_v1/` (ignored by Git).
All 12 results were independently recounted; all 15 saved checkpoints restored with
matching fingerprints. Verification is in the artifact directory.

CSV tables: `reports/tables/thunderbird_pilot_v1_raw_results.csv` and
`reports/tables/thunderbird_pilot_v1_summary.csv`.

Runtime includes audit/inference/update but excludes shared initial fit, loading and
output serialization. Fit duration is recorded once per seed in its worker manifest.

Quality: 65 tests passed; Ruff check/format, mypy (31 source files), and 41 YAML
configuration validations passed. See artifact `quality/` records.
Backup readback verification is recorded in `docs/thunderbird_backup_verification.json`
after packaging to E:/backups. E is on this machine, not off-machine/cloud storage.
