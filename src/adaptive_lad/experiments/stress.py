"""Offline candidate audit around the unchanged V1 sequential experiment runner."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Any
from unittest.mock import patch

import numpy as np
import pandas as pd

from adaptive_lad.adaptation.selection import AdaptationSelection, select_adaptation_candidates
from adaptive_lad.experiments import runner
from adaptive_lad.experiments.runner import RunResult

CANDIDATE_COLUMNS = [
    "event_uid",
    "window_id",
    "template_id",
    "_normalized_anomaly_score",
    "_prediction",
    "_novel_to_reference",
    "decision_window_id",
    "selected",
    "anomaly_label_offline",
]


@dataclass(frozen=True)
class AuditedRun:
    result: RunResult
    candidates: pd.DataFrame
    execution_seconds_including_audit: float


def run_audited_experiment(
    events: pd.DataFrame, ground_truth: dict[str, Any], **kwargs: Any
) -> AuditedRun:
    """No sharing between methods; the original selector result reaches model.update."""
    if events.event_uid.duplicated().any():
        raise ValueError("Offline audit requires unique event UIDs")
    labels = events.set_index("event_uid").anomaly_label
    candidate_frames = []
    summaries = []

    def audit(buffered: pd.DataFrame, **selection_kwargs: Any) -> AdaptationSelection:
        if {"anomaly_label", "drift_label"} & set(buffered.columns):
            raise AssertionError("Evaluation labels reached sample selection")
        selected = select_adaptation_candidates(buffered, **selection_kwargs)
        if {"anomaly_label", "drift_label"} & set(selected.events.columns):
            raise AssertionError("Labels reached model update")
        # Selection is complete. Label-bearing objects below are audit copies only.
        frame = buffered[CANDIDATE_COLUMNS[:6]].copy()
        window_id = int(buffered.window_id.max())
        frame["decision_window_id"] = window_id
        frame["selected"] = frame.event_uid.isin(selected.events.event_uid)
        frame["anomaly_label_offline"] = labels.loc[frame.event_uid].to_numpy()
        anomalies = int(frame.loc[frame.selected, "anomaly_label_offline"].sum())
        summaries.append(
            {
                "window_id": window_id,
                "selected_true_anomalies_offline": anomalies,
                "selected_contamination_rate": anomalies / selected.selected_count
                if selected.selected_count
                else np.nan,
                "successful_update": selected.selected_count > 0,
                "observed": selected.observed_count,
                "selected": selected.selected_count,
                "rejected": selected.rejected_count,
            }
        )
        candidate_frames.append(frame)
        return selected

    started = perf_counter()
    # One worker process executes one method at a time; no threaded interception.
    with patch.object(runner, "select_adaptation_candidates", audit):
        result = runner.run_experiment(events, ground_truth, **kwargs)
    elapsed = perf_counter() - started
    actions = result.adaptation_events.copy()
    actions["selected_true_anomalies_offline"] = 0
    actions["selected_contamination_rate"] = np.nan
    actions["successful_update"] = False
    if len(summaries) != int(actions.decision.sum()):
        raise AssertionError("Missing selection audit for a decision request")
    for summary in summaries:
        mask = actions.window_id == summary["window_id"]
        if int(mask.sum()) != 1:
            raise AssertionError("Ambiguous decision window")
        action = actions.loc[mask].iloc[0]
        for audit_name, action_name in [
            ("observed", "adaptation_observed_count"),
            ("selected", "adaptation_selected_count"),
            ("rejected", "adaptation_rejected_count"),
        ]:
            if summary[audit_name] != action[action_name]:
                raise AssertionError("Original runner/audit count mismatch")
        for name in [
            "selected_true_anomalies_offline",
            "selected_contamination_rate",
            "successful_update",
        ]:
            actions.loc[mask, name] = summary[name]
    candidates = (
        pd.concat(candidate_frames, ignore_index=True)
        if candidate_frames
        else pd.DataFrame(columns=CANDIDATE_COLUMNS)
    )
    enriched = RunResult(result.predictions, result.drift_features, actions, result.metrics)
    return AuditedRun(enriched, candidates, elapsed)
