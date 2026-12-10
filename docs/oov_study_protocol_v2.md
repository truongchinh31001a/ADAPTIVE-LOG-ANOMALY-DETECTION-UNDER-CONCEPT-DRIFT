# V2-04 — Frozen parameter-signature OOV study r1

Registered 19/11/2026 before scoring this variant. Authorized by the user's request
to proceed after V2-03. One variant per domain, three development seeds, zero fits,
six logical detector-validation evaluations. No policy validation, exploratory-eval
scoring, holdout access, online update, or new detector family.

## Parent and question

Neither V2-03 parent passed baseline gates. Compare the diagnostic configurations
already fixed there: Thunderbird L20/k9 continuous host history; HDFS L20/k9 padded
within-block any-miss. These are diagnostic parents, not adopted baselines. Keep
weights, original contexts, all known-target decisions, population and initial OOV
groups fixed. Ask whether conservative parameter equivalence can explain and reduce
some forced OOV alarms. This bounded target-only contrast does not estimate a fully
normalized sequence model or deployment adaptation.

## Train-only catalogue and the single variant

Canonicalize full raw messages by masking only process-name[decimal PID], valid
IPv4 with optional valid port, explicit blk_integer, and 0x-prefixed hex addresses;
collapse whitespace. Preserve case, error/severity literals, numeric status/count
values, bare hexadecimal strings, usernames and paths. Reject reserved marker
collisions. Exact signature AND component must match normal train. HDFS component
includes source severity plus logger; Thunderbird uses its source component plus
the preserved message. No substring/similarity matching or future parser templates.

Catalogue includes ALL normal train, using frozen memberships. Each usable signature
requires at least5 observations, at least2 distinct hosts (Thunderbird) or blocks
(HDFS), and exactly one normal-train template ID in initial vocabulary. Store
ambiguous/unsupported entries as rejected, never choose a class by validation label
or majority label. Catalogue freezes before joining evaluation truth or scoring.

For an initial OOV target only, if the exact catalogue signature is eligible, score
the aliased known class using the unchanged parent logits/context. Past aliased
observations remain original UNKNOWN in context. This isolates current-target
aliasing, keeps known-target predictions unchanged, and is explicitly narrower than
normalizing the whole stream. Unmapped OOV remains anomaly. If no matches, retain
the no-op result. No new template/class/weights, waiting period or online admission;
current vocabulary equals initial vocabulary. Effective target aliases are logged
separately. Immediate decision latency0; quarantine/admission contamination N/A.

## Audit and leakage controls

Audit train-anomaly-only IDs separately from parser clusters created after train
and parser IDs observed outside available normal-train traces. For HDFS, retrospective
block availability differs from raw parser first appearance. First occurrence and
canonical-match evidence do not prove semantic equivalence or true semantic novelty.
Report unresolved signatures rather than inventing a ground-truth novelty label.
Do not normalize with validation/source-end template strings. Raw material is read
only for train catalogue and detector-validation OOV source lines; full HDFS IDs may
be used to audit first source occurrence, with no model score/selection on other roles.

Model inputs exclude truth. Join labels only after catalogue/application decisions.
Record four fixed initial groups. HDFS group truth is block label and OOV presence;
no event-level anomaly truth. For mapped memberships, report membership-in-anomalous
blocks as a proxy, not event contamination. Recurrence never grows the catalogue;
regression checks cover repeated benign/long anomalous unknowns, preservation of
error/status semantics, ambiguity, future extension refusal and original contexts.

## Outcomes, gates and bounds

Report per-seed precision/recall/F1, FP/FN/normal FPR, coverage, mapping attempts and
acceptances, normal-OOV FPR and anomaly-known/OOV recall with support. Preserve all
denominators, no removal/abstention. Parameter equivalence is not proof of normality.
Check possible collisions and mapped-event labels offline; a no-op/negative result
is valid. Save catalogue, request lineage, vocabulary versions/hashes, predictions,
original/aliased targets and contexts, state fingerprints and runtime.

Each seed: FPR≤1%, recall≥80%, coverage≥99%. Also mean normal-OOV FPR must decrease,
mean F1 must not decrease, and anomaly subgroup recall must not drop more than2pp
where support≥50. Normal-OOV FPR claims require100 units. Insufficient support is
inconclusive, not pass (Thunderbird anomaly-OOV18; HDFS normal-OOV3). No eligible
parent means diagnostic-only; no operator/policy adoption. Do not loosen gates.

Since known decisions are fixed, also report optimistic bounds: eliminate every
normal-OOV FP without losing any anomaly, and the corresponding minimum possible
FPR. HDFS already flags every anomaly-OOV block, so this OOV-only target intervention
cannot increase recall on the missed known-only blocks. These bounds do not apply
to other detector families or full-context normalization.

One CPU worker, one Torch thread; monitor actual worker-tree RSS≤22GiB, Dfree≥15GiB,
Efree≥20GiB, stage≤2h, seed≤30min. Smoke tests before batch; stop on data/seal/context
or prediction-pairing failure and preserve attempts. Restore all six actual parent
checkpoints; independently recount saved predictions and catalogue eligibility.
V1/V2 predecessor hashes remain protected except two progress checklists. Update
exposure r4, report, checklist and verified incremental E backup at completion.
