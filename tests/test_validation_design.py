from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

import pandas as pd

from adaptive_lad.data.validation_design import (
    assign_completion_proxy,
    choose_cutoff,
    extract_development,
)


def test_extract_never_consumes_reserved_labels_and_excludes_partial_window(tmp_path: Path) -> None:
    payload = (
        b"- 100 d h m d t loc normal\nALERT 101 d h m d t loc fault\n"
        b"- 102 d h m d t loc normal\nALERT 200 d h m d t loc heldout\n"
    )
    source = tmp_path / "source.tar.gz"
    with tarfile.open(source, "w:gz") as bundle:
        member = tarfile.TarInfo("Thunderbird.log")
        member.size = len(payload)
        bundle.addfile(member, io.BytesIO(payload))
    prefix = payload.splitlines(keepends=True)[:2]
    meta, hourly = extract_development(
        source,
        tmp_path / "development.log",
        member="Thunderbird.log",
        max_lines=100,
        end_exclusive=150,
        old_prefix_sha256=hashlib.sha256(b"".join(prefix)).hexdigest(),
        old_lines=2,
        window_size=2,
    )
    assert meta["physical_lines"] == 3 and meta["usable_lines"] == 2
    assert meta["partial_lines_excluded"] == 1
    assert int(hourly.anomalous.sum()) == 1
    assert b"heldout" not in (tmp_path / "development.log").read_bytes()
    assert not meta["holdout_labels_or_scores_accessed"]


def test_cutoff_chooses_first_support_eligible_not_best_prevalence() -> None:
    hourly = pd.DataFrame(
        {
            "start_line": [1, 11, 21, 31],
            "end_line": [10, 20, 30, 40],
            "hour": [0, 1, 2, 3],
            "normal": [5, 5, 5, 5],
            "anomalous": [1, 1, 1, 1],
        }
    )
    criteria = {
        "minimum_normal_units_each_validation": 5,
        "minimum_anomalous_units_each_validation": 1,
        "minimum_positive_hour_bins": 1,
        "minimum_anomalies_in_positive_hour_bin": 1,
    }
    cutoff, records = choose_cutoff(hourly, train_end=10, candidates=[20, 30], criteria=criteria)
    assert cutoff == 20 and all(row["eligible"] for row in records)


def test_completion_proxy_keeps_ties_together_and_exposes_offline_lookback() -> None:
    inventory = pd.DataFrame(
        {
            "block_id": [f"b{i}" for i in range(10)],
            "start_clock": [0] * 10,
            "end_clock": [1, 2, 3, 3, 4, 5, 6, 7, 8, 9],
            "split": ["purged"] * 10,
        }
    )
    assigned, cutoffs = assign_completion_proxy(inventory, [0.2, 0.4, 0.6])
    assert assigned.block_id.nunique() == len(inventory)
    assert assigned.groupby("end_clock").split.nunique().max() == 1
    assert assigned.loc[assigned.split == "train", "end_clock"].max() < cutoffs[0]
    assert assigned.loc[assigned.split == "detector_validation", "start_clock"].min() == 0
    assert "v1_split" in assigned
