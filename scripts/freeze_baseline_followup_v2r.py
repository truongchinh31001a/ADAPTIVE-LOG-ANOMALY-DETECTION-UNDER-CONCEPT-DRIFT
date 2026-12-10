"""V2R-01 only: pin inputs/code, validate existing caches and restore old models."""

from __future__ import annotations

import csv
import hashlib
import json
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from run_baseline_followup_v2r import workspace_bytes

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.hdfs import blocks_to_events
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/baseline_followup_v2r.yaml"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def predecessor_index(config: dict, control: Path) -> dict:
    preservation = read_json(ROOT / "docs/v2_baseline_preservation.json")
    index = {}
    packages = [preservation["backup_root"]]
    inventory = Path(preservation["control_root"]) / "baseline_inventory.csv"
    with inventory.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            index[row["path"]] = {
                "sha256": row["sha256"],
                "backup": str(Path(packages[0]) / row["path"]),
            }
    for name in [
        "v2_02_05_backup_verification.json",
        "v2_03_backup_verification.json",
        "v2_04_backup_verification.json",
    ]:
        previous = read_json(ROOT / "docs" / name)
        package = Path(previous["destination"])
        manifest = package / "payload_manifest.csv"
        assert sha256_file(manifest) == previous["manifest_sha256"]
        packages.append(str(package))
        with manifest.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                index[row["path"]] = {"sha256": row["sha256"], "backup": str(package / row["path"])}
    allowed = set(config["preservation"]["mutable_progress_docs"])
    checked = 0
    for name, item in index.items():
        if name not in allowed:
            assert sha256_file(ROOT / name) == item["sha256"], name
            checked += 1
    write_json(
        {
            "protected_files": checked,
            "mismatches": 0,
            "packages": packages,
            "mutable_progress_docs": sorted(allowed),
        },
        control / "predecessor_guard.json",
    )
    print(f"PREDECESSOR GUARD {checked} files unchanged", flush=True)
    return index


def pin_inputs(config: dict, control: Path, upstream: dict) -> dict:
    names = [
        config["preservation"]["exposure"],
        config["preservation"]["holdout_reservation"],
        config["thunderbird"]["events"],
        config["thunderbird"]["split_assignment"],
        config["hdfs_v1"]["sessions"],
        config["hdfs_v1"]["assignment"],
        config["hdfs_v1"]["materialization"],
        "docs/baseline_detector_freeze_v2.json",
        "docs/oov_variant_decision_v2.json",
        "configs/experiments/validation_design_v2.yaml",
        "configs/experiments/baseline_validation_v2.yaml",
    ]
    for dataset in ["thunderbird", "hdfs_v1"]:
        spec = config[dataset]
        for seed in config["seeds"]:
            parent = Path(spec["parent_root"]) / f"seed{seed}" / "L20"
            names.extend(
                (parent / name).as_posix()
                for name in [
                    "detector_config.json",
                    "worker_manifest.json",
                    "training_targets.parquet",
                    "training_arrays.npz",
                    "initial/state.json",
                    "initial/weights.pt",
                    "initial/replay.parquet",
                ]
            )
            scored = parent.with_name("L20_continuous") if dataset == "thunderbird" else parent
            names.extend(
                (scored / name).as_posix()
                for name in [
                    "event_evidence.parquet",
                    "worker_manifest.json",
                    "evaluation_context_sample.npz",
                    f"{spec['parent']}_predictions.parquet",
                ]
            )
    rows = []
    for name in sorted(set(names)):
        path = ROOT / name
        digest = sha256_file(path)
        assert name in upstream and digest == upstream[name]["sha256"], name
        backup = Path(upstream[name]["backup"])
        assert sha256_file(backup) == digest, str(backup)
        rows.append(
            {
                "path": name,
                "bytes": path.stat().st_size,
                "sha256": digest,
                "upstream_backup": str(backup),
                "backup_sha256_matches": True,
            }
        )
    write_table(pd.DataFrame(rows), control / "input_manifest.csv")
    return {r["path"]: r["sha256"] for r in rows}


def verify_training(
    model: object, normal: pd.DataFrame, parent: Path, first_uids: list[str] | None
) -> list[str]:
    targets = pd.read_parquet(parent / "training_targets.parquet")
    assert set(targets.columns) == {"event_uid", "timestamp", "host", "template_id"}
    assert len(targets) == 300000 and not targets.event_uid.duplicated().any()
    normal = normal.sort_values("timestamp", kind="stable")
    expected = np.linspace(0, len(normal) - 1, 300000, dtype=np.int64)
    actual = normal.iloc[expected].reset_index(drop=True)
    pd.testing.assert_frame_equal(targets.reset_index(drop=True), actual[targets.columns])
    arrays = np.load(parent / "training_arrays.npz", allow_pickle=False)
    assert arrays["contexts"].shape == (300000, 20)
    assert np.array_equal(arrays["targets"], targets.template_id.map(model.template_to_index))
    uids = targets.event_uid.tolist()
    if first_uids is not None:
        assert uids == first_uids
    return uids


