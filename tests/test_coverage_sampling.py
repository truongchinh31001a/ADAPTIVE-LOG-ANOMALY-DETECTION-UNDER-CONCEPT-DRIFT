import numpy as np
import pandas as pd
import pytest

from adaptive_lad.detectors.deep_log import DeepLogDetector
from adaptive_lad.experiments.coverage_sampling import (
    CoverageSamplerDeepLog,
    coverage_sample_indices,
)


def population():
    return pd.DataFrame(
        {
            "event_uid": [f"event-{i}" for i in range(45)],
            "timestamp": pd.date_range("2026-01-01", periods=45, freq="s", tz="UTC"),
            "host": ["a", "b", "a"] * 15,
            "template_id": ["common"] * 22 + ["rare"] * 2 + ["common"] * 20 + ["single"],
        }
    )


def test_coverage_is_complete_unique_and_deterministic():
    frame = population()
    indices = coverage_sample_indices(frame, 10, rare_maximum=2)
    assert len(indices) == len(np.unique(indices)) == 10
    assert np.all(indices[1:] > indices[:-1])
    assert {22, 23, 44}.issubset(indices)
    assert set(frame.iloc[indices].template_id) == set(frame.template_id)
    assert np.array_equal(indices, coverage_sample_indices(frame, 10, rare_maximum=2))
    assert np.array_equal(coverage_sample_indices(frame, 100), np.arange(45))


def test_sampler_cannot_discard_rare_support_to_satisfy_an_infeasible_budget():
    with pytest.raises(ValueError, match="exceeds"):
        coverage_sample_indices(population(), 2, rare_maximum=2)


def test_training_only_projection_rejects_truth_duplicates_and_future_order():
    frame = population()
    with pytest.raises(ValueError, match="label-free"):
        coverage_sample_indices(frame.assign(anomaly_label=0), 10, 2)
    with pytest.raises(ValueError, match="Duplicate"):
        coverage_sample_indices(frame.assign(event_uid="same"), 10, 2)
    with pytest.raises(ValueError, match="chronological"):
        coverage_sample_indices(frame.iloc[::-1], 10, 2)


def test_changing_sampler_preserves_original_contexts_and_initialization():
    frame = population()
    # Default rare threshold100 makes all45 mandatory, so use a larger fixture.
    frame = pd.concat(
        [
            frame.assign(
                event_uid=lambda f, j=j: f.event_uid + f"-{j}",
                timestamp=lambda f, j=j: f.timestamp + pd.Timedelta(minutes=j),
            )
            for j in range(8)
        ],
        ignore_index=True,
    )
    base = DeepLogDetector(sequence_length=4, random_seed=101)
    contrast = CoverageSamplerDeepLog(sequence_length=4, random_seed=101)
    base._ensure_templates(frame)
    contrast._ensure_templates(frame)
    for name, tensor in base.model.state_dict().items():
        assert np.array_equal(
            tensor.detach().numpy(), contrast.model.state_dict()[name].detach().numpy()
        )
    full_contexts, full_targets = base._sequence_arrays(frame, sample_limit=None)
    selected = coverage_sample_indices(frame, 80)
    contexts, targets = contrast._sequence_arrays(frame, sample_limit=80)
    assert np.array_equal(contexts, full_contexts[selected])
    assert np.array_equal(targets, full_targets[selected])
    assert np.array_equal(contrast._sequence_arrays(frame, sample_limit=None)[0], full_contexts)
