import copy
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
import pytest

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.data.bgl import make_demo_events
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.drift.generator import generate_scenario
from adaptive_lad.experiments import runner
from adaptive_lad.experiments.update_budget import (
    ARMS,
    RequestBudgetPolicy,
    make_budget_policy,
    midpoint_window,
    run_budget_group,
)
from adaptive_lad.policies.strategies import AdaptationDecision


def test_midpoint_is_position_based_and_has_future_opportunity():
    assert midpoint_window(list(range(190, 260))) == 224
    assert midpoint_window(list(range(95, 160))) == 126
    assert midpoint_window([4, 9]) == 4
    with pytest.raises(ValueError):
        midpoint_window([259])


def test_quota_prevents_delegate_state_updates_and_counts_empty_request():
    class Always:
        def __init__(self):
            self.calls = 0

        def decide(self, f):
            self.calls += 1
            return AdaptationDecision(f.window_id, True, 1.0, "alarm", "update", "test")

    base = Always()
    policy = RequestBudgetPolicy(base, 1, "cap")
    assert policy.decide(SimpleNamespace(window_id=10)).decision
    # No successful-update feedback is required: empty selection consumes request quota.
    assert not policy.decide(SimpleNamespace(window_id=11)).decision
    assert base.calls == policy.granted == 1
    assert policy.trace[-1]["budget_blocked_window"]
    assert policy.trace[-1]["raw_request_if_evaluated"] is None


@pytest.mark.parametrize("empty_selection", [False, True])
def test_shared_execution_observer_and_label_isolation_match_independent_runner(
    tmp_path, empty_selection
):
    generated = generate_scenario(
        make_demo_events(seed=17, num_windows=22, window_size=40),
        ScenarioConfig(
            "BUDGET",
            "frequency",
            "sudden",
            12,
            12,
            0.25,
            (),
            40,
            17,
            evaluation_start_window=5,
            evaluation_end_window=21,
        ),
    )
    detector_cfg = load_yaml("configs/detector/deep_log.yaml")
    detector_cfg.update(
        epochs=1,
        update_epochs=1,
        sequence_length=3,
        embedding_dim=4,
        hidden_size=8,
        max_training_sequences=70,
        replay_events=40,
        batch_size=64,
        top_k=2,
    )
    initial = build_detector(detector_cfg)
    initial.fit(generated.events[generated.events.window_id < 5])
    policy_cfg = load_yaml("configs/policy/default.yaml")
    policy_cfg.update(
        divergence_threshold=0.0,
        magnitude_threshold=0.0,
        minimum_persistence=1,
        adaptation_minimum_recurrent_template_events=1,
        adaptation_minimum_recurrent_template_windows=1,
    )
    if empty_selection:
        policy_cfg["adaptation_minimum_recurrent_template_events"] = 10**9
        # Make every evaluation target unknown: no low-risk bypass of recurrence.
        generated.events.loc[generated.events.window_id >= 5, "template_id"] = "UNSEEN_EDGE"
    char = load_yaml("configs/characterization/default.yaml")
    char["minimum_reference_events"] = 10
    ids = list(range(5, 22))
    kwargs = dict(
        warmup_windows=5,
        evaluation_window_ids=ids,
        characterization_reference_window_ids=[4],
        initial_detector=initial,
        characterization_config=char,
        policy_config=policy_cfg,
    )
    results, ledger, runtime, operations = run_budget_group(
        generated.events, generated.ground_truth, audit_dir=tmp_path / "shared", **kwargs
    )
    if empty_selection:
        assert not operations
        assert (
            results["periodic_uniform_B1"].adaptation_events.action.eq("skipped_empty_update").sum()
            == 1
        )
        assert results["periodic_uniform_B1"].adaptation_events.quota_used_after.max() == 1
    else:
        assert operations and all(o["optimizer_steps_actual"] > 0 for o in operations)
    assert runtime["model_window_evaluations"] < len(ARMS) * len(ids)
    for arm in ARMS:
        budget = make_budget_policy(arm, policy_cfg, ids)
        with patch.object(runner, "build_policy", lambda *a, _budget=budget, **k: _budget):
            independent = runner.run_experiment(
                generated.events,
                generated.ground_truth,
                method="proposed",
                warmup_windows=5,
                evaluation_window_ids=ids,
                characterization_reference_window_ids=[4],
                prefitted_detector=copy.deepcopy(initial),
                detector_config=detector_cfg,
                characterization_config=char,
                policy_config=policy_cfg,
            )
        pd.testing.assert_frame_equal(results[arm].predictions, independent.predictions)
        pd.testing.assert_frame_equal(results[arm].drift_features, independent.drift_features)
        pd.testing.assert_frame_equal(
            results[arm].adaptation_events[independent.adaptation_events.columns],
            independent.adaptation_events,
        )
        assert results[arm].metrics == independent.metrics
    changed = generated.events.copy()
    changed.loc[changed.window_id >= 5, "anomaly_label"] = (
        1 - changed.loc[changed.window_id >= 5, "anomaly_label"]
    )
    repeated, _, _, _ = run_budget_group(
        changed, generated.ground_truth, audit_dir=tmp_path / "label_flip", **kwargs
    )
    for arm in ARMS:
        assert results[arm].predictions.prediction.equals(repeated[arm].predictions.prediction)
        cols = ["window_id", "decision", "action", "adaptation_selected_count", "quota_used_after"]
        pd.testing.assert_frame_equal(
            results[arm].adaptation_events[cols], repeated[arm].adaptation_events[cols]
        )
