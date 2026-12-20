"""Execute one paired seed of the frozen BGL request-budget extension."""

from __future__ import annotations

import argparse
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
from adaptive_lad.experiments.diagnostics import restore_snapshot, state_fingerprint
from adaptive_lad.experiments.update_budget import ARMS, run_budget_group
from adaptive_lad.io import environment_manifest, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--phase", choices=["validation", "test"], required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    session = args.session.resolve()
    seal = json.loads((session / "freeze.json").read_text(encoding="utf-8"))
    config = load_yaml(ROOT / "configs/experiments/update_budget_v1.yaml")
    frozen = load_yaml(ROOT / config["frozen_experiment"])
    if os.environ.get("PYTHONHASHSEED") != config["python_hash_seed"]:
        raise ValueError("PYTHONHASHSEED must equal frozen value")
    for rel, expected in seal["sealed_files"].items():
        if sha(ROOT / rel) != expected:
            raise ValueError(f"Sealed input changed: {rel}")
    allowed = config["test_seeds"] if args.phase == "test" else [config["validation_seed"]]
    if args.seed not in allowed or list(ARMS) != config["arms"]:
        raise ValueError("Unregistered seed or arm list")
    if args.phase == "test":
        gate = json.loads((session / "validation_gate.json").read_text())
        if not gate["passed"]:
            raise ValueError("Validation smoke gate not passed")
    checkpoint = json.loads((ROOT / config["checkpoint_registry"]).read_text())["checkpoints"][
        f"{args.phase}/seed{args.seed}"
    ]
    output = session / args.phase / f"seed{args.seed}"
    output.mkdir(parents=True, exist_ok=True)
    if (output / "worker_manifest.json").exists() and not args.resume:
        raise FileExistsError("Existing worker requires verified resume")
    source = ROOT / checkpoint["source"]
    for name, expected in checkpoint["files"].items():
        if sha(source / name) != expected:
            raise ValueError("Pinned checkpoint changed")
        target = output / (
            "source_worker_manifest.json" if name == "worker_manifest.json" else name
        )
        if not target.exists():
            shutil.copy2(source / name, target)
        if sha(target) != expected:
            raise ValueError("Checkpoint copy differs")
    detector_cfg = {**load_yaml(ROOT / frozen["detector_config"]), "random_seed": args.seed}
    initial = restore_checkpoint(detector_cfg, output)
    initial_fp = fingerprint(initial)[0]
    if initial_fp != checkpoint["fingerprint"]:
        raise ValueError("Restored initial state differs")
    if (output / "worker_manifest.json").exists():
        previous = json.loads((output / "worker_manifest.json").read_text())
        if previous["freeze_sha256"] != sha(session / "freeze.json"):
            raise ValueError("Resume freeze differs")
    write_json(
        dict(
            **environment_manifest(),
            phase=args.phase,
            seed=args.seed,
            freeze_sha256=sha(session / "freeze.json"),
            initial_fingerprint=initial_fp,
            checkpoint_source=checkpoint,
            detector_config=detector_cfg,
            fits=0,
            provenance=(
                "New execution using reconstructed D2-04 initial state; "
                "not historical primary identity"
            ),
        ),
        output / "worker_manifest.json",
    )
    print(f"INITIAL {args.phase} seed={args.seed} {initial_fp}", flush=True)
    if sha(ROOT / config["input_events"]) != config["input_sha256"]:
        raise ValueError("BGL data changed")
    events = pd.read_parquet(ROOT / config["input_events"])
    split_end = int(events.loc[events.split == frozen[f"{args.phase}_split"], "window_id"].max())
    phase_events = events[events.window_id <= split_end].copy()
    del events
    scenarios = [
        ScenarioConfig.from_yaml(p)
        for p in sorted((ROOT / frozen[f"{args.phase}_scenarios"]).glob("*.yaml"))
    ]
    by_id = {s.scenario_id.rsplit("_", 1)[-1]: s for s in scenarios}
    start = int(frozen[f"{args.phase}_warmup_windows"])
    ids = list(range(start, int(by_id["S6"].evaluation_end_window) + 1))
    reference_ids = stationary_reference_window_ids(phase_events, by_id["S6"])
    stationary = generate_scenario(phase_events, replace(by_id["S6"], random_seed=args.seed)).events
    heldout = {t for s in scenarios if s.drift_type == "emergence" for t in s.affected_templates}
    pool = phase_events[phase_events.template_id.isin(heldout)].copy()
    pool["event_uid"] = "pool-" + pool.event_uid.astype(str)
    pool["heldout_only"] = True
    stationary["heldout_only"] = False
    backbone = pd.concat([stationary, pool], ignore_index=True)
    del phase_events, stationary, pool
    gc.collect()
    char = load_yaml(ROOT / frozen["characterization_config"])
    policy = load_yaml(ROOT / frozen["policy_config"])
    primary = pd.read_csv(ROOT / "reports/tables/per_seed_results.csv")
    cases = config["test_cases"] if args.phase == "test" else config["validation_cases"]
    all_rows = []
    for case in cases:
        scenario = replace(
            by_id[case], random_seed=args.seed, drift_magnitude=0.0 if case == "S6" else 0.25
        )
        folder = output / "scenarios" / case
        if (folder / "completion.json").exists() and args.resume:
            done = json.loads((folder / "completion.json").read_text())
            for rel, expected in done["output_hashes"].items():
                if sha(output / rel) != expected:
                    raise ValueError("Completed output changed")
            all_rows.extend(done["result_rows"])
            continue
        if folder.exists() and any(folder.iterdir()):
            raise FileExistsError(
                f"Incomplete scenario retained, use a separate retry folder: {folder}"
            )
        print(f"SCENARIO {args.phase} seed={args.seed} {case}", flush=True)
        generation_start = perf_counter()
        generated = generate_scenario(backbone, scenario)
        generation_seconds = perf_counter() - generation_start
        if args.phase == "test":
            prior = primary[
                (primary.scenario_id == scenario.scenario_id) & (primary.seed == args.seed)
            ]
            if set(prior.stream_sha256) != {generated.ground_truth["stream_sha256"]}:
                raise ValueError("Stream differs from primary")
        results, ledger, runtime, updates = run_budget_group(
            generated.events,
            generated.ground_truth,
            warmup_windows=start,
            evaluation_window_ids=ids,
            characterization_reference_window_ids=reference_ids,
            initial_detector=initial,
            characterization_config=char,
            policy_config=policy,
            audit_dir=folder / "updates",
        )
        write_table(ledger, folder / "execution_ledger.parquet")
        write_json(generated.ground_truth, folder / "ground_truth.json")
        write_json(runtime, folder / "runtime.json")
        restored_operations = []
        for update in updates:
            snapshot = next(Path(update["snapshot_root"]).glob("update_*/after"))
            restored = restore_snapshot(detector_cfg, snapshot)
            if state_fingerprint(restored)[0] != update["after_fingerprint"]:
                raise ValueError("New final snapshot restore differs")
            restored_operations.append(update["operation_id"])
        scenario_rows = []
        for arm, result in results.items():
            fidelity = None
            if arm in {"static_B0", "proposed_cap_B1"}:
                old_method = "static" if arm == "static_B0" else "proposed"
                if args.phase == "test":
                    expected = prior[prior.method == old_method].iloc[0]
                else:
                    if arm == "proposed_cap_B1":
                        historical = ROOT / config["validation_reference_metrics"][case]
                        expected = json.loads(historical.read_text())
                    else:
                        expected = None
                if expected is not None:
                    assert_metrics(result.metrics, expected)
                    fidelity = True
            target = folder / arm
            write_table(result.predictions, target / "predictions.parquet")
            write_table(result.drift_features, target / "drift_features.parquet")
            write_table(result.adaptation_events, target / "adaptation_events.parquet")
            write_json(result.metrics, target / "metrics.json")
            selected_updates = [u for u in updates if arm in u["members"]]
            decisions = result.adaptation_events
            if len(selected_updates) != int(decisions.successful_update.sum()):
                raise ValueError("Logical successful update accounting differs")
            predictions = result.predictions
            y = predictions.anomaly_label.astype(int)
            p = predictions.prediction.astype(int)
            tp = int(((y == 1) & (p == 1)).sum())
            fp = int(((y == 0) & (p == 1)).sum())
            fn = int(((y == 1) & (p == 0)).sum())
            tn = int(((y == 0) & (p == 0)).sum())
            if abs(2 * tp / (2 * tp + fp + fn) - result.metrics["f1"]) > 1e-12:
                raise ValueError("Confusion recount differs")
            row = dict(
                phase=args.phase,
                case=case,
                scenario_id=scenario.scenario_id,
                seed=args.seed,
                arm=arm,
                **result.metrics,
                tp=tp,
                fp=fp,
                fn=fn,
                tn=tn,
                normal_fpr=fp / (fp + tn),
                recall=tp / (tp + fn),
                successful_updates=len(selected_updates),
                skipped_updates=int((decisions.action == "skipped_empty_update").sum()),
                optimizer_steps=sum(u["optimizer_steps_actual"] for u in selected_updates),
                training_targets=sum(u["training_targets"] for u in selected_updates),
                target_exposures=sum(u["target_exposures_with_epochs"] for u in selected_updates),
                selected_events=int(decisions.adaptation_selected_count.sum()),
                selected_anomalies=int(decisions.selected_true_anomalies_offline.sum()),
                initial_fingerprint=initial_fp,
                final_fingerprint=selected_updates[-1]["after_fingerprint"]
                if selected_updates
                else initial_fp,
                stream_sha256=generated.ground_truth["stream_sha256"],
                primary_fidelity=fidelity,
                source_run=target.relative_to(ROOT).as_posix(),
                generation_seconds_shared=generation_seconds,
            )
            write_json(
                dict(
                    row=row,
                    scenario=scenario.to_dict(),
                    initial_checkpoint_source=checkpoint,
                    detector_config=detector_cfg,
                    policy_config=policy,
                    characterization_config=char,
                    final_snapshot=selected_updates[-1]["snapshot_root"]
                    if selected_updates
                    else None,
                    runtime_is_group_shared=True,
                ),
                target / "run_manifest.json",
            )
            scenario_rows.append(row)
            print(
                f"DONE {args.phase} seed={args.seed} {case} {arm} "
                f"f1={row['f1']:.6f} requests={row['adaptation_count']} "
                f"steps={row['optimizer_steps']}",
                flush=True,
            )
        hashes = {
            p.relative_to(output).as_posix(): sha(p) for p in folder.rglob("*") if p.is_file()
        }
        write_json(
            dict(
                result_rows=scenario_rows,
                output_hashes=hashes,
                restored_update_operations=restored_operations,
                runtime=runtime,
            ),
            folder / "completion.json",
        )
        all_rows.extend(scenario_rows)
        write_table(pd.DataFrame(all_rows), output / "results_raw.csv")
        del generated, results
        gc.collect()
    write_json(
        dict(
            phase=args.phase,
            seed=args.seed,
            logical_runs=len(all_rows),
            fits=0,
            completed=True,
            results_sha256=sha(output / "results_raw.csv"),
        ),
        output / "completion.json",
    )


if __name__ == "__main__":
    main()
