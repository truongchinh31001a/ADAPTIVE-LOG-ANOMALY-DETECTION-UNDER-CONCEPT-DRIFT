"""Block-isolated DeepLog adapter and block-level detection metrics."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pandas as pd
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support


def blocks_to_events(sessions: pd.DataFrame) -> pd.DataFrame:
    if sessions.block_id.duplicated().any():
        raise ValueError("A batch must contain distinct complete blocks")
    for row in sessions.itertuples(index=False):
        if not len(row.template_ids) or not (
            len(row.template_ids) == len(row.clock_values) == len(row.source_lines)
        ):
            raise ValueError("Empty or misaligned block sequence")
    frame = sessions[["block_id", "template_ids", "clock_values", "source_lines"]].explode(
        ["template_ids", "clock_values", "source_lines"], ignore_index=True
    )
    codes = frame.pop("template_ids").astype("int64")
    names = {int(code): f"HF_D{int(code):08d}" for code in codes.unique()}
    frame["template_id"] = codes.map(names)
    frame["timestamp"] = pd.to_datetime(frame.pop("clock_values").astype("int64"), unit="s")
    frame["source_line"] = frame.pop("source_lines").astype("int64")
    frame["host"] = frame.block_id
    frame["event_uid"] = "hdfs-" + frame.block_id + "-" + frame.source_line.astype(str)
    if frame.event_uid.duplicated().any():
        raise ValueError("Duplicate source membership within a block")
    # Session labels never reach the detector through this adapter.
    return frame.sort_values("timestamp", kind="stable").reset_index(drop=True)


def aggregate_block_predictions(events: pd.DataFrame) -> pd.DataFrame:
    return events.groupby("block_id", as_index=False, sort=False).agg(
        prediction=("prediction", "max"),
        event_misses=("prediction", "sum"),
        event_count=("prediction", "size"),
        oov_events=("initial_oov", "sum"),
    )


def predict_block_batches(
    detector: Any, sessions: pd.DataFrame, *, batch_blocks: int
) -> Iterator[tuple[pd.DataFrame, pd.DataFrame]]:
    if batch_blocks <= 0 or sessions.block_id.duplicated().any():
        raise ValueError("Invalid block batches")
    known = set(detector.template_to_index)
    for start in range(0, len(sessions), batch_blocks):
        batch = sessions.iloc[start : start + batch_blocks]
        events = blocks_to_events(batch)
        events["prediction"] = detector.predict(events)
        events["initial_oov"] = ~events.template_id.isin(known)
        aggregated = aggregate_block_predictions(events)
        expected = batch[["block_id", "block_anomaly_label", "events"]]
        summary = expected.merge(aggregated, on="block_id", how="left", validate="one_to_one")
        if not summary.events.eq(summary.event_count).all():
            raise AssertionError("Block inference lost targets")
        yield (
            summary.drop(columns="events"),
            events[["block_id", "source_line", "template_id", "prediction", "initial_oov"]],
        )


def block_metrics(predictions: pd.DataFrame) -> dict[str, Any]:
    if predictions.empty or predictions.block_id.duplicated().any():
        raise ValueError("Block predictions must be nonempty and unique")
    truth, predicted = predictions.block_anomaly_label, predictions.prediction
    precision, recall, f1, _ = precision_recall_fscore_support(
        truth, predicted, average="binary", zero_division=0
    )
    tn, fp, fn, tp = (int(x) for x in confusion_matrix(truth, predicted, labels=[0, 1]).ravel())
    normal_lengths = predictions.loc[truth == 0, "event_count"]
    return {
        "evaluation_unit": "block",
        "blocks": len(predictions),
        "normal_blocks": int((truth == 0).sum()),
        "anomalous_blocks": int(truth.sum()),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "event_memberships": int(predictions.event_count.sum()),
        "initial_oov_events": int(predictions.oov_events.sum()),
        "initial_oov_rate": float(predictions.oov_events.sum() / predictions.event_count.sum()),
        "blocks_with_oov": int((predictions.oov_events > 0).sum()),
        "normal_length_median": float(normal_lengths.median()),
        "normal_length_p95": float(normal_lengths.quantile(0.95)),
        "adaptation_delay": None,
        "false_adaptation_rate": None,
        "adaptation_count": 0,
        "adaptation_ground_truth": "unavailable",
    }
