# V2-03 — Baseline development r1

Registered 19/11/2026 before new model fit, inference or selection. Authorization:
user request to execute V2-03. Config `configs/experiments/baseline_validation_v2.yaml`.
V1 source/data/artifacts remain immutable. No adaptation, OOV admission or holdout access.

## Population, training and access

Use V2-02 frozen train and **detector_validation only**. Policy validation is kept
for future policy work, not pooled into detector tuning. HDFS exploratory evaluation
is not scored. Thunderbird reserved December holdout remains unopened. HDFS remains
exploratory offline complete recorded-trace classification; retrospective last-time
assignment is not online availability. Materialize all frozen HDFS block sequences
causally from raw and compare retained sequences/parser IDs with V1; store source
membership and ordering checks. New materialization is not new label/score access
to an independent HDFS test.

Fit only normal train events/blocks. Strip evaluation truth from every model input.
V1 rule filters normal train before creating host histories; retain this rule and
disclose stitching across removed anomaly events. Vocabulary uses all normal train,
SGD uses deterministic evenly spaced at most300k targets, five epochs, batch512,
Adam0.001, dimensions32/64/1 and fixed V1 settings otherwise. Save sampled UIDs and
context arrays, actual targets/steps/exposures, input vocabulary and restored initial
checkpoints. No validation refit. Seeds101/202/303; never choose a best seed.

## Frozen grid and anchors

Contexts10/20 × top-k1/3/5/9 × three seeds × two domains =48 logical evaluations,
12 full fits. Top-k reuses weights and one forward pass per fit (exact separate
torch.topk calls at each k). Context10/top-k9 is **fixed-V1 hyperparameter anchor
refit on new normal train**, not the old V1 checkpoint or a zero-shot transfer claim.
Training budget is fixed, not another Cartesian grid. No training-budget contrast
in this bounded round. OOV-only predicts anomaly iff target/block has a template
outside that same normal-train vocabulary; deterministic, scored once/domain,
not three independent seeds. Template-frequency extension is deferred.

Thunderbird base resets host histories at each10k evaluation window exactly as V1.
Training remains continuous over normal train, as V1. HDFS base uses within-block
left padding and any miss, including prefixes and short blocks. Every target/block
is represented. Report event/block units separately, no propagation of block truth
to per-event truth, four initial-vocabulary groups and time/length/boundary summaries.

## Contrasts selected by a rule fixed before scores

After the entire grid, choose one parent/domain: eligible grid winner, or if none
eligible the best mean-F1 **diagnostic parent** using the same tie rule below. The
latter does not authorize adoption. All three seeds share the parent config.

Thunderbird one contrast: same parent weights and training, continuous causal
host history across evaluation windows. Warm from all observed train events mapped
by frozen vocabulary, including anomalies as unlabelled observed history. No label
is inspected to choose inference history. Never include the current/future target
in context. Report new hosts, padding, boundary targets and changed context count.

HDFS two isolated inference contrasts on saved parent event misses:
1. Ignore known-target misses until context has L prior block events; OOV always
   flags. A block with no full-context target and no OOV **abstains**, does not become
   silently normal. Store abstention; coverage uses every block. Primary full-population
   confusion counts abstained anomalies as FN (prediction0), plus covered-only metrics.
   This is inference prefix handling only, no retraining.
2. Retain every padded prefix target but require miss fraction≥0.10, inclusive,
   instead of any miss; any OOV still flags. Same denominator includes all block
   events, no silent short-block deletion. Not a simultaneous prefix change.

Three additional Thunderbird forward passes and six HDFS reductions, no new fits.
Total12 fits,59 logical evaluations =48 grid+9 contrasts+2 deterministic anchors.
Save all variants, failures and execution counts; evaluation reuse is not replication.

## Gates, selection and stopping

On detector validation each seed must have FPR≤1%, recall≥80%, coverage≥99%.
Choose highest mean F1 among eligible configs. If within0.005 of the highest mean,
prefer lower mean FPR, then mean inference runtime on this machine, then lexical ID.
Final eligible candidates include grid, contrasts and deterministic OOV-only (its
one deterministic result must meet all gates). Unsupported OOV recall groups cannot
support positive subgroup claims (Thunderbird anomaly-OOV n18). If no eligible
candidate, decision is **no adoption**, retain anchor for diagnostics and hold
policy extension. Store diagnostic ranking without calling it a selected baseline.
These engineering gates are not changed after results. Three model seeds measure
training variation, not independent temporal/domain uncertainty.

Maximum2 CPU workers, one Torch thread each,22GiB aggregate RSS, Dfree≥15GiB,
Efree≥20GiB,12GiB additional workspace, smoke10min, worker30min, stage2h. Smoke is
the first seed101/context10/domain fit plus inference, retained as its actual run,
not a duplicate fit. Stop affected work on integrity/context/leakage/resource failure;
preserve attempt and document repair before resuming, no overwrite. Freeze config,
protocol, execution code/data hashes before dispatch and recheck at worker completion.
Output report/per-seed confusion/variance/runtime, checkpoint restores, independent
metric recount, exposure revision and backup E (same-machine copy).