def verify_domain(config: dict, dataset: str, control: Path, upstream: dict) -> dict:
    spec = config[dataset]
    if dataset == "thunderbird":
        source = pd.read_parquet(
            ROOT / spec["events"],
            columns=[
                "event_uid",
                "source_line",
                "timestamp",
                "host",
                "template_id",
                "window_id",
                "split",
                "anomaly_label",
                "development_initial_oov",
            ],
            filters=[("split", "in", ["train", "detector_validation"])],
        )
        assert source.timestamp.is_monotonic_increasing and not source.event_uid.duplicated().any()
        normal = source[(source.split == "train") & (source.anomaly_label == 0)]
        normal = normal[["event_uid", "timestamp", "host", "template_id"]]
        assert len(normal) == spec["normal_train_events"]
        evaluation = source[source.split == "detector_validation"].reset_index(drop=True)
        assert len(evaluation) == spec["evaluation_events"]
        assert (
            evaluation.source_line.iloc[0] == 2000001 and evaluation.source_line.iloc[-1] == 4000000
        )
        assignment = pd.read_parquet(
            ROOT / spec["split_assignment"], filters=[("split", "==", "detector_validation")]
        )
        pd.testing.assert_frame_equal(
            evaluation[assignment.columns].reset_index(drop=True), assignment
        )
        source_to_block = None
    else:
        sessions = pd.read_parquet(
            ROOT / spec["sessions"], filters=[("split", "in", ["train", "detector_validation"])]
        )
        normal_blocks = sessions[(sessions.split == "train") & (sessions.block_anomaly_label == 0)]
        assert len(normal_blocks) == spec["normal_train_blocks"]
        normal = blocks_to_events(
            normal_blocks[["block_id", "template_ids", "clock_values", "source_lines"]]
        )
        normal = normal[["event_uid", "timestamp", "host", "template_id"]]
        evaluation = sessions[sessions.split == "detector_validation"].reset_index(drop=True)
        assert len(evaluation) == spec["evaluation_blocks"]
        assert set(normal_blocks.block_id).isdisjoint(evaluation.block_id)
        assert normal_blocks.end_clock.max() < evaluation.end_clock.min()
        assignment = pd.read_parquet(
            ROOT / spec["assignment"], filters=[("split", "==", "detector_validation")]
        )
        cols = ["block_id", "block_anomaly_label", "start_clock", "end_clock", "events", "split"]
        pd.testing.assert_frame_equal(evaluation[cols], assignment[cols])
        materialization = read_json(ROOT / spec["materialization"])
        source_to_block = np.zeros(materialization["source_lines"] + 1, dtype=np.int32)
        for index, row in enumerate(evaluation.itertuples(index=False), 1):
            assert not source_to_block[row.source_lines].any()
            source_to_block[row.source_lines] = index
        assert int((source_to_block > 0).sum()) == spec["evaluation_event_memberships"]
    rows, first_uids, first_vocabulary = [], None, None
    for seed in config["seeds"]:
        parent = ROOT / spec["parent_root"] / f"seed{seed}/L20"
        model_config = read_json(parent / "detector_config.json")
        source_model = restore_snapshot(model_config, parent / "initial")
        fingerprint = state_fingerprint(source_model)[0]
        relative = (parent / "initial/state.json").relative_to(ROOT).as_posix()
        backup_initial = Path(upstream[relative]["backup"]).parent
        backup_model = restore_snapshot(model_config, backup_initial)
        assert state_fingerprint(backup_model)[0] == fingerprint
        vocabulary = source_model.template_to_index
        assert len(vocabulary) == spec["initial_vocabulary_size"]
        assert set(normal.template_id) == set(vocabulary)
        assert source_model.score_scale > 0 and np.isfinite(source_model.score_scale)
        if first_vocabulary is not None:
            assert vocabulary == first_vocabulary
        first_vocabulary = vocabulary
        first_uids = verify_training(source_model, normal, parent, first_uids)
        scored = parent.with_name("L20_continuous") if dataset == "thunderbird" else parent
        manifest = read_json(scored / "worker_manifest.json")
        assert manifest["status"] == "complete" and manifest["initial_fingerprint"] == fingerprint
        cache = pd.read_parquet(scored / "event_evidence.parquet")
        assert sha256_file(scored / "event_evidence.parquet") == manifest["event_evidence_sha256"]
        assert not any("label" in name for name in cache.columns)
        assert not cache.event_uid.duplicated().any()
        assert np.isfinite(cache.nll).all() and (cache.nll >= 0).all()
        assert cache.initial_oov.eq(~cache.template_id.isin(vocabulary)).all()
        predictions = pd.read_parquet(scored / f"{spec['parent']}_predictions.parquet")
        if dataset == "thunderbird":
            assert cache.event_uid.equals(evaluation.event_uid)
            assert cache.source_line.equals(evaluation.source_line)
            assert cache.template_id.equals(evaluation.template_id)
            assert cache.initial_oov.equals(
                evaluation.development_initial_oov.rename("initial_oov")
            )
            assert predictions.event_uid.equals(evaluation.event_uid)
            assert predictions.anomaly_label.equals(evaluation.anomaly_label)
            assert predictions.prediction.equals(cache.miss_k9.rename("prediction"))
            assert int(evaluation.anomaly_label.sum()) == spec["anomaly_events"]
        else:
            assert len(cache) == spec["evaluation_event_memberships"]
            assert not cache.source_line.duplicated().any()
            assert set(cache.block_id) == set(evaluation.block_id)
            expected_codes = pd.Index(evaluation.block_id).get_indexer(cache.block_id) + 1
            assert np.array_equal(source_to_block[cache.source_line], expected_codes)
            assert predictions.block_id.equals(evaluation.block_id)
            assert predictions.block_anomaly_label.equals(evaluation.block_anomaly_label)
            assert predictions.event_count.equals(evaluation.events.rename("event_count"))
            flags = cache.groupby("block_id").initial_oov.any()
            assert predictions.initial_oov.eq(predictions.block_id.map(flags)).all()
            assert int(evaluation.block_anomaly_label.sum()) == spec["anomaly_blocks"]
        rows.append(
            {
                "seed": seed,
                "source_fingerprint": fingerprint,
                "source_restore": True,
                "upstream_backup_restore": True,
                "vocabulary_size": len(vocabulary),
                "sampled_normal_targets": len(first_uids),
                "cache_targets": len(cache),
                "finite_nonnegative_nll": True,
                "initial_oov_events": int(cache.initial_oov.sum()),
                "uids_truth_groups_and_memberships_aligned": True,
                "score_scale_from_normal_training": source_model.score_scale,
                "new_predictions_or_thresholds_computed": False,
            }
        )
        print(
            f"VERIFY {dataset} seed{seed}: source/E restore and cached inputs aligned", flush=True
        )
    result = {
        "dataset": dataset,
        "rows": rows,
        "sampled_uid_order_sha256": hashlib.sha256("\n".join(first_uids).encode()).hexdigest(),
        "model_projection_columns": list(normal.columns),
        "label_free_model_inputs": True,
        "new_detector_fits": 0,
        "new_evaluations": 0,
        "new_model_forward_passes": 0,
    }
    write_json(result, control / f"{dataset}_input_verification.json")
    return result


