"""Counterfactual ablation execution sharing identical detector-history prefixes."""

from __future__ import annotations

import copy
import hashlib
import json
from collections import deque
from dataclasses import dataclass
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd

from adaptive_lad.detectors.base import Detector
from adaptive_lad.drift.characterization import DriftCharacterizer
from adaptive_lad.evaluation.metrics import evaluate_run
from adaptive_lad.experiments.runner import RunResult
from adaptive_lad.policies.ablations import (
    AblationSpec,
    make_ablation_policy,
    select_for_ablation,
    trigger_state,
)


@dataclass
class SharedState:
    detector: Detector
    characterizer: DriftCharacterizer
    buffer: deque[pd.DataFrame]
    reference_templates: set[str]
    members: list[str]


def run_ablation_group(
    events: pd.DataFrame,
    ground_truth: dict[str, Any],
    *,
    warmup_windows: int,
    evaluation_window_ids: list[int],
    characterization_reference_window_ids: list[int],
    initial_detector: Detector,
    characterization_config: dict[str, Any],
    policy_config: dict[str, Any],
    specs: list[AblationSpec],
    share_prefixes: bool = True,
) -> tuple[dict[str, RunResult], pd.DataFrame, dict[str, Any]]:
    started = perf_counter()
    window_ids = sorted(int(v) for v in events.window_id.unique())
    training_ids = window_ids[:warmup_windows]
    evaluation_ids = sorted(set(evaluation_window_ids))
    if set(training_ids) & set(evaluation_ids) or min(evaluation_ids) <= max(training_ids):
        raise ValueError("Evaluation must follow warm-up")
    if not set(evaluation_ids).issubset(window_ids):
        raise ValueError("Missing evaluation windows")
    if not set(characterization_reference_window_ids).issubset(training_ids):
        raise ValueError("Reference must be inside warm-up")
    training = events[events.window_id.isin(training_ids)].copy()
    normal = training[training.anomaly_label == 0]
    reference_training = normal if not normal.empty else training
    char = DriftCharacterizer(**characterization_config)
    char.mark_seen(reference_training)
    for window_id in characterization_reference_window_ids:
        window = reference_training[reference_training.window_id == window_id]
        if not window.empty:
            char.update(window, np.zeros(len(window), dtype=float))
    char.freeze_reference()
    policies = {spec.variant: make_ablation_policy(policy_config, spec) for spec in specs}
    if len(policies) != len(specs):
        raise ValueError("Duplicate variants")
    by_variant = {spec.variant: spec for spec in specs}
    buffer_size = int(policy_config["adaptation_buffer_windows"])
    state = SharedState(
        copy.deepcopy(initial_detector),
        char,
        deque(maxlen=buffer_size),
        {str(v) for v in reference_training.template_id},
        list(policies),
    )
    if share_prefixes:
        states = [state]
    else:
        states = []
        for variant in policies:
            clone = copy.deepcopy(state)
            clone.members = [variant]
            states.append(clone)
    prediction_rows: dict[str, list[pd.DataFrame]] = {v: [] for v in policies}
    feature_rows: dict[str, list[dict[str, Any]]] = {v: [] for v in policies}
    decision_rows: dict[str, list[dict[str, Any]]] = {v: [] for v in policies}
    ledger = []
    labels_buffer: deque[pd.DataFrame] = deque(maxlen=buffer_size)
    equivalence_checks = 0
    clones = 0
    model_evaluations = 0
    for window_id in evaluation_ids:
        window = events[events.window_id == window_id].copy()
        # This audit-only label frame is never passed into policy/selection/model.update.
        labels_buffer.append(window[["event_uid", "anomaly_label"]].copy())
        offline_labels = pd.concat(list(labels_buffer), ignore_index=True).set_index("event_uid")
        next_states = []
        decisions_this_window: dict[str, bool] = {}
        for current in states:
            model_evaluations += 1
            score_started = perf_counter()
            scores = current.detector.score(window)
            normalized = current.detector.normalized_score(window)
            predictions = current.detector.predict(window)
            audit = window[["event_uid", "window_id", "anomaly_label", "template_id"]].copy()
            audit["anomaly_score"] = scores
            audit["prediction"] = predictions
            features = current.characterizer.update(window, normalized)
            buffered = window.drop(columns=["anomaly_label", "drift_label"], errors="ignore").copy()
            buffered["_normalized_anomaly_score"] = normalized
            buffered["_prediction"] = predictions
            buffered["_novel_to_reference"] = ~buffered.template_id.astype(str).isin(
                current.reference_templates
            )
            current.buffer.append(buffered)
            combined = pd.concat(list(current.buffer), ignore_index=True)
            partitions: dict[str, list[str]] = {}
            selections: dict[str, pd.DataFrame] = {}
            selection_cache = {}
            for variant in current.members:
                decision = policies[variant].decide(features)
                decisions_this_window[variant] = decision.decision
                prediction_rows[variant].append(audit)
                feature_rows[variant].append(features.to_dict())
                row = decision.to_dict()
                row.update(
                    variant=variant,
                    adaptation_observed_count=0,
                    adaptation_selected_count=0,
                    adaptation_rejected_count=0,
                    recurrent_template_count=0,
                    recurrent_novel_template_count=0,
                    selected_true_anomalies_offline=0,
                    selected_contamination_rate=np.nan,
                    successful_update=False,
                )
                key = "no_model_update"
                if decision.decision:
                    enabled = by_variant[variant].recurrence_filter_enabled
                    if enabled not in selection_cache:
                        selection_cache[enabled] = select_for_ablation(
                            combined, policy_config, by_variant[variant]
                        )
                    selected = selection_cache[enabled]
                    row.update(
                        adaptation_observed_count=selected.observed_count,
                        adaptation_selected_count=selected.selected_count,
                        adaptation_rejected_count=selected.rejected_count,
                        recurrent_template_count=selected.recurrent_template_count,
                        recurrent_novel_template_count=selected.recurrent_novel_template_count,
                    )
                    if selected.events.empty:
                        row["action"] = "skipped_empty_update"
                    else:
                        if {"anomaly_label", "drift_label"} & set(selected.events.columns):
                            raise AssertionError("Labels leaked into update")
                        selected_anomalies = int(
                            offline_labels.loc[selected.events.event_uid, "anomaly_label"].sum()
                        )
                        row.update(
                            selected_true_anomalies_offline=selected_anomalies,
                            selected_contamination_rate=selected_anomalies
                            / selected.selected_count,
                            successful_update=True,
                        )
                        key = hashlib.sha256(
                            "\n".join(selected.events.event_uid).encode()
                        ).hexdigest()
                        if key in selections and not selected.events.equals(selections[key]):
                            raise AssertionError("Selection signature collision")
                        selections[key] = selected.events
                partitions.setdefault(key, []).append(variant)
                decision_rows[variant].append(row)
            # Clone every branch before mutating any one branch.
            branches = []
            if len(partitions) == 1:
                key, members = next(iter(partitions.items()))
                current.members = members
                branches.append((key, current))
            else:
                for key, members in partitions.items():
                    clone = copy.deepcopy(current)
                    clone.members = members
                    branches.append((key, clone))
                    clones += 1
            score_seconds = perf_counter() - score_started
            for key, branch in branches:
                update_started = perf_counter()
                if key != "no_model_update":
                    branch.detector.update(selections[key])
                    branch.characterizer.rebase(selections[key])
                    branch.reference_templates.update(str(v) for v in selections[key].template_id)
                next_states.append(branch)
                ledger.append(
                    {
                        "window_id": window_id,
                        "members": json.dumps(branch.members),
                        "parent_evaluation_id": model_evaluations,
                        "parent_members": json.dumps(current.members),
                        "score_and_decision_seconds_shared": score_seconds,
                        "update_seconds": perf_counter() - update_started,
                        "model_update": key != "no_model_update",
                    }
                )
        if "A0" in policies and "A3" in policies:
            if decisions_this_window["A0"] != decisions_this_window["A3"] or trigger_state(
                policies["A0"]
            ) != trigger_state(policies["A3"]):
                raise AssertionError("A0/A3 trigger or relevant state mismatch")
            equivalence_checks += 1
        states = next_states
    results = {}
    for variant in policies:
        predictions = pd.concat(prediction_rows[variant], ignore_index=True)
        features = pd.DataFrame(feature_rows[variant])
        decisions = pd.DataFrame(decision_rows[variant])
        metrics = evaluate_run(
            predictions, decisions, ground_truth, evaluation_windows=evaluation_ids
        )
        results[variant] = RunResult(predictions, features, decisions, metrics)
    runtime = {
        "wall_seconds": perf_counter() - started,
        "logical_policy_evaluations": len(specs) * len(evaluation_ids),
        "a0_a3_window_checks": equivalence_checks,
        "cloned_branches": clones,
        "model_window_evaluations": model_evaluations,
        "final_model_trajectories": len(states),
        "runtime_is_shared_not_isolated_per_variant": True,
    }
    return results, pd.DataFrame(ledger), runtime
