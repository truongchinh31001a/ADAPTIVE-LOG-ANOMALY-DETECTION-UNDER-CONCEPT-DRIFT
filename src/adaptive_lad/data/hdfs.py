"""Causal HDFS parsing with block labels and purged wall-clock splits."""

from __future__ import annotations

import calendar
import hashlib
import re
import shutil
import zipfile
from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from adaptive_lad.data.bgl import _build_drain_miner
from adaptive_lad.io import sha256_file, write_json, write_table

BLOCK_PATTERN = re.compile(r"\bblk_-?\d+\b")


@lru_cache(maxsize=4096)
def _clock_value(date: str, time: str) -> int:
    # A coordinate for naive source wall-clock order; timezone is unspecified.
    return calendar.timegm(datetime.strptime(date + time, "%y%m%d%H%M%S").timetuple())


def iter_hdfs(path: Path) -> Iterator[tuple[int, int, str, list[str]]]:
    with path.open("r", encoding="utf-8", errors="strict") as source:
        for number, line in enumerate(source, start=1):
            fields = line.rstrip("\r\n").split(maxsplit=5)
            if len(fields) != 6:
                raise ValueError(f"Malformed HDFS line {number}")
            try:
                epoch = _clock_value(fields[0], fields[1])
            except ValueError as exc:
                raise ValueError(f"Invalid HDFS timestamp at line {number}") from exc
            content = fields[5]
            yield number, epoch, content, sorted(set(BLOCK_PATTERN.findall(content)))


def extract_hdfs(archive: Path, expected_md5: str) -> dict[str, Any]:
    digest = hashlib.md5()
    with archive.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected_md5:
        raise ValueError("HDFS archive MD5 differs from Loghub")
    members = {
        "HDFS.log": "HDFS.log",
        "preprocessed/anomaly_label.csv": "anomaly_label.csv",
        "README.md": "SOURCE_README.md",
    }
    with zipfile.ZipFile(archive) as bundle:
        for member, name in members.items():
            target = archive.parent / name
            if target.exists():
                raise FileExistsError(target)
            temporary = target.with_suffix(target.suffix + ".part")
            with bundle.open(member) as source, temporary.open("wb") as destination:
                shutil.copyfileobj(source, destination, length=8 * 1024 * 1024)
            temporary.replace(target)
    metadata = {
        "archive_md5_verified": digest.hexdigest(),
        "archive_sha256": sha256_file(archive),
        "files": {name: sha256_file(archive.parent / name) for name in members.values()},
    }
    write_json(metadata, archive.parent / "source_verification.json")
    return metadata


def assign_lifetime_split(start: int, end: int, train_end: int, val_end: int) -> str:
    if end < train_end:
        return "train"
    if start >= train_end and end < val_end:
        return "validation"
    if start >= val_end:
        return "test"
    return "purged"


def scan_hdfs(
    source: Path, labels_path: Path, *, train_fraction: float, validation_fraction: float
) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not 0 < train_fraction < 1 or not 0 < validation_fraction < 1 - train_fraction:
        raise ValueError("Invalid time split fractions")
    labels = pd.read_csv(labels_path, dtype=str)
    if set(labels.columns) != {"BlockId", "Label"} or labels.BlockId.duplicated().any():
        raise ValueError("Invalid/duplicate HDFS block labels")
    if not set(labels.Label).issubset({"Normal", "Anomaly"}):
        raise ValueError("Unrecognized block labels")
    bounds: dict[str, list[int]] = {}
    minimum, maximum = 2**63 - 1, -1
    previous = -1
    no_block, multi_block, lines, inversions = 0, 0, 0, 0
    for number, epoch, _content, blocks in iter_hdfs(source):
        lines = number
        minimum, maximum = min(minimum, epoch), max(maximum, epoch)
        inversions += int(epoch < previous)
        previous = epoch
        no_block += int(not blocks)
        multi_block += int(len(blocks) > 1)
        for block in blocks:
            if block not in bounds:
                bounds[block] = [epoch, epoch, 1]
            else:
                record = bounds[block]
                record[0], record[1] = min(record[0], epoch), max(record[1], epoch)
                record[2] += 1
        if number % 1_000_000 == 0:
            print(f"SCAN {number:,} lines, {len(bounds):,} blocks", flush=True)
    if not bounds or inversions:
        raise ValueError(
            f"Cannot parse causally: {len(bounds)} blocks, {inversions} time reversals"
        )
    train_end = minimum + int((maximum - minimum) * train_fraction)
    val_end = minimum + int((maximum - minimum) * (train_fraction + validation_fraction))
    records = [(key, *value) for key, value in bounds.items()]
    sessions = pd.DataFrame(records, columns=["block_id", "start_clock", "end_clock", "events"])
    del bounds, records
    sessions = sessions.merge(
        labels, left_on="block_id", right_on="BlockId", how="left", validate="one_to_one"
    )
    if sessions.Label.isna().any() or len(sessions) != len(labels):
        raise ValueError("Raw blocks and label mapping differ")
    sessions["block_anomaly_label"] = (sessions.Label == "Anomaly").astype("int8")
    sessions = sessions.drop(columns=["Label", "BlockId"])
    sessions["split"] = [
        assign_lifetime_split(int(s), int(e), train_end, val_end)
        for s, e in zip(sessions.start_clock, sessions.end_clock, strict=True)
    ]
    sessions = sessions.sort_values(["start_clock", "block_id"], kind="stable").reset_index(
        drop=True
    )
    stats = {
        "raw_lines": lines,
        "no_block_lines": no_block,
        "multiple_block_lines": multi_block,
        "source_epoch_inversions": inversions,
        "minimum_clock": minimum,
        "maximum_clock": maximum,
        "train_end_clock": train_end,
        "validation_end_clock": val_end,
        "timezone": "source wall clock, unspecified; integer coordinate is not asserted UTC",
        "split_summary": [
            {
                "split": split,
                "blocks": len(part),
                "anomalous_blocks": int(part.block_anomaly_label.sum()),
                "event_memberships": int(part.events.sum()),
            }
            for split, part in sessions.groupby("split", sort=False)
        ],
    }
    return sessions, stats


