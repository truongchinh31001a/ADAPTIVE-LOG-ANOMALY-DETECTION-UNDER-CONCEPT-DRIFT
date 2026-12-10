from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from adaptive_lad.data.hdfs import (
    assign_lifetime_split,
    iter_hdfs,
    prepare_hdfs,
    verify_session_splits,
)
from adaptive_lad.detectors.deep_log import DeepLogDetector
from adaptive_lad.experiments.hdfs import block_metrics, blocks_to_events, predict_block_batches


def test_whole_block_lifetime_purges_boundary_crossings() -> None:
    assert assign_lifetime_split(0, 19, 20, 40) == "train"
    assert assign_lifetime_split(0, 20, 20, 40) == "purged"
    assert assign_lifetime_split(20, 39, 20, 40) == "validation"
    assert assign_lifetime_split(20, 40, 20, 40) == "purged"
    assert assign_lifetime_split(40, 100, 20, 40) == "test"
    assert assign_lifetime_split(10, 90, 20, 40) == "purged"


def test_hdfs_deduplicates_block_memberships_and_never_creates_line_truth(tmp_path: Path) -> None:
    source = tmp_path / "HDFS.log"
    source.write_text(
        "081109 000000 1 INFO dfs.Node: receive blk_-1\n"
        "081109 000010 1 INFO dfs.Node: transfer blk_-1 blk_-1 blk_2\n"
        "081109 000021 1 INFO dfs.Node: receive blk_3\n"
        "081109 000030 1 INFO dfs.Node: transfer blk_2 blk_3\n"
        "081109 000050 1 INFO dfs.Node: receive blk_4\n"
        "081109 000140 1 INFO dfs.Node: done blk_4\n",
        encoding="utf-8",
    )
    labels = tmp_path / "labels.csv"
    labels.write_text(
        "BlockId,Label\nblk_-1,Normal\nblk_2,Anomaly\nblk_3,Normal\nblk_4,Anomaly\n",
        encoding="utf-8",
    )
    output = tmp_path / "sessions.parquet"
    stats = prepare_hdfs(source, labels, output)
    sessions = pd.read_parquet(output)
    assert set(sessions.block_id) == {"blk_-1", "blk_3", "blk_4"}
    assert stats["multiple_block_lines"] == 2
    assert sessions.set_index("block_id").loc["blk_-1", "events"] == 2
    assert verify_session_splits(sessions, stats)["disjoint_source_lines"]
    events = blocks_to_events(sessions)
    assert "anomaly_label" not in events and "block_anomaly_label" not in events
    assert events.host.equals(events.block_id)
    assert events.template_id.str.startswith("HF_D").all()
    assert events.event_uid.is_unique
    assert list(iter_hdfs(source))[1][3] == ["blk_-1", "blk_2"]
    overlapping = sessions.copy()
    row = overlapping.index[overlapping.split == "test"][0]
    overlapping.at[row, "source_lines"] = np.array([1, 6])
    with pytest.raises(AssertionError, match="physical source line"):
        verify_session_splits(overlapping, stats)


def test_hdfs_fails_on_unordered_timestamps_and_missing_labels(tmp_path: Path) -> None:
    source = tmp_path / "HDFS.log"
    source.write_text(
        "081109 000001 1 INFO dfs.Node: a blk_1\n081109 000000 1 INFO dfs.Node: a blk_1\n",
        encoding="utf-8",
    )
    labels = tmp_path / "labels.csv"
    labels.write_text("BlockId,Label\nblk_1,Normal\n", encoding="utf-8")
    with pytest.raises(ValueError, match="time reversals"):
        prepare_hdfs(source, labels, tmp_path / "events.parquet")
    source.write_text("081109 000000 1 INFO dfs.Node: a blk_2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="label mapping"):
        prepare_hdfs(source, labels, tmp_path / "events.parquet")


def test_complete_block_batching_preserves_context_and_predictions() -> None:
    sessions = pd.DataFrame(
        {
            "block_id": ["blk_1", "blk_2", "blk_3"],
            "template_ids": [[1, 2, 1], [2, 1, 2], [3, 3]],
            "clock_values": [[1, 3, 5], [2, 4, 6], [7, 8]],
            "source_lines": [[1, 3, 5], [2, 4, 6], [7, 8]],
            "events": [3, 3, 2],
            "block_anomaly_label": [0, 0, 1],
        }
    )
    train = blocks_to_events(sessions.iloc[:2])
    detector = DeepLogDetector(
        sequence_length=2, embedding_dim=4, hidden_size=4, epochs=1, batch_size=8, top_k=1
    )
    detector.fit(train)
    contexts, targets = detector._sequence_arrays(train, sample_limit=None)
    assert not contexts[:2].any()  # First target of each interleaved block is isolated.
    np.testing.assert_array_equal(contexts[2], [0, targets[0]])
    np.testing.assert_array_equal(contexts[3], [0, targets[1]])
    all_at_once = pd.concat(
        [s for s, _ in predict_block_batches(detector, sessions, batch_blocks=3)]
    )
    separately = pd.concat(
        [s for s, _ in predict_block_batches(detector, sessions, batch_blocks=1)]
    )
    pd.testing.assert_frame_equal(
        all_at_once.reset_index(drop=True), separately.reset_index(drop=True)
    )
    unseen = all_at_once[all_at_once.block_id == "blk_3"].iloc[0]
    assert unseen.prediction == 1 and unseen.oov_events == 2
    metrics = block_metrics(all_at_once)
    assert metrics["blocks"] == 3 and metrics["anomalous_blocks"] == 1
    assert metrics["tp"] == 1 and metrics["fn"] == 0
    assert metrics["adaptation_delay"] is None


def test_block_adapter_rejects_duplicate_memberships() -> None:
    sessions = pd.DataFrame(
        {
            "block_id": ["blk_1"],
            "template_ids": [[1, 2]],
            "clock_values": [[1, 1]],
            "source_lines": [[1, 1]],
        }
    )
    with pytest.raises(ValueError, match="Duplicate source membership"):
        blocks_to_events(sessions)
