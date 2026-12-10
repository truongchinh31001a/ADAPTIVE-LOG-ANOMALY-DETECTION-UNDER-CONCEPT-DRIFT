"""Bounded development extraction and support-only chronological split selection."""

from __future__ import annotations

import hashlib
import tarfile
from pathlib import Path
from typing import Any

import pandas as pd

from adaptive_lad.io import sha256_file, write_json, write_table


def support_counts(frame: pd.DataFrame, criteria: dict[str, Any]) -> dict[str, Any]:
    normal = int(frame.normal.sum()) if len(frame) else 0
    anomalies = int(frame.anomalous.sum()) if len(frame) else 0
    hours = frame.groupby("hour").anomalous.sum() if len(frame) else pd.Series(dtype=int)
    positive_hours = int((hours >= criteria["minimum_anomalies_in_positive_hour_bin"]).sum())
    return {
        "normal": normal,
        "anomalous": anomalies,
        "units": normal + anomalies,
        "positive_hour_bins": positive_hours,
        "ready": normal >= criteria["minimum_normal_units_each_validation"]
        and anomalies >= criteria["minimum_anomalous_units_each_validation"]
        and positive_hours >= criteria["minimum_positive_hour_bins"],
    }


def choose_cutoff(
    hourly: pd.DataFrame, *, train_end: int, candidates: list[int], criteria: dict[str, Any]
) -> tuple[int, list[dict[str, Any]]]:
    records = []
    for cutoff in candidates:
        detector = support_counts(
            hourly[(hourly.end_line > train_end) & (hourly.end_line <= cutoff)], criteria
        )
        policy = support_counts(hourly[hourly.start_line > cutoff], criteria)
        records.append(
            {
                "cutoff": cutoff,
                "detector": detector,
                "policy": policy,
                "eligible": detector["ready"] and policy["ready"],
            }
        )
    eligible = [r["cutoff"] for r in records if r["eligible"]]
    return int(eligible[0] if eligible else candidates[0]), records


def extract_development(
    archive: Path,
    output: Path,
    *,
    member: str,
    max_lines: int,
    end_exclusive: int,
    old_prefix_sha256: str,
    old_lines: int = 2_000_000,
    window_size: int = 10_000,
) -> tuple[dict[str, Any], pd.DataFrame]:
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[tuple[int, int], list[int]] = {}
    original = hashlib.sha256()
    full = hashlib.sha256()
    previous = -1
    count = 0
    reason = "source_line_cap"
    temporary = output.with_suffix(".part")
    with tarfile.open(archive, "r|gz") as bundle:
        for entry in bundle:
            if entry.name != member:
                continue
            stream = bundle.extractfile(entry)
            assert stream is not None
            with temporary.open("wb") as target:
                for number in range(1, max_lines + 1):
                    line = stream.readline()
                    if not line:
                        reason = "source_eof"
                        break
                    header = line.split(None, 2)
                    if len(header) < 3 or not header[1].isdigit():
                        raise ValueError(f"Invalid header line {number}")
                    epoch = int(header[1])
                    if epoch >= end_exclusive:
                        reason = "calendar_cutoff_header_only"
                        break
                    if epoch < previous:
                        raise ValueError(f"Source clock reversal line {number}")
                    previous = epoch
                    target.write(line)
                    full.update(line)
                    if number <= old_lines:
                        original.update(line)
                    values = counts.setdefault(((number - 1) // window_size, epoch // 3600), [0, 0])
                    values[int(header[0] != b"-")] += 1
                    count = number
                    if number % 1_000_000 == 0:
                        print(f"EXTRACT development {number:,} lines", flush=True)
            break
        else:
            raise ValueError("Thunderbird member missing")
    if count < old_lines or original.hexdigest() != old_prefix_sha256:
        raise AssertionError("Existing V1 prefix differs")
    temporary.replace(output)
    usable = count // window_size * window_size
    hourly = pd.DataFrame(
        [
            {
                "window_id": w,
                "hour": hour,
                "start_line": w * window_size + 1,
                "end_line": (w + 1) * window_size,
                "normal": value[0],
                "anomalous": value[1],
            }
            for (w, hour), value in sorted(counts.items())
            if (w + 1) * window_size <= usable
        ]
    )
    metadata = {
        "physical_lines": count,
        "usable_lines": usable,
        "partial_lines_excluded": count - usable,
        "stop_reason": reason,
        "source_sha256": full.hexdigest(),
        "old_prefix_sha256_verified": original.hexdigest(),
        "source_clock_reversals": 0,
        "maximum_development_epoch": previous,
        "holdout_labels_or_scores_accessed": False,
    }
    assert sha256_file(output) == metadata["source_sha256"]
    write_json(metadata, output.with_suffix(".source.json"))
    return metadata, hourly


def assign_completion_proxy(
    inventory: pd.DataFrame, fractions: list[float]
) -> tuple[pd.DataFrame, list[int]]:
    if inventory.block_id.duplicated().any():
        raise ValueError("Duplicate blocks")
    cutoffs = [int(inventory.end_clock.quantile(fraction)) for fraction in fractions]
    if not cutoffs[0] < cutoffs[1] < cutoffs[2]:
        raise ValueError("Insufficient unique availability times")
    output = inventory.rename(columns={"split": "v1_split"}).copy()
    output["split"] = "exploratory_evaluation"
    output.loc[output.end_clock < cutoffs[2], "split"] = "policy_validation"
    output.loc[output.end_clock < cutoffs[1], "split"] = "detector_validation"
    output.loc[output.end_clock < cutoffs[0], "split"] = "train"
    output["availability_proxy"] = output.end_clock
    return output.sort_values(["availability_proxy", "block_id"], kind="stable").reset_index(
        drop=True
    ), cutoffs


def save_hourly_support(frame: pd.DataFrame, path: Path) -> None:
    write_table(frame, path)
