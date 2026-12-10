"""Label-free context construction and bounded V2 baseline selection."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import torch


def causal_contexts(
    targets: np.ndarray, keys: np.ndarray, length: int
) -> tuple[np.ndarray, np.ndarray]:
    """Return left-padded prior-only contexts in original chronological row order."""
    if length <= 0 or len(targets) != len(keys):
        raise ValueError("Invalid context inputs")
    contexts = np.zeros((len(targets), length), dtype=np.int64)
    if not len(targets):
        return contexts, np.zeros(0, dtype=np.int32)
    groups, _ = pd.factorize(keys, sort=False)
    if (groups < 0).any():
        raise ValueError("Missing sequence key")
    order = np.argsort(groups, kind="stable")
    counts = np.bincount(groups)
    starts = np.repeat(np.cumsum(counts) - counts, counts)
    positions = np.arange(len(targets))
    history_sorted = positions - starts
    history = np.empty(len(targets), dtype=np.int32)
    history[order] = history_sorted
    for lag in range(1, length + 1):
        valid = history_sorted >= lag
        destination, source = order[valid], order[positions[valid] - lag]
        if np.any(source >= destination):
            raise AssertionError("Current or future target leaked into context")
        contexts[destination, -lag] = targets[source]
    return contexts, history


def infer_top_k(
    detector: Any, contexts: np.ndarray, targets: np.ndarray, top_ks: list[int]
) -> dict[str, np.ndarray]:
    """One forward pass; exact independent topk calls retain V1 decision semantics."""
    if detector.model is None or not len(targets):
        raise ValueError("Need fitted model and nonempty targets")
    result = {f"miss_k{k}": np.empty(len(targets), dtype=np.int8) for k in top_ks}
    result["nll"] = np.empty(len(targets), dtype=np.float32)
    detector.model.eval()
    with torch.no_grad():
        for start in range(0, len(targets), detector.batch_size):
            stop = min(start + detector.batch_size, len(targets))
            logits = detector.model(torch.from_numpy(contexts[start:stop]).to(detector.device))
            target = torch.from_numpy(targets[start:stop]).to(detector.device)
            unknown = target == detector._UNKNOWN
            safe = target.clone()
            safe[unknown] = 0
            nll = -torch.log_softmax(logits, dim=1).gather(1, safe[:, None]).squeeze(1)
            nll[unknown] = -np.log(1e-12)
            result["nll"][start:stop] = nll.cpu().numpy()
            logits[:, :2] = -torch.inf
            for k in top_ks:
                candidates = torch.topk(
                    logits, k=min(k, len(detector.template_to_index)), dim=1
                ).indices
                miss = ~(candidates == target[:, None]).any(dim=1)
                miss[unknown] = True
                result[f"miss_k{k}"][start:stop] = miss.to(torch.int8).cpu().numpy()
    return result


def population_metrics(
    truth: np.ndarray, prediction: np.ndarray, covered: np.ndarray | None = None
) -> dict[str, Any]:
    if len(truth) != len(prediction) or not len(truth):
        raise ValueError("Invalid metric population")
    truth, prediction = np.asarray(truth), np.asarray(prediction)
    if covered is None:
        covered = np.ones(len(truth), dtype=bool)
    if len(covered) != len(truth) or not np.isin(truth, [0, 1]).all():
        raise ValueError("Invalid truth/coverage")
    if not np.isin(prediction, [0, 1]).all() or np.any(prediction[~covered] != 0):
        raise ValueError("Abstentions require explicit coverage and prediction0")
    tp = int(((truth == 1) & (prediction == 1)).sum())
    fp = int(((truth == 0) & (prediction == 1)).sum())
    fn = int(((truth == 1) & (prediction == 0)).sum())
    tn = int(((truth == 0) & (prediction == 0)).sum())
    return {
        "units": len(truth),
        "normal": tn + fp,
        "anomalous": tp + fn,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "normal_fpr": fp / (tn + fp) if tn + fp else None,
        "coverage": float(np.mean(covered)),
        "abstained": int((~covered).sum()),
    }


def block_decisions(events: pd.DataFrame, miss_column: str, rule: str) -> pd.DataFrame:
    """Reduce event evidence without access to block truth."""
    required = {"block_id", "initial_oov", "history_count", miss_column}
    if not required.issubset(events.columns):
        raise ValueError("Missing event evidence")
    frame = events[["block_id", "initial_oov", "history_count", miss_column]].copy()
    # Full-context status is explicit, never inferred from post-filter target counts.
    if "full_context" not in events:
        raise ValueError("Missing full-context flag")
    frame["full_context"] = events.full_context.to_numpy()
    frame["full_miss"] = frame[miss_column].where(frame.full_context | frame.initial_oov, 0)
    summary = (
        frame.groupby("block_id", sort=False)
        .agg(
            event_count=(miss_column, "size"),
            event_misses=(miss_column, "sum"),
            full_misses=("full_miss", "sum"),
            oov_events=("initial_oov", "sum"),
            full_context_targets=("full_context", "sum"),
        )
        .reset_index()
    )
    summary["covered"] = True
    if rule == "any_miss":
        prediction = summary.event_misses > 0
    elif rule == "full_context":
        prediction = summary.full_misses > 0
        summary["covered"] = (summary.full_context_targets > 0) | (summary.oov_events > 0)
    elif rule == "fraction_010":
        # Integer comparison fixes the inclusive threshold, avoiding float rounding.
        prediction = (10 * summary.event_misses >= summary.event_count) | (summary.oov_events > 0)
    else:
        raise ValueError(f"Unknown aggregation {rule}")
    summary["prediction"] = prediction.astype("int8")
    summary["initial_oov"] = summary.oov_events > 0
    return summary


def candidate_summary(rows: pd.DataFrame, seeds: list[int]) -> pd.DataFrame:
    summaries = []
    for (dataset, variant), part in rows.groupby(["dataset", "variant"], sort=True):
        deterministic = variant == "oov_only"
        complete = len(part) == (1 if deterministic else len(seeds))
        if not deterministic:
            complete = complete and set(part.seed.astype(int)) == set(seeds)
        eligible = complete and bool(
            ((part.normal_fpr <= 0.01) & (part.recall >= 0.8) & (part.coverage >= 0.99)).all()
        )
        summaries.append(
            {
                "dataset": dataset,
                "variant": variant,
                "eligible": eligible,
                "runs": len(part),
                "mean_f1": float(part.f1.mean()),
                "sd_f1": float(part.f1.std(ddof=1)) if len(part) > 1 else None,
                "mean_normal_fpr": float(part.normal_fpr.mean()),
                "mean_recall": float(part.recall.mean()),
                "minimum_coverage": float(part.coverage.min()),
                "mean_inference_seconds": float(part.inference_seconds.mean()),
            }
        )
    return pd.DataFrame(summaries)


def choose_candidate(summary: pd.DataFrame, *, require_eligible: bool = True) -> str | None:
    part = summary[summary.eligible] if require_eligible else summary
    if part.empty:
        return None
    tied = part[part.mean_f1 >= part.mean_f1.max() - 0.005]
    return str(
        tied.sort_values(["mean_normal_fpr", "mean_inference_seconds", "variant"], kind="stable")
        .iloc[0]
        .variant
    )
