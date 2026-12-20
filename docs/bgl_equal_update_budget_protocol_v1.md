# BGL request-budget comparison V1 — execution protocol

Prepared12/12/2026 following Thầy Vũ's feedback and the user's instruction “oke thực hiện thôi”. Freeze is the machine manifest written before validation smoke; this document alone does not assert an earlier preregistration. Existing primary and test scenarios have already been observed, so all results are post-primary supplementary/exploratory.

## Fixed scope and estimand

S1–S6 ×five paired model seeds ×five arms =150 logical test executions. Validation smoke: S1/S3/S6, seed101, same five arms =15. Static_B0 is a no-update anchor; proposed_cap_B1, naive_cap_B1, periodic_uniform_B1 and periodic_cap5_B1 have the same maximum quota of one granted request. A granted empty-selection request consumes quota. Quota is checked before calling the underlying policy; after exhaustion, the delegate is not advanced or probed. Blocked windows are not counterfactual raw requests.

Proposed/naive are not forced to spend quota in negative controls. Report realized requests, successes and skips; only compare equal-success subsets as equal actual-update counts, without dropping failed/missing-trigger seeds. Same request budget is not same SGD/target budget: frozen epochs5, replay20k, incoming tail20k and shared operator remain fixed, but actual input/targets/steps can differ by timing/admission. Capture actual targets, epochs, Adam steps, selected contamination and group runtime. Do not infer compute savings directly from request counts.

## Periodic placement

Uniform one-request schedule uses only sorted evaluation-window positions: index floor(H/2)-1. Test190–259 gives request after224, leaving35 scored windows; smoke95–159 gives126. Capped legacy periodic keeps interval5 (first194 test,99 smoke) and stops after its first request. Both contrasts are declared and reported separately; neither uses drift GT, proposed action timing or outcomes. No end-of-horizon interval70 comparator, retrospective best-time search or post-result schedule changes.

## Inputs and pairing

Use frozen BGL event hash/configs, generator construction and reference rule from V1. Test initial model fit provenance is offline normal0–189, evaluation190–259; validationfit0–94/eval95–159. Restore the existing D2-04 reconstructed checkpoint for each seed, pin file hashes against archived protected-source inventory, verify state fingerprint, and deep-copy paired state. These are not historical original checkpoints; D2-02.5 remains open.

Generate stationary backbone/pools exactly as primary; seed/magnitude/stream hashes must match per_seed_results.csv for every test case. Check static and proposed-cap metrics against original primary (all original proposed cases used≤1request); validation A0 metrics provide fidelity anchors. New quota arms are evaluated through genuine model/reference updates, never truncated old predictions.

## Execution fidelity and telemetry

The unchanged V1 ablation engine shares only trajectories with identical detector/reference/buffer state and identical selected UIDs. The new wrapper changes policy selection/quota only, retaining the original selector/operator and score-before-update order. Targeted tests compare full predictions, features, actions and metrics with independent unchanged runner executions on tiny DeepLog data, test quota state behavior and flip only evaluation labels. The shared-inference ledger is saved; physical model-window forwards/training operations differ from logical arm counts.

Use the existing read-only UpdateObserver for before/after weights/vocabulary/replay, selected/effective incoming/training-pool UID lineage and actual context/target arrays. Count actual Adam.step calls and assert agreement with arrays/epochs/batch size. Link each shared training operation to its arm membership and action window. Restore final successful-update snapshots and verify fingerprints before analysis acceptance. Old helper provenance labels are replaced only within new output snapshots.

Save every run's predictions, drift features, action trace (quota state/success/skip), original metrics, ground truth, resolved config, initial/final fingerprint pointers; save selected/target lineage and update operations. Offline labels join after selection; they never affect policy, selection or model update.

## Outcomes and statistics

Primary: overall event-F1, normal FPR, recall/confusions, requests/successes/skips, false-request count/FAR denominator and observed/censored AD. Pair by scenario/seed; n5 model seeds, not independent environments. Report mean/sample SD and differences against both declared periodic arms and naive; paired bootstrap uses the existing exhaustive n^n resampling, 95% percentile inverted_cdf, exploratory without p-values. No pooling windows/scenarios to inflate n.

Common intervals: S1/S2 221–259, S3 201–259, S4 206–259. Post-update F1 is secondary and policy-specific. For S5/S6, AD N/A and all granted requests are false under the unchanged adaptation GT. Detection benefit can still occur in S6: false under drift-necessity GT does not mean useless for detector refinement. Preserve quality/cost trade-offs and adverse/null outcomes; H2 is not promoted to full support solely from low counts.

## Resources, gate and stopping

Use at most2 isolated worker processes, CPU one torch thread per worker, no GPU/external datasets/holdouts. Budget maximum7200seconds for the full session; if elapsed/resources exceed this or pairing/fidelity/label/schedule checks fail, stop and retain logs/partial artifacts, then resolve the concrete issue without selecting a favorable replacement. Expected output size is below5GB; disk free checked before start. Source/config/protocol/checkpoint/data hashes are sealed; resume completed cases only if output hashes and sealed inputs match. No changed execution source during a worker.

Run unit/integration/quality gates first, then validation smoke and fidelity, then release the150-run test matrix. Main matrix seed workers may overlap, at most2. Analysis only begins after all expected combinations and hashes/accounting checks pass. Do not claim a final release, independent validation, applied English thesis or resolved historical-state gap from this experiment.
