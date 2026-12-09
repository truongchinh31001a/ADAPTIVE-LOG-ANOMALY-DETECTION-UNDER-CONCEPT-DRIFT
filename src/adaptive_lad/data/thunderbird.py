"""Bounded, chronological Thunderbird ingestion without changing BGL preparation."""

from __future__ import annotations

import hashlib
import json
import tarfile
from itertools import islice
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from adaptive_lad.data.bgl import _build_drain_miner, _drain_template, dataset_stats
from adaptive_lad.io import sha256_file, write_json, write_table


def extract_prefix(
    archive: Path, output: Path, *, expected_md5: str, member: str, max_lines: int
) -> dict[str, Any]:
    """Verify the full archive, then copy a bounded prefix without full extraction."""
    if max_lines <= 0:
        raise ValueError("max_lines must be positive")
    digest = hashlib.md5()  # Published source integrity checksum, not a security primitive.
    with archive.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected_md5:
        raise ValueError("Thunderbird archive differs from published Loghub MD5")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".part")
    count = 0
    with tarfile.open(archive, "r|gz") as bundle:
        for entry in bundle:
            if entry.name != member or not entry.isfile():
                continue
            source = bundle.extractfile(entry)
            assert source is not None
            with temporary.open("wb") as target:
                for line in islice(source, max_lines):
                    target.write(line)
                    count += 1
            break
        else:
            raise ValueError(f"Archive member not found: {member}")
    if count != max_lines:
        raise ValueError(f"Requested {max_lines} lines, found {count}")
    temporary.replace(output)
    metadata = {
        "archive": str(archive.resolve()),
        "archive_md5_verified": digest.hexdigest(),
        "archive_sha256": sha256_file(archive),
        "member": member,
        "prefix": str(output.resolve()),
        "prefix_sha256": sha256_file(output),
        "physical_source_lines": count,
        "selection": "first physical source lines, independent of labels/model results",
    }
    write_json(metadata, output.with_suffix(".source.json"))
    return metadata


def prepare_thunderbird(
    source: Path,
    output: Path,
    *,
    max_lines: int = 2_000_000,
    window_size: int = 10_000,
    train_fraction: float = 0.2,
    validation_fraction: float = 0.2,
    parser_config: dict[str, Any] | None = None,
) -> pd.DataFrame:
    if window_size <= 0 or max_lines <= 0:
        raise ValueError("window_size and max_lines must be positive")
    if not 0 < train_fraction < 1 or not 0 < validation_fraction < 1 - train_fraction:
        raise ValueError("Invalid chronological split fractions")
    config = parser_config or {
        "implementation": "drain3",
        "similarity_threshold": 0.40,
        "depth": 4,
        "max_children": 100,
    }
    if config["implementation"] != "drain3":
        raise ValueError("Thunderbird V1 requires Drain3")
    rows = []
    with source.open("r", encoding="utf-8", errors="strict") as handle:
        for line_number, line in enumerate(islice(handle, max_lines), start=1):
            fields = line.rstrip("\r\n").split(maxsplit=8)
            if len(fields) != 9 or not fields[1].isdigit():
                raise ValueError(f"Malformed Thunderbird source line {line_number}")
            message = fields[8]
            component = message.split(":", 1)[0].split("[", 1)[0]
            rows.append(
                (line_number, int(fields[1]), fields[3], component, message, int(fields[0] != "-"))
            )
    if len(rows) < 3 * window_size:
        raise ValueError("Need at least three complete windows")
    frame = pd.DataFrame(
        rows,
        columns=["source_line", "epoch", "host", "component", "raw_message", "anomaly_label"],
    )
    del rows
    source_inversions = int((frame.epoch.diff() < 0).sum())
    frame = frame.sort_values("epoch", kind="stable").reset_index(drop=True)
    frame["timestamp"] = pd.to_datetime(frame.pop("epoch"), unit="s", utc=True)
    frame["event_uid"] = [f"thunderbird-{n:012d}" for n in frame.source_line]
    frame["dataset"] = "thunderbird"
    frame["window_id"] = np.arange(len(frame), dtype=np.int64) // window_size
    num_windows = int(frame.window_id.max()) + 1
    train_windows = max(1, int(num_windows * train_fraction))
    validation_end = train_windows + max(1, int(num_windows * validation_fraction))
    if validation_end >= num_windows:
        raise ValueError("Split leaves no test windows")
    frame["split"] = np.where(
        frame.window_id < train_windows,
        "train",
        np.where(frame.window_id < validation_end, "validation", "test"),
    )
    miner = _build_drain_miner(config)
    templates, identifiers, parameters = [], [], []
    boundaries = {train_windows * window_size: "train_end", validation_end * window_size: "val_end"}
    for position, message in enumerate(frame.raw_message, start=1):
        template, identifier, values = _drain_template(miner, message)
        templates.append(template)
        identifiers.append("TB_" + identifier)
        parameters.append(json.dumps(values))
        if position in boundaries or position == len(frame):
            name = boundaries.get(position, "test_end")
            write_json(
                {
                    "position": position,
                    "mode": "causal online, no retrospective reparse",
                    "clusters": [
                        {
                            "template_id": f"TB_D{cluster.cluster_id:08d}",
                            "template": cluster.get_template(),
                            "size": cluster.size,
                        }
                        for cluster in miner.drain.clusters
                    ],
                },
                output.parent / f"parser_{name}.json",
            )
        if position % 100_000 == 0:
            print(f"PARSE {position:,}/{len(frame):,}", flush=True)
    frame["parsed_message"] = templates
    frame["template_id"] = identifiers
    frame["parameters"] = parameters
    frame["anomaly_label"] = frame.anomaly_label.astype("int8")
    write_table(frame, output)
    stats = dataset_stats(frame)
    stats.update(
        parser={**config, "version": "0.9.11"},
        source_path=str(source.resolve()),
        source_sha256=sha256_file(source),
        events_sha256=sha256_file(output),
        malformed_lines=0,
        source_epoch_inversions=source_inversions,
        split_summary=[
            {
                "split": split,
                "events": len(part),
                "anomalies": int(part.anomaly_label.sum()),
                "first_window": int(part.window_id.min()),
                "last_window": int(part.window_id.max()),
                "first_timestamp": part.timestamp.min(),
                "last_timestamp": part.timestamp.max(),
                "unique_templates": int(part.template_id.nunique()),
            }
            for split, part in frame.groupby("split", sort=False)
        ],
    )
    write_json(stats, output.parent / "dataset_stats.json")
    write_table(
        frame.groupby("template_id", as_index=False).agg(
            parsed_message=("parsed_message", "last"),
            frequency=("event_uid", "size"),
            anomaly_ratio=("anomaly_label", "mean"),
        ),
        output.parent / "templates.parquet",
    )
    return frame
