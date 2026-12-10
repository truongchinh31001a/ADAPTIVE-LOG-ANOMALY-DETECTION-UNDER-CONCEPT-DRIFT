"""Execute one paired seed of the post-primary ablation protocol."""

from __future__ import annotations

import argparse
import copy
import gc
import hashlib
import json
import os
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
import torch

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.detectors.deep_log import DeepLogTrainingSummary, _NextTemplateLSTM
from adaptive_lad.detectors.factory import build_detector
from adaptive_lad.drift.generator import generate_scenario, stationary_reference_window_ids
from adaptive_lad.experiments.ablation import run_ablation_group
from adaptive_lad.experiments.runner import run_experiment
from adaptive_lad.io import environment_manifest, frame_sha256, write_json, write_table
from adaptive_lad.policies.ablations import AblationSpec

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint(detector: Any) -> tuple[str, dict[str, Any]]:
    digest = hashlib.sha256()
    for name, tensor in sorted(detector.model.state_dict().items()):
        value = tensor.detach().cpu().contiguous()
        digest.update(json.dumps([name, str(value.dtype), list(value.shape)]).encode())
        digest.update(value.numpy().tobytes())
    state = {
        "vocabulary": detector.template_to_index,
        "score_scale": detector.score_scale,
        "model_version": detector._model_version,
        "random_seed": detector.random_seed,
        "replay_sha256": frame_sha256(detector._replay),
        "training_summary": asdict(detector.training_summary),
    }
    digest.update(json.dumps(state, sort_keys=True).encode())
    return digest.hexdigest(), state


def assert_metrics(actual: dict[str, Any], expected: Any) -> None:
    for name, value in actual.items():
        other = expected[name]
        if (value is None or pd.isna(value)) and (other is None or pd.isna(other)):
            continue
        if value is None or other is None or not np.isclose(value, other, rtol=0, atol=1e-12):
            raise AssertionError(f"A0/reference differs for {name}: {value} != {other}")


def save_checkpoint(detector: Any, folder: Path, fp: str, state: dict[str, Any]) -> None:
    torch.save({"state_dict": detector.model.state_dict()}, folder / "initial_checkpoint.pt")
    detector._replay.to_parquet(folder / "initial_replay.parquet", index=False)
    write_json(
        {
            "fingerprint": fp,
            "state": state,
            "provenance": "reconstructed D2-04, not historical weights",
        },
        folder / "initial_state.json",
    )


