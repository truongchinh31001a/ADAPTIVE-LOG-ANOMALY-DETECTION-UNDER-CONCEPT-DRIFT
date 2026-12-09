import copy
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path

import pandas as pd
import pytest

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.data.bgl import make_demo_events
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.drift.characterization import DriftFeatures
from adaptive_lad.drift.generator import generate_scenario
from adaptive_lad.experiments import runner
from adaptive_lad.experiments.ablation import run_ablation_group
from adaptive_lad.policies.ablations import (
    AblationSpec,
    make_ablation_policy,
    select_for_ablation,
    trigger_state,
)
from adaptive_lad.policies.strategies import ProposedDriftAwarePolicy

ROOT = Path(__file__).resolve().parents[1]


def specs():
    config = load_yaml(ROOT / "configs/experiments/ablation_v1.yaml")
    return [AblationSpec.from_mapping(load_yaml(ROOT / p)) for p in config["variants"].values()]


def feature(window=0, **overrides):
    values = dict(
        window_id=window,
        start_time=pd.Timestamp("2026-01-01", tz="UTC"),
        end_time=pd.Timestamp("2026-01-01", tz="UTC"),
        num_events=100,
        num_templates=5,
        num_new_templates=0,
        new_template_rate=0.0,
        template_frequency_vector="{}",
        distribution_divergence=0.2,
        drift_magnitude=0.1,
        persistence=6,
        anomaly_evidence=0.05,
    )
    values.update(overrides)
    return DriftFeatures(**values)


def test_each_variant_changes_exactly_one_declared_flag():
    variants = specs()
    full = asdict(variants[0])
    for variant in variants:
        differences = {k for k, v in asdict(variant).items() if k != "variant" and v != full[k]}
        assert len(differences) == (0 if variant.variant == "A0" else 1)
    bad = asdict(variants[1])
    bad["transient_guard_enabled"] = False
    with pytest.raises(ValueError, match="one-component"):
        AblationSpec.from_mapping(bad)


def test_a0_and_a5_use_the_unmodified_primary_policy_class():
    config = load_yaml(ROOT / "configs/policy/default.yaml")
    assert type(make_ablation_policy(config, specs()[0])) is ProposedDriftAwarePolicy
    assert type(make_ablation_policy(config, specs()[5])) is ProposedDriftAwarePolicy


def test_a0_a3_decisions_and_relevant_state_match_across_threshold_edges():
    config = load_yaml(ROOT / "configs/policy/default.yaml")
    a0 = make_ablation_policy(config, specs()[0])
    a3 = make_ablation_policy(config, specs()[3])
    combinations = product(
        [0.0, 0.049, 0.05, 0.2],
        [0.0, 0.029, 0.03, 0.2],
        [0.029, 0.03, 0.2],
        [0, 5, 6, 10],
        [0.1, 0.11, 0.5],
    )
    for window, (jsd, ntr, magnitude, persistence, evidence) in enumerate(combinations):
        current = feature(
            window,
            distribution_divergence=jsd,
            new_template_rate=ntr,
            drift_magnitude=magnitude,
            persistence=persistence,
            anomaly_evidence=evidence,
        )
        first, second = a0.decide(current), a3.decide(current)
        assert first.decision == second.decision
        assert first.action == second.action
        assert trigger_state(a0) == trigger_state(a3)


def test_a1_only_bypasses_persistence_and_retains_transient_guard():
    config = load_yaml(ROOT / "configs/policy/default.yaml")
    a0 = make_ablation_policy(config, specs()[0])
    a1 = make_ablation_policy(config, specs()[1])
    assert not a0.decide(feature(persistence=1)).decision
    assert a1.decide(feature(persistence=1)).decision
    guarded = make_ablation_policy(config, specs()[1])
    assert not guarded.decide(feature(persistence=1, anomaly_evidence=0.5)).decision
    emergence = make_ablation_policy(config, specs()[1])
    assert emergence.decide(
        feature(persistence=1, anomaly_evidence=0.5, new_template_rate=0.2)
    ).decision
    assert emergence.minimum_persistence == 6


def test_a2_is_structural_policy_ablation_and_keeps_emergence_bookkeeping():
    config = load_yaml(ROOT / "configs/policy/default.yaml")
    a0 = make_ablation_policy(config, specs()[0])
    a2 = make_ablation_policy(config, specs()[2])
    current = feature(distribution_divergence=0.01, new_template_rate=0.1)
    assert a0.decide(current).decision
    assert not a2.decide(current).decision
    assert a2.last_emergence_signal == current.window_id


