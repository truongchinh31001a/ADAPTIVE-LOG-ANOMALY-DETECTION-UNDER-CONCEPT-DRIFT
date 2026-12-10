# V2R-05 — One normal-only LSA causal-prediction family (r3)

Registered05/12/2026 before any new IDF/SVD/ridge fit or validation score, following
the user's instruction to continue. r1/r2 negative outcomes and payload backups remain
immutable. Only Thunderbird normal train and already-observed detector-validation are
in scope. No HDFS family, supervised reference, policy/holdout/exploratory-eval access.

## Choice, provenance and falsifiable outcome

Select a lightweight semantic-input family: latent semantic analysis of raw log text,
plus a normal-trained causal predictor and lexical reconstruction residual. LSA is
linear bag-of-ngrams co-occurrence semantics, not a pretrained language model with
guaranteed semantic/negation understanding. No external encoder or new dependency.
It tests whether content and coarse causal context offer a useful operating point
where template-ID next-event models did not. It is neither LogSD nor LogRobust
reproduction. Rejection: no shared threshold quantile meets every-seed gates. No
post-outcome grid/architecture expansion. Corpus and dataset already seen: development.

Sources checked05/12/2026: [TruncatedSVD/LSA](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html),
[TF-IDF formula](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfTransformer.html),
[hashing limitations](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html),
[ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html).
The causal detector/score composition is a project proposal, not a published guarantee.
LogSD's original dual networks/frequency masking and LogRobust's supervised objective
are different. MiniLM was considered, not downloaded or run; this r3 chooses only LSA.

## Feature and causal boundary

Only raw current-message text is embedded. Lowercase, collapse whitespace, mask only
the syntactic process PID `process[digits]:`; retain body numbers/error codes and words
including not/no/failed/error. Hash word unigrams+bigrams,2^18positive bins, no stopwords,
single-character word/digit tokens retained. Collisions remain possible and are a
limitation; hashing is not a perfect semantic representation. No future template
catalogue or validation vocabulary/IDF is learned.

Smoothed IDF=log((1+n_normal_documents)/(1+normal_document_frequency))+1, using all
1,993,410normal train messages. Duplicate normalized messages may be stored once with
their exact multiplicity for IDF. Sublinear TF=1+log(count),L2normalize. For each actual
seed101/202/303, randomizedTruncatedSVD64,n_iter5,n_oversamples10 fits only original
300k linspace targets, using sqrt(multiplicity)-weighted unique TF-IDF rows. No r2
sampler substitution. Duplicate compression preserves weighted Gram energy; do not
interpret distinct texts or3seeds as independent environments.

Ridge(alpha1,intercept,Cholesky) maps mean previous up-to20same-host LSA vectors to
current64dimensional vector. Training causal contexts follow the existing normal-filtered
stitching; train inputs are label-free after normal selection. The ridge uses the same
300k target UIDs. Validation history warms on all observed train messages with labels
stripped, and includes previous observed validation messages, never current/future in
the predictor. Within-message bidirectional text processing is not across-event lookahead.

Score=max(sequentialMSE/train95scale,lexicalSquaredResidual/train95scale), both scales
computed only on300k training targets with floor1e-12. Lexical residual is the squared
TF-IDF norm outside the LSA span. Similarity to normal text cannot alone override a
high score or whitelist an initial-OOV event. Empty text has lexical residual1.
Initial-known/OOV uses the frozen DeepLog vocabulary979 for comparable group semantics.
Retain OOV→alert,all events and short histories; no admission/update/abstention.

Four candidates:score>normal-training combined-score quantiles0.95/0.99/0.995/0.999,
linear interpolation and floor1e-12,ORinitialOOV. One quantile config must pass all three
seeds:normalFPR≤1%,anomalyrecall≥80%,coverage≥99%. Selection maxmeanF1 then within0.005
lowerFPR,decisiontime,lexicalID. Noeligible→noadoption. Compare saved DeepLog top-k9 and
r1NLL×2 on identical UIDs; these are family comparisons, not isolating only embeddings.
Actual12candidates×4groups=48group audits and100k-event bins; preserve support
floors50anomalies/100normalOOV. AnomalyOOV18 remains unsupported for positive claims.

## Tests, accounting and execution

Regression fixtures must distinguish opened/not opened,no error/error,failed/success
anderrorcode0/1 in lexical features. These tests are lexical integrity, not a claim
of perfect anomaly decisions. Future/current/other-host modifications must not change
earlier causal means. WeightedIDF must match an expanded-corpus sklearn oracle.
Save numeric IDF/LSA/ridge/scales and test restore score equality on bounded samples.

Additive cap3composite fits/12evaluations/3validation population score passes. Fitted
components:one shared IDF,three actual randomized SVD andthree ridge fits, recorded
separately; no fake deterministic replications. Mark first fit attempt before IDF.
Previous17baselinefits/91evals plus6OOVevals;15historicalarms separate. After this scope
caps20baselinefits/103evals,baseline+OOV109. Encoder fine-tuning/other family not allowed.

One worker/oneBLAS thread,RSS22GiB,Dfree15GiB,Efree20GiB,additional12GiB;first actual
seed101 smoke10min,subsequent seed30min,stage2h. Stop on hash,resource,pairing,causal or
budget failure; no overwrite/retry adding unregistered fits. Pin source/config/data,
parent predictions/checkpoints and dependency versions before fit. Restore/metric
recount does not create additional candidates; record actual attempts on failures.
New roots follow config. Final reports/decision/exposure and verified new E backup
must preserve r1/r2 and distinguish supervised-reference deferred/N/A(V2R-05.3).
