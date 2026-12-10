"""Reconstruct every frozen V2 block with causal Drain IDs; never change V1."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.data.bgl import _build_drain_miner
from adaptive_lad.data.hdfs import iter_hdfs
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config_path = ROOT / "configs/experiments/baseline_validation_v2.yaml"
    config = load_yaml(config_path)
    spec = config["hdfs_v1"]
    output = ROOT / spec["sessions"]
    if output.parent.exists():
        raise FileExistsError(output.parent)
    output.parent.mkdir(parents=True)
    started = perf_counter()
    assignment_path = ROOT / spec["assignment"]
    assert sha256_file(assignment_path) == spec["assignment_sha256"]
    assignment = pd.read_parquet(assignment_path)
    assert not assignment.block_id.duplicated().any() and len(assignment) == 575061
    paths = [config_path, ROOT / config["protocol"], Path(__file__)]
    seal = {str(p.relative_to(ROOT)): sha256_file(p) for p in paths}
    write_json(
        {**environment_manifest(), "status": "running", "sealed_files": seal},
        output.parent / "materialization_manifest.json",
    )
    sequences: dict[str, tuple[list[int], list[int], list[int]]] = {
        block: ([], [], []) for block in assignment.block_id
    }
    miner = _build_drain_miner(spec["parser"])
    occupancy = np.zeros(11175630, dtype=np.int8)
    previous = -1
    inversions = multiple = no_block = 0
    for number, clock, content, blocks in iter_hdfs(ROOT / spec["raw"]):
        inversions += clock < previous
        previous = clock
        multiple += len(blocks) > 1
        no_block += not blocks
        cluster = int(miner.add_log_message(content)["cluster_id"])
        for block in blocks:
            ids, times, lines = sequences[block]
            ids.append(cluster)
            times.append(clock)
            lines.append(number)
            occupancy[number] += 1
        if number % 1000000 == 0:
            print(f"MATERIALIZE {number:,} lines", flush=True)
    assert inversions == 0 and multiple == 0 and int(occupancy.max()) == 1
    assert number == 11175629
    for row in assignment.itertuples(index=False):
        ids, clocks, lines = sequences[row.block_id]
        assert len(ids) == row.events == len(clocks) == len(lines)
        assert clocks[0] == row.start_clock and clocks[-1] == row.end_clock
        assert all(a < b for a, b in zip(lines, lines[1:], strict=False))
    prior = pd.read_parquet(ROOT / "data/silver/hdfs_v1/baseline_v1/sessions.parquet")
    for row in prior.itertuples(index=False):
        actual = sequences[row.block_id]
        for values, expected in zip(
            actual, (row.template_ids, row.clock_values, row.source_lines), strict=True
        ):
            assert np.array_equal(values, expected), row.block_id
    assignment["template_ids"] = [sequences[b][0] for b in assignment.block_id]
    assignment["clock_values"] = [sequences[b][1] for b in assignment.block_id]
    assignment["source_lines"] = [sequences[b][2] for b in assignment.block_id]
    write_table(assignment, output)
    assert {str(p.relative_to(ROOT)): sha256_file(p) for p in paths} == seal
    result = {
        **environment_manifest(),
        "status": "complete",
        "sealed_files": seal,
        "source_sha256": sha256_file(ROOT / spec["raw"]),
        "assignment_sha256": sha256_file(assignment_path),
        "sessions_sha256": sha256_file(output),
        "blocks": len(assignment),
        "source_lines": number,
        "memberships": int(assignment.events.sum()),
        "no_block_lines": no_block,
        "multiple_block_lines": multiple,
        "time_inversions": inversions,
        "disjoint_source_memberships": True,
        "all_sequence_lengths_and_boundaries_verified": True,
        "v1_retained_sequences_exact_match": len(prior),
        "normal_train_blocks": int(
            ((assignment.split == "train") & (assignment.block_anomaly_label == 0)).sum()
        ),
        "parser_templates": len(miner.drain.clusters),
        "runtime_seconds": perf_counter() - started,
        "models_fit_or_scored": 0,
        "task": spec["task"],
    }
    write_json(result, output.parent / "materialization_manifest.json")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
