"""Execute one paired V2-05 historical seed; C fidelity gate precedes all counterfactuals."""

from __future__ import annotations

import argparse
import gc
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.update_intervention import (
    group_metrics,
    intervene,
    representative_replay,
)
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    config_path = ROOT / "configs/experiments/thunderbird_update_intervention_v2.yaml"
    config = load_yaml(config_path)
    assert args.seed in config["seeds"]
    output = ROOT / config["output"] / f"seed{args.seed}"
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    started = perf_counter()
    print(f"START pid={os.getpid()} seed={args.seed}", flush=True)
    source = ROOT / config["source_events"]
    assert sha256_file(source) == config["source_sha256"]
    v1 = ROOT / config["source_runs"] / f"seed{args.seed}"
    v1_manifest = json.loads((v1 / "worker_manifest.json").read_text())
    detector_config = v1_manifest["resolved_configs"]["detector"]
    seal_paths = [
        Path(__file__),
        config_path,
        ROOT / config["protocol"],
        ROOT / "src/adaptive_lad/experiments/update_intervention.py",
        ROOT / "src/adaptive_lad/detectors/deep_log.py",
        ROOT / "uv.lock",
    ]
    sealed = {str(p.relative_to(ROOT)): sha256_file(p) for p in seal_paths}
    manifest = {
        **environment_manifest(),
        "status": "running",
        "seed": args.seed,
        "config": config,
        "detector": detector_config,
        "sealed_files": sealed,
        "source_sha256": config["source_sha256"],
    }
    write_json(manifest, output / "worker_manifest.json")
    events = pd.read_parquet(source)
    metadata = events.set_index("event_uid")[["anomaly_label", "window_id"]]
    candidates = pd.read_parquet(v1 / "proposed/candidates_offline.parquet")
    ids = candidates.loc[candidates.selected, "event_uid"]
    anchors = json.loads((ROOT / config["anchor_registry"]).read_text())[
        "thunderbird_update_anchors"
    ]
    anchor = next(a for a in anchors if a["seed"] == args.seed)
    import hashlib

    assert (
        hashlib.sha256("\n".join(sorted(ids.astype(str))).encode()).hexdigest()
        == anchor["selected_uid_sha256"]
    )
    assert int(metadata.loc[ids, "anomaly_label"].sum()) == 0
    selected = events[events.event_uid.isin(ids)].drop(columns=["anomaly_label", "split"])
    assert int(selected.window_id.max()) <= config["update_window"]
    m0 = restore_snapshot(detector_config, v1 / "initial")
    initial_known = set(m0.template_to_index)
    assert state_fingerprint(m0)[0] == anchor["initial_fingerprint"]
    replay_pool = events.loc[
        (events.split == "train") & (events.anomaly_label == 0),
        ["event_uid", "timestamp", "host", "template_id"],
    ]
    replacement = representative_replay(replay_pool, config["replay_targets"], args.seed + 2105)
    del m0, replay_pool, candidates
    rows, records = [], {}
    for arm in config["arms"]:
        if perf_counter() - started > 1800:
            raise RuntimeError("Worker budget exhausted")
        print(f"ARM seed={args.seed} {arm}", flush=True)
        detector = restore_snapshot(detector_config, v1 / "initial")
        target = output / arm
        record = intervene(
            detector,
            selected,
            arm=arm,
            output=target,
            replacement_replay=replacement if arm == "E" else None,
        )
        if arm == "C":
            expected = json.loads((v1 / "proposed/final/state.json").read_text())
            assert record["final_fingerprint"] == expected["fingerprint"], "C state differs from V1"
        if arm == "D":
            for key in ["contexts", "targets"]:
                np.testing.assert_array_equal(
                    np.load(target / "training_arrays.npz")[key],
                    np.load(output / "C/training_arrays.npz")[key],
                )
            assert record["final_weights_hash"] == records["C"]["first_epoch_weights_hash"]
        pool = pd.read_parquet(target / "pool.parquet")
        record["pool_anomalies_offline"] = int(metadata.loc[pool.event_uid, "anomaly_label"].sum())
        record["incoming_anomalies_offline"] = int(
            metadata.loc[
                pd.read_parquet(target / "incoming.parquet").event_uid, "anomaly_label"
            ].sum()
        )
        for phase, bounds in [
            ("future", config["future_windows"]),
            ("old_probe", config["old_probe_windows"]),
        ]:
            predictions = []
            for window_id in range(bounds[0], bounds[1] + 1):
                window = events[events.window_id == window_id]
                features = window.drop(columns=["anomaly_label", "split"])
                scores = detector.score(features)
                predicted = detector.predict(features)
                audit = window[["event_uid", "window_id", "template_id", "anomaly_label"]].copy()
                audit["prediction"] = predicted
                audit["anomaly_score"] = scores
                audit["initial_oov"] = ~audit.template_id.isin(initial_known)
                audit["current_oov"] = ~audit.template_id.isin(detector.template_to_index)
                predictions.append(audit)
            combined = pd.concat(predictions, ignore_index=True)
            if phase == "future" and arm in {"A", "C"}:
                method = "static" if arm == "A" else "proposed"
                old = pd.read_parquet(v1 / method / "predictions.parquet").set_index("event_uid")
                expected = old.loc[combined.event_uid]
                np.testing.assert_array_equal(combined.prediction, expected.prediction)
                np.testing.assert_allclose(
                    combined.anomaly_score, expected.anomaly_score, rtol=0, atol=0
                )
                record["source_predictions_exact"] = True
            write_table(combined, target / f"{phase}_predictions.parquet")
            for row in group_metrics(combined):
                rows.append({"seed": args.seed, "arm": arm, "phase": phase, **row})
        restored = restore_snapshot(detector_config, target / "checkpoint")
        assert state_fingerprint(restored)[0] == record["final_fingerprint"]
        assert state_fingerprint(detector)[0] == record["final_fingerprint"]
        if arm == "B" and record["added_templates"] == 0:
            for phase in ["future", "old_probe"]:
                pd.testing.assert_frame_equal(
                    pd.read_parquet(target / f"{phase}_predictions.parquet"),
                    pd.read_parquet(output / "A" / f"{phase}_predictions.parquet"),
                )
        record["checkpoint_restore_verified"] = True
        write_json(record, target / "intervention.json")
        records[arm] = record
        write_table(pd.DataFrame(rows), output / "metrics.csv")
        print(
            f"DONE seed={args.seed} arm={arm} steps={record['steps']} "
            f"vocab_added={record['added_templates']}",
            flush=True,
        )
        del detector, restored, combined, predictions, pool
        gc.collect()
    assert {str(p.relative_to(ROOT)): sha256_file(p) for p in seal_paths} == sealed
    manifest.update(
        status="complete",
        runtime_seconds=perf_counter() - started,
        arms=list(records),
        c_reproduces_v1=True,
        d_matches_c_epoch1=True,
    )
    write_json(manifest, output / "worker_manifest.json")


if __name__ == "__main__":
    main()
