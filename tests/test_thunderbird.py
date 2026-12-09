from __future__ import annotations

import hashlib
import io
import json
import tarfile
from pathlib import Path

import pandas as pd
import pytest

from adaptive_lad.data.thunderbird import extract_prefix, prepare_thunderbird
from adaptive_lad.experiments.external import natural_metrics, window_confusions


def test_thunderbird_orders_by_epoch_keeps_labels_hosts_and_source_identity(tmp_path: Path) -> None:
    source = tmp_path / "Thunderbird.log"
    rows = []
    # Reverse source order deliberately: mining and splits must follow event chronology.
    for n in reversed(range(12)):
        label = "KERNEL" if n == 10 else "-"
        rows.append(
            f"{label} {1131523501 + n} 2005.11.09 dn{n % 2} Nov 10 00:05:01 "
            f"src@dn{n % 2} service[42]: completed request {n}\n"
        )
    source.write_text("".join(rows), encoding="utf-8")
    events = prepare_thunderbird(
        source,
        tmp_path / "events.parquet",
        max_lines=12,
        window_size=3,
        train_fraction=0.25,
        validation_fraction=0.25,
    )
    assert events.timestamp.is_monotonic_increasing
    assert events.source_line.tolist() == list(reversed(range(1, 13)))
    assert events.event_uid.iloc[0] == "thunderbird-000000000012"
    assert events.loc[events.anomaly_label == 1, "source_line"].tolist() == [2]
    assert set(events.host) == {"dn0", "dn1"}
    assert set(events.dataset) == {"thunderbird"}
    assert events.groupby("window_id").split.nunique().eq(1).all()
    assert events.loc[events.split == "test", "window_id"].unique().tolist() == [2, 3]
    assert events.template_id.str.startswith("TB_D").all()
    assert events.template_id.nunique() == 1
    assert events.raw_message.iloc[0] == "service[42]: completed request 0"
    assert "2005" not in events.parsed_message.iloc[0]
    boundary = json.loads((tmp_path / "parser_train_end.json").read_text())
    assert sum(c["size"] for c in boundary["clusters"]) == 3


def test_thunderbird_rejects_malformed_records_instead_of_silently_dropping(tmp_path: Path) -> None:
    source = tmp_path / "broken.log"
    source.write_text("not a Thunderbird record\n", encoding="utf-8")
    with pytest.raises(ValueError, match="source line 1"):
        prepare_thunderbird(source, tmp_path / "events.parquet", window_size=1)
    assert not (tmp_path / "events.parquet").exists()


def test_prefix_is_verified_bounded_and_never_extracts_archive_paths(tmp_path: Path) -> None:
    archive = tmp_path / "source.tar.gz"
    payload = b"first\nsecond\nthird\n"
    with tarfile.open(archive, "w:gz") as bundle:
        info = tarfile.TarInfo("Thunderbird.log")
        info.size = len(payload)
        bundle.addfile(info, io.BytesIO(payload))
    md5 = hashlib.md5(archive.read_bytes()).hexdigest()
    output = tmp_path / "prefix.log"
    with pytest.raises(ValueError, match="MD5"):
        extract_prefix(archive, output, expected_md5="bad", member="Thunderbird.log", max_lines=2)
    assert not output.exists()
    metadata = extract_prefix(
        archive, output, expected_md5=md5, member="Thunderbird.log", max_lines=2
    )
    assert output.read_bytes() == b"first\nsecond\n"
    assert metadata["physical_source_lines"] == 2
    assert metadata["archive_md5_verified"] == md5


def test_natural_metrics_do_not_claim_false_updates_without_drift_ground_truth() -> None:
    predictions = pd.DataFrame(
        {"window_id": [1, 1, 2, 2], "anomaly_label": [0, 1, 1, 0], "prediction": [0, 1, 0, 1]}
    )
    actions = pd.DataFrame(
        {
            "adaptation_selected_count": [10, 20],
            "selected_true_anomalies_offline": [0, 3],
            "successful_update": [True, True],
        }
    )
    legacy = {"false_adaptation_rate": 1, "false_adaptation_count": 2, "adaptation_count": 2}
    metrics = natural_metrics(predictions, actions, legacy)
    assert metrics["f1"] == 0.5
    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert metrics["false_adaptation_rate"] is None
    assert metrics["false_adaptation_count"] is None
    assert metrics["adaptation_delay"] is None
    assert metrics["missed_adaptations"] is None
    assert metrics["selected_contamination_rate_offline"] == 0.1
    assert metrics["successful_update_count"] == 2
    windows = window_confusions(predictions)
    assert windows.loc[0, "f1"] == 1.0
    assert windows.loc[1, "f1"] == 0.0
    assert int(windows.tp.sum()) == metrics["tp"]
