# HDFS_v1 block baseline V1

Frozen before model fitting or inspecting model predictions, 2026-11-19. The user
accepted a block baseline first, followed by adaptation experiments after baseline
validation. This execution establishes that prerequisite. Four adaptation policies
are not claimed as evaluated by this static baseline. Preserve all BGL/Thunderbird
experiments and outputs.

## Source, labels and parser

- Official LogPAI Loghub v8: https://zenodo.org/records/8196385.
- `HDFS_v1.zip`, published MD5 `76a24b4d9a6164d543fb275f89773260`.
- Verify complete archive, extract only `HDFS.log`, `preprocessed/anomaly_label.csv`
  and README, retaining license notice. Use the entire source log, not a favorable
  prefix, label-balanced subsample or a parsing sample.
- Source `Normal`/`Anomaly` labels belong to block traces. Join exclusively at the
  block table/evaluation. Never claim these are ground-truth labels of all messages
  in an anomalous block. Do not train with abnormal block traces.
- Extract unique `blk_-?digits` IDs from message content. A line naming multiple
  distinct blocks belongs once to each block; retain its source-line identity.
  Lines with no block ID contribute parser observations but no labeled session.
- Fail on malformed records, invalid labels, missing/duplicate label mappings, or
  source-order timestamp reversals. Resolve such ingestion issues before any model
  fit; do not silently discard malformed data.
- Drain3 0.9.11: similarity .40, depth 4, max_children 100, numeric token handling on.
  Mine only the message, excluding date/time, process ID, level and component header.
  Causal online mining, stable namespaced IDs `HF_D...`, no retrospective reparsing.
- Save parser cluster snapshots at temporal split boundaries and source end.
- Source timestamps have no stated timezone. Interpret date/time as naive source
  wall-clock values for ordering and interval arithmetic; do not claim true UTC.

## Purged chronological split

- First scan the whole raw log to obtain global source clock min/max and every
  block's first/last timestamps and line counts, without using block labels to
  choose boundaries.
- Train boundary = minimum + floor(20% of total source duration); validation boundary
  = minimum + floor(40%). Train/validation/test wall-clock intervals are [min,c1),
  [c1,c2), [c2,max], respectively.
- A block is retained only when its complete lifetime belongs to one interval.
  Purge every block crossing a boundary; disclose counts and label support of purged
  blocks. No future rows of a training block may appear after the training boundary.
- This also prevents one source line from entering two retained splits: all of its
  block memberships share the line's source timestamp. Verify disjoint source lines
  between retained splits as well as disjoint block IDs.
- Include only normal retained train blocks in fitting; validation and test are never
  fitted. Report zero-support or missing-label cases, without choosing new boundaries
  using test performance.

## DeepLog and evaluation

- Three independent static DeepLog fits, seeds 1101/1202/1303. Use the existing V1
  detector hyperparameters unchanged, including top_k=9, length=10, five epochs,
  300,000 training target cap, CPU with one Torch thread per worker.
- Sequence key is block ID, not machine host. Input adapter places block ID in the
  detector's `host` field; keep the source schema and this mapping explicit.
- Reuse V1's left-padded contexts and include early targets. This is a DeepLog-style
  baseline, not an exact replication of a published full-context-only benchmark.
- Unknown template targets remain misses. Predict a block anomalous if ANY of its
  targets misses top-k. Threshold/rule is fixed here; no test-driven top-k, threshold,
  prefix skipping, point adjustment, or oracle selection.
- Inference batches contain complete blocks, so contexts never reset inside a block.
  Compare split-batch predictions to a small complete-block reference in tests.
- Report validation and test precision, recall, F1, confusion counts, coverage,
  prevalence, block lengths, OOV rates, inference and fit runtime. Primary test remains
  untouched by calibration; validation is descriptive in this fixed baseline.
- Save source/config/software checksums, actual checkpoints/replay/vocabulary,
  event-miss counts and block predictions. Independently recount metrics and restore
  all initial checkpoints before reporting completion.
- No AD/FAR, drift episodes, adaptation decisions or event-level detection F1 are
  available from this baseline. Do not equate session F1 with BGL/Thunderbird event F1.

## Follow-up scope

First inspect baseline correctness, vocabulary coverage and validation failure modes.
Any calibration uses a separate version and validation only, preserving this attempt.
The next adaptation protocol must define completion-time availability of whole blocks,
windowing, selection and replay without leaking unfinished block outcomes or labels.
It must distinguish natural chronology (no adaptation GT) from controlled drift. Do
not port BGL's event-level label/contamination definitions silently to HDFS.
