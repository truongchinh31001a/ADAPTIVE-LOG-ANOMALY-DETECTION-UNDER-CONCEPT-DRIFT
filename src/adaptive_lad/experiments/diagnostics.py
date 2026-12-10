"""Read-only lineage/checkpoint observers for frozen DeepLog V1 updates."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from contextlib import ExitStack, contextmanager
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any
from unittest.mock import patch

import numpy as np
import pandas as pd
import torch

from adaptive_lad.detectors.deep_log import DeepLogTrainingSummary, _NextTemplateLSTM
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.io import frame_sha256, write_json, write_table


def state_fingerprint(detector: Any) -> tuple[str, dict[str, Any]]:
    digest = hashlib.sha256()
    for name, tensor in sorted(detector.model.state_dict().items()):
        value = tensor.detach().cpu().contiguous()
        digest.update(json.dumps([name, str(value.dtype), list(value.shape)]).encode())
        digest.update(value.numpy().tobytes())
    state = dict(
        vocabulary=detector.template_to_index,
        score_scale=detector.score_scale,
        model_version=detector._model_version,
        random_seed=detector.random_seed,
        replay_sha256=frame_sha256(detector._replay),
        training_summary=asdict(detector.training_summary),
    )
    digest.update(json.dumps(state, sort_keys=True).encode())
    return digest.hexdigest(), state


def save_snapshot(detector: Any, folder: Path) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    fp, state = state_fingerprint(detector)
    torch.save(dict(state_dict=detector.model.state_dict()), folder / "weights.pt")
    write_table(detector._replay, folder / "replay.parquet")
    write_json(
        dict(
            fingerprint=fp,
            state=state,
            provenance="D2-06 snapshot of actual frozen V1 run; not historical primary",
        ),
        folder / "state.json",
    )
    return fp


def restore_snapshot(config: dict[str, Any], folder: Path) -> Any:
    metadata = json.loads((folder / "state.json").read_text())
    state = metadata["state"]
    detector: Any = build_detector(config)
    detector.template_to_index = state["vocabulary"]
    detector.score_scale = state["score_scale"]
    detector._model_version = state["model_version"]
    detector.training_summary = DeepLogTrainingSummary(**state["training_summary"])
    detector._replay = pd.read_parquet(folder / "replay.parquet")
    detector.model = _NextTemplateLSTM(
        len(detector.template_to_index) + 2,
        detector.embedding_dim,
        detector.hidden_size,
        detector.num_layers,
    ).to(detector.device)
    saved = torch.load(folder / "weights.pt", weights_only=True, map_location="cpu")
    detector.model.load_state_dict(saved["state_dict"])
    detector._invalidate_cache()
    if state_fingerprint(detector)[0] != metadata["fingerprint"]:
        raise ValueError("Snapshot restore fingerprint differs")
    return detector


def sequence_lineage(
    detector: Any,
    events: pd.DataFrame,
    contexts: np.ndarray,
    targets: np.ndarray,
    sample_limit: int | None,
    metadata: pd.DataFrame,
) -> pd.DataFrame:
    ordered = events.sort_values("timestamp", kind="stable")
    ids = (
        np.linspace(0, len(ordered) - 1, sample_limit, dtype=np.int64)
        if sample_limit is not None and len(ordered) > sample_limit
        else np.arange(len(ordered))
    )
    if len(ids) != len(targets):
        raise AssertionError("Sampled target count differs from original arrays")
    positions = {int(position): i for i, position in enumerate(ids)}
    info = metadata.loc[ordered.event_uid]
    histories: dict[str, deque[tuple[int, int, int]]] = {}
    rows = []
    for position, (event, window_id, label) in enumerate(
        zip(ordered.itertuples(index=False), info.window_id, info.anomaly_label, strict=True)
    ):
        host = str(getattr(event, "host", "__global__")) or "__global__"
        history = histories.setdefault(host, deque(maxlen=detector.sequence_length))
        code = detector.template_to_index.get(str(event.template_id), detector._UNKNOWN)
        if position in positions:
            index = positions[position]
            expected = np.zeros(detector.sequence_length, dtype=np.int64)
            if history:
                expected[-len(history) :] = [entry[0] for entry in history]
            if targets[index] != code or not np.array_equal(contexts[index], expected):
                raise AssertionError("Host/context/target lineage differs from V1 arrays")
            rows.append(
                dict(
                    event_uid=str(event.event_uid),
                    template_id=str(event.template_id),
                    window_id=int(window_id),
                    host=host,
                    target_code=int(code),
                    anomaly_label_offline=int(label),
                    left_padding=int((expected == detector._PAD).sum()),
                    unknown_contexts=int((expected == detector._UNKNOWN).sum()),
                    cross_window_contexts=sum(w != window_id for _, w, _ in history),
                    older_than_previous_window_contexts=sum(
                        w < window_id - 1 for _, w, _ in history
                    ),
                    anomaly_contexts_offline=sum(y for _, _, y in history),
                )
            )
        history.append((int(code), int(window_id), int(label)))
    return pd.DataFrame(rows)


class UpdateObserver:
    def __init__(self, detector: Any, metadata: pd.DataFrame, output: Path):
        self.detector = detector
        self.metadata = metadata.set_index("event_uid")
        if self.metadata.index.duplicated().any():
            raise ValueError("Ambiguous offline metadata")
        self.output = output
        self.records: list[dict[str, Any]] = []
        self.active: dict[str, Any] | None = None

    def stage(self, frame: pd.DataFrame, name: str) -> None:
        assert self.active is not None
        info = self.metadata.loc[frame.event_uid]
        audit = frame[
            [c for c in ["event_uid", "timestamp", "host", "template_id"] if c in frame]
        ].copy()
        audit["window_id"] = info.window_id.to_numpy()
        audit["anomaly_label_offline"] = info.anomaly_label.to_numpy()
        selected_ids = self.active["selected_ids"]
        old_ids = self.active["old_replay_ids"]
        audit["in_selected_buffer"] = audit.event_uid.isin(selected_ids)
        audit["in_old_replay"] = audit.event_uid.isin(old_ids)
        count = len(audit)
        anomalies = int(audit.anomaly_label_offline.sum())
        self.active["stages"][name] = dict(
            events=count,
            unique_events=int(audit.event_uid.nunique()),
            anomaly_exposures=anomalies,
            contamination_rate=anomalies / count if count else None,
        )
        write_table(audit, self.active["folder"] / f"{name}.parquet")

    @contextmanager
    def observe(self):
        detector = self.detector
        original_update = detector.update
        original_replay = detector._replay_frame
        original_ensure = detector._ensure_templates
        original_arrays = detector._sequence_arrays
        original_train = detector._train_arrays

        def replay(events):
            result = original_replay(events)
            if self.active is not None:
                self.active["replay_calls"] += 1
                name = "effective_incoming" if self.active["replay_calls"] == 1 else "replay_after"
                self.stage(result, name)
            return result

        def ensure(events):
            before = dict(detector.template_to_index)
            old = {k: v.detach().cpu().clone() for k, v in detector.model.state_dict().items()}
            original_ensure(events)
            if self.active is not None:
                inherited = True
                for name, value in old.items():
                    current = detector.model.state_dict()[name].detach().cpu()
                    slices = tuple(slice(0, n) for n in value.shape)
                    inherited &= torch.equal(value, current[slices])
                if not inherited or any(
                    detector.template_to_index[k] != v for k, v in before.items()
                ):
                    raise AssertionError("Inherited model/vocabulary changed before training")
                self.active["expansion"] = dict(
                    before_vocabulary=before,
                    after_vocabulary=dict(detector.template_to_index),
                    added_templates=sorted(set(detector.template_to_index) - set(before)),
                    inherited_weights_equal=True,
                )
                self.active["expanded_weights"] = {
                    k: v.detach().cpu().clone() for k, v in detector.model.state_dict().items()
                }

        def arrays(events, *, sample_limit):
            result = original_arrays(events, sample_limit=sample_limit)
            if self.active is not None:
                self.stage(events, "training_pool")
                lineage = sequence_lineage(detector, events, *result, sample_limit, self.metadata)
                lineage["in_selected_buffer"] = lineage.event_uid.isin(self.active["selected_ids"])
                lineage["in_old_replay"] = lineage.event_uid.isin(self.active["old_replay_ids"])
                write_table(lineage, self.active["folder"] / "training_targets.parquet")
                np.savez_compressed(
                    self.active["folder"] / "training_arrays.npz",
                    contexts=result[0],
                    targets=result[1],
                )
                self.active["training_targets"] = len(lineage)
                self.active["training_anomaly_targets"] = int(lineage.anomaly_label_offline.sum())
                self.active["context_lineage_checked"] = True
            return result

        def train(contexts, targets, epochs):
            start = perf_counter()
            result = original_train(contexts, targets, epochs)
            if self.active is not None:
                self.active.update(
                    epochs=int(epochs),
                    target_exposures_with_epochs=int(len(targets) * epochs),
                    training_seconds=perf_counter() - start,
                    final_loss=float(result),
                )
            return result

        def update(events):
            if {"anomaly_label", "drift_label"} & set(events.columns):
                raise AssertionError("Labels reached observed update")
            window_id = int(self.metadata.loc[events.event_uid, "window_id"].max())
            folder = self.output / f"update_{len(self.records) + 1:02d}_w{window_id}"
            folder.mkdir(parents=True, exist_ok=True)
            before = {k: v.detach().cpu().clone() for k, v in detector.model.state_dict().items()}
            self.active = dict(
                folder=folder,
                selected_ids=set(events.event_uid),
                old_replay_ids=set(detector._replay.event_uid),
                stages={},
                replay_calls=0,
            )
            start = perf_counter()
            try:
                before_fp = save_snapshot(detector, folder / "before")
                self.stage(events, "selected")
                original_update(events)
                after_fp = save_snapshot(detector, folder / "after")
                if self.active["replay_calls"] != 2:
                    raise AssertionError("Unexpected replay-frame calls in frozen V1 update")
                delta = 0.0
                expanded_delta = 0.0
                new_delta = 0.0
                for name, value in detector.model.state_dict().items():
                    current = value.detach().cpu()
                    slices = tuple(slice(0, n) for n in before[name].shape)
                    delta += float(((current[slices] - before[name]) ** 2).sum())
                    expanded_delta += float(
                        ((current - self.active["expanded_weights"][name]) ** 2).sum()
                    )
                    if current.shape[0] > before[name].shape[0]:
                        start_row = before[name].shape[0]
                        new_delta += float(
                            (
                                (
                                    current[start_row:]
                                    - self.active["expanded_weights"][name][start_row:]
                                )
                                ** 2
                            ).sum()
                        )
                record = {
                    k: v
                    for k, v in self.active.items()
                    if k not in {"folder", "selected_ids", "old_replay_ids", "expanded_weights"}
                }
                record.update(
                    window_id=window_id,
                    before_fingerprint=before_fp,
                    after_fingerprint=after_fp,
                    shared_parameter_l2_change=delta**0.5,
                    training_parameter_l2_change=expanded_delta**0.5,
                    new_rows_l2_change=new_delta**0.5,
                    cache_invalidated=detector._cache_key is None,
                    score_scale=detector.score_scale,
                    model_version=detector._model_version,
                    observer_update_seconds=perf_counter() - start,
                    folder=folder.name,
                )
                if not record["cache_invalidated"]:
                    raise AssertionError("Update left stale inference cache")
                write_json(record, folder / "update.json")
                self.records.append(record)
            finally:
                self.active = None

        with ExitStack() as stack:
            for name, wrapper in [
                ("update", update),
                ("_replay_frame", replay),
                ("_ensure_templates", ensure),
                ("_sequence_arrays", arrays),
                ("_train_arrays", train),
            ]:
                stack.enter_context(patch.object(detector, name, wrapper))
            yield self


def checkpoint_probe(detector: Any, window: pd.DataFrame) -> pd.DataFrame:
    """Observe actual original inference logits on fixed inputs after online execution."""
    ordered = window.sort_values("timestamp", kind="stable")
    contexts, targets = detector._sequence_arrays(ordered, sample_limit=None)
    batches = []

    def collect(module, inputs, output):
        batches.append(output.detach().cpu())

    hook = detector.model.register_forward_hook(collect)
    try:
        scores, predictions = detector._infer_arrays(contexts, targets)
    finally:
        hook.remove()
    logits = torch.cat(batches)
    logits[:, :2] = -torch.inf
    k = min(detector.top_k, len(detector.template_to_index))
    candidates = torch.topk(logits, k=k, dim=1).indices.numpy()
    known = targets != detector._UNKNOWN
    membership = (candidates == targets[:, None]).any(axis=1) & known
    if not np.array_equal(predictions, (~membership).astype(np.int8)):
        raise AssertionError("Observed logits/top-k disagree with original inference")
    target_logits = logits[torch.arange(len(targets)), torch.from_numpy(targets)]
    rank = 1 + (logits > target_logits[:, None]).sum(dim=1).numpy()
    ties = (logits == target_logits[:, None]).sum(dim=1).numpy()
    frame = ordered[["event_uid", "window_id", "template_id", "anomaly_label"]].copy()
    frame = frame.rename(columns={"anomaly_label": "anomaly_label_offline"})
    frame["target_code"] = targets
    frame["target_oov"] = ~known
    frame["unknown_contexts"] = (contexts == detector._UNKNOWN).sum(axis=1)
    frame["left_padding"] = (contexts == detector._PAD).sum(axis=1)
    frame["target_rank"] = np.where(known, rank, np.nan)
    frame["target_ties"] = np.where(known, ties, 0)
    frame["in_top_k"] = membership
    frame["effective_k"] = k
    frame["prediction"] = predictions
    frame["anomaly_score"] = scores
    return frame
