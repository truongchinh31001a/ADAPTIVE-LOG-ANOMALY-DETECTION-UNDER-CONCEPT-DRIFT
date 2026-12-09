import numpy as np
import pandas as pd
import pytest

from adaptive_lad.detectors.deep_log import DeepLogDetector
from adaptive_lad.experiments.baseline_validation import (
    block_decisions,
    candidate_summary,
    causal_contexts,
    choose_candidate,
    infer_top_k,
    population_metrics,
)


def test_contexts_prior_only_across_interleaved_hosts_and_reset():
    targets = np.array([2, 3, 4, 5, 6])
    contexts, history = causal_contexts(targets, np.array(["a", "b", "a", "a", "b"]), 2)
    assert contexts.tolist() == [[0, 0], [0, 0], [0, 2], [2, 4], [0, 3]]
    assert history.tolist() == [0, 0, 1, 2, 1]
    reset, _ = causal_contexts(targets, np.array(["a0", "b0", "a0", "a1", "b1"]), 2)
    assert reset[3:].tolist() == [[0, 0], [0, 0]]
    changed = targets.copy()
    changed[3:] = 100
    assert np.array_equal(
        causal_contexts(changed, np.array(["a", "b", "a", "a", "b"]), 2)[0][:4], contexts[:4]
    )


def test_vectorized_context_and_multik_predictions_match_v1_reference():
    frame = pd.DataFrame(
        {
            "timestamp": pd.date_range("2020-01-01", periods=20, freq="s"),
            "template_id": ["a", "b", "c", "d"] * 5,
            "host": ["h1", "h2", "h1", "h1"] * 5,
        }
    )
    model = DeepLogDetector(
        sequence_length=3, embedding_dim=4, hidden_size=8, epochs=1, batch_size=8
    )
    model.fit(frame)
    frame.loc[19, "template_id"] = "unseen"
    target = frame.template_id.map(model.template_to_index).fillna(1).to_numpy(dtype=np.int64)
    contexts, _ = causal_contexts(target, frame.host.to_numpy(), 3)
    reference, truth = model._sequence_arrays(frame, sample_limit=None)
    assert np.array_equal(contexts, reference) and np.array_equal(target, truth)
    result = infer_top_k(model, contexts, target, [1, 3, 5, 9])
    for k in [1, 3, 5, 9]:
        model.top_k = k
        score, predicted = model._infer_arrays(reference, truth)
        assert np.array_equal(predicted, result[f"miss_k{k}"])
        assert np.array_equal(score, result["nll"])


def test_block_prefix_abstention_fraction_and_oov_are_explicit():
    events = pd.DataFrame(
        {
            "block_id": ["short", "short", "oov", "long", "long", "long"],
            "initial_oov": [False, False, True, False, False, False],
            "history_count": [0, 1, 0, 0, 1, 2],
            "full_context": [False, False, False, False, False, True],
            "miss_k9": [1, 0, 1, 1, 0, 0],
        }
    )
    base = block_decisions(events, "miss_k9", "any_miss").set_index("block_id")
    prefix = block_decisions(events, "miss_k9", "full_context").set_index("block_id")
    assert base.prediction.tolist() == [1, 1, 1]
    assert prefix.prediction.tolist() == [0, 1, 0]
    assert prefix.covered.tolist() == [False, True, True]
    metrics = population_metrics(
        np.array([1, 1, 0]), prefix.prediction.to_numpy(), prefix.covered.to_numpy()
    )
    assert metrics["fn"] == 1 and metrics["coverage"] == pytest.approx(2 / 3)
    many = pd.DataFrame(
        {
            "block_id": ["b"] * 11,
            "initial_oov": [False] * 11,
            "history_count": range(11),
            "full_context": [True] * 11,
            "miss_k9": [1] + [0] * 10,
        }
    )
    assert block_decisions(many, "miss_k9", "fraction_010").prediction.iloc[0] == 0
    many.loc[0, "initial_oov"] = True
    assert block_decisions(many, "miss_k9", "fraction_010").prediction.iloc[0] == 1


def test_selection_all_seeds_required_and_no_silent_gate_relaxation():
    rows = []
    for variant, f1, fpr in [
        ("best", 0.90, 0.02),
        ("eligible", 0.8, 0.009),
        ("tied", 0.797, 0.001),
    ]:
        for seed in [101, 202, 303]:
            rows.append(
                dict(
                    dataset="d",
                    variant=variant,
                    seed=seed,
                    f1=f1,
                    normal_fpr=fpr,
                    recall=0.9,
                    coverage=1.0,
                    inference_seconds=1.0,
                )
            )
    summary = candidate_summary(pd.DataFrame(rows), [101, 202, 303])
    assert choose_candidate(summary) == "tied"
    assert choose_candidate(summary[summary.variant == "best"]) is None
    assert choose_candidate(summary, require_eligible=False) == "best"
    incomplete = candidate_summary(pd.DataFrame(rows).iloc[:2], [101, 202, 303])
    assert not incomplete.eligible.any()