def main() -> None:
    started = perf_counter()
    config = load_yaml(CONFIG)
    control = ROOT / config["controls"]
    if control.exists():
        raise FileExistsError(control)
    control.mkdir(parents=True)
    execution_paths = list((ROOT / "src").rglob("*.py")) + [
        CONFIG,
        ROOT / config["protocol"],
        Path(__file__),
        ROOT / "scripts/run_baseline_followup_v2r.py",
        ROOT / "tests/test_baseline_followup.py",
        ROOT / "pyproject.toml",
        ROOT / "uv.lock",
    ]
    sealed = {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in execution_paths}
    write_json(
        {
            **environment_manifest(),
            "status": "running",
            "phase": "V2R-01_preflight_only",
            "sealed_files": sealed,
            "grid_fixed_before_cache_validation": True,
        },
        control / "preflight.json",
    )
    upstream = predecessor_index(config, control)
    inputs = pin_inputs(config, control, upstream)
    holdout = read_json(ROOT / config["preservation"]["holdout_reservation"])
    assert not holdout["labels_opened"] and not holdout["predictions_accessed"]
    domains = {d: verify_domain(config, d, control, upstream) for d in ["thunderbird", "hdfs_v1"]}
    for name, digest in {**sealed, **inputs}.items():
        assert sha256_file(ROOT / name) == digest, name
    packages = ["numpy", "pandas", "scikit-learn", "torch", "pyarrow", "psutil", "threadpoolctl"]
    freeze = {
        **environment_manifest(),
        "revision": config["revision"],
        "config": config,
        "sealed_files": sealed,
        "inputs": inputs,
        "workspace_bytes": workspace_bytes(),
        "package_versions": {p: version(p) for p in packages},
        "before_any_new_real_data_threshold_or_model_fit": True,
        "incremental_budget": {"detector_fits": 2, "logical_evaluations": 26},
        "scope_authorized_now": "V2R-01 only; no dispatch of calibrate/count/coverage",
    }
    write_json(freeze, control / "freeze.json")
    verification = {
        **environment_manifest(),
        "status": "verified",
        "V2R_01_tasks": 4,
        "inputs_pinned": len(inputs),
        "execution_files_sealed": len(sealed),
        "source_checkpoint_restores": 6,
        "upstream_backup_checkpoint_restores": 6,
        "cached_populations_verified": 6,
        "new_detector_fits": 0,
        "new_evaluations": 0,
        "new_model_forward_passes": 0,
        "threshold_sweeps_executed": 0,
        "coverage_audit_executed": False,
        "holdout_unopened": True,
        "policy_validation_unscored": True,
        "hdfs_online_ready": False,
        "runtime_seconds": perf_counter() - started,
        "domains": {
            d: {
                "label_free_model_inputs": v["label_free_model_inputs"],
                "cached_cases": len(v["rows"]),
            }
            for d, v in domains.items()
        },
    }
    write_json(verification, control / "verification.json")
    print(json.dumps(verification), flush=True)


if __name__ == "__main__":
    main()
