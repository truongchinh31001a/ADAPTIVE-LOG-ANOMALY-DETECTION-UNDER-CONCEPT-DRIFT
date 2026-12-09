# Thunderbird pilot V1

Protocol written before model fitting or inspecting any model result (2026-11-19).
User authorized trying Thunderbird. This is a bounded exploratory external dataset
test, not a replacement for the BGL primary matrix or the HDFS proposal requirement.

## Source and subset

- LogPAI Loghub v8: https://zenodo.org/records/8196385.
- `Thunderbird.tar.gz`, published MD5 `0891b048df2919dc78c99c4428686b44`.
- Verify the complete compressed archive before extracting a prefix. Keep the original.
- Use exactly the first 2,000,000 physical source lines of `Thunderbird.log`, without
  selecting a favorable period or sampling by anomaly label. Keep source line UIDs.
- This is a file-prefix subset, then ordered by Unix epoch with stable source-order
  ties. It is not asserted to represent all 244 days or a complete calendar interval.
- Strictly reject malformed/non-UTF8 rows rather than silently losing data.
- Label `-` is non-alert (0); every other source category is alert (1), following
  https://github.com/logpai/loghub/blob/master/Thunderbird/README.md.
- Include the Loghub license notice with the local data copy. Cite Loghub (ISSRE 2023)
  and Oliner & Stearley (DSN 2007) when using this dataset in a publication.

## Preparation and chronology

- Sort the bounded prefix before parsing; mine message content only, excluding label,
  timestamp, hostname and location header. Preserve hostname as DeepLog sequence key.
- Drain3 0.9.11, similarity .40, depth 4, max_children 100, numeric token handling on,
  identical settings to the BGL parser. Dataset namespace `TB_D...`.
- Causal online template mining across the sorted stream; emit stable cluster IDs
  and never reparse past messages using future cluster state. Save boundary snapshots.
- 10,000-event windows; first 20% of windows train, next 20% validation, last 60% test.
  With 2 million valid records: train 0-39, validation 40-79, test 80-199.
- Fit DeepLog only on normal train rows. Validation is reserved and unused for tuning
  or fitting. Natural chronology and original alert labels are retained in test.
- Use the existing runner's reference initialization on the train windows; no labels
  may reach online characterization, selection or update. Audit labels only afterward.

## Frozen experiment

- Refit DeepLog independently on Thunderbird train for seeds 1101/1202/1303. Keep
  detector hyperparameters, policy and characterization settings identical to V1.
- Static, periodic, naive and proposed receive the same stream and an identical
  cloned initial checkpoint within each seed. Save checkpoint, fingerprint and replay.
- Twelve model runs (4 methods x 3 seeds). No tuning, favorable seed selection or
  detector/threshold fixes based on this test. A future revision needs a new protocol.
- Save predictions, per-window metrics/features, decisions, offline selection
  contamination, initial/final checkpoints, runtime, configs, environment and hashes.
- Report precision, recall, F1, confusion counts, update requests vs successful updates,
  initial-normal-train OOV coverage, anomaly prevalence and per-seed mean/sample SD.
- No natural drift/adaptation ground truth exists here. AD, FAR and false-update
  counts MUST be N/A, even though the legacy metric evaluator supplies numerical
  placeholders for an empty episode list. Suppress those placeholders in saved results.
- No controlled emergence or long-anomaly injection is included in this first pilot;
  these need separate frozen scenario pools and a subsequent protocol.
- If positive labels are absent from any split, disclose that scope and metric support;
  do not choose a new subset after seeing model scores. If fitting is infeasible,
  report the failure and preserve the original frozen attempt.

## Interpretation

This tests a fixed adaptation policy with a detector refitted on a second dataset in
the HPC/supercomputer family. It is neither zero-shot checkpoint transfer nor broad
cross-domain/detector-family validation. Native alert labels do not establish concept
drift or adaptation necessity. Preserve the BGL evidence and unresolved historical gaps.
