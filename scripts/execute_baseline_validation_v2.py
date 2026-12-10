"""Freeze and supervise the bounded V2-03 batch, max two CPU workers."""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import psutil

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_validation import candidate_summary, choose_candidate
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def supervise(jobs: list[tuple[str, list[str]]], control: Path, *, smoke: bool) -> list[dict]:
    queue = list(jobs)
    active: list[dict] = []
    completed = []
    maximum_rss = 0
    started = time.monotonic()
    while queue or active:
        while queue and len(active) < 2:
            assert shutil.disk_usage("D:/").free >= 15 * 1024**3
            assert shutil.disk_usage("E:/").free >= 20 * 1024**3
            name, arguments = queue.pop(0)
            log = (control / "logs" / f"{name}.log").open("w", encoding="utf-8")
            process = subprocess.Popen(
                [sys.executable, str(ROOT / "scripts/run_baseline_validation_v2.py"), *arguments],
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            active.append(
                dict(
                    name=name,
                    arguments=arguments,
                    process=process,
                    start=time.monotonic(),
                    log=log,
                    peak_rss=0,
                    started_at=environment_manifest()["created_at_utc"],
                )
            )
            print(f"DISPATCH {name} pid={process.pid}", flush=True)
        rss = 0
        for job in active[:]:
            process = job["process"]
            try:
                size = psutil.Process(process.pid).memory_info().rss
                job["peak_rss"] = max(job["peak_rss"], size)
                rss += size
            except psutil.NoSuchProcess:
                pass
            elapsed = time.monotonic() - job["start"]
            if process.poll() is not None:
                job["log"].close()
                record = {k: v for k, v in job.items() if k not in {"process", "log", "start"}}
                record.update(
                    exit_code=process.returncode,
                    runtime_seconds=elapsed,
                    ended_at=environment_manifest()["created_at_utc"],
                )
                completed.append(record)
                active.remove(job)
                write_json(completed, control / f"{'smoke' if smoke else 'batch'}_jobs.json")
                if process.returncode:
                    for running in active:
                        running["process"].terminate()
                    raise RuntimeError(f"Worker failed; preserve {record['name']} log")
                print(f"COMPLETE {record['name']} {elapsed:.1f}s", flush=True)
            elif elapsed > (600 if smoke else 1800):
                for running in active:
                    running["process"].terminate()
                raise RuntimeError(f"Time budget exceeded {job['name']}")
        maximum_rss = max(maximum_rss, rss)
        if rss > 22 * 1024**3 or time.monotonic() - started > 7200:
            for running in active:
                running["process"].terminate()
            raise RuntimeError("Resource/stage budget exceeded")
        write_json(
            {
                "active": [j["name"] for j in active],
                "queued": len(queue),
                "completed": len(completed),
                "maximum_sampled_aggregate_rss": maximum_rss,
                "sampling_interval_seconds": 2,
                "not_continuous_peak_measurement": True,
            },
            control / "live_status.json",
        )
        if active:
            time.sleep(2)
    return completed


def collect_grid(config: dict) -> pd.DataFrame:
    paths = []
    for dataset in config["datasets"]:
        root = ROOT / config["output"].format(dataset=dataset)
        paths.extend(root.glob("seed*/L[12]0/results.csv"))
    return pd.concat([pd.read_csv(path) for path in paths], ignore_index=True)


def main() -> None:
    config_path = ROOT / "configs/experiments/baseline_validation_v2.yaml"
    config = load_yaml(config_path)
    control = ROOT / config["controls"]
    if control.exists():
        raise FileExistsError(control)
    (control / "logs").mkdir(parents=True)
    sealed_paths = list((ROOT / "src").rglob("*.py")) + [
        config_path,
        ROOT / config["protocol"],
        ROOT / config["detector_config"],
        Path(__file__),
        ROOT / "scripts/run_baseline_validation_v2.py",
        ROOT / "uv.lock",
    ]
    hdfs_path = ROOT / config["hdfs_v1"]["sessions"]
    write_json(
        {
            **environment_manifest(),
            "phase": "before_first_fit_or_score",
            "config": config,
            "sealed_files": {str(p.relative_to(ROOT)): sha256_file(p) for p in sealed_paths},
            "data": {
                config["thunderbird"]["events"]: sha256_file(
                    ROOT / config["thunderbird"]["events"]
                ),
                config["hdfs_v1"]["sessions"]: sha256_file(hdfs_path),
            },
            "holdout_accessed": False,
            "policy_validation_scored": False,
            "planned_full_fits": 12,
            "planned_logical_evaluations": 59,
        },
        control / "freeze.json",
    )
    jobs = []
    for seed in config["seeds"]:
        for length in config["contexts"]:
            for dataset in config["datasets"]:
                arguments = ["--dataset", dataset, "--seed", str(seed), "--context", str(length)]
                jobs.append((f"{dataset}_seed{seed}_L{length}", arguments))
    smoke_jobs = jobs[:2]
    supervise(smoke_jobs, control, smoke=True)
    write_json(
        {"passed": True, "retained_as_actual_grid_runs": True, "jobs": [j[0] for j in smoke_jobs]},
        control / "smoke_verification.json",
    )
    supervise(jobs[2:], control, smoke=False)
    grid = collect_grid(config)
    assert len(grid) == 48
    write_table(grid, control / "grid_results.csv")
    summary = candidate_summary(grid, config["seeds"])
    write_table(summary, control / "grid_summary.csv")
    parents = {}
    for dataset in config["datasets"]:
        part = summary[summary.dataset == dataset]
        selected = choose_candidate(part)
        diagnostic = choose_candidate(part, require_eligible=False)
        parents[dataset] = {
            "eligible_grid_winner": selected,
            "parent": selected or diagnostic,
            "diagnostic_only": selected is None,
        }
    write_json(
        {**environment_manifest(), "rule_frozen_before_grid": True, "parents": parents},
        control / "contrast_parents.json",
    )
    # Same-weight continuous host contrast. HDFS contrasts need only saved evidence.
    parent = parents["thunderbird"]["parent"]
    length, k = (int(x[1:]) for x in parent.split("_"))
    contrasts = [
        (
            f"thunderbird_seed{seed}_L{length}_continuous",
            [
                "--dataset",
                "thunderbird",
                "--seed",
                str(seed),
                "--context",
                str(length),
                "--continuous",
                "--top-k",
                str(k),
            ],
        )
        for seed in config["seeds"]
    ]
    # Distinct logs/records preserve grid job timings instead of overwriting them.
    contrast_control = control / "contrasts"
    (contrast_control / "logs").mkdir(parents=True)
    supervise(contrasts, contrast_control, smoke=False)
    write_json(
        {
            **environment_manifest(),
            "status": "models_complete",
            "full_fits": 12,
            "grid_evaluations": 48,
            "continuous_evaluations": 3,
            "pending": "HDFS contrast/OOV reductions, report, verification, backup",
        },
        control / "batch_completion.json",
    )
    print("MODEL BATCH COMPLETE", flush=True)


if __name__ == "__main__":
    main()
