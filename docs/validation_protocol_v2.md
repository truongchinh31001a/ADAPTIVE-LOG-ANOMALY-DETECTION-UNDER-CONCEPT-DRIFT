# V2-02 — Validation/development design r1

Frozen before reading additional Thunderbird content or fitting/scoring V2 models.
Config: `configs/experiments/validation_design_v2.yaml`. User authorized V2-02 in
parallel with V2-05; these data are not inputs to historical update interventions.

## Support and selection, before model tuning

Per detector/policy validation partition: at least10k normal units,200 anomaly
units, and two source-clock hour bins with at least20 anomalies each. These are
coverage checks, not independent sample size or a power calculation. For subgroup
claims require at least50 anomaly units/group or100 normal-OOV units. Otherwise
mark unsupported/N/A; do not alter test or silently relax the gate.

Model selection later uses seeds101/202/303 and V2-01 FPR/recall/coverage gates;
confirmatory seeds2101/2202/2303 do not confer data independence. No new model is
fit or evaluated by this design stage. Default final fitting stays normal train
only, with no validation refit; parser is causal online, not retrospectively
reparsed. Detector and policy validation are disjoint chronological partitions.

## Thunderbird: fixed bounded development and unopened holdout

Reserve UTC [2005-12-01,2005-12-08) in the fixed archive BEFORE new access. Do not
extract, parse labels, obtain support/model scores, or choose a replacement based
on outcomes there. The reservation is a predicate/hash/access contract, not a
claim that support or chronological order in the unopened region was verified.
Support failure on eventual final access is reported, not used to search another
test. Development ends before2005-11-20, leaving a calendar gap.

Read at most first7m physical source lines (existing2m +≤5m new), and stop before
the development calendar cutoff. Inspect timestamp header before interpreting
label/content. Check the existing2m raw prefix hash. Full10k windows only enter
processed development; report any final partial window. Reject malformed rows or
timestamp reversal rather than mining an out-of-order stream silently.

Train is fixed first2m source lines (now explicitly development; contains previously
observed V1 test). Fit only normal rows later. Candidate detector-validation end
lines are4m/4.5m/5m; remaining development is policy validation. Select the FIRST
candidate satisfying support for BOTH partitions, using development labels/EDA
only, never model scores. If none passes, retain first candidate with not-ready
flags and report limitations; do not expand outside budget or read holdout.

Mine causal online Drain3 with V1 settings and stable IDs. Save boundary snapshots,
source membership and first2m parser-ID concordance against V1. No future cluster
state rewrites previous events. Freeze assignment/checksums and support/time-bin
tables before V2-03 tuning. Any future access to reserved holdout requires a separate
frozen test manifest; all access must be recorded in exposure ledger.

## HDFS: exploratory offline recorded-trace task

All source labels/lifetime metadata and V1 val/test scores have already been observed.
There is no new independent HDFS holdout here. The revised task is **offline
classification of complete recorded traces**, ordered by last-observed timestamp
as an explicitly retrospective availability PROXY. This is NOT a deployed online
block-completion detector, and last-observed time is not asserted to be known online.

Assign all575061 block IDs by20th/40th/60th percentile of end times (metadata only,
no model scores), with equal end-time ties kept together in the later interval:
train, detector validation, policy validation, exploratory evaluation. Source rows
of evaluation traces can begin earlier than train cutoff; scoring is only after
the complete recorded trace under this offline task. Train model inputs and label
availability are restricted to train traces whose end proxy precedes the cutoff.
Normal train only, no refit on validation. Do not claim strict non-overlapping raw
timestamp intervals or online causal operation from this alternative design.

Retain block ID disjointness and verify shared physical-line risk using V1's full
raw audit (zero multi-block lines); rerun source membership checks when materializing
all traces in V2-03. This assignment includes formerly purged blocks; source
sequence data must be reconstructed from raw using frozen IDs before fitting.

Audit source templates for possible closure markers, lifetime/length/prevalence,
V1 purge distributions and source-edge counts in the last300s. No single trustworthy
closure/timeout rule is claimed from label/last-time metadata. For online claims,
traces are potentially censored/unconfirmed; defer policy availability protocol
to V2-06. The offline task uses complete recorded traces as supplied, so no selective
right-edge deletion is applied to boost metrics. Report the edge count separately.

## Artifacts and completion

Persist split assignments, support/time-group tables, exposure/access manifest,
data/code/config hashes and readiness flags. A fully documented support shortfall
does not become a tuning-ready dataset. Freeze design and counts before subsequent
model selection. Keep all V1 inputs/results unchanged; development seeds, times,
normal/OOV groups and task assumptions remain distinct from confirmatory evidence.
