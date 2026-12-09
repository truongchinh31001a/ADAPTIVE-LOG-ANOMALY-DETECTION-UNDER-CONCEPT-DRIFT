"""One train-only rare-target coverage contrast, independent of validation labels."""

from __future__ import annotations

import numpy as np
import pandas as pd

from adaptive_lad.detectors.deep_log import DeepLogDetector


def coverage_sample_indices(
    chronological: pd.DataFrame, budget: int, rare_maximum: int = 100
) -> np.ndarray:
    if any("label" in str(c).lower() for c in chronological.columns):
        raise ValueError("Sampler accepts label-free normal-training inputs only")
    if budget <= 0 or rare_maximum <= 0 or chronological.empty:
        raise ValueError("Need a nonempty population and positive budget/support")
    if not chronological.timestamp.is_monotonic_increasing:
        raise ValueError("Sampler requires stable chronological order")
    if chronological.event_uid.duplicated().any():
        raise ValueError("Duplicate training UID")
    if len(chronological) <= budget:
        return np.arange(len(chronological), dtype=np.int64)
    groups = chronological.groupby("template_id", sort=True).indices
    required: list[int] = []
    for locations in groups.values():
        positions = np.asarray(locations, dtype=np.int64)
        required.extend(
            positions
            if len(positions) <= rare_maximum
            else positions[len(positions) // 2 : len(positions) // 2 + 1]
        )
    mandatory = np.sort(np.asarray(required, dtype=np.int64))
    if len(mandatory) > budget:
        raise ValueError("Mandatory rare/all-template coverage exceeds the frozen budget")
    available = np.ones(len(chronological), dtype=bool)
    available[mandatory] = False
    rest = np.flatnonzero(available)
    remaining = budget - len(mandatory)
    selected = (
        rest[np.linspace(0, len(rest) - 1, remaining, dtype=np.int64)]
        if remaining
        else np.empty(0, dtype=np.int64)
    )
    return np.sort(np.r_[mandatory, selected])


class CoverageSamplerDeepLog(DeepLogDetector):
    """Only the training target sampler differs from the unchanged DeepLog parent."""

    def _sequence_arrays(self, events, *, sample_limit):
        if sample_limit is None or len(events) <= sample_limit:
            return super()._sequence_arrays(events, sample_limit=sample_limit)
        chronological = events.sort_values("timestamp", kind="stable")
        selected = coverage_sample_indices(chronological, sample_limit)
        contexts, targets = super()._sequence_arrays(chronological, sample_limit=None)
        return contexts[selected], targets[selected]
