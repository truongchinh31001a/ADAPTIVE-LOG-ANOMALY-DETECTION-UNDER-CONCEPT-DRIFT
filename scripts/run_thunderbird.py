"""Run one paired seed of the frozen natural Thunderbird pilot."""

from __future__ import annotations

import argparse
import copy
import gc
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any

import pandas as pd
import torch

from adaptive_lad.config import load_yaml
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.experiments.diagnostics import state_fingerprint
from adaptive_lad.experiments.external import natural_metrics, window_confusions
from adaptive_lad.experiments.stress import run_audited_experiment
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def save_checkpoint(detector: Any, output: Path) -> str:
    output.mkdir(parents=True, exist_ok=True)
    fingerprint, state = state_fingerprint(detector)
    torch.save({"state_dict": detector.model.state_dict()}, output / "weights.pt")
    write_table(detector._replay, output / "replay.parquet")
    write_json(
        {"fingerprint": fingerprint, "state": state, "provenance": "actual Thunderbird pilot"},
        output / "state.json",
    )
    return fingerprint


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "configs/experiments/thunderbird_pilot_v1.yaml"
    )
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    config = load_yaml(args.config)
    if args.seed not in config["test_seeds"]:
        raise ValueError("Seed outside frozen pilot")
    output = ROOT / config["output"] / f"seed{args.seed}"
    if output.exists():
        raise FileExistsError(f"Preserve existing attempt: {output}")
    output.mkdir(parents=True)
    events_path = ROOT / config["events"]
    detector_config = {**load_yaml(ROOT / config["detector_config"]), "random_seed": args.seed}
    characterization = load_yaml(ROOT / config["characterization_config"])
    policy = load_yaml(ROOT / config["policy_config"])
    sealed_paths = list((ROOT / "src/adaptive_lad").rglob("*.py")) + [
        Path(__file__),
        args.config,
        ROOT / config["protocol"],
        ROOT / "uv.lock",
        ROOT / config["detector_config"],
        ROOT / config["characterization_config"],
        ROOT / config["policy_config"],
    ]
    sealed = {str(p.relative_to(ROOT)): sha256_file(p) for p in sealed_paths}
    manifest = {
        **environment_manifest(),
        "experiment": config,
        "seed": args.seed,
        "events_sha256": sha256_file(events_path),
        "sealed_files": sealed,
        "resolved_configs": {
            "detector": detector_config,
            "characterization": characterization,
            "policy": policy,
        },
        "package_versions": {p: version(p) for p in ["torch", "pandas", "numpy", "drain3"]},
        "status": "running",
    }
    write_json(manifest, output / "worker_manifest.json")
    started = perf_counter()
    events = pd.read_parquet(events_path)
    if set(events.dataset) != {"thunderbird"} or events.event_uid.duplicated().any():
        raise ValueError("Dataset identity/UID mismatch")
    if not events.timestamp.is_monotonic_increasing:
        raise ValueError("Events are not chronological")
    training = events[events.split == config["fit_split"]]
    evaluation_ids = sorted(
        int(w) for w in events.loc[events.split == config["evaluation_split"], "window_id"].unique()
    )
    training_ids = sorted(int(w) for w in training.window_id.unique())
    if training_ids != list(range(len(training_ids))) or max(training_ids) >= min(evaluation_ids):
        raise ValueError("Invalid train/test chronology")
    initial: Any = build_detector(detector_config)
    fit_started = perf_counter()
    print(f"FIT seed={args.seed} train_events={len(training):,}", flush=True)
    initial.fit(training)
    fit_seconds = perf_counter() - fit_started
    initial_fp = save_checkpoint(initial, output / "initial")
    known = set(initial.template_to_index)
    test = events[events.window_id.isin(evaluation_ids)]
    initial_oov = ~test.template_id.astype(str).isin(known)
    write_json(
        {
            "evaluation_events": len(test),
            "initial_oov_events": int(initial_oov.sum()),
            "initial_oov_rate": float(initial_oov.mean()),
            "normal_oov_events": int((initial_oov & (test.anomaly_label == 0)).sum()),
            "alert_oov_events": int((initial_oov & (test.anomaly_label == 1)).sum()),
            "normal_train_templates": len(known),
            "test_templates": int(test.template_id.nunique()),
            "training_summary": initial.training_summary.__dict__,
        },
        output / "coverage.json",
    )
    manifest.update(
        initial_fingerprint=initial_fp,
        fit_seconds=fit_seconds,
        training_window_ids=training_ids,
        evaluation_window_ids=evaluation_ids,
        reserved_validation="unused for fitting/tuning",
    )
    write_json(manifest, output / "worker_manifest.json")
    rows = []
    for method in config["methods"]:
        print(f"RUN seed={args.seed} method={method}", flush=True)
        detector = copy.deepcopy(initial)
        if state_fingerprint(detector)[0] != initial_fp:
            raise AssertionError("Unpaired initial detector")
        audited = run_audited_experiment(
            events,
            {"scenario_id": "THUNDERBIRD_NATURAL", "episodes": []},
            method=method,
            warmup_windows=len(training_ids),
            detector_config=detector_config,
            characterization_config=characterization,
            policy_config=policy,
            evaluation_window_ids=evaluation_ids,
            prefitted_detector=detector,
        )
        result = audited.result
        metrics = natural_metrics(result.predictions, result.adaptation_events, result.metrics)
        metrics.update(
            seed=args.seed,
            method=method,
            initial_fingerprint=initial_fp,
            execution_seconds_including_audit=audited.execution_seconds_including_audit,
        )
        destination = output / method
        write_table(result.predictions, destination / "predictions.parquet")
        write_table(result.drift_features, destination / "drift_features.parquet")
        write_table(result.adaptation_events, destination / "adaptation_events.parquet")
        write_table(audited.candidates, destination / "candidates_offline.parquet")
        write_table(window_confusions(result.predictions), destination / "window_metrics.csv")
        metrics["final_fingerprint"] = save_checkpoint(detector, destination / "final")
        write_json(metrics, destination / "metrics.json")
        rows.append(metrics)
        write_table(pd.DataFrame(rows), output / "results.csv")
        print(
            f"DONE seed={args.seed} method={method} F1={metrics['f1']:.6f} "
            f"updates={metrics['successful_update_count']} "
            f"seconds={audited.execution_seconds_including_audit:.1f}",
            flush=True,
        )
        del detector, audited, result
        gc.collect()
    if state_fingerprint(initial)[0] != initial_fp:
        raise AssertionError("Initial detector mutated")
    if {str(p.relative_to(ROOT)): sha256_file(p) for p in sealed_paths} != sealed:
        raise AssertionError("Frozen execution source changed during pilot")
    manifest.update(status="complete", total_seconds=perf_counter() - started)
    write_json(manifest, output / "worker_manifest.json")


if __name__ == "__main__":
    main()
