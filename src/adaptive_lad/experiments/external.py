"""Metrics for natural external streams with unknown adaptation ground truth."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support


def natural_metrics(
    predictions: pd.DataFrame, actions: pd.DataFrame, legacy_metrics: dict[str, Any]
) -> dict[str, Any]:
    truth = predictions.anomaly_label.to_numpy(dtype=int)
    predicted = predictions.prediction.to_numpy(dtype=int)
    precision, recall, f1, _ = precision_recall_fscore_support(
        truth, predicted, average="binary", zero_division=0
    )
    tn, fp, fn, tp = (int(x) for x in confusion_matrix(truth, predicted, labels=[0, 1]).ravel())
    selected = int(actions.adaptation_selected_count.sum())
    selected_anomalies = int(actions.selected_true_anomalies_offline.sum())
    return {
        **legacy_metrics,
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "positive_support": int(truth.sum()),
        "normal_support": int((truth == 0).sum()),
        "anomaly_prevalence": float(truth.mean()),
        "successful_update_count": int(actions.successful_update.sum()),
        "selected_exposures": selected,
        "selected_anomaly_exposures_offline": selected_anomalies,
        "selected_contamination_rate_offline": selected_anomalies / selected if selected else None,
        # Empty episodes do NOT mean that every natural-stream update is false.
        "adaptation_delay": None,
        "missed_adaptations": None,
        "false_adaptation_rate": None,
        "false_adaptation_count": None,
        "adaptation_ground_truth": "unavailable on natural chronology",
    }


def window_confusions(predictions: pd.DataFrame) -> pd.DataFrame:
    frame = predictions[["window_id", "anomaly_label", "prediction"]].copy()
    truth = frame.anomaly_label.to_numpy(dtype=int)
    predicted = frame.prediction.to_numpy(dtype=int)
    for key, value in {
        "tp": (truth == 1) & (predicted == 1),
        "tn": (truth == 0) & (predicted == 0),
        "fp": (truth == 0) & (predicted == 1),
        "fn": (truth == 1) & (predicted == 0),
    }.items():
        frame[key] = value.astype(int)
    result = frame.groupby("window_id", as_index=False)[["tp", "tn", "fp", "fn"]].sum()
    for key, numerator, denominator in [
        ("precision", result.tp, result.tp + result.fp),
        ("recall", result.tp, result.tp + result.fn),
        ("f1", 2 * result.tp, 2 * result.tp + result.fp + result.fn),
    ]:
        result[key] = np.divide(
            numerator,
            denominator,
            out=np.zeros(len(result), dtype=float),
            where=denominator.to_numpy() != 0,
        )
    return result
