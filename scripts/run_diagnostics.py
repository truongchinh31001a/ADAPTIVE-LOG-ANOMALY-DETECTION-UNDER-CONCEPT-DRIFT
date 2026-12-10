"""Replay frozen methods with update lineage and post-hoc checkpoint probes."""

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

import numpy as np
import pandas as pd
from run_ablation import assert_metrics, restore_checkpoint, sha

from adaptive_lad.config import ScenarioConfig, load_yaml
from adaptive_lad.drift.generator import generate_scenario, stationary_reference_window_ids
from adaptive_lad.experiments.diagnostics import (
    UpdateObserver,
    checkpoint_probe,
    restore_snapshot,
    state_fingerprint,
)
from adaptive_lad.experiments.stress import run_audited_experiment
from adaptive_lad.io import environment_manifest, write_json, write_table
from adaptive_lad.policies.ablations import AblationSpec, select_for_ablation

ROOT = Path(__file__).resolve().parents[1]


def existing_reference(config, phase, seed, case):
    if case in {"S7", "S8"}:
        return (
            ROOT
            / config["stress_source"]
            / phase
            / f"seed{seed}"
            / "runs"
            / f"BGL_TEST_{case}_seed{seed}_proposed"
        )
    return (
        ROOT
        / config["ablation_source"]
        / phase
        / f"seed{seed}"
        / "runs"
        / f"BGL_{'TEST' if phase == 'test' else 'VAL'}_{case}_seed{seed}_mag0.25_A0"
    )


def compare_reference(result, folder):
    expected = json.loads((folder / "metrics.json").read_text())
    assert_metrics(result.metrics, expected)
    for name, actual in [
        ("predictions", result.predictions),
        ("drift_features", result.drift_features),
        ("adaptation_events", result.adaptation_events),
    ]:
        reference = pd.read_parquet(folder / f"{name}.parquet")
        columns = [c for c in reference if c != "variant"]
        pd.testing.assert_frame_equal(actual[columns], reference[columns], check_exact=True)