def prepare_hdfs(
    source: Path,
    labels: Path,
    output: Path,
    *,
    train_fraction: float = 0.2,
    validation_fraction: float = 0.2,
    parser_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(output)
    sessions, stats = scan_hdfs(
        source, labels, train_fraction=train_fraction, validation_fraction=validation_fraction
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    write_table(sessions, output.parent / "block_inventory.parquet")
    write_json(stats, output.parent / "scan_stats.json")
    retained = sessions[sessions.split != "purged"].copy()
    sequences: dict[str, tuple[list[int], list[int], list[int]]] = {
        block: ([], [], []) for block in retained.block_id
    }
    config = parser_config or {"similarity_threshold": 0.40, "depth": 4, "max_children": 100}
    miner = _build_drain_miner(config)
    checkpoints = [
        (stats["train_end_clock"], "train_end"),
        (stats["validation_end_clock"], "validation_end"),
    ]

    def snapshot(name: str, position: int) -> None:
        write_json(
            {
                "position": position,
                "clusters": [
                    {"id": int(c.cluster_id), "template": c.get_template(), "size": c.size}
                    for c in miner.drain.clusters
                ],
            },
            output.parent / f"parser_{name}.json",
        )

    for number, epoch, content, blocks in iter_hdfs(source):
        while checkpoints and epoch >= checkpoints[0][0]:
            snapshot(checkpoints.pop(0)[1], number - 1)
        result = miner.add_log_message(content)
        cluster = int(result["cluster_id"])
        for block in blocks:
            if block in sequences:
                ids, times, lines = sequences[block]
                ids.append(cluster)
                times.append(epoch)
                lines.append(number)
        if number % 1_000_000 == 0:
            print(f"MINE {number:,}/{stats['raw_lines']:,}", flush=True)
    snapshot("source_end", stats["raw_lines"])
    retained["template_ids"] = [sequences[b][0] for b in retained.block_id]
    retained["clock_values"] = [sequences[b][1] for b in retained.block_id]
    retained["source_lines"] = [sequences[b][2] for b in retained.block_id]
    if any(
        len(ids) != count for ids, count in zip(retained.template_ids, retained.events, strict=True)
    ):
        raise AssertionError("Session memberships lost during mining")
    write_table(retained, output)
    stats.update(
        source_sha256=sha256_file(source),
        labels_sha256=sha256_file(labels),
        sessions_sha256=sha256_file(output),
        parser=config,
        parser_unique_templates=len(miner.drain.clusters),
    )
    write_json(stats, output.parent / "dataset_stats.json")
    return stats


def verify_session_splits(sessions: pd.DataFrame, stats: dict[str, Any]) -> dict[str, Any]:
    if sessions.block_id.duplicated().any() or "purged" in set(sessions.split):
        raise ValueError("Retained blocks must be unique and non-purged")
    expected = [
        assign_lifetime_split(
            int(s), int(e), stats["train_end_clock"], stats["validation_end_clock"]
        )
        for s, e in zip(sessions.start_clock, sessions.end_clock, strict=True)
    ]
    if expected != sessions.split.tolist():
        raise AssertionError("Block lifetime disagrees with split")
    occupancy = np.zeros(stats["raw_lines"] + 1, dtype=np.int8)
    records = []
    for index, split in enumerate(["train", "validation", "test"], start=1):
        part = sessions[sessions.split == split]
        if part.empty:
            raise ValueError(f"No {split} blocks")
        lines = np.unique(np.concatenate(part.source_lines.to_numpy()).astype(np.int64))
        if np.any(lines <= 0) or np.any(lines > stats["raw_lines"]):
            raise ValueError("Invalid source line")
        if np.any(occupancy[lines] != 0):
            raise AssertionError("Same physical source line appears across splits")
        occupancy[lines] = index
        records.append({"split": split, "blocks": len(part), "unique_source_lines": len(lines)})
    return {
        "verified": True,
        "disjoint_block_ids": True,
        "disjoint_source_lines": True,
        "lifetime_boundaries_verified": True,
        "splits": records,
    }
