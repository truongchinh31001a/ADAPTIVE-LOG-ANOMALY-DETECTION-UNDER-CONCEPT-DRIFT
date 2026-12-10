from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from adaptive_lad.detectors.deep_log import DeepLogDetector
from adaptive_lad.experiments.update_intervention import intervene, representative_replay


def frame(count: int, offset: int = 0) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "event_uid": [f"e{i}" for i in range(offset, offset + count)],
            "timestamp": pd.to_datetime(np.arange(offset, offset + count), unit="s", utc=True),
            "host": ["host"] * count,
            "template_id": [f"T{i % 3}" for i in range(offset, offset + count)],
        }
    )


def test_representative_replay_is_causal_unique_deterministic_and_budget_matched() -> None:
    pool = frame(150)
    first = representative_replay(pool, 30, 7)
    pd.testing.assert_frame_equal(first, representative_replay(pool, 30, 7))
    assert len(first) == first.event_uid.nunique() == 30
    assert set(first.template_id) == set(pool.template_id)
    assert first.timestamp.is_monotonic_increasing
    assert set(first.event_uid).issubset(pool.event_uid)


def test_update_arms_preserve_noop_and_match_first_epoch(tmp_path: Path) -> None:
    initial = DeepLogDetector(
        sequence_length=3,
        embedding_dim=4,
        hidden_size=4,
        epochs=1,
        update_epochs=5,
        batch_size=16,
        replay_events=32,
    )
    initial.fit(frame(96))
    selected = frame(48, 100)
    a = intervene(copy.deepcopy(initial), selected, arm="A", output=tmp_path / "A")
    b = intervene(copy.deepcopy(initial), selected, arm="B", output=tmp_path / "B")
    c = intervene(copy.deepcopy(initial), selected, arm="C", output=tmp_path / "C")
    d = intervene(copy.deepcopy(initial), selected, arm="D", output=tmp_path / "D")
    assert a["final_fingerprint"] == b["final_fingerprint"] == a["initial_fingerprint"]
    assert c["first_epoch_weights_hash"] == d["final_weights_hash"]
    assert c["target_exposures"] == 5 * d["target_exposures"]
    for key in ["contexts", "targets"]:
        np.testing.assert_array_equal(
            np.load(tmp_path / "C/training_arrays.npz")[key],
            np.load(tmp_path / "D/training_arrays.npz")[key],
        )
    selected["anomaly_label"] = 0
    with pytest.raises(AssertionError, match="labels reached"):
        intervene(copy.deepcopy(initial), selected, arm="C", output=tmp_path / "bad")
