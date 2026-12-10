import copy
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.data.bgl import make_demo_events
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.drift.generator import generate_scenario
from adaptive_lad.experiments.diagnostics import (
    UpdateObserver,
    checkpoint_probe,
    restore_snapshot,
    save_snapshot,
    sequence_lineage,
    state_fingerprint,
)
from adaptive_lad.experiments.stress import run_audited_experiment

ROOT = Path(__file__).resolve().parents[1]


def fixture_data():
    config = replace(
        ScenarioConfig.from_yaml(ROOT / "configs/scenarios/s3_sudden_emergence.yaml"),
        window_size=40,
    )
    generated = generate_scenario(make_demo_events(seed=17, num_windows=15, window_size=40), config)
    detector_config = load_yaml(ROOT / "configs/detector/deep_log.yaml")
    detector_config.update(
        epochs=1,
        update_epochs=1,
        embedding_dim=4,
        hidden_size=8,
        max_training_sequences=50,
        replay_events=60,
        batch_size=64,
        top_k=2,
    )
    detector = build_detector(detector_config)
    detector.fit(generated.events[generated.events.window_id < 5])
    policy = load_yaml(ROOT / "configs/policy/default.yaml")
    policy.update(
        periodic_interval=3,
        adaptation_minimum_recurrent_template_events=3,
        adaptation_minimum_recurrent_template_windows=2,
    )
    kwargs = dict(
        method="periodic",
        warmup_windows=5,
        detector_config=detector_config,
        characterization_config=load_yaml(ROOT / "configs/characterization/default.yaml"),
        policy_config=policy,
        evaluation_window_ids=list(range(5, 15)),
        characterization_reference_window_ids=list(range(5)),
    )
    return generated, detector, kwargs


def lineage_fixture():
    detector = SimpleNamespace(
        sequence_length=3, template_to_index={"A": 2, "B": 3}, _UNKNOWN=1, _PAD=0
    )
    events = pd.DataFrame(
        dict(
            event_uid=list("abcd"),
            timestamp=pd.date_range("2026-01-01", periods=4, freq="s"),
            host=["h1", "h2", "h1", "h1"],
            template_id=["A", "B", "C", "B"],
        )
    )
    metadata = pd.DataFrame(
        dict(event_uid=list("abcd"), window_id=[0, 0, 2, 3], anomaly_label=[0, 1, 1, 0])
    ).set_index("event_uid")
    contexts = np.array([[0, 0, 0], [0, 2, 1]], dtype=np.int64)
    targets = np.array([2, 3], dtype=np.int64)
    return detector, events, contexts, targets, metadata


def test_lineage_host_isolation_padding_unknown_and_pre_sample_context():
    d, events, x, y, meta = lineage_fixture()
    result = sequence_lineage(d, events, x, y, 2, meta)
    assert result.event_uid.tolist() == ["a", "d"]
    last = result.iloc[-1]
    assert last.left_padding == 1 and last.unknown_contexts == 1
    assert last.cross_window_contexts == 2 and last.older_than_previous_window_contexts == 1
    assert last.anomaly_contexts_offline == 1


def test_context_audit_rejects_reset_or_cross_host_error():
    d, events, x, y, meta = lineage_fixture()
    x[-1] = [0, 0, 0]
    with pytest.raises(AssertionError, match="lineage differs"):
        sequence_lineage(d, events, x, y, 2, meta)


def test_snapshot_restore_and_actual_topk_unknown_probe(tmp_path):
    generated, detector, kwargs = fixture_data()
    original = state_fingerprint(detector)[0]
    assert save_snapshot(detector, tmp_path) == original
    restored = restore_snapshot(kwargs["detector_config"], tmp_path)
    window = generated.events[generated.events.window_id == 6].copy()
    window.iloc[0, window.columns.get_loc("template_id")] = "AUDIT_UNKNOWN"
    probe = checkpoint_probe(restored, window)
    assert probe.iloc[0].target_oov and pd.isna(probe.iloc[0].target_rank)
    assert probe.iloc[0].prediction == 1 and not probe.iloc[0].in_top_k
    assert (probe.effective_k == 2).all()
    np.testing.assert_array_equal(probe.prediction, restored.predict(window))
    assert not restored.model._forward_hooks
    assert state_fingerprint(restored)[0] == original