def test_a4_removes_hysteresis_but_retains_inclusive_ten_window_cooldown():
    config = load_yaml(ROOT / "configs/policy/default.yaml")
    full = make_ablation_policy(config, specs()[0])
    ablated = make_ablation_policy(config, specs()[4])
    full_actions = [w for w in range(24) if full.decide(feature(w)).decision]
    ablated_actions = [w for w in range(24) if ablated.decide(feature(w)).decision]
    assert full_actions == [0]
    assert ablated_actions == [0, 11, 22]
    assert ablated.cooldown_windows == full.cooldown_windows == 10


def test_a5_removes_only_recurrent_high_risk_eligibility_and_rejects_labels():
    config = load_yaml(ROOT / "configs/policy/default.yaml")
    config["adaptation_minimum_recurrent_template_events"] = 3
    buffered = pd.DataFrame(
        {
            "event_uid": ["a", "b", "c", "n"],
            "window_id": [1, 2, 3, 3],
            "template_id": ["HIGH", "HIGH", "HIGH", "LOW"],
            "_normalized_anomaly_score": [1, 1, 1, 0.1],
            "_prediction": [1, 1, 1, 0],
            "_novel_to_reference": [True, True, True, False],
        }
    )
    full = select_for_ablation(buffered, config, specs()[0])
    ablated = select_for_ablation(buffered, config, specs()[5])
    assert full.selected_count == 4
    assert list(ablated.events.event_uid) == ["n"]
    assert full.recurrent_template_count == ablated.recurrent_template_count == 1
    with pytest.raises(ValueError, match="labels"):
        select_for_ablation(buffered.assign(anomaly_label=0), config, specs()[5])


@pytest.mark.parametrize("detector_kind", ["template_frequency", "deep_log"])
def test_shared_runner_matches_frozen_runner_for_every_variant(monkeypatch, detector_kind):
    generated = generate_scenario(
        make_demo_events(seed=17, num_windows=15, window_size=40),
        replace(
            ScenarioConfig.from_yaml(ROOT / "configs/scenarios/s3_sudden_emergence.yaml"),
            window_size=40,
        ),
    )
    policy_config = load_yaml(ROOT / "configs/policy/default.yaml")
    policy_config.update(minimum_persistence=2, adaptation_minimum_recurrent_template_events=3)
    detector_config = load_yaml(ROOT / f"configs/detector/{detector_kind}.yaml")
    if detector_kind == "deep_log":
        detector_config.update(
            epochs=1,
            update_epochs=1,
            embedding_dim=4,
            hidden_size=8,
            max_training_sequences=200,
            batch_size=64,
        )
    detector = build_detector(detector_config)
    detector.fit(generated.events[generated.events.window_id < 5])
    characterization = load_yaml(ROOT / "configs/characterization/default.yaml")
    variants = specs()
    shared, _, runtime = run_ablation_group(
        generated.events,
        generated.ground_truth,
        warmup_windows=5,
        evaluation_window_ids=list(range(5, 15)),
        characterization_reference_window_ids=list(range(5)),
        initial_detector=detector,
        characterization_config=characterization,
        policy_config=policy_config,
        specs=variants,
    )
    assert runtime["a0_a3_window_checks"] == 10
    for variant in variants:
        monkeypatch.setattr(
            runner,
            "build_policy",
            lambda *args, spec=variant, **kwargs: make_ablation_policy(policy_config, spec),
        )
        monkeypatch.setattr(
            runner,
            "select_adaptation_candidates",
            lambda buffered, spec=variant, **kwargs: select_for_ablation(
                buffered, policy_config, spec
            ),
        )
        reference = runner.run_experiment(
            generated.events,
            generated.ground_truth,
            method="proposed",
            warmup_windows=5,
            detector_config=detector_config,
            characterization_config=characterization,
            policy_config=policy_config,
            evaluation_window_ids=list(range(5, 15)),
            prefitted_detector=copy.deepcopy(detector),
            characterization_reference_window_ids=list(range(5)),
        )
        pd.testing.assert_frame_equal(shared[variant.variant].predictions, reference.predictions)
        pd.testing.assert_frame_equal(
            shared[variant.variant].drift_features, reference.drift_features
        )
        pd.testing.assert_frame_equal(
            shared[variant.variant].adaptation_events[reference.adaptation_events.columns],
            reference.adaptation_events,
        )
        assert shared[variant.variant].metrics == reference.metrics
