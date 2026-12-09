"""Isolated post-primary component ablations; frozen strategies.py is unchanged."""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import Any

import pandas as pd

from adaptive_lad.adaptation.selection import AdaptationSelection, select_adaptation_candidates
from adaptive_lad.drift.characterization import DriftFeatures
from adaptive_lad.policies.strategies import AdaptationDecision, ProposedDriftAwarePolicy


@dataclass(frozen=True)
class AblationSpec:
    variant: str
    persistence_gate_enabled: bool = True
    new_template_branch_enabled: bool = True
    transient_guard_enabled: bool = True
    hysteresis_enabled: bool = True
    recurrence_filter_enabled: bool = True

    @classmethod
    def from_mapping(cls, config: dict[str, Any]) -> AblationSpec:
        names = [field.name for field in fields(cls)]
        for name in names[1:]:
            if type(config[name]) is not bool:
                raise ValueError(f"Ablation flag must be Boolean: {name}")
        spec = cls(**{name: config[name] for name in names})
        changed = {name for name in names[1:] if not getattr(spec, name)}
        expected = {
            "A0": set(),
            "A1": {"persistence_gate_enabled"},
            "A2": {"new_template_branch_enabled"},
            "A3": {"transient_guard_enabled"},
            "A4": {"hysteresis_enabled"},
            "A5": {"recurrence_filter_enabled"},
        }
        if spec.variant not in expected or changed != expected[spec.variant]:
            raise ValueError("Variant differs from its declared one-component ablation")
        return spec


class AblatedProposedPolicy(ProposedDriftAwarePolicy):
    def __init__(self, spec: AblationSpec, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.spec = spec

    def decide(self, features: DriftFeatures) -> AdaptationDecision:
        structural_signal = features.distribution_divergence >= self.divergence_threshold or (
            self.spec.new_template_branch_enabled
            and features.new_template_rate >= self.new_template_rate_threshold
        )
        if features.new_template_rate >= self.new_template_rate_threshold:
            self.last_emergence_signal = features.window_id
        recent_emergence = (
            self.last_emergence_signal is not None
            and features.window_id - self.last_emergence_signal <= self.minimum_persistence
        )
        persistent = features.persistence >= self.minimum_persistence
        large_enough = features.drift_magnitude >= self.magnitude_threshold
        transient_guard = (
            self.spec.transient_guard_enabled
            and features.anomaly_evidence > self.maximum_anomaly_evidence
            and not recent_emergence
            and features.persistence < self.minimum_persistence
        )
        if self.spec.hysteresis_enabled:
            if structural_signal and large_enough:
                self.stable_windows = 0
            else:
                self.stable_windows += 1
                if self.stable_windows >= self.rearm_stable_windows:
                    self.armed = True
        else:
            self.armed = True
            self.stable_windows = 0
        cooldown = (
            self.last_adaptation is not None
            and features.window_id - self.last_adaptation <= self.cooldown_windows
        )
        adapt = (
            structural_signal
            and (persistent or not self.spec.persistence_gate_enabled)
            and large_enough
            and not transient_guard
            and not cooldown
            and self.armed
        )
        if adapt:
            self.last_adaptation = features.window_id
            if self.spec.hysteresis_enabled:
                self.armed = False
        checks = {
            "structural": structural_signal,
            "persistent": persistent,
            "magnitude": large_enough,
            "recent_emergence": recent_emergence,
            "transient_guard": transient_guard,
            "cooldown": cooldown,
            "armed": self.armed,
        }
        return AdaptationDecision(
            window_id=features.window_id,
            decision=adapt,
            decision_score=float(features.drift_magnitude),
            reason=", ".join(f"{name}={value}" for name, value in checks.items()),
            action="update" if adapt else "none",
            method="proposed",
        )


def make_ablation_policy(config: dict[str, Any], spec: AblationSpec) -> ProposedDriftAwarePolicy:
    kwargs: dict[str, Any] = {
        "divergence_threshold": float(config["divergence_threshold"]),
        "new_template_rate_threshold": float(config["new_template_rate_threshold"]),
        "magnitude_threshold": float(config["magnitude_threshold"]),
        "minimum_persistence": int(config["minimum_persistence"]),
        "maximum_anomaly_evidence": float(config["maximum_anomaly_evidence"]),
        "cooldown_windows": int(config["cooldown_windows"]),
        "rearm_stable_windows": int(config["rearm_stable_windows"]),
    }
    if spec.variant in {"A0", "A5"}:
        return ProposedDriftAwarePolicy(**kwargs)
    return AblatedProposedPolicy(spec, **kwargs)


def trigger_state(policy: ProposedDriftAwarePolicy) -> tuple[Any, ...]:
    return (
        policy.last_adaptation,
        policy.last_emergence_signal,
        policy.stable_windows,
        policy.armed,
    )


def select_for_ablation(
    buffered: pd.DataFrame, config: dict[str, Any], spec: AblationSpec
) -> AdaptationSelection:
    if {"anomaly_label", "drift_label"} & set(buffered.columns):
        raise ValueError("Evaluation labels must be removed before ablation selection")
    reference = select_adaptation_candidates(
        buffered,
        maximum_normalized_score=float(config["adaptation_maximum_normalized_score"]),
        minimum_recurrent_template_windows=int(
            config["adaptation_minimum_recurrent_template_windows"]
        ),
        minimum_recurrent_template_events=int(
            config["adaptation_minimum_recurrent_template_events"]
        ),
    )
    if spec.recurrence_filter_enabled:
        return reference
    low_risk = (buffered["_prediction"].astype(int) == 0) & (
        buffered["_normalized_anomaly_score"].astype(float)
        <= float(config["adaptation_maximum_normalized_score"])
    )
    selected = buffered.loc[low_risk, reference.events.columns].copy()
    return replace(
        reference,
        events=selected,
        selected_count=len(selected),
        rejected_count=len(buffered) - len(selected),
    )