def test_observer_preserves_runner_and_records_cropping_and_sampled_targets(tmp_path):
    generated, initial, kwargs = fixture_data()
    expected = run_audited_experiment(
        generated.events,
        generated.ground_truth,
        prefitted_detector=copy.deepcopy(initial),
        **kwargs,
    )
    detector = copy.deepcopy(initial)
    metadata = generated.events[["event_uid", "window_id", "anomaly_label"]]
    observer = UpdateObserver(detector, metadata, tmp_path)
    with observer.observe():
        actual = run_audited_experiment(
            generated.events, generated.ground_truth, prefitted_detector=detector, **kwargs
        )
    pd.testing.assert_frame_equal(actual.result.predictions, expected.result.predictions)
    pd.testing.assert_frame_equal(
        actual.result.adaptation_events, expected.result.adaptation_events
    )
    assert actual.result.metrics == expected.result.metrics
    assert len(observer.records) == 3
    for record in observer.records:
        assert record["cache_invalidated"] and record["context_lineage_checked"]
        assert record["training_targets"] == 50 and record["target_exposures_with_epochs"] == 50
        assert record["stages"]["effective_incoming"]["events"] == 60
        assert record["stages"]["selected"]["events"] > 60
        assert record["stages"]["training_pool"]["events"] == 120
        assert record["expansion"]["inherited_weights_equal"]
        folder = tmp_path / record["folder"]
        targets = pd.read_parquet(folder / "training_targets.parquet")
        assert len(targets) == 50 and targets.event_uid.nunique() == 50
        restored = restore_snapshot(kwargs["detector_config"], folder / "after")
        assert state_fingerprint(restored)[0] == record["after_fingerprint"]


def test_offline_label_flip_does_not_change_update_weights(tmp_path):
    generated, initial, kwargs = fixture_data()
    fingerprints = []
    for flip in [False, True]:
        events = generated.events.copy()
        if flip:
            mask = events.window_id >= 5
            events.loc[mask, "anomaly_label"] = 1 - events.loc[mask, "anomaly_label"]
        detector = copy.deepcopy(initial)
        observer = UpdateObserver(
            detector, events[["event_uid", "window_id", "anomaly_label"]], tmp_path / str(flip)
        )
        with observer.observe():
            run_audited_experiment(
                events, generated.ground_truth, prefitted_detector=detector, **kwargs
            )
        fingerprints.append(state_fingerprint(detector)[0])
    assert fingerprints[0] == fingerprints[1]


def test_observer_restores_methods_on_failure(tmp_path):
    generated, detector, _ = fixture_data()
    original = detector.update
    observer = UpdateObserver(
        detector, generated.events[["event_uid", "window_id", "anomaly_label"]], tmp_path
    )
    with pytest.raises(AssertionError, match="Labels reached"):
        with observer.observe():
            detector.update(generated.events.iloc[:5])
    assert detector.update == original and observer.active is None


def test_diagnostic_registry_matrix_and_frozen_limits():
    config = load_yaml(ROOT / "configs/experiments/diagnostics_v1.yaml")
    assert len(config["test_seeds"]) * 2 * 2 + len(config["stress_seeds"]) * 2 == 26
    registry = json.loads((ROOT / config["checkpoint_registry"]).read_text())
    assert len(registry["checkpoints"]) == 6
    model = load_yaml(ROOT / "configs/detector/deep_log.yaml")
    assert (model["replay_events"], model["max_training_sequences"], model["top_k"]) == (
        20000,
        300000,
        9,
    )