def run_probes(run_dir, generated, result, records, detector_config, late):
    anchors = 0
    for record in records:
        update_folder = run_dir / "updates" / record["folder"]
        for side in ["before", "after"]:
            detector = restore_snapshot(detector_config, update_folder / side)
            frames = []
            for role, window_id in [
                ("at_update", record["window_id"]),
                ("next", record["window_id"] + 1),
                ("late", late),
            ]:
                window = generated.events[generated.events.window_id == window_id]
                probe = checkpoint_probe(detector, window)
                probe["snapshot_side"] = side
                probe["update_window"] = record["window_id"]
                probe["probe_role"] = role
                if (side == "before" and role == "at_update") or (
                    side == "after" and role == "next"
                ):
                    online = result.predictions[result.predictions.window_id == window_id]
                    first = probe.set_index("event_uid").sort_index()
                    second = online.set_index("event_uid").sort_index()
                    np.testing.assert_array_equal(first.prediction, second.prediction)
                    np.testing.assert_array_equal(first.anomaly_score, second.anomaly_score)
                    anchors += 1
                frames.append(probe)
            write_table(
                pd.concat(frames, ignore_index=True), update_folder / f"probes_{side}.parquet"
            )
    return anchors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "configs/experiments/diagnostics_v1.yaml"
    )
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--phase", choices=["validation", "test"], required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = load_yaml(args.config)
    frozen = load_yaml(ROOT / config["frozen_experiment"])
    allowed = config["test_seeds"] if args.phase == "test" else [config["validation_seed"]]
    if args.seed not in allowed or os.environ.get("PYTHONHASHSEED") != "0":
        raise ValueError("Seed/hash seed not in diagnostic protocol")
    output = args.session.resolve() / args.phase / f"seed{args.seed}"
    output.mkdir(parents=True, exist_ok=True)
    if (output / "worker_manifest.json").exists() and not args.resume:
        raise FileExistsError("Existing worker requires matching-input resume")
    sealed = {
        p.relative_to(ROOT).as_posix(): sha(p)
        for directory in ["src", "configs"]
        for p in (ROOT / directory).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    for p in [
        Path(__file__),
        ROOT / "scripts/run_ablation.py",
        ROOT / config["protocol"],
        ROOT / "uv.lock",
    ]:
        sealed[p.relative_to(ROOT).as_posix()] = sha(p)
    if args.resume and (output / "worker_manifest.json").exists():
        if json.loads((output / "worker_manifest.json").read_text())["sealed_files"] != sealed:
            raise ValueError("Cannot resume after sealed input changes")
    registry = json.loads((ROOT / config["checkpoint_registry"]).read_text())
    checkpoint = registry["checkpoints"][f"{args.phase}/seed{args.seed}"]
    for name, expected in checkpoint["files"].items():
        source = ROOT / checkpoint["source"] / name
        if sha(source) != expected:
            raise ValueError("Checkpoint source differs from pinned E-verified bytes")
        target = output / (
            "source_worker_manifest.json" if name == "worker_manifest.json" else name
        )
        if not target.exists():
            shutil.copy2(source, target)
        if sha(target) != expected:
            raise ValueError("Checkpoint copy differs")
    started = perf_counter()
    detector_config = {**load_yaml(ROOT / frozen["detector_config"]), "random_seed": args.seed}
    initial = restore_checkpoint(detector_config, output)
    initial_fp, _ = state_fingerprint(initial)
    if initial_fp != checkpoint["fingerprint"]:
        raise ValueError("Restored fingerprint differs")
    write_json(
        {
            **environment_manifest(),
            "phase": args.phase,
            "seed": args.seed,
            "sealed_files": sealed,
            "checkpoint_source": checkpoint,
            "initial_fingerprint": initial_fp,
            "detector_config": detector_config,
        },
        output / "worker_manifest.json",
    )
    print(f"INITIAL {args.phase} seed={args.seed} fingerprint={initial_fp}", flush=True)
    path = ROOT / config["input_events"]
    if sha(path) != config["input_sha256"]:
        raise ValueError("Frozen BGL differs")
    events = pd.read_parquet(path)
    phase_end = int(events.loc[events.split == frozen[f"{args.phase}_split"], "window_id"].max())
    phase_events = events[events.window_id <= phase_end].copy()
    del events
    original = [
        ScenarioConfig.from_yaml(p)
        for p in sorted((ROOT / frozen[f"{args.phase}_scenarios"]).glob("*.yaml"))
    ]
    cases = {c.scenario_id.rsplit("_", 1)[-1]: c for c in original}
    if args.phase == "test" and args.seed in config["stress_seeds"]:
        cases.update(
            {
                c.scenario_id.rsplit("_", 1)[-1]: c
                for c in [
                    ScenarioConfig.from_yaml(p)
                    for p in sorted((ROOT / "configs/scenarios/bgl_stress_v1/test").glob("*.yaml"))
                ]
            }
        )
    selected_cases = list(
        config["test_cases"] if args.phase == "test" else config["validation_cases"]
    )
    if args.phase == "test" and args.seed in config["stress_seeds"]:
        selected_cases += config["stress_cases"]
    start = frozen[f"{args.phase}_warmup_windows"]
    evaluation_ids = list(range(start, cases["S6"].evaluation_end_window + 1))
    reference_ids = stationary_reference_window_ids(phase_events, cases["S6"])
    stationary = generate_scenario(phase_events, replace(cases["S6"], random_seed=args.seed)).events
    heldout_templates = {
        t for c in original if c.drift_type == "emergence" for t in c.affected_templates
    }
    pool = phase_events[phase_events.template_id.isin(heldout_templates)].copy()
    pool["event_uid"] = "pool-" + pool.event_uid.astype(str)
    pool["heldout_only"] = True
    stationary["heldout_only"] = False
    backbone = pd.concat([stationary, pool], ignore_index=True)
    del phase_events, stationary, pool
    gc.collect()
    characterization = load_yaml(ROOT / frozen["characterization_config"])
    policy = load_yaml(ROOT / frozen["policy_config"])
    primary = pd.read_csv(ROOT / "artifacts/bgl/test_primary_fixed/results_raw.csv")
    rows = []
    for case in selected_cases:
        scenario = replace(cases[case], random_seed=args.seed)
        scenario_dir = output / "scenarios" / scenario.scenario_id
        if args.resume and (scenario_dir / "completion.json").exists():
            done = json.loads((scenario_dir / "completion.json").read_text())
            for name, expected in done["output_hashes"].items():
                if sha(output / name) != expected:
                    raise ValueError("Completed artifacts differ")
            rows.extend(done["result_rows"])
            continue
        print(f"SCENARIO {args.phase} {case} seed={args.seed}", flush=True)
        generation_started = perf_counter()
        generated = generate_scenario(backbone, scenario)
        generation_seconds = perf_counter() - generation_started
        methods = ["static", "proposed"] if case in {"S3", "S4"} else ["proposed"]
        reference = existing_reference(config, args.phase, args.seed, case)
        if reference.exists():
            expected_truth = json.loads((reference / "ground_truth.json").read_text())
            if generated.ground_truth["stream_sha256"] != expected_truth["stream_sha256"]:
                raise ValueError("Diagnostic stream differs from source")
        outputs, scenario_rows = [], []
        for method in methods:
            run_dir = output / "runs" / f"{scenario.scenario_id}_seed{args.seed}_{method}"
            run_dir.mkdir(parents=True, exist_ok=True)
            detector = copy.deepcopy(initial)
            meta = generated.events.loc[
                (generated.events.window_id.isin(evaluation_ids))
                | generated.events.event_uid.isin(initial._replay.event_uid),
                ["event_uid", "window_id", "anomaly_label"],
            ]
            observer = UpdateObserver(detector, meta, run_dir / "updates")
            run_started = perf_counter()
            with observer.observe():
                audited = run_audited_experiment(
                    generated.events,
                    generated.ground_truth,
                    method=method,
                    warmup_windows=start,
                    detector_config=detector_config,
                    characterization_config=characterization,
                    policy_config=policy,
                    evaluation_window_ids=evaluation_ids,
                    prefitted_detector=detector,
                    characterization_reference_window_ids=reference_ids,
                )
            execution_seconds = perf_counter() - run_started
            result = audited.result
            reference_kind = "smoke_original_runner_regression"
            if method == "proposed" and reference.exists():
                compare_reference(result, reference)
                reference_kind = "full_existing_telemetry"
                source_actions = pd.read_parquet(reference / "adaptation_events.parquet")
                expected_updates = int(
                    (source_actions.decision & source_actions.adaptation_selected_count.gt(0)).sum()
                )
                if len(observer.records) != expected_updates:
                    raise ValueError("Observed update count differs from source")
            if args.phase == "test" and method == "static":
                expected = primary[
                    (primary.scenario_id == scenario.scenario_id)
                    & (primary.seed == args.seed)
                    & (primary.method == method)
                ].iloc[0]
                assert_metrics(result.metrics, expected)
                reference_kind = "primary_metrics_only"
            if state_fingerprint(initial)[0] != initial_fp:
                raise AssertionError("Initial detector was mutated by a replay")
            write_json(result.metrics, run_dir / "metrics.json")
            write_json(generated.ground_truth, run_dir / "ground_truth.json")
            write_json(
                dict(
                    case=case,
                    method=method,
                    seed=args.seed,
                    phase=args.phase,
                    scenario=scenario.to_dict(),
                    initial_fingerprint=initial_fp,
                    initial_vocabulary=dict(initial.template_to_index),
                    detector_config=detector_config,
                    policy_config=policy,
                    characterization_config=characterization,
                    reference_kind=reference_kind,
                    reference=reference.relative_to(ROOT).as_posix()
                    if reference.exists()
                    else None,
                ),
                run_dir / "run_manifest.json",
            )
            for frame, name in [
                (result.predictions, "predictions"),
                (result.drift_features, "drift_features"),
                (result.adaptation_events, "adaptation_events"),
                (audited.candidates, "candidate_audit"),
            ]:
                write_table(frame, run_dir / f"{name}.parquet")
            late = (
                config["probe_late_window"]
                if args.phase == "test"
                else config["validation_probe_late_window"]
            )
            anchors = run_probes(
                run_dir, generated, result, observer.records, detector_config, late
            )
            write_json(
                dict(updates=observer.records, probe_anchor_checks=anchors),
                run_dir / "update_audit.json",
            )
            if case in {"S3", "S4"} and method == "proposed" and args.phase == "test":
                first_window = int(
                    result.adaptation_events.loc[
                        result.adaptation_events.decision, "window_id"
                    ].min()
                )
                buffered = audited.candidates[audited.candidates.decision_window_id == first_window]
                selection = select_for_ablation(
                    buffered.drop(
                        columns=["selected", "anomaly_label_offline", "decision_window_id"]
                    ),
                    policy,
                    AblationSpec.from_mapping(
                        load_yaml(ROOT / "configs/policy/ablation_v1/a5_no_recurrence.yaml")
                    ),
                )
                a5_dir = Path(str(reference).removesuffix("A0") + "A5")
                old_actions = pd.read_parquet(a5_dir / "adaptation_events.parquet")
                old_first = old_actions[old_actions.window_id == first_window].iloc[0]
                if selection.selected_count != old_first.adaptation_selected_count:
                    raise ValueError("First common A5 selection count differs")
                frame = buffered.copy()
                frame["a5_selected"] = frame.event_uid.isin(selection.events.event_uid)
                write_table(frame, run_dir / "first_action_a5_selection.parquet")
            row = dict(
                case=case,
                seed=args.seed,
                method=method,
                phase=args.phase,
                **result.metrics,
                reference_kind=reference_kind,
                successful_updates=len(observer.records),
                probe_anchor_checks=anchors,
                selected_events=int(result.adaptation_events.adaptation_selected_count.sum()),
                selected_true_anomalies_offline=int(
                    result.adaptation_events.selected_true_anomalies_offline.sum()
                ),
                generation_seconds_shared=generation_seconds,
                execution_seconds_with_observer=execution_seconds,
                initial_fingerprint=initial_fp,
                stream_sha256=generated.ground_truth["stream_sha256"],
                source_run=run_dir.relative_to(ROOT).as_posix(),
            )
            rows.append(row)
            scenario_rows.append(row)
            outputs.extend(p for p in run_dir.rglob("*") if p.is_file())
            print(
                f"DONE {args.phase} {case} seed={args.seed} method={method} "
                f"updates={len(observer.records)} anchors={anchors}",
                flush=True,
            )
            del audited, result, detector, observer, meta
            gc.collect()
        write_json(
            dict(
                result_rows=scenario_rows,
                output_hashes={p.relative_to(output).as_posix(): sha(p) for p in outputs},
            ),
            scenario_dir / "completion.json",
        )
        write_table(pd.DataFrame(rows), output / "results_raw.csv")
        del generated
        gc.collect()
    write_json(
        dict(
            runs=len(rows), phase=args.phase, seed=args.seed, wall_seconds=perf_counter() - started
        ),
        output / "completion.json",
    )
    print(f"COMPLETE {args.phase} seed={args.seed} runs={len(rows)}", flush=True)


if __name__ == "__main__":
    main()
