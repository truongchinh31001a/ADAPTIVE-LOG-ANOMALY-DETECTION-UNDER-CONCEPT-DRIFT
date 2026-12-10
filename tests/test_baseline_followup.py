import numpy as np
import pandas as pd
import pytest

from adaptive_lad.experiments.baseline_followup import (
    CountPCA,
    calibrated_predictions,
    count_features,
    coverage_tables,
    select_candidate,
)


def test_nll_strict_threshold_and_oov_override_without_label_input():
    nll = np.array([0.0, 2.0, 2.001, 0.1])
    unknown = np.array([False, False, False, True])
    assert calibrated_predictions(nll, unknown, 2.0, 1.0).tolist() == [0, 0, 1, 1]
    assert calibrated_predictions(nll, unknown, 2.0, 100.0).tolist() == [0, 0, 0, 1]
    with pytest.raises(ValueError):
        calibrated_predictions(np.array([np.nan]), np.array([False]), 1.0, 1.0)


def test_relative_composition_separates_explicit_length_and_keeps_other_short_blocks():
    sessions = pd.DataFrame(
        {"block_id": ["a", "b", "c"], "template_ids": [[1, 2], [1, 2, 1, 2], [9]]}
    )
    composition, unknown, _ = count_features(
        sessions, ["HF_D00000001", "HF_D00000002"], include_length=False
    )
    augmented, _, names = count_features(
        sessions, ["HF_D00000001", "HF_D00000002"], include_length=True
    )
    assert np.array_equal(composition[0], composition[1])
    assert augmented[0, -1] != augmented[1, -1]
    assert unknown.tolist() == [False, False, True] and names[-1] == "log1p_length"
    with pytest.raises(ValueError):
        count_features(
            sessions.assign(block_anomaly_label=0), ["HF_D00000001"], include_length=False
        )


def test_pca_numeric_restore_and_no_evaluation_refit(tmp_path):
    normal = np.array([[0.0, 1.0, 0.0], [0.1, 0.9, 0.0], [0.2, 0.8, 0.0], [0.3, 0.7, 0.0]])
    model = CountPCA.fit(normal)
    before = model.scaler_mean.copy()
    evaluation = np.array([[0.0, 1.0, 0.0], [0.1, 0.9, 100.0]])
    scores = model.score(evaluation)
    assert scores[1] > scores[0] and np.array_equal(before, model.scaler_mean)
    model.save(tmp_path / "model")
    assert np.allclose(CountPCA.restore(tmp_path / "model").score(evaluation), scores, atol=1e-12)


def test_common_candidate_requires_all_seeds_and_deterministic_is_not_replicated():
    rows = []
    for seed in [101, 202, 303]:
        rows.append(
            dict(
                candidate="bad",
                seed=seed,
                deterministic=False,
                normal_fpr=0.02 if seed == 303 else 0.001,
                recall=0.99,
                coverage=1.0,
                f1=0.95,
                decision_seconds=1.0,
            )
        )
    rows.append(
        dict(
            candidate="pca",
            seed=0,
            deterministic=True,
            normal_fpr=0.005,
            recall=0.85,
            coverage=1.0,
            f1=0.8,
            decision_seconds=1.0,
        )
    )
    assert select_candidate(pd.DataFrame(rows), [101, 202, 303])["selected"] == "pca"
    assert select_candidate(pd.DataFrame(rows[:2]), [101, 202, 303])["selected"] is None


def test_coverage_uses_actual_uid_order_and_normal_train_contexts():
    normal = pd.DataFrame(
        {
            "event_uid": list("abcdef"),
            "timestamp": pd.date_range("2020-01-01", periods=6, freq="s"),
            "host": ["h"] * 6,
            "template_id": ["A", "B"] * 3,
        }
    )
    result = coverage_tables(normal, ["a", "c", "f"], {"A": 2, "B": 3}, length=2)
    assert result["summary"].sampled_targets.iloc[0] == 3
    with pytest.raises(ValueError):
        coverage_tables(normal, ["a", "f", "c"], {"A": 2, "B": 3}, length=2)
