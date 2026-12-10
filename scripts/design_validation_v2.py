"""Materialize bounded Thunderbird development and exploratory HDFS split contracts."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.data.hdfs import iter_hdfs
from adaptive_lad.data.thunderbird import prepare_thunderbird
from adaptive_lad.data.validation_design import (
    assign_completion_proxy,
    choose_cutoff,
    extract_development,
    support_counts,
)
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def thunderbird(config: dict, output: Path) -> dict:
    spec = config["thunderbird"]
    archive = ROOT / spec["archive"]
    assert sha256_file(archive) == spec["archive_sha256"]
    end = int(pd.Timestamp(spec["development_end_exclusive_utc"]).timestamp())
    old_source = json.loads(
        (ROOT / "data/bronze/thunderbird/Thunderbird_prefix_2000000.source.json").read_text()
    )
    extraction, hourly = extract_development(
        archive,
        ROOT / spec["raw_output"],
        member=spec["member"],
        max_lines=spec["maximum_total_source_lines"],
        end_exclusive=end,
        old_prefix_sha256=old_source["prefix_sha256"],
        window_size=spec["window_size"],
    )
    cutoff, choices = choose_cutoff(
        hourly,
        train_end=spec["train_end_line"],
        candidates=spec["detector_end_candidates"],
        criteria=config["support"],
    )
    write_json(
        {
            "chosen": cutoff,
            "candidates": choices,
            "selection_inputs": "development labels only, no model scores",
        },
        output / "thunderbird_cutoff_selection.json",
    )
    write_table(hourly, output / "thunderbird_hourly_support.csv")
    usable = extraction["usable_lines"]
    if usable <= cutoff:
        write_json(
            {"ready": False, "reason": "insufficient development length; no dataset model-ready"},
            output / "thunderbird_readiness.json",
        )
        return {"dataset": "thunderbird", "ready": False, "rows": [], "extraction": extraction}
    n_windows = usable // spec["window_size"]
    training_windows = spec["train_end_line"] // spec["window_size"]
    detector_windows = (cutoff - spec["train_end_line"]) // spec["window_size"]
    events_path = ROOT / spec["events"]
    frame = prepare_thunderbird(
        ROOT / spec["raw_output"],
        events_path,
        max_lines=usable,
        window_size=spec["window_size"],
        train_fraction=float(np.nextafter(training_windows / n_windows, np.inf)),
        validation_fraction=float(np.nextafter(detector_windows / n_windows, np.inf)),
        parser_config=spec["parser"],
    )
    for name, expected in [("train_end", spec["train_end_line"]), ("val_end", cutoff)]:
        snapshot = json.loads((events_path.parent / f"parser_{name}.json").read_text())
        assert snapshot["position"] == expected
    frame["split"] = np.where(
        frame.source_line <= spec["train_end_line"],
        "train",
        np.where(frame.source_line <= cutoff, "detector_validation", "policy_validation"),
    )
    old = pd.read_parquet(
        ROOT / "data/silver/thunderbird/pilot_v1/events.parquet",
        columns=["event_uid", "timestamp", "template_id", "anomaly_label"],
    )
    pd.testing.assert_frame_equal(
        frame.loc[frame.source_line <= 2_000_000, old.columns].reset_index(drop=True), old
    )
    known = set(frame.loc[(frame.split == "train") & (frame.anomaly_label == 0), "template_id"])
    frame["development_initial_oov"] = ~frame.template_id.isin(known)
    write_table(frame, events_path)
    rows = []
    for split in ["train", "detector_validation", "policy_validation"]:
        mask = frame.split == split
        part = frame.loc[
            mask, ["timestamp", "anomaly_label", "development_initial_oov", "source_line"]
        ]
        window_hourly = hourly[
            (hourly.start_line >= int(part.source_line.min()))
            & (hourly.end_line <= int(part.source_line.max()))
        ]
        row = {
            "dataset": "thunderbird",
            "split": split,
            "unit": "event",
            **support_counts(window_hourly, config["support"]),
            "first_source_line": int(part.source_line.min()),
            "last_source_line": int(part.source_line.max()),
            "start": str(part.timestamp.min()),
            "end": str(part.timestamp.max()),
        }
        for group, labels, oov in [
            ("normal_known", 0, False),
            ("normal_oov", 0, True),
            ("anomaly_known", 1, False),
            ("anomaly_oov", 1, True),
        ]:
            row[group] = int(
                ((part.anomaly_label == labels) & (part.development_initial_oov == oov)).sum()
            )
        rows.append(row)
    ready = all(row["ready"] for row in rows if row["split"] != "train")
    readiness = {
        "ready": ready,
        "support": rows,
        "events_sha256": sha256_file(events_path),
        "initial_normal_train_templates": len(known),
        "prefix_parser_ids_match_v1": True,
        "no_model_fit_or_score": True,
        "holdout_opened": False,
    }
    write_json(readiness, output / "thunderbird_readiness.json")
    write_json(readiness, events_path.parent / "validation_design_stats.json")
    write_table(
        frame[["event_uid", "source_line", "timestamp", "window_id", "split"]],
        events_path.parent / "split_assignment.parquet",
    )
    return {
        "dataset": "thunderbird",
        "ready": ready,
        "rows": rows,
        "extraction": extraction,
        "events_sha256": readiness["events_sha256"],
    }


def hdfs(config: dict, output: Path) -> dict:
    spec = config["hdfs_v1"]
    inventory = pd.read_parquet(ROOT / spec["inventory"])
    stats = json.loads((ROOT / spec["original_stats"]).read_text())
    assert sha256_file(ROOT / "data/bronze/hdfs_v1/HDFS.log") == stats["source_sha256"]
    assignment, cutoffs = assign_completion_proxy(inventory, spec["end_time_quantile_cutoffs"])
    lookup = assignment.set_index("block_id")
    marker = re.compile(r"\b(?:delet\w*|clos\w*|complet\w*)\b", re.I)
    first_marker = {}
    seen = set()
    multiple = 0
    raw_count = 0
    for number, epoch, message, blocks in iter_hdfs(ROOT / "data/bronze/hdfs_v1/HDFS.log"):
        raw_count = number
        multiple += int(len(blocks) > 1)
        seen.update(blocks)
        if marker.search(message):
            for block in blocks:
                first_marker.setdefault(block, epoch)
        if number % 3_000_000 == 0:
            print(f"HDFS closure/membership audit {number:,}", flush=True)
    assert seen == set(assignment.block_id) and multiple == 0 and raw_count == stats["raw_lines"]
    marker_before_last = sum(
        first_marker[b] < int(lookup.loc[b, "end_clock"]) for b in first_marker
    )
    previous_end = None
    rows = []
    for split in ["train", "detector_validation", "policy_validation", "exploratory_evaluation"]:
        part = assignment[assignment.split == split]
        if previous_end is not None:
            assert previous_end < int(part.end_clock.min())
        previous_end = int(part.end_clock.max())
        hourly = pd.DataFrame(
            {
                "hour": part.end_clock // 3600,
                "normal": (part.block_anomaly_label == 0).astype(int),
                "anomalous": part.block_anomaly_label.astype(int),
            }
        )
        rows.append(
            {
                "dataset": "hdfs_v1",
                "split": split,
                "unit": "block",
                **support_counts(hourly, config["support"]),
                "first_end_proxy": int(part.end_clock.min()),
                "last_end_proxy": int(part.end_clock.max()),
                "source_memberships": int(part.events.sum()),
                "median_lifetime_seconds": float((part.end_clock - part.start_clock).median()),
                "median_length": float(part.events.median()),
            }
        )
    write_table(assignment, ROOT / spec["assignment"])
    write_table(
        pd.crosstab(assignment.v1_split, assignment.split).reset_index(),
        output / "hdfs_v1_vs_v2_assignment.csv",
    )
    edge = assignment.end_clock >= stats["maximum_clock"] - spec["right_edge_diagnostic_seconds"]
    result = {
        "dataset": "hdfs_v1",
        "rows": rows,
        "ready": all(
            r["ready"] for r in rows if r["split"] in {"detector_validation", "policy_validation"}
        ),
        "cutoffs": cutoffs,
        "blocks": len(assignment),
        "raw_source_lines": raw_count,
        "disjoint_block_ids": True,
        "source_multi_block_lines": multiple,
        "candidate_marker_blocks": len(first_marker),
        "marker_before_last_observation_blocks": marker_before_last,
        "right_edge_unconfirmed_blocks": int(edge.sum()),
        "online_closure_certified": False,
        "task": spec["task"],
        "availability_proxy": spec["availability_proxy"],
        "independent_holdout": False,
        "sequence_materialization_pending_stage03": True,
        "assignment_sha256": sha256_file(ROOT / spec["assignment"]),
    }
    write_json(result, output / "hdfs_readiness.json")
    return result


def main() -> None:
    config_path = ROOT / "configs/experiments/validation_design_v2.yaml"
    config = load_yaml(config_path)
    output = ROOT / config["output"]
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    started = perf_counter()
    holdout = {
        **config["thunderbird"]["holdout"],
        "archive_sha256": config["thunderbird"]["archive_sha256"],
        "reserved_at": environment_manifest()["created_at_utc"],
        "support_unknown_until_final_access": True,
        "labels_opened": False,
        "predictions_accessed": False,
        "development_end_exclusive": config["thunderbird"]["development_end_exclusive_utc"],
    }
    assert pd.Timestamp(holdout["development_end_exclusive"]) < pd.Timestamp(
        holdout["start_inclusive_utc"]
    )
    write_json(holdout, output / "thunderbird_holdout_reservation.json")
    print(f"DESIGN pid={os.getpid()} HOLDOUT RESERVED before extraction", flush=True)
    seal = {
        str(p.relative_to(ROOT)): sha256_file(p)
        for p in [
            config_path,
            Path(__file__),
            ROOT / config["protocol"],
            ROOT / "src/adaptive_lad/data/validation_design.py",
        ]
    }
    write_json(
        {**environment_manifest(), "status": "running", "config": config, "sealed_files": seal},
        output / "design_manifest.json",
    )
    tb = thunderbird(config, output)
    hf = hdfs(config, output)
    write_table(
        pd.DataFrame(tb["rows"] + hf["rows"]), ROOT / "reports/tables/validation_v2_support.csv"
    )
    write_json(
        {
            **environment_manifest(),
            "status": "complete",
            "config": config,
            "sealed_files": seal,
            "thunderbird": tb,
            "hdfs": hf,
            "holdout": holdout,
            "runtime_seconds": perf_counter() - started,
            "new_model_executions": 0,
        },
        output / "design_manifest.json",
    )
    print(f"DESIGN COMPLETE tb_ready={tb['ready']} hdfs_ready={hf['ready']}", flush=True)


if __name__ == "__main__":
    main()
