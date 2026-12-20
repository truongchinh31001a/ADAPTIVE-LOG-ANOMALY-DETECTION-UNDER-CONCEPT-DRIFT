"""Versioned request-budget experiment around the unchanged V1 execution engine."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pandas as pd
import torch

from adaptive_lad.detectors.deep_log import DeepLogDetector
from adaptive_lad.experiments import ablation, runner
from adaptive_lad.experiments.diagnostics import UpdateObserver, state_fingerprint
from adaptive_lad.io import write_json
from adaptive_lad.policies.ablations import AblationSpec
from adaptive_lad.policies.strategies import AdaptationDecision, build_policy

ARMS = (
    "static_B0",
    "proposed_cap_B1",
    "naive_cap_B1",
    "periodic_uniform_B1",
    "periodic_cap5_B1",
)


def midpoint_window(window_ids: list[int]) -> int:
    if len(window_ids) < 2 or window_ids != sorted(set(window_ids)):
        raise ValueError("A sorted horizon with at least two windows is required")
    return window_ids[len(window_ids) // 2 - 1]


class ScheduledPolicy:
    def __init__(self, request_window: int):
        self.request_window = request_window

    def decide(self, features: Any) -> AdaptationDecision:
        requested = features.window_id == self.request_window
        return AdaptationDecision(
            features.window_id,
            requested,
            float(requested),
            "fixed horizon midpoint",
            "update" if requested else "none",
            "periodic_uniform",
        )


class RequestBudgetPolicy:
    """Exhausted policies are never advanced as if a suppressed update happened."""

    def __init__(self, base: Any, budget: int, name: str):
        if budget < 0:
            raise ValueError("Request quota must be nonnegative")
        self.base = base
        self.budget = budget
        self.name = name
        self.granted = 0
        self.trace: list[dict[str, Any]] = []

    def decide(self, features: Any) -> AdaptationDecision:
        before = self.granted
        exhausted = before >= self.budget
        if exhausted:
            decision = AdaptationDecision(
                features.window_id, False, 0.0, "request budget exhausted", "none", self.name
            )
            raw = None  # not a counterfactual raw-request count
        else:
            original = self.base.decide(features)
            raw = bool(original.decision)
            self.granted += int(raw)  # a granted empty-selection request also consumes quota
            decision = replace(original, method=self.name)
        self.trace.append(
            dict(
                window_id=features.window_id,
                quota=self.budget,
                quota_used_before=before,
                quota_used_after=self.granted,
                budget_blocked_window=exhausted,
                raw_request_if_evaluated=raw,
            )
        )
        return decision


def make_budget_policy(arm: str, config: dict[str, Any], ids: list[int]) -> RequestBudgetPolicy:
    if arm not in ARMS:
        raise ValueError(f"Unknown budget arm: {arm}")
    base: Any
    if arm == "periodic_uniform_B1":
        base = ScheduledPolicy(midpoint_window(ids))
    else:
        method = {
            "static_B0": "static",
            "proposed_cap_B1": "proposed",
            "naive_cap_B1": "naive",
            "periodic_cap5_B1": "periodic",
        }[arm]
        base = build_policy(method, config, first_evaluation_window=ids[0])
    return RequestBudgetPolicy(base, 0 if arm == "static_B0" else 1, arm)


class IndexedUpdateObserver(UpdateObserver):
    """Use one read-only offline metadata index for the whole paired group."""

    def __init__(self, detector: Any, metadata_index: pd.DataFrame, output: Path):
        self.detector = detector
        self.metadata = metadata_index
        self.output = output
        self.records: list[dict[str, Any]] = []
        self.active: dict[str, Any] | None = None


def run_budget_group(
    events: pd.DataFrame,
    ground_truth: dict[str, Any],
    *,
    warmup_windows: int,
    evaluation_window_ids: list[int],
    characterization_reference_window_ids: list[int],
    initial_detector: Any,
    characterization_config: dict[str, Any],
    policy_config: dict[str, Any],
    audit_dir: Path,
    share_prefixes: bool = True,
) -> tuple[dict[str, runner.RunResult], pd.DataFrame, dict[str, Any], list[dict[str, Any]]]:
    """Share only exactly identical trajectories, validated against independent V1 runs."""
    initial_fp = state_fingerprint(initial_detector)[0]
    metadata = events[["event_uid", "window_id", "anomaly_label"]].set_index("event_uid")
    if metadata.index.duplicated().any():
        raise ValueError("Unique source UIDs required")
    policies: dict[str, RequestBudgetPolicy] = {}
    updates: list[dict[str, Any]] = []
    optimizer_steps = [0]
    original_update = DeepLogDetector.update
    original_step = torch.optim.Adam.step

    def factory(config: dict[str, Any], spec: AblationSpec) -> RequestBudgetPolicy:
        policy = make_budget_policy(spec.variant, config, evaluation_window_ids)
        policies[spec.variant] = policy
        return policy

    def count_step(optimizer: Any, *args: Any, **kwargs: Any) -> Any:
        optimizer_steps[0] += 1
        return original_step(optimizer, *args, **kwargs)

    def observed_update(detector: Any, selected: pd.DataFrame) -> None:
        folder = audit_dir / f"operation_{len(updates) + 1:02d}"
        observer = IndexedUpdateObserver(detector, metadata, folder)
        before_steps = optimizer_steps[0]
        # Install the original bound method before the observer captures its original_update.
        with patch.object(detector, "update", original_update.__get__(detector, type(detector))):
            with observer.observe():
                detector.update(selected)
        if len(observer.records) != 1:
            raise AssertionError("Exactly one observed update expected")
        record = observer.records[0]
        record["optimizer_steps_actual"] = optimizer_steps[0] - before_steps
        expected_steps = (
            math.ceil(record["training_targets"] / detector.batch_size) * record["epochs"]
        )
        if record["optimizer_steps_actual"] != expected_steps:
            raise AssertionError("Observed optimizer steps differ from training arrays")
        record["operation_id"] = folder.name
        record["selected_max_window_id"] = record["window_id"]
        record["snapshot_root"] = str(folder)
        for snapshot in folder.glob("update_*/before/state.json"):
            for path in [snapshot, snapshot.parent.parent / "after/state.json"]:
                saved = json.loads(path.read_text(encoding="utf-8"))
                saved["provenance"] = (
                    "New BGL request-budget extension snapshot, not historical primary"
                )
                write_json(saved, path)
        updates.append(record)

    with patch.object(ablation, "make_ablation_policy", factory):
        with patch.object(DeepLogDetector, "update", observed_update):
            with patch.object(torch.optim.Adam, "step", count_step):
                results, ledger, runtime = ablation.run_ablation_group(
                    events,
                    ground_truth,
                    warmup_windows=warmup_windows,
                    evaluation_window_ids=evaluation_window_ids,
                    characterization_reference_window_ids=characterization_reference_window_ids,
                    initial_detector=initial_detector,
                    characterization_config=characterization_config,
                    policy_config=policy_config,
                    specs=[AblationSpec(variant=arm) for arm in ARMS],
                    share_prefixes=share_prefixes,
                )
    changed = ledger[ledger.model_update.astype(bool)]
    if len(changed) != len(updates):
        raise AssertionError("Update observer/branch ledger mismatch")
    for update, (_, row) in zip(updates, changed.iterrows(), strict=True):
        update["action_window_id"] = int(row.window_id)
        update["members"] = json.loads(row.members)
        if update["selected_max_window_id"] > update["action_window_id"]:
            raise AssertionError("Future selected event")
    enriched = {}
    for arm, result in results.items():
        actions = result.adaptation_events.merge(
            pd.DataFrame(policies[arm].trace), on="window_id", validate="one_to_one"
        )
        if (
            int(actions.decision.sum()) != policies[arm].granted
            or policies[arm].granted > policies[arm].budget
        ):
            raise AssertionError("Request quota/action mismatch")
        actions["update_operation_id"] = ""
        for update in updates:
            if arm in update["members"]:
                mask = actions.window_id == update["action_window_id"]
                actions.loc[mask, "update_operation_id"] = update["operation_id"]
        enriched[arm] = runner.RunResult(
            result.predictions, result.drift_features, actions, result.metrics
        )
    if state_fingerprint(initial_detector)[0] != initial_fp:
        raise AssertionError("Paired initial model was mutated")
    runtime.update(
        actual_training_operations=len(updates),
        actual_optimizer_steps=optimizer_steps[0],
        request_budget=1,
        initial_fingerprint=initial_fp,
    )
    write_json(updates, audit_dir / "update_operations.json")
    return enriched, ledger, runtime, updates
