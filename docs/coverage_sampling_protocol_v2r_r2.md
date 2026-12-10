# V2R-04.3/04.4 — One training-target sampling contrast (r2)

Registered05/12/2026 after the user's instruction to continue. This supersedes only
the r1 decision to defer sampler retraining; all r1 data, code, grids and outcomes
remain immutable. It does not authorize a new model family or holdout/policy scoring.

## Hypothesis and fixed controls

The train-only audit found170/979 Thunderbird template classes omitted by the saved
300k linspace sample, all with at most100 normal training occurrences. Test whether
one coverage-preserving sampler reduces false positives while maintaining recall.
Missing support motivates this contrast; it does not establish a causal diagnosis.
Control: actual L20/k9 continuous parent predictions for seeds101/202/303 and their
already-observed NLL×2 predictions. No refit of controls, threshold search or best-seed
selection. All outcomes remain development on previously observed detector-validation.

## Exact sampler, frozen before outcomes

Normal train only,1,993,410 events; stable timestamp sort, original same-host causal
contexts built from the whole normal-filtered history before target selection.
For each template with≤100 candidate targets retain every occurrence. For every
nonrare template retain its middle chronological occurrence (floor(n/2), zero-based).
Exclude mandatory positions, choose the remaining number of targets by integer
linspace over the remaining chronological positions, and merge/sort. Exactly300k
unique targets without replacement; reject if mandatory support exceeds the budget.
Neither training context boundaries nor the vocabulary can depend on validation.
The selected UID order is deterministic and shared by all three model seeds.
This emphasizes rare targets while retaining most of the original frequency mix;
it is neither uniform class balancing nor a reproduction of LogSD.

Keep parent architecture/vocabulary initialization/optimizer/learning rate/epochs,
batch512,300k targets,5epochs,586steps/epoch and2930steps unchanged. Only sampling
identities/order and their induced SGD batches change. No augmentation or oversampling.
Save selected UIDs, indices, contexts, targets, exposure and train-only coverage.
Validate original linspace arrays against saved parent arrays, and new arrays
against original full candidate contexts. Check same model initialization per seed.

## Two preregistered decisions from one inference pass per seed

Primary: top-k9, identical semantics/context/OOV rule as parent. This is the direct
sampler contrast. Secondary: keep the exact old numeric threshold2×parent score_scale
for that seed; score NLL from the new model and force initial-OOV alerts. Do not use
the new fit's training scale for this contrast and do not sweep any new threshold.
The new model's standard fit still computes its own training scale, which is saved
but unused here. This holds the operating threshold fixed; different models' NLL
distributions may still shift, so the secondary contrast is not calibration proof.

All observed train messages (including train anomalies, with labels stripped) warm
causal inference history exactly as the parent. Only normal train fits weights.
Current event and prior same-host events enter inference, never future messages.
Evaluate the same2m events/156,363 anomalies; keep all events and four initial-known/OOV
groups, time bins and coverage. Support floors50anomalies/100normal-OOV remain;
anomaly-OOV18 is inconclusive for a positive subgroup claim. AD/FAR remain N/A.

Gates per seed: normalFPR≤1%, recall≥80%, coverage≥99%. A rule must pass all three
seeds. Among eligible rules use meanF1, then within0.005 lower meanFPR, lower mean
decision time, lexical ID. No eligible: no-adoption. Do not refine sampler, threshold
or gate after seeing results. Passing detector gates still requires separate operator,
reference/trigger/causal-availability validation before any policy matrix.

## Additive accounting and stop rules

Previous baseline14fits/85evals plus6OOVevals;15historical update arms separate.
Incremental allowance3fullfits,6logicalevaluations,3validation population forwards.
Cumulative baseline17fits/91evals,baseline+OOV97evals. Saved-prediction recount/restore
verification is not another candidate. Model training score inference is part of fit;
two bounded forwards (original/restored models, the same1024normal-train contexts)
are audited separately from population inference; neither is a validation candidate.
First actual seed101 is the smoke, retained as a real run; no duplicated scientific
smoke fit. One CPU thread per worker,max2workers,aggregateRSS≤22GiB;Dfree≥15GiB,
Efree≥20GiB,additional workspace≤12GiB;smoke≤10min,seed≤30min,stage≤2h.
Pin execution source/config, candidate/cache/checkpoint/split inputs and environment
before first fit. Hash guards run before/after workers; stop on integrity/lineage,
resource/time/label leakage violations. Preserve failed attempts and refuse overwrite.

New roots:`artifacts/v2r/04/coverage_sampling_v2r_r2/` and
`artifacts/thunderbird/v2r/coverage_sampling_v2r_r2/seed{seed}/`.
After recount write paired deltas/groups/time bins, actual target and step counts,
candidate decision, report and a new verified E backup referencing old input packages.
HDFS and family extensions remain deferred; no policy-validation/exploratory-eval or
reserved Thunderbird holdout access. Keep earlier negative outcomes intact.
