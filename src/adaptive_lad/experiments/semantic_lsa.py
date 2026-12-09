"""Normal-only latent-semantic causal prediction, with lexical reconstruction audit."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize


def normalize_message(message: str) -> str:
    # Mask only a syntactically identified process PID. Body numbers/error codes stay.
    return " ".join(re.sub(r"(?<=\w)\[\d+\](?=:)", "[PID]", str(message)).lower().split())


def vectorizer(features: int = 2**18) -> HashingVectorizer:
    return HashingVectorizer(
        n_features=features,
        alternate_sign=False,
        norm=None,
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b\w+\b",
        stop_words=None,
        lowercase=False,
        dtype=np.float64,
    )


def weighted_idf(counts: sparse.csr_matrix, document_counts: np.ndarray) -> np.ndarray:
    weights = np.asarray(document_counts, dtype=np.float64)
    if len(weights) != counts.shape[0] or not len(weights) or (weights <= 0).any():
        raise ValueError("Need positive normal-train document multiplicities")
    present = counts.copy()
    present.data[:] = 1
    df = np.asarray(present.T @ weights).ravel()
    return np.log((1 + weights.sum()) / (1 + df)) + 1


def tfidf(counts: sparse.csr_matrix, idf: np.ndarray) -> sparse.csr_matrix:
    if counts.shape[1] != len(idf):
        raise ValueError("Feature/IDF schema mismatch")
    result = counts.copy().astype(np.float64)
    result.data = 1 + np.log(result.data)
    return normalize(result.multiply(idf).tocsr(), norm="l2", copy=False)


def prior_mean(vectors: np.ndarray, hosts: np.ndarray, length: int = 20) -> np.ndarray:
    """Average previous up-to-L same-host vectors; current/future are never included."""
    if len(vectors) != len(hosts) or length <= 0 or vectors.ndim != 2:
        raise ValueError("Invalid causal semantic inputs")
    keys, _ = pd.factorize(hosts, sort=False)
    if (keys < 0).any():
        raise ValueError("Missing host")
    order = np.argsort(keys, kind="stable")
    boundaries = np.r_[0, np.cumsum(np.bincount(keys))]
    result = np.zeros(vectors.shape, dtype=np.float32)
    for lo, hi in zip(boundaries[:-1], boundaries[1:], strict=True):
        ids = order[lo:hi]
        prefix = np.vstack(
            [np.zeros((1, vectors.shape[1])), np.cumsum(vectors[ids], axis=0, dtype=np.float64)]
        )
        positions = np.arange(len(ids))
        denominator = np.maximum(1, np.minimum(length, positions))
        result[ids] = (prefix[positions] - prefix[np.maximum(0, positions - length)]) / denominator[
            :, None
        ]
    return result


@dataclass
class CausalLSA:
    idf: np.ndarray
    components: np.ndarray
    coefficient: np.ndarray
    intercept: np.ndarray
    sequential_scale: float
    lexical_scale: float

    def embed(self, messages: list[str]) -> tuple[np.ndarray, np.ndarray]:
        matrix = tfidf(vectorizer(len(self.idf)).transform(messages), self.idf)
        projected = np.asarray(matrix @ self.components.T)
        energy = np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel()
        residual = np.where(
            energy == 0, 1.0, np.maximum(0, energy - np.square(projected).sum(axis=1))
        )
        return projected.astype(np.float32), residual

    def scores(self, current: np.ndarray, previous: np.ndarray, lexical: np.ndarray) -> np.ndarray:
        predicted = previous @ self.coefficient.T + self.intercept
        sequential = np.mean(np.square(current - predicted), axis=1)
        return np.maximum(sequential / self.sequential_scale, lexical / self.lexical_scale)

    def save(self, path: Path) -> None:
        if path.exists():
            raise FileExistsError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            path,
            idf=self.idf,
            components=self.components,
            coefficient=self.coefficient,
            intercept=self.intercept,
            sequential_scale=self.sequential_scale,
            lexical_scale=self.lexical_scale,
        )

    @classmethod
    def restore(cls, path: Path) -> CausalLSA:
        state = np.load(path, allow_pickle=False)
        return cls(
            state["idf"],
            state["components"],
            state["coefficient"],
            state["intercept"],
            float(state["sequential_scale"]),
            float(state["lexical_scale"]),
        )
