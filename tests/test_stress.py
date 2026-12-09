import copy
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.data.bgl import make_demo_events
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.drift.generator import generate_scenario
from adaptive_lad.experiments import runner
from adaptive_lad.experiments.stress import run_audited_experiment

ROOT = Path(__file__).resolve().parents[1]


def demo_config(duration=10):
    return ScenarioConfig(
        scenario_id="STRESS",
        drift_type="transient_anomaly",
        temporal_pattern="sudden",
        start_window=10,
        end_window=10 + duration - 1,
        drift_magnitude=0.25,
        affected_templates=(),
        window_size=40,
        random_seed=17,
        evaluation_start_window=5,
        evaluation_end_window=29,
    )


@pytest.mark.parametrize("duration", [10, 20])
def test_long_burst_is_negative_target_with_deterministic_prefix_and_recovery(duration):
    events = make_demo_events(seed=17, num_windows=35, window_size=40)
    config = demo_config(duration)
    actual = generate_scenario(events, config)
    repeated = generate_scenario(events, config)
    pd.testing.assert_frame_equal(actual.events, repeated.events)
    assert actual.ground_truth["episodes"] == []
    assert not actual.ground_truth["requires_adaptation"]
    assert actual.ground_truth["invalid_regions"][0]["end_window"] == 10 + duration - 1
    short = generate_scenario(events, replace(config, end_window=14))
    cols = ["event_uid", "template_id", "anomaly_label"]
    pd.testing.assert_frame_equal(
        actual.events.loc[actual.events.window_id <= 14, cols],
        short.events.loc[short.events.window_id <= 14, cols],
    )
    control = generate_scenario(
        events,
        replace(
            config,
            drift_type="none",
            temporal_pattern="none",
            start_window=None,
            end_window=None,
            drift_magnitude=0.0,
        ),
    )
    mask = (actual.events.window_id < 10) | (actual.events.window_id >= 10 + duration)
    pd.testing.assert_frame_equal(actual.events.loc[mask, cols], control.events.loc[mask, cols])


def test_transient_generator_is_stable_across_process_hash_seeds():
    code = """
from adaptive_lad.config import ScenarioConfig
from adaptive_lad.data.bgl import make_demo_events
from adaptive_lad.drift.generator import generate_scenario
c=ScenarioConfig('STRESS','transient_anomaly','sudden',10,29,.25,(),40,17)
print(generate_scenario(make_demo_events(seed=17,num_windows=35,window_size=40),c).ground_truth['stream_sha256'])
"""
    hashes = []
    for seed in ["0", "1"]:
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env={**os.environ, "PYTHONHASHSEED": seed},
            check=True,
            capture_output=True,
            text=True,
        )
        hashes.append(result.stdout.strip())
    assert len(hashes[0]) == 64 and hashes[0] == hashes[1]


@pytest.mark.parametrize("kind", ["template_frequency", "deep_log"])
def test_audit_matches_original_all_methods_and_label_flip_cannot_change_selection(kind):
    generated = generate_scenario(
        make_demo_events(seed=17, num_windows=35, window_size=40), demo_config()
    )
    detector_config = load_yaml(ROOT / f"configs/detector/{kind}.yaml")
    if kind == "deep_log":
        detector_config.update(
            epochs=1,
            update_epochs=1,
            embedding_dim=4,
            hidden_size=8,
            max_training_sequences=120,
            batch_size=64,
        )
    detector = build_detector(detector_config)
    detector.fit(generated.events[generated.events.window_id < 5])
    policy = load_yaml(ROOT / "configs/policy/default.yaml")
    policy.update(
        minimum_persistence=3,
        adaptation_minimum_recurrent_template_events=3,
        adaptation_minimum_recurrent_template_windows=2,
    )
    kwargs = dict(
        warmup_windows=5,
        detector_config=detector_config,
        characterization_config=load_yaml(ROOT / "configs/characterization/default.yaml"),
        policy_config=policy,
        evaluation_window_ids=list(range(5, 30)),
        characterization_reference_window_ids=list(range(5)),
    )
    original_selector = runner.select_adaptation_candidates
    flipped = generated.events.copy()
    mask = flipped.window_id >= 5
    flipped.loc[mask, "anomaly_label"] = 1 - flipped.loc[mask, "anomaly_label"]
    for method in ["static", "periodic", "naive", "proposed"]:
        expected = runner.run_experiment(
            generated.events,
            generated.ground_truth,
            prefitted_detector=copy.deepcopy(detector),
            method=method,
            **kwargs,
        )
        audited = run_audited_experiment(
            generated.events,
            generated.ground_truth,
            prefitted_detector=copy.deepcopy(detector),
            method=method,
            **kwargs,
        )
        assert runner.select_adaptation_candidates is original_selector
        actual = audited.result
        pd.testing.assert_frame_equal(expected.predictions, actual.predictions)
        pd.testing.assert_frame_equal(expected.drift_features, actual.drift_features)
        pd.testing.assert_frame_equal(
            expected.adaptation_events, actual.adaptation_events[expected.adaptation_events.columns]
        )
        assert expected.metrics == actual.metrics
        other = run_audited_experiment(
            flipped,
            generated.ground_truth,
            prefitted_detector=copy.deepcopy(detector),
            method=method,
            **kwargs,
        )
        pd.testing.assert_frame_equal(
            actual.predictions.drop(columns="anomaly_label"),
            other.result.predictions.drop(columns="anomaly_label"),
        )
        pd.testing.assert_frame_equal(
            actual.adaptation_events[expected.adaptation_events.columns],
            other.result.adaptation_events[expected.adaptation_events.columns],
        )
        cols = [c for c in audited.candidates if c != "anomaly_label_offline"]
        pd.testing.assert_frame_equal(audited.candidates[cols], other.candidates[cols])
        selected = audited.candidates[audited.candidates.selected.astype(bool)]
        assert int(selected.anomaly_label_offline.sum()) == int(
            actual.adaptation_events.selected_true_anomalies_offline.sum()
        )


def test_original_selector_is_restored_if_runner_fails(monkeypatch):
    original = runner.select_adaptation_candidates

    def fail(*args, **kwargs):
        assert runner.select_adaptation_candidates is not original
        raise RuntimeError("probe")

    monkeypatch.setattr(runner, "run_experiment", fail)
    with pytest.raises(RuntimeError, match="probe"):
        run_audited_experiment(make_demo_events(num_windows=5, window_size=40), {})
    assert runner.select_adaptation_candidates is original


def test_stress_matrix_and_checkpoint_registry_are_explicit():
    config = load_yaml(ROOT / "configs/experiments/stress_v1.yaml")
    assert len(config["test_seeds"]) * len(config["test_cases"]) * len(config["methods"]) == 48
    registry = json.loads((ROOT / config["checkpoint_registry"]).read_text())
    assert len(registry["checkpoints"]) == 4
    for duration, name in [(10, "s7"), (20, "s8")]:
        case = ScenarioConfig.from_yaml(
            ROOT / config["scenario_directories"]["test"] / f"{name}_anomaly_{duration}.yaml"
        )
        assert case.end_window - case.start_window + 1 == duration
        assert case.evaluation_end_window - case.end_window >= 20
