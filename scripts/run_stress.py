"""Run the frozen minimum D2-05 matrix using unchanged V1 policies and runner."""

from __future__ import annotations

import argparse
import copy
import gc
import json
import os
import shutil
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import pandas as pd
from run_ablation import assert_metrics, fingerprint, restore_checkpoint, sha

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.drift.generator import generate_scenario, stationary_reference_window_ids
from adaptive_lad.experiments.stress import run_audited_experiment
from adaptive_lad.io import environment_manifest, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/experiments/stress_v1.yaml")
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--phase", choices=["validation", "test"], required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = load_yaml(args.config)
    frozen = load_yaml(ROOT / config["frozen_experiment"])
    phase = args.phase
    seeds = config["test_seeds"] if phase == "test" else [config["validation_seed"]]
    if args.seed not in seeds or os.environ.get("PYTHONHASHSEED") != config["python_hash_seed"]:
        raise ValueError("Seed/hash seed differs from frozen stress protocol")
    output = args.session.resolve() / phase / f"seed{args.seed}"
    output.mkdir(parents=True, exist_ok=True)
    if (output / "worker_manifest.json").exists() and not args.resume:
        raise FileExistsError("Existing stress worker: resume only with matching inputs")
    sealed = {
        p.relative_to(ROOT).as_posix(): sha(p)
        for directory in ["src", "configs"]
        for p in (ROOT / directory).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    for path in [
        Path(__file__),
        ROOT / "scripts/run_ablation.py",
        ROOT / config["protocol"],
        ROOT / "uv.lock",
    ]:
        sealed[path.relative_to(ROOT).as_posix()] = sha(path)
    if args.resume and (output / "worker_manifest.json").exists():
        old = json.loads((output / "worker_manifest.json").read_text())
        if old["sealed_files"] != sealed:
            raise ValueError("Cannot resume with changed code/config/protocol")
    registry = json.loads((ROOT / config["checkpoint_registry"]).read_text())
    checkpoint = registry["checkpoints"][f"{phase}/seed{args.seed}"]
    source = ROOT / checkpoint["source"]
    for name, expected in checkpoint["files"].items():
        if sha(source / name) != expected:
            raise ValueError(f"D2-04 checkpoint source differs: {name}")
        target = output / (
            "source_worker_manifest.json" if name == "worker_manifest.json" else name
        )
        if not target.exists():
            shutil.copy2(source / name, target)
        if sha(target) != expected:
            raise ValueError("Stress checkpoint copy differs")
    started = perf_counter()
    detector_config = {**load_yaml(ROOT / frozen["detector_config"]), "random_seed": args.seed}
    restore_started = perf_counter()
    initial = restore_checkpoint(detector_config, output)
    initial_fp, _ = fingerprint(initial)
    if initial_fp != checkpoint["fingerprint"]:
        raise ValueError("Initial fingerprint differs from pinned registry")
    restore_seconds = perf_counter() - restore_started
    write_json(
        {
            **environment_manifest(),
            "phase": phase,
            "seed": args.seed,
            "sealed_files": sealed,
            "initial_fingerprint": initial_fp,
            "checkpoint_source": checkpoint,
            "checkpoint_restore_seconds": restore_seconds,
            "detector_config": detector_config,
            "methods": config["methods"],
            "python_hash_seed": os.environ["PYTHONHASHSEED"],
            "execution": "independent original V1 runner per method; audit wrapper only",
        },
        output / "worker_manifest.json",
    )
    print(f"INITIAL {phase} seed={args.seed} fingerprint={initial_fp}", flush=True)
    input_path = ROOT / config["input_events"]
    if sha(input_path) != config["input_sha256"]:
        raise ValueError("Frozen BGL input differs")
    events = pd.read_parquet(input_path)
    phase_end = int(events.loc[events.split == frozen[f"{phase}_split"], "window_id"].max())
    phase_events = events[events.window_id <= phase_end].copy()
    del events
    original = [
        ScenarioConfig.from_yaml(p)
        for p in sorted((ROOT / frozen[f"{phase}_scenarios"]).glob("*.yaml"))
    ]
    by_id = {c.scenario_id.rsplit("_", 1)[-1]: c for c in original}
    by_id.update(
        {
            c.scenario_id.rsplit("_", 1)[-1]: c
            for c in [
                ScenarioConfig.from_yaml(p)
                for p in sorted((ROOT / config["scenario_directories"][phase]).glob("*.yaml"))
            ]
        }
    )
    cases = config["test_cases"] if phase == "test" else config["validation_cases"]
    start = int(frozen[f"{phase}_warmup_windows"])
    evaluation_ids = list(range(start, int(by_id["S6"].evaluation_end_window) + 1))
    reference_ids = stationary_reference_window_ids(phase_events, by_id["S6"])
    backbone_started = perf_counter()
    stationary = generate_scenario(phase_events, replace(by_id["S6"], random_seed=args.seed)).events
    heldout_templates = {
        t for c in original if c.drift_type == "emergence" for t in c.affected_templates
    }
    pool = phase_events[phase_events.template_id.isin(heldout_templates)].copy()
    pool["event_uid"] = "pool-" + pool.event_uid.astype(str)
    pool["heldout_only"] = True
    stationary["heldout_only"] = False
    backbone = pd.concat([stationary, pool], ignore_index=True)
    backbone_seconds = perf_counter() - backbone_started
    del phase_events, stationary, pool
    gc.collect()
    characterization = load_yaml(ROOT / frozen["characterization_config"])
    policy = load_yaml(ROOT / frozen["policy_config"])
    primary = pd.read_csv(ROOT / "artifacts/bgl/test_primary_fixed/results_raw.csv")
    rows = []
    for case in cases:
        scenario = replace(by_id[case], random_seed=args.seed)
        scenario_dir = output / "scenarios" / scenario.scenario_id
        if args.resume and (scenario_dir / "completion.json").exists():
            done = json.loads((scenario_dir / "completion.json").read_text())
            for name, expected in done["output_hashes"].items():
                if sha(output / name) != expected:
                    raise ValueError("Completed scenario outputs changed")
            rows.extend(done["result_rows"])
            continue
        print(f"SCENARIO {phase} {case} seed={args.seed}", flush=True)
        generation_started = perf_counter()
        generated = generate_scenario(backbone, scenario)
        generation_seconds = perf_counter() - generation_started
        if generated.ground_truth["requires_adaptation"] or generated.ground_truth["episodes"]:
            raise ValueError("Stress negative-control target must be fixed independently")
        outputs = []
        scenario_rows = []
        for method in config["methods"]:
            audited = run_audited_experiment(
                generated.events,
                generated.ground_truth,
                method=method,
                warmup_windows=start,
                detector_config=detector_config,
                characterization_config=characterization,
                policy_config=policy,
                evaluation_window_ids=evaluation_ids,
                prefitted_detector=copy.deepcopy(initial),
                characterization_reference_window_ids=reference_ids,
            )
            result = audited.result
            control_match = None
            if phase == "test" and case in {"S5", "S6"}:
                expected = primary[
                    (primary.scenario_id == scenario.scenario_id)
                    & (primary.seed == args.seed)
                    & (primary.method == method)
                ].iloc[0]
                assert_metrics(result.metrics, expected)
                truth_path = (
                    ROOT
                    / f"artifacts/bgl/test_primary_seed{args.seed}/runs"
                    / (
                        f"{scenario.scenario_id}_seed{args.seed}"
                        f"_mag{scenario.drift_magnitude:.2f}_{method}"
                    )
                    / "ground_truth.json"
                )
                if (
                    generated.ground_truth["stream_sha256"]
                    != json.loads(truth_path.read_text())["stream_sha256"]
                ):
                    raise ValueError("S5/S6 control stream differs from primary")
                control_match = True
            run_id = f"{scenario.scenario_id}_seed{args.seed}_{method}"
            run_dir = output / "runs" / run_id
            write_json(result.metrics, run_dir / "metrics.json")
            write_json(generated.ground_truth, run_dir / "ground_truth.json")
            write_json(
                {
                    "scenario": scenario.to_dict(),
                    "method": method,
                    "initial_fingerprint": initial_fp,
                    "detector_config": detector_config,
                    "policy_config": policy,
                    "characterization_config": characterization,
                },
                run_dir / "run_manifest.json",
            )
            for frame, name in [
                (result.predictions, "predictions"),
                (result.drift_features, "drift_features"),
                (result.adaptation_events, "adaptation_events"),
                (audited.candidates, "candidate_audit"),
            ]:
                write_table(frame, run_dir / f"{name}.parquet")
            outputs.extend(p for p in run_dir.iterdir() if p.is_file())
            actions = result.adaptation_events
            selected = int(actions.adaptation_selected_count.sum())
            anomalies = int(actions.selected_true_anomalies_offline.sum())
            row = {
                "phase": phase,
                "scenario_id": scenario.scenario_id,
                "case": case,
                "seed": args.seed,
                "method": method,
                **result.metrics,
                "successful_updates": int(actions.successful_update.sum()),
                "skipped_updates": int((actions.action == "skipped_empty_update").sum()),
                "selected_events": selected,
                "selected_true_anomalies_offline": anomalies,
                "selected_contamination_rate": anomalies / selected if selected else None,
                "execution_seconds_including_audit": audited.execution_seconds_including_audit,
                "generation_seconds_shared": generation_seconds,
                "initial_fingerprint": initial_fp,
                "stream_sha256": generated.ground_truth["stream_sha256"],
                "control_matches_primary": control_match,
                "source_run": run_dir.relative_to(ROOT).as_posix(),
            }
            rows.append(row)
            scenario_rows.append(row)
            print(
                f"DONE {phase} {case} seed={args.seed} method={method} "
                f"seconds={audited.execution_seconds_including_audit:.1f}",
                flush=True,
            )
            del audited, result
            gc.collect()
        write_json(
            {
                "result_rows": scenario_rows,
                "output_hashes": {p.relative_to(output).as_posix(): sha(p) for p in outputs},
            },
            scenario_dir / "completion.json",
        )
        write_table(pd.DataFrame(rows), output / "results_raw.csv")
        del generated
        gc.collect()
    write_json(
        {
            "phase": phase,
            "seed": args.seed,
            "runs": len(rows),
            "wall_seconds": perf_counter() - started,
            "checkpoint_restore_seconds": restore_seconds,
            "backbone_seconds": backbone_seconds,
        },
        output / "completion.json",
    )
    print(f"COMPLETE {phase} seed={args.seed} runs={len(rows)}", flush=True)


if __name__ == "__main__":
    main()
