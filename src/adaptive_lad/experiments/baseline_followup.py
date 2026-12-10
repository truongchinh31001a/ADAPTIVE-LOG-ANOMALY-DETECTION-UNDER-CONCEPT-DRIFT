"""Frozen V2R primitives: NLL calibration, count PCA and train-only coverage."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from adaptive_lad.experiments.baseline_validation import causal_contexts
from adaptive_lad.io import write_json


def calibrated_predictions(
    nll: np.ndarray, initial_oov: np.ndarray, scale: float, multiplier: float
) -> np.ndarray:
    nll, initial_oov = np.asarray(nll, dtype=np.float64), np.asarray(initial_oov)
    if (
        len(nll) != len(initial_oov)
        or not np.isfinite(nll).all()
        or (nll < 0).any()
        or not np.isfinite(scale)
        or not np.isfinite(multiplier)
        or scale <= 0
        or multiplier <= 0
    ):
        raise ValueError("Invalid NLL calibration inputs")
    return (initial_oov.astype(bool) | (nll > scale * multiplier)).astype(np.int8)


def count_features(
    sessions: pd.DataFrame, vocabulary: list[str], *, include_length: bool
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    if any("label" in str(column).lower() for column in sessions.columns):
        raise ValueError("Truth must not reach the feature engine")
    if (
        sessions.block_id.duplicated().any()
        or not vocabulary
        or len(set(vocabulary)) != len(vocabulary)
    ):
        raise ValueError("Invalid block population or vocabulary")
    mapping = {int(name.removeprefix("HF_D")): i for i, name in enumerate(vocabulary)}
    other = len(vocabulary)
    matrix = np.zeros((len(sessions), other + 1 + int(include_length)), dtype=np.float64)
    oov = np.zeros(len(sessions), dtype=bool)
    for i, ids in enumerate(sessions.template_ids):
        if not len(ids):
            raise ValueError("Empty blocks cannot be silently dropped")
        for value, count in zip(*np.unique(ids, return_counts=True), strict=True):
            index = mapping.get(int(value), other)
            matrix[i, index] += int(count) / len(ids)
        oov[i] = matrix[i, other] > 0
        if include_length:
            matrix[i, -1] = np.log1p(len(ids))
    names = [f"freq_{name}" for name in vocabulary] + ["freq_OTHER"]
    if include_length:
        names.append("log1p_length")
    return matrix, oov, names


@dataclass
class CountPCA:
    scaler_mean: np.ndarray
    scaler_scale: np.ndarray
    pca_mean: np.ndarray
    components: np.ndarray
    explained_variance_ratio: np.ndarray
    training_rows: int

    @classmethod
    def fit(cls, normal_features: np.ndarray, retained_variance: float = 0.95) -> CountPCA:
        if len(normal_features) < 2 or not np.isfinite(normal_features).all():
            raise ValueError("Need finite normal training rows")
        scaler = StandardScaler().fit(normal_features)
        normalized = scaler.transform(normal_features)
        pca = PCA(n_components=retained_variance, svd_solver="full").fit(normalized)
        return cls(
            scaler.mean_,
            scaler.scale_,
            pca.mean_,
            pca.components_,
            pca.explained_variance_ratio_,
            len(normal_features),
        )

    def score(self, features: np.ndarray) -> np.ndarray:
        if not np.isfinite(features).all() or features.shape[1] != len(self.scaler_mean):
            raise ValueError("Feature schema or finite-value violation")
        normalized = (features - self.scaler_mean) / self.scaler_scale - self.pca_mean
        reconstructed = (normalized @ self.components.T) @ self.components
        return np.mean(np.square(normalized - reconstructed), axis=1)

    def save(self, path: Path) -> None:
        if path.exists():
            raise FileExistsError(path)
        path.mkdir(parents=True)
        np.savez_compressed(
            path / "state.npz",
            scaler_mean=self.scaler_mean,
            scaler_scale=self.scaler_scale,
            pca_mean=self.pca_mean,
            components=self.components,
            explained_variance_ratio=self.explained_variance_ratio,
        )
        write_json(
            {
                "training_rows": self.training_rows,
                "solver": "full",
                "randomness": "none",
                "fitted_on": "normal_train_only",
            },
            path / "metadata.json",
        )

    @classmethod
    def restore(cls, path: Path) -> CountPCA:
        import json

        arrays = np.load(path / "state.npz", allow_pickle=False)
        metadata = json.loads((path / "metadata.json").read_text())
        return cls(
            scaler_mean=arrays["scaler_mean"],
            scaler_scale=arrays["scaler_scale"],
            pca_mean=arrays["pca_mean"],
            components=arrays["components"],
            explained_variance_ratio=arrays["explained_variance_ratio"],
            training_rows=metadata["training_rows"],
        )


def select_candidate(rows: pd.DataFrame, seeds: list[int]) -> dict[str, Any]:
    summaries = []
    for candidate, part in rows.groupby("candidate", sort=True):
        deterministic = bool(part.deterministic.all())
        complete = len(part) == (1 if deterministic else len(seeds))
        if not deterministic:
            complete = complete and set(part.seed.astype(int)) == set(seeds)
        eligible = complete and bool(
            ((part.normal_fpr <= 0.01) & (part.recall >= 0.8) & (part.coverage >= 0.99)).all()
        )
        summaries.append(
            {
                "candidate": candidate,
                "eligible": eligible,
                "deterministic": deterministic,
                "runs": len(part),
                "mean_f1": float(part.f1.mean()),
                "mean_fpr": float(part.normal_fpr.mean()),
                "mean_seconds": float(part.decision_seconds.mean()),
            }
        )
    summary = pd.DataFrame(summaries)
    eligible = summary[summary.eligible] if len(summary) else summary
    if eligible.empty:
        return {"selected": None, "decision": "no_adoption", "summary": summaries}
    tied = eligible[eligible.mean_f1 >= eligible.mean_f1.max() - 0.005]
    winner = tied.sort_values(["mean_fpr", "mean_seconds", "candidate"]).iloc[0].candidate
    return {
        "selected": winner,
        "decision": "eligible_for_further_development_only",
        "summary": summaries,
    }


def coverage_tables(
    normal: pd.DataFrame, selected_uids: list[str], vocabulary: dict[str, int], *, length: int = 20
) -> dict[str, pd.DataFrame]:
    if any("label" in str(column).lower() for column in normal.columns):
        raise ValueError("Coverage engine requires label-free normal train projection")
    frame = normal.sort_values("timestamp", kind="stable").reset_index(drop=True).copy()
    if frame.event_uid.duplicated().any():
        raise ValueError("Duplicate candidate UID")
    locations = pd.Index(frame.event_uid).get_indexer(selected_uids)
    if (locations < 0).any() or len(np.unique(locations)) != len(locations):
        raise ValueError("Missing or duplicate sampled UID")
    expected = np.linspace(0, len(frame) - 1, len(selected_uids), dtype=np.int64)
    if not np.array_equal(locations, expected):
        raise ValueError("Actual sampled UID order differs from frozen original linspace")
    codes = frame.template_id.map(vocabulary).to_numpy(dtype=np.int64)
    if (codes < 2).any():
        raise ValueError("Unknown target in normal training pool")
    contexts, _ = causal_contexts(codes, frame.host.to_numpy(), length)
    signature = pd.util.hash_pandas_object(pd.DataFrame(np.c_[contexts, codes]), index=False)
    frame["sampled"] = False
    frame.loc[locations, "sampled"] = True
    frame["context_hash64"] = signature
    frame["hour"] = frame.timestamp.dt.floor("h")
    result = {}
    for name, key in [("template", "template_id"), ("sequence", "host"), ("hour", "hour")]:
        result[name] = (
            frame.groupby(key, sort=True)
            .agg(
                candidates=("event_uid", "size"),
                sampled_targets=("sampled", "sum"),
                candidate_context_hashes=("context_hash64", "nunique"),
            )
            .reset_index()
        )
    result["summary"] = pd.DataFrame(
        [
            {
                "candidate_targets": len(frame),
                "sampled_targets": len(locations),
                "unique_sampled_uids": len(np.unique(locations)),
                "duplicate_sample_exposures": 0,
                "candidate_context_hashes": int(signature.nunique()),
                "sampled_context_hashes": int(signature.iloc[locations].nunique()),
                "context_hash_not_collision_free_proof": True,
            }
        ]
    )
    missing = ~signature.isin(set(signature.iloc[locations]))
    examples = frame.loc[missing].drop_duplicates("context_hash64").head(1000)
    result["lost_context_examples"] = examples[
        ["event_uid", "timestamp", "host", "template_id", "context_hash64"]
    ].copy()
    result["lost_context_examples"]["original_context_codes"] = [
        contexts[int(i)].tolist() for i in examples.index
    ]
    return result
