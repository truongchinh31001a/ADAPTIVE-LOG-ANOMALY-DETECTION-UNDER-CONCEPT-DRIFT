import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/build_statistical_analysis.py"
SPEC = importlib.util.spec_from_file_location("statistics_builder", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
stats = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stats)


def protocol_case(*, missed: int = 0, control: bool = False):
    row = {
        "evaluation_window_count": 13,
        "false_adaptation_count": 1,
        "false_adaptation_rate": 1 / (13 if control else 7),
        "missed_adaptations": missed,
        "adaptation_delay": np.nan if control else 5 if missed else 2,
        "f1_post_drift": np.nan if control else 0.8,
    }
    truth = {
        "scenario": {"evaluation_start_window": 8, "evaluation_end_window": 20},
        "episodes": []
        if control
        else [
            {
                "drift_start": 10,
                "drift_end": 10,
                "valid_adaptation_start": 10,
                "valid_adaptation_end": 15,
            }
        ],
    }
    return row, truth


def paired_fixture() -> pd.DataFrame:
    rows = []
    for seed in [1, 2, 3, 4, 5]:
        for method in stats.METHODS:
            rows.append(
                {
                    "scenario_id": "BGL_TEST_S1",
                    "drift_magnitude": 0.25,
                    "seed": seed,
                    "method": method,
                    "stream_sha256": f"stream-{seed}",
                    "f1": seed / 10 + (0.2 if method == "proposed" else 0),
                    "f1_common_post_drift": 0.7 if method == "proposed" else 0.3,
                    "false_adaptation_rate": 0.0,
                    "adaptation_count": 0 if method == "static" else 1,
                    "false_adaptation_count": 0,
                    "missed_adaptations": int(method == "static"),
                    "ad_observed": np.nan if method == "static" else 2.0,
                    "ad_status": "right_censored" if method == "static" else "observed",
                    "episode_count": 1,
                    "far_denominator_windows": 64,
                }
            )
    return pd.DataFrame(rows)


def test_censored_delay_is_retained_but_not_observed():
    row, truth = protocol_case(missed=1)
    result = stats.derive_protocol_fields(row, truth)
    assert result["ad_v1_stored"] == 5
    assert result["ad_status"] == "right_censored"
    assert np.isnan(result["ad_observed"])
    assert result["detected_episode_count"] == 0
    assert result["censor_horizon_windows"] == 5


def test_controls_keep_delay_and_common_interval_not_applicable():
    row, truth = protocol_case(control=True)
    result = stats.derive_protocol_fields(row, truth)
    assert result["ad_status"] == "not_applicable"
    assert np.isnan(result["ad_observed"])
    assert np.isnan(result["f1_common_post_drift"])
    assert result["far_denominator_windows"] == 13


def test_common_interval_depends_on_drift_end_instead_of_adaptation_time():
    row, truth = protocol_case()
    first = stats.derive_protocol_fields(row, truth)
    later = stats.derive_protocol_fields({**row, "adaptation_delay": 4}, truth)
    for field in ["common_interval_start", "common_interval_end", "common_interval_windows"]:
        assert first[field] == later[field]
    assert first["common_interval_start"] == 11
    assert first["common_interval_end"] == 20
    assert first["common_interval_windows"] == 10


def test_far_denominator_intersects_valid_interval_with_evaluation_horizon():
    row, truth = protocol_case()
    truth["episodes"][0].update(valid_adaptation_end=25)
    row["false_adaptation_rate"] = 1 / 2
    result = stats.derive_protocol_fields(row, truth)
    assert result["valid_interval_evaluation_windows"] == 11
    assert result["far_denominator_windows"] == 2


def test_pairing_aligns_seed_after_independent_row_reordering():
    original = paired_fixture()
    reordered = original.iloc[::-1].reset_index(drop=True)
    a = (
        stats.paired_effects(original)
        .sort_values(["comparator", "metric", "seed"])
        .reset_index(drop=True)
    )
    b = (
        stats.paired_effects(reordered)
        .sort_values(["comparator", "metric", "seed"])
        .reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(a, b)
    f1 = a[(a.comparator == "static") & (a.metric == "f1")]
    assert np.allclose(f1.difference, 0.2)


def test_pairing_rejects_missing_seed_and_different_stream():
    frame = paired_fixture()
    missing = frame[~((frame.seed == 3) & (frame.method == "naive"))]
    with pytest.raises(ValueError, match="seed sets"):
        stats.paired_effects(missing)
    frame.loc[(frame.seed == 2) & (frame.method == "static"), "stream_sha256"] = "different"
    with pytest.raises(ValueError, match="different streams"):
        stats.paired_effects(frame)


def test_static_observed_delay_effect_has_zero_eligible_pairs_not_zero_effect():
    effects = stats.paired_effects(paired_fixture())
    delay = effects[(effects.comparator == "static") & (effects.metric == "ad_observed")]
    assert not delay.eligible.any()
    assert delay.difference.isna().all()
    summary = stats.effect_summary(effects)
    row = summary[(summary.comparator == "static") & (summary.metric == "ad_observed")].iloc[0]
    assert row["n"] == 0 and row.n_excluded == 5
    assert pd.isna(row["mean"]) and pd.isna(row.ci95_low)
    assert row.bootstrap_resamples == 0


def test_exact_bootstrap_uses_discrete_resampling_distribution_without_rng():
    result = stats.exact_paired_bootstrap([0.0, 1.0])
    assert result == {"ci95_low": 0.0, "ci95_high": 1.0, "bootstrap_resamples": 4}
    constant = stats.exact_paired_bootstrap(np.full(5, 0.25))
    assert constant["ci95_low"] == constant["ci95_high"] == 0.25
    assert constant["bootstrap_resamples"] == 3125
    assert stats.exact_paired_bootstrap([])["bootstrap_resamples"] == 0
    assert np.isnan(stats.exact_paired_bootstrap([0.2])["ci95_low"])


def test_primary_matrix_rejects_duplicate_replacing_expected_combination():
    frame = pd.DataFrame(
        [
            {
                "phase": "test",
                "scenario_id": f"BGL_TEST_S{s}",
                "seed": seed,
                "drift_magnitude": 0 if s == 6 else 0.25,
                "method": method,
            }
            for s in range(1, 7)
            for seed in stats.SEEDS
            for method in stats.METHODS
        ]
    )
    stats.validate_primary(frame)
    frame.iloc[-1] = frame.iloc[0]
    with pytest.raises(ValueError, match="120 expected"):
        stats.validate_primary(frame)
