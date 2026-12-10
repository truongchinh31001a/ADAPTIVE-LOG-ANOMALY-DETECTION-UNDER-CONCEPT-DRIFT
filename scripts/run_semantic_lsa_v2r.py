"""Freeze and run one bounded normal-only latent-semantic family, never other splits."""

from __future__ import annotations

import argparse
import gc
import json
import os
import threading
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from run_baseline_followup_v2r import acquire_slot, watch, workspace_bytes
from sklearn.decomposition import TruncatedSVD
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_validation import population_metrics
from adaptive_lad.experiments.semantic_lsa import (
    CausalLSA,
    normalize_message,
    prior_mean,
    tfidf,
    vectorizer,
    weighted_idf,
)
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/semantic_lsa_v2r_r3.yaml"
MUTABLE = {
    "checklist.md",
    "docs/checklist_external_validation_v2.md",
    "docs/checklist_baseline_followup_v2.md",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def guard(items):
    for name, digest in items.items():
        assert sha256_file(ROOT / name) == digest, name


def dependencies():
    return {
        n: version(n)
        for n in ["numpy", "scipy", "pandas", "scikit-learn", "pyarrow", "psutil", "threadpoolctl"]
    }


def freeze(config):
    control = ROOT / config["controls"]
    if control.exists():
        raise FileExistsError(control)
    previous = read(ROOT / "artifacts/v2r/04/coverage_sampling_v2r_r2/freeze.json")
    seals = dict(previous["seals"])
    upstream = read(ROOT / "docs/coverage_sampling_backup_v2r_r2.json")
    package = Path(upstream["destination"])
    assert sha256_file(package / "payload_manifest.csv") == upstream["manifest_sha256"]
    for row in pd.read_csv(package / "payload_manifest.csv").itertuples(index=False):
        if row.path not in MUTABLE:
            seals[row.path] = row.sha256
    guard(seals)
    for name in [
        "src/adaptive_lad/experiments/semantic_lsa.py",
        "tests/test_semantic_lsa.py",
        "scripts/run_semantic_lsa_v2r.py",
        "configs/experiments/semantic_lsa_v2r_r3.yaml",
        config["protocol"],
        "docs/coverage_sampling_backup_v2r_r2.json",
    ]:
        seals[name] = sha256_file(ROOT / name)
    control.mkdir(parents=True)
    write_json(
        {
            **environment_manifest(),
            "status": "frozen_before_first_fit",
            "config": config,
            "seals": seals,
            "dependencies": dependencies(),
            "workspace_bytes": workspace_bytes(),
            "previous_backup": upstream["destination"],
            "scientific_fits": 0,
            "scientific_evaluations": 0,
        },
        control / "freeze.json",
    )
    print(f"FROZEN one LSA family;{len(seals)}hashes;0new fits/evals", flush=True)


def run(config):
    control = ROOT / config["controls"]
    frozen = read(control / "freeze.json")
    assert (
        frozen["status"] == "frozen_before_first_fit" and frozen["dependencies"] == dependencies()
    )
    guard(frozen["seals"])
    output = ROOT / config["output"]
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    slot = acquire_slot(control)
    started = time.monotonic()
    state = {"job_started": started, "job_limit_seconds": 600}
    done = threading.Event()
    observer = threading.Thread(
        target=watch,
        args=(control, output, done, state, frozen["workspace_bytes"], started),
        daemon=True,
    )
    observer.start()
    accounting = {
        "fit_attempts": 0,
        "idf_fits": 0,
        "svd_fits": 0,
        "ridge_fits": 0,
        "logical_evaluations": 0,
        "validation_population_score_passes": 0,
    }
    write_json(
        {**environment_manifest(), "status": "running", **accounting}, output / "execution.json"
    )
    try:
        with threadpool_limits(limits=1):
            execute(config, output, state, accounting)
        guard(frozen["seals"])
        write_json(
            {
                **environment_manifest(),
                "status": "complete",
                **accounting,
                "runtime_seconds": time.monotonic() - started,
                "dependencies": dependencies(),
                "source_inputs_unchanged": True,
                "holdout_unopened": True,
                "policy_validation_unscored": True,
            },
            output / "execution.json",
        )
    except Exception as error:
        write_json(
            {
                "status": "failed",
                "error_type": type(error).__name__,
                "error": str(error),
                "accounting": accounting,
            },
            output / "failure.json",
        )
        raise
    finally:
        done.set()
        observer.join(timeout=5)
        if slot.exists() and read(slot)["pid"] == os.getpid():
            slot.unlink()


def execute(config, output, state, accounting):
    frame = pd.read_parquet(
        ROOT / config["events"],
        columns=[
            "event_uid",
            "timestamp",
            "host",
            "raw_message",
            "template_id",
            "split",
            "anomaly_label",
            "window_id",
        ],
        filters=[("split", "in", ["train", "detector_validation"])],
    )
    assert frame.timestamp.is_monotonic_increasing and frame.event_uid.nunique() == 4000000
    normal = frame[(frame.split == "train") & (frame.anomaly_label == 0)].reset_index(drop=True)
    assert len(normal) == 1993410
    selected = np.linspace(0, len(normal) - 1, 300000, dtype=np.int64)
    for seed in config["seeds"]:
        parent = ROOT / config["parent_root"] / f"seed{seed}/L20/training_targets.parquet"
        assert (
            normal.iloc[selected]
            .event_uid.reset_index(drop=True)
            .equals(pd.read_parquet(parent).event_uid)
        )
    write_table(
        normal.iloc[selected][["event_uid", "timestamp", "host", "template_id"]],
        output / "training_targets.parquet",
    )
    normalized = normal.raw_message.map(normalize_message)
    normal_codes, normal_texts = pd.factorize(normalized, sort=False)
    normal_weights = np.bincount(normal_codes)
    del normalized
    all_normalized = frame.raw_message.map(normalize_message)
    all_codes, all_texts = pd.factorize(all_normalized, sort=False)
    del all_normalized
    eval_mask = frame.split.eq("detector_validation").to_numpy()
    assert eval_mask.sum() == 2000000 and eval_mask[-1] and not eval_mask[0]
    metadata = frame.loc[eval_mask, ["event_uid", "window_id", "anomaly_label"]].reset_index(
        drop=True
    )
    parent_vocabulary = read(ROOT / config["parent_root"] / "seed101/L20/initial/state.json")[
        "state"
    ]["vocabulary"]
    initial_oov = ~frame.loc[eval_mask, "template_id"].isin(parent_vocabulary).to_numpy()
    parent_prediction = pd.read_parquet(
        ROOT
        / config["parent_root"]
        / "seed101/L20_continuous/L20_k9_continuous_predictions.parquet"
    )
    assert metadata.event_uid.equals(parent_prediction.event_uid)
    assert metadata.anomaly_label.equals(parent_prediction.anomaly_label)
    assert np.array_equal(initial_oov, parent_prediction.initial_oov)
    assert metadata.anomaly_label.sum() == 156363 and initial_oov.sum() == 2088
    del parent_prediction
    hosts = frame.host.to_numpy()
    normal_hosts = normal.host.to_numpy()
    # Shared IDF is the first learned component of the first composite fit attempt.
    accounting["fit_attempts"] = 1
    write_json(
        {**accounting, "status": "first_composite_fit_started_before_IDF"},
        output / "execution.json",
    )
    print(f"IDF normal-only:{len(normal_texts)}unique texts/{len(normal)}documents", flush=True)
    counts = vectorizer(config["representation"]["hashing_features"]).transform(normal_texts)
    idf = weighted_idf(counts, normal_weights)
    accounting["idf_fits"] = 1
    matrix = tfidf(counts, idf)
    del counts, normal, frame
    gc.collect()
    np.save(output / "shared_normal_idf.npy", idf, allow_pickle=False)
    write_table(
        pd.DataFrame({"normalized_text": normal_texts, "normal_document_count": normal_weights}),
        output / "normal_training_corpus.parquet",
    )
    sample_weights = np.bincount(normal_codes[selected], minlength=len(normal_texts))
    support = np.flatnonzero(sample_weights)
    weighted = matrix[support].multiply(np.sqrt(sample_weights[support])[:, None]).tocsr()
    write_json(
        {
            "normal_documents": 1993410,
            "unique_normal_texts": len(normal_texts),
            "svd_target_uids": 300000,
            "unique_svd_texts": len(support),
            "idf_fit_split": "normal_train_only",
            "hashing_features": len(idf),
            "body_error_codes_preserved": True,
        },
        output / "representation_manifest.json",
    )
    for seed in config["seeds"]:
        seed_started = time.monotonic()
        if seed != 101:
            state.update(job_started=seed_started, job_limit_seconds=1800)
            accounting["fit_attempts"] += 1
        folder = output / f"seed{seed}"
        folder.mkdir()
        write_json(
            {**environment_manifest(), "status": "fit_started", "seed": seed},
            folder / "execution.json",
        )
        print(f"SVD/RIDGE seed{seed}:64dimensions,original300k targets", flush=True)
        accounting["svd_fits"] += 1
        svd = TruncatedSVD(
            n_components=64, algorithm="randomized", n_iter=5, n_oversamples=10, random_state=seed
        ).fit(weighted)
        assert np.allclose(svd.components_ @ svd.components_.T, np.eye(64), atol=1e-6)
        projections = np.asarray(matrix @ svd.components_.T)
        lex = np.maximum(
            0,
            np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel()
            - np.square(projections).sum(axis=1),
        )
        energy = np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel()
        lex[energy == 0] = 1
        current = projections.astype(np.float32)[normal_codes]
        previous = prior_mean(current, normal_hosts, 20)
        accounting["ridge_fits"] += 1
        reg = Ridge(alpha=1.0, fit_intercept=True, solver="cholesky").fit(
            previous[selected].astype(np.float64), current[selected].astype(np.float64)
        )
        train_seq = np.mean(np.square(current[selected] - reg.predict(previous[selected])), axis=1)
        train_lex = lex[normal_codes[selected]]
        seq_scale = max(float(np.quantile(train_seq, 0.95, method="linear")), 1e-12)
        lex_scale = max(float(np.quantile(train_lex, 0.95, method="linear")), 1e-12)
        model = CausalLSA(idf, svd.components_, reg.coef_, reg.intercept_, seq_scale, lex_scale)
        training_scores = np.maximum(train_seq / seq_scale, train_lex / lex_scale)
        model.save(folder / "model.npz")
        np.savez_compressed(
            folder / "training_scores.npz",
            scores=training_scores,
            sequential=train_seq,
            lexical=train_lex,
        )
        # Restore check includes both numeric inference and current-message transformation.
        restored = CausalLSA.restore(folder / "model.npz")
        sample = np.linspace(0, 299999, 1024, dtype=np.int64)
        assert np.array_equal(
            model.scores(current[selected[sample]], previous[selected[sample]], train_lex[sample]),
            restored.scores(
                current[selected[sample]], previous[selected[sample]], train_lex[sample]
            ),
        )
        text_sample = normal_texts[:16].tolist()
        assert all(
            np.array_equal(a, b)
            for a, b in zip(model.embed(text_sample), restored.embed(text_sample), strict=True)
        )
        saved_hash = sha256_file(folder / "model.npz")
        fit_seconds = time.monotonic() - seed_started
        del restored, current, previous, projections, lex, reg, svd
        gc.collect()
        print(f"SCORE seed{seed}:current messages + strictly prior same-host history", flush=True)
        unique_z = np.empty((len(all_texts), 64), dtype=np.float32)
        unique_lex = np.empty(len(all_texts), dtype=np.float64)
        for start in range(0, len(all_texts), 20000):
            stop = min(start + 20000, len(all_texts))
            unique_z[start:stop], unique_lex[start:stop] = model.embed(
                all_texts[start:stop].tolist()
            )
        current = unique_z[all_codes]
        previous = prior_mean(current, hosts, 20)
        scores = np.empty(2000000, dtype=np.float64)
        validation_z = current[2000000:]
        validation_previous = previous[2000000:]
        validation_lex = unique_lex[all_codes[2000000:]]
        accounting["validation_population_score_passes"] += 1
        for start in range(0, 2000000, 65536):
            stop = min(start + 65536, 2000000)
            scores[start:stop] = model.scores(
                validation_z[start:stop],
                validation_previous[start:stop],
                validation_lex[start:stop],
            )
        assert np.isfinite(scores).all() and np.isfinite(training_scores).all()
        write_table(
            metadata[["event_uid"]].assign(score=scores, initial_oov=initial_oov),
            folder / "scores.parquet",
        )
        rows = []
        for q in config["detector"]["threshold_quantiles"]:
            threshold = max(float(np.quantile(training_scores, q, method="linear")), 1e-12)
            decision_started = time.perf_counter()
            prediction = (initial_oov | (scores > threshold)).astype(np.int8)
            decision_seconds = time.perf_counter() - decision_started
            candidate = f"lsa_causal_q{q:g}"
            units = metadata.assign(initial_oov=initial_oov, prediction=prediction, covered=True)
            result = {
                "seed": seed,
                "candidate": candidate,
                "deterministic": False,
                "quantile": q,
                "threshold": threshold,
                "decision_seconds": decision_seconds,
                **population_metrics(units.anomaly_label.to_numpy(), prediction),
            }
            rows.append(result)
            write_table(units, folder / f"q{q:g}_predictions.parquet")
            accounting["logical_evaluations"] += 1
            print(
                f"RESULT seed{seed} q{q}:F1={result['f1']:.6f},"
                f"FPR={result['normal_fpr']:.5%},recall={result['recall']:.5%}",
                flush=True,
            )
        write_table(pd.DataFrame(rows), folder / "per_seed.csv")
        assert sha256_file(folder / "model.npz") == saved_hash
        elapsed = time.monotonic() - seed_started
        write_json(
            {
                **environment_manifest(),
                "status": "complete",
                "seed": seed,
                "fit_seconds": fit_seconds,
                "runtime_seconds": elapsed,
                "model_sha256": saved_hash,
                "restore_verified": True,
                "fit_rows": 300000,
                "normal_idf_documents": 1993410,
                "training_scale": {"sequential": seq_scale, "lexical": lex_scale},
                "source_scope": "normal_train_only",
                "logical_evaluations": 4,
                "validation_population_score_passes": 1,
                "holdout_unopened": True,
                "policy_validation_unscored": True,
            },
            folder / "execution.json",
        )
        guard(read(ROOT / config["controls"] / "freeze.json")["seals"])
        del (
            model,
            current,
            previous,
            validation_z,
            validation_previous,
            validation_lex,
            unique_z,
            unique_lex,
            scores,
            units,
        )
        gc.collect()
    assert accounting == {
        "fit_attempts": 3,
        "idf_fits": 1,
        "svd_fits": 3,
        "ridge_fits": 3,
        "logical_evaluations": 12,
        "validation_population_score_passes": 3,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["freeze", "run"], required=True)
    args = parser.parse_args()
    config = load_yaml(CONFIG)
    (freeze if args.stage == "freeze" else run)(config)


if __name__ == "__main__":
    main()
