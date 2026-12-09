"""Fixed-input interventions around the unchanged V1 DeepLog update operator."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any
from unittest.mock import patch

import numpy as np
import pandas as pd
import torch

from adaptive_lad.experiments.diagnostics import state_fingerprint
from adaptive_lad.io import write_json, write_table


def weights_hash(detector: Any) -> str:
    digest = hashlib.sha256()
    for key, tensor in sorted(detector.model.state_dict().items()):
        digest.update(key.encode())
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def representative_replay(pool: pd.DataFrame, count: int, seed: int) -> pd.DataFrame:
    if len(pool) < count or pool.event_uid.duplicated().any():
        raise ValueError("Insufficient or duplicate replay pool")
    rng = np.random.default_rng(seed)
    groups = pool.groupby("template_id", sort=True).indices
    quota = count // len(groups)
    chosen = []
    for positions in groups.values():
        chosen.extend(rng.choice(positions, min(quota, len(positions)), replace=False).tolist())
    remaining = np.setdiff1d(np.arange(len(pool)), np.asarray(chosen, dtype=np.int64))
    chosen.extend(rng.choice(remaining, count - len(chosen), replace=False).tolist())
    return pool.iloc[sorted(chosen)].sort_values("timestamp", kind="stable").reset_index(drop=True)


def checkpoint(detector: Any, folder: Path) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    fp, state = state_fingerprint(detector)
    torch.save({"state_dict": detector.model.state_dict()}, folder / "weights.pt")
    write_table(detector._replay, folder / "replay.parquet")
    write_json(
        {"fingerprint": fp, "state": state, "provenance": "V2-05 actual intervention"},
        folder / "state.json",
    )
    return fp


def intervene(
    detector: Any,
    selected: pd.DataFrame,
    *,
    arm: str,
    output: Path,
    replacement_replay: pd.DataFrame | None = None,
) -> dict[str, Any]:
    forbidden = {"anomaly_label", "block_anomaly_label", "drift_label"}
    if forbidden & set(selected.columns):
        raise AssertionError("Evaluation labels reached intervention")
    output.mkdir(parents=True, exist_ok=True)
    initial_fp = state_fingerprint(detector)[0]
    initial_weights = weights_hash(detector)
    incoming = detector._replay_frame(selected)
    old_replay = detector._replay.copy()
    if arm == "E":
        if replacement_replay is None or forbidden & set(replacement_replay.columns):
            raise ValueError("E requires label-free replacement replay")
        if len(replacement_replay) != len(old_replay):
            raise ValueError("Replay budget differs")
        if not set(replacement_replay.template_id).issubset(detector.template_to_index):
            raise ValueError("E must not introduce new vocabulary")
        detector._replay = replacement_replay.copy()
        old_replay = detector._replay.copy()
    combined = (
        pd.concat([old_replay, incoming], ignore_index=True)
        .drop_duplicates("event_uid", keep="last")
        .sort_values("timestamp", kind="stable")
        .reset_index(drop=True)
    )
    write_table(
        selected[["event_uid", "timestamp", "host", "template_id"]], output / "selected.parquet"
    )
    write_table(incoming, output / "incoming.parquet")
    write_table(old_replay, output / "old_replay.parquet")
    write_table(combined, output / "pool.parquet")
    record: dict[str, Any] = {
        "arm": arm,
        "initial_fingerprint": initial_fp,
        "initial_weights_hash": initial_weights,
        "selected_count": len(selected),
        "incoming_count": len(incoming),
        "old_replay_count": len(old_replay),
        "pool_count": len(combined),
        "old_replay_templates": int(old_replay.template_id.nunique()),
        "initial_vocabulary": len(detector.template_to_index),
        "epochs": 0,
        "targets": 0,
        "steps": 0,
        "target_exposures": 0,
    }
    if arm == "A":
        pass
    elif arm == "B":
        detector._ensure_templates(incoming)
    elif arm in {"C", "D", "E"}:
        detector.update_epochs = 1 if arm == "D" else 5
        original_train = detector._train_arrays
        original_step = torch.optim.Adam.step

        def train(contexts: np.ndarray, targets: np.ndarray, epochs: int) -> float:
            expected_contexts, expected_targets = detector._sequence_arrays(
                combined, sample_limit=detector.max_training_sequences
            )
            np.testing.assert_array_equal(contexts, expected_contexts)
            np.testing.assert_array_equal(targets, expected_targets)
            np.savez_compressed(output / "training_arrays.npz", contexts=contexts, targets=targets)
            positions = (
                np.linspace(0, len(combined) - 1, len(targets), dtype=np.int64)
                if len(combined) > len(targets)
                else np.arange(len(combined))
            )
            write_table(combined.iloc[positions], output / "training_targets.parquet")
            record.update(
                epochs=epochs,
                targets=len(targets),
                target_exposures=epochs * len(targets),
                expanded_initial_weights_hash=weights_hash(detector),
                batches_per_epoch=math.ceil(len(targets) / detector.batch_size),
            )
            return float(original_train(contexts, targets, epochs))

        def step(optimizer: Any, *args: Any, **kwargs: Any) -> Any:
            result = original_step(optimizer, *args, **kwargs)
            record["steps"] += 1
            if record["steps"] == record["batches_per_epoch"]:
                record["first_epoch_weights_hash"] = weights_hash(detector)
                torch.save(
                    {"state_dict": detector.model.state_dict()}, output / "first_epoch_weights.pt"
                )
            return result

        with (
            patch.object(detector, "_train_arrays", train),
            patch.object(torch.optim.Adam, "step", step),
        ):
            detector.update(selected)
        if record["steps"] != record["epochs"] * record["batches_per_epoch"]:
            raise AssertionError("Unexpected optimizer step count")
    else:
        raise ValueError(arm)
    record.update(
        final_vocabulary=len(detector.template_to_index), final_weights_hash=weights_hash(detector)
    )
    record["added_templates"] = record["final_vocabulary"] - record["initial_vocabulary"]
    record["final_fingerprint"] = checkpoint(detector, output / "checkpoint")
    if arm == "A" and record["final_fingerprint"] != initial_fp:
        raise AssertionError("No-op changed model")
    if arm == "B" and not record["added_templates"] and record["final_fingerprint"] != initial_fp:
        raise AssertionError("No-expansion B changed state")
    write_json(record, output / "intervention.json")
    return record


def confusion_metrics(predictions: pd.DataFrame) -> dict[str, Any]:
    truth, predicted = predictions.anomaly_label, predictions.prediction
    tp = int(((truth == 1) & (predicted == 1)).sum())
    tn = int(((truth == 0) & (predicted == 0)).sum())
    fp = int(((truth == 0) & (predicted == 1)).sum())
    fn = int(((truth == 1) & (predicted == 0)).sum())
    return {
        "events": len(predictions),
        "positive_support": tp + fn,
        "normal_support": tn + fp,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if tp + fn else None,
        "normal_fpr": fp / (fp + tn) if fp + tn else None,
    }


def group_metrics(predictions: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for group, mask in {
        "all": pd.Series(True, index=predictions.index),
        "normal_known": (predictions.anomaly_label == 0) & ~predictions.initial_oov,
        "normal_oov": (predictions.anomaly_label == 0) & predictions.initial_oov,
        "anomaly_known": (predictions.anomaly_label == 1) & ~predictions.initial_oov,
        "anomaly_oov": (predictions.anomaly_label == 1) & predictions.initial_oov,
    }.items():
        rows.append({"group": group, **confusion_metrics(predictions[mask])})
    return rows