def restore_checkpoint(config: dict[str, Any], folder: Path) -> Any:
    metadata = json.loads((folder / "initial_state.json").read_text())
    state = metadata["state"]
    detector: Any = build_detector(config)
    detector.template_to_index = state["vocabulary"]
    detector.score_scale = state["score_scale"]
    detector._model_version = state["model_version"]
    detector.training_summary = DeepLogTrainingSummary(**state["training_summary"])
    detector._replay = pd.read_parquet(folder / "initial_replay.parquet")
    detector.model = _NextTemplateLSTM(
        len(detector.template_to_index) + 2,
        detector.embedding_dim,
        detector.hidden_size,
        detector.num_layers,
    ).to(detector.device)
    checkpoint = torch.load(folder / "initial_checkpoint.pt", weights_only=True, map_location="cpu")
    detector.model.load_state_dict(checkpoint["state_dict"])
    detector._invalidate_cache()
    actual, _ = fingerprint(detector)
    if actual != metadata["fingerprint"]:
        raise ValueError("Restored initial checkpoint differs from its canonical fingerprint")
    return detector


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "configs/experiments/ablation_v1.yaml"
    )
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--phase", choices=["validation", "test"], required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    experiment = load_yaml(args.config)
    frozen = load_yaml(ROOT / experiment["frozen_experiment"])
    specs = [
        AblationSpec.from_mapping(load_yaml(ROOT / path))
        for path in experiment["variants"].values()
    ]
    phase = args.phase
    output = args.session.resolve() / phase / f"seed{args.seed}"
    output.mkdir(parents=True, exist_ok=True)
    if (output / "worker_manifest.json").exists() and not args.resume:
        raise FileExistsError("Use --resume with matching code/config/protocol to resume a seed")
    sealed = {
        p.relative_to(ROOT).as_posix(): sha(p)
        for folder in ["src", "configs"]
        for p in (ROOT / folder).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    for path in [args.config, ROOT / "docs/ablation_protocol.md", Path(__file__), ROOT / "uv.lock"]:
        sealed[path.relative_to(ROOT).as_posix()] = sha(path)
    if args.resume and (output / "worker_manifest.json").exists():
        old = json.loads((output / "worker_manifest.json").read_text())
        if old["sealed_files"] != sealed:
            raise ValueError("Cannot resume after execution code/config/protocol changed")
    events_path = ROOT / experiment["input_events"]
    if sha(events_path) != experiment["input_sha256"]:
        raise ValueError("BGL input differs from frozen bytes")
    started = perf_counter()
    print(f"LOAD {phase} seed={args.seed}", flush=True)
    events = pd.read_parquet(events_path)
    phase_end = int(events.loc[events.split == frozen[f"{phase}_split"], "window_id"].max())
    phase_events = events[events.window_id <= phase_end].copy()
    del events
    gc.collect()
    start = int(frozen[f"{phase}_warmup_windows"])
    all_scenarios = [
        ScenarioConfig.from_yaml(p)
        for p in sorted((ROOT / frozen[f"{phase}_scenarios"]).glob("*.yaml"))
    ]
    allowed = (
        experiment["test_scenarios"]
        if phase == "test"
        else experiment["validation_smoke_scenarios"]
    )
    selected = [c for c in all_scenarios if c.scenario_id.rsplit("_", 1)[-1] in allowed]
    detector_config = {**load_yaml(ROOT / frozen["detector_config"]), "random_seed": args.seed}
    characterization = load_yaml(ROOT / frozen["characterization_config"])
    policy = load_yaml(ROOT / frozen["policy_config"])
    training = phase_events[phase_events.window_id < start]
    fit_started = perf_counter()
    if args.resume and (output / "initial_state.json").exists():
        initial = restore_checkpoint(detector_config, output)
    else:
        initial = build_detector(detector_config)
        initial.fit(training)
    initial_fp, initial_state = fingerprint(initial)
    fit_seconds = perf_counter() - fit_started
    if not (output / "initial_state.json").exists():
        save_checkpoint(initial, output, initial_fp, initial_state)
    write_json(
        {
            **environment_manifest(),
            "phase": phase,
            "seed": args.seed,
            "sealed_files": sealed,
            "initial_fingerprint": initial_fp,
            "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
            "fit_or_restore_seconds": fit_seconds,
            "checkpoint_provenance": "new D2-04 reconstruction; no historical checkpoint reuse",
            "detector_config": detector_config,
            "characterization_config": characterization,
            "policy_config": policy,
            "variant_specs": [asdict(s) for s in specs],
        },
        output / "worker_manifest.json",
    )
    print(f"INITIAL {phase} seed={args.seed} fingerprint={initial_fp}", flush=True)
    no_drift = next(c for c in all_scenarios if c.drift_type == "none")
    stationary = generate_scenario(phase_events, replace(no_drift, random_seed=args.seed)).events
    heldout_templates = {
        t for c in all_scenarios if c.drift_type == "emergence" for t in c.affected_templates
    }
    pool = phase_events[phase_events.template_id.isin(heldout_templates)].copy()
    pool["event_uid"] = "pool-" + pool.event_uid.astype(str)
    pool["heldout_only"] = True
    stationary["heldout_only"] = False
    backbone = pd.concat([stationary, pool], ignore_index=True)
    reference_ids = stationary_reference_window_ids(phase_events, all_scenarios[0])
    evaluation_ids = list(range(start, int(all_scenarios[0].evaluation_end_window) + 1))
    primary = pd.read_csv(ROOT / "artifacts/bgl/test_primary_fixed/results_raw.csv")
    rows = []
    scenario_records = []
    for scenario in selected:
        resolved = replace(
            scenario,
            random_seed=args.seed,
            drift_magnitude=0.0 if scenario.drift_type == "none" else experiment["drift_magnitude"],
        )
        scenario_dir = output / "scenarios" / resolved.scenario_id
        if args.resume and (scenario_dir / "completion.json").exists():
            completed = json.loads((scenario_dir / "completion.json").read_text())
            for path, expected in completed["output_hashes"].items():
                if sha(output / path) != expected:
                    raise ValueError("Completed scenario output changed")
            rows.extend(completed["result_rows"])
            scenario_records.append(completed["runtime"])
            continue
        print(f"SCENARIO {phase} {resolved.scenario_id} seed={args.seed}", flush=True)
        generation_started = perf_counter()
        generated = generate_scenario(backbone, resolved)
        generation_seconds = perf_counter() - generation_started
        results, ledger, runtime = run_ablation_group(
            generated.events,
            generated.ground_truth,
            warmup_windows=start,
            evaluation_window_ids=evaluation_ids,
            characterization_reference_window_ids=reference_ids,
            initial_detector=initial,
            characterization_config=characterization,
            policy_config=policy,
            specs=specs,
        )
        runtime.update(
            scenario_id=resolved.scenario_id, seed=args.seed, generation_seconds=generation_seconds
        )
        if phase == "validation":
            reference = run_experiment(
                generated.events,
                generated.ground_truth,
                method="proposed",
                warmup_windows=start,
                detector_config=detector_config,
                characterization_config=characterization,
                policy_config=policy,
                evaluation_window_ids=evaluation_ids,
                prefitted_detector=copy.deepcopy(initial),
                characterization_reference_window_ids=reference_ids,
            )
            pd.testing.assert_frame_equal(results["A0"].predictions, reference.predictions)
            pd.testing.assert_frame_equal(results["A0"].drift_features, reference.drift_features)
            assert_metrics(results["A0"].metrics, reference.metrics)
            runtime["a0_matches_original_runner"] = True
            del reference
        else:
            historical = primary[
                (primary.scenario_id == resolved.scenario_id)
                & (primary.seed == args.seed)
                & (primary.method == "proposed")
            ].iloc[0]
            assert_metrics(results["A0"].metrics, historical)
            source = (
                f"test_frequency_fixed_seed{args.seed}"
                if resolved.drift_type == "frequency"
                else f"test_primary_seed{args.seed}"
            )
            truth_path = (
                ROOT
                / "artifacts/bgl"
                / source
                / "runs"
                / (
                    f"{resolved.scenario_id}_seed{args.seed}"
                    f"_mag{resolved.drift_magnitude:.2f}_proposed"
                )
                / "ground_truth.json"
            )
            if (
                generated.ground_truth["stream_sha256"]
                != json.loads(truth_path.read_text())["stream_sha256"]
            ):
                raise AssertionError("New ablation stream differs from final primary")
            runtime["a0_matches_primary_metrics_and_stream"] = True
        outputs = []
        scenario_rows = []
        for variant, result in results.items():
            run_id = (
                f"{resolved.scenario_id}_seed{args.seed}"
                f"_mag{resolved.drift_magnitude:.2f}_{variant}"
            )
            run_dir = output / "runs" / run_id
            write_json(result.metrics, run_dir / "metrics.json")
            write_json(generated.ground_truth, run_dir / "ground_truth.json")
            write_json(
                {
                    "scenario": resolved.to_dict(),
                    "variant_spec": asdict(next(s for s in specs if s.variant == variant)),
                    "initial_fingerprint": initial_fp,
                },
                run_dir / "run_manifest.json",
            )
            write_table(result.predictions, run_dir / "predictions.parquet")
            write_table(result.drift_features, run_dir / "drift_features.parquet")
            write_table(result.adaptation_events, run_dir / "adaptation_events.parquet")
            outputs.extend(p for p in run_dir.iterdir() if p.is_file())
            adapted = result.adaptation_events[result.adaptation_events.decision]
            selected_count = int(adapted.adaptation_selected_count.sum())
            anomaly_count = int(adapted.selected_true_anomalies_offline.sum())
            row = {
                "phase": phase,
                "scenario_id": resolved.scenario_id,
                "seed": args.seed,
                "drift_magnitude": resolved.drift_magnitude,
                "variant": variant,
                **result.metrics,
                "successful_updates": int(adapted.successful_update.sum()),
                "skipped_updates": int((adapted.action == "skipped_empty_update").sum()),
                "selected_events": selected_count,
                "selected_true_anomalies_offline": anomaly_count,
                "selected_contamination_rate": anomaly_count / selected_count
                if selected_count
                else None,
                "stream_sha256": generated.ground_truth["stream_sha256"],
                "initial_fingerprint": initial_fp,
                "source_run": run_dir.relative_to(ROOT).as_posix(),
            }
            rows.append(row)
            scenario_rows.append(row)
        write_table(ledger, scenario_dir / "runtime_ledger.parquet")
        write_json(runtime, scenario_dir / "runtime.json")
        outputs += [scenario_dir / "runtime_ledger.parquet", scenario_dir / "runtime.json"]
        write_json(
            {
                "runtime": runtime,
                "result_rows": scenario_rows,
                "output_hashes": {p.relative_to(output).as_posix(): sha(p) for p in outputs},
            },
            scenario_dir / "completion.json",
        )
        scenario_records.append(runtime)
        pd.DataFrame(rows).to_csv(output / "results_raw.csv", index=False)
        print(
            f"DONE {resolved.scenario_id} seed={args.seed}: 6 variants; "
            f"trajectories={runtime['final_model_trajectories']}; "
            f"seconds={runtime['wall_seconds']:.1f}",
            flush=True,
        )
        del results, ledger, generated
        gc.collect()
    write_json(
        {
            "phase": phase,
            "seed": args.seed,
            "logical_runs": len(rows),
            "wall_seconds": perf_counter() - started,
            "fit_or_restore_seconds": fit_seconds,
            "scenarios": scenario_records,
            "initial_fingerprint": initial_fp,
        },
        output / "completion.json",
    )
    print(f"COMPLETE {phase} seed={args.seed} runs={len(rows)}", flush=True)


if __name__ == "__main__":
    main()
