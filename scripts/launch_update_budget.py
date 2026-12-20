"""Verify validation outputs, then supervise at most two frozen test workers."""

from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
from run_ablation import sha

from adaptive_lad.io import write_json

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    args = parser.parse_args()
    session = args.session.resolve()
    frozen = json.loads((session / "freeze.json").read_text(encoding="utf-8"))
    config = frozen["config"]
    validation = session / "validation" / "seed101"
    completion = json.loads((validation / "completion.json").read_text())
    if not completion["completed"] or completion["logical_runs"] != 15:
        raise ValueError("Validation incomplete")
    rows = pd.read_csv(validation / "results_raw.csv")
    expected = set(itertools.product(config["validation_cases"], config["arms"]))
    if set(rows[["case", "arm"]].itertuples(index=False, name=None)) != expected or len(rows) != 15:
        raise ValueError("Validation matrix differs")
    for case in config["validation_cases"]:
        done = json.loads((validation / "scenarios" / case / "completion.json").read_text())
        for rel, expected_sha in done["output_hashes"].items():
            if sha(validation / rel) != expected_sha:
                raise ValueError("Validation output changed")
    proposed = rows[rows.arm == "proposed_cap_B1"]
    if (
        not proposed.primary_fidelity.notna().all()
        or not proposed.primary_fidelity.astype(str).str.lower().eq("true").all()
        or (rows.adaptation_count > 1).any()
    ):
        raise ValueError("Validation fidelity or quota failed")
    write_json(
        dict(
            passed=True,
            logical_runs=15,
            proposed_fidelity_cases=3,
            output_hashes_verified=True,
            results_sha256=sha(validation / "results_raw.csv"),
            validation_output=validation.relative_to(ROOT).as_posix(),
        ),
        session / "validation_gate.json",
    )
    print("VALIDATION_GATE passed:15 runs,3 frozen-policy fidelity anchors", flush=True)
    active = {}
    finished = []
    pending = list(config["test_seeds"])
    started = time.monotonic()
    env = {**os.environ, "PYTHONHASHSEED": "0", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    write_json(
        dict(
            launcher_sha256=sha(Path(__file__)),
            analysis_script_sha256=sha(ROOT / "scripts/build_update_budget_analysis.py"),
            max_workers=config["max_workers"],
            maximum_wall_seconds=config["maximum_full_session_wall_seconds"],
        ),
        session / "controller_manifest.json",
    )
    try:
        while pending or active:
            if time.monotonic() - started > config["maximum_full_session_wall_seconds"]:
                raise TimeoutError("Frozen full-session wall-time limit exceeded")
            while pending and len(active) < config["max_workers"]:
                seed = pending.pop(0)
                log_path = session / f"test_seed{seed}.log"
                if log_path.exists():
                    raise FileExistsError("Controller never silently overwrites a worker log")
                log = log_path.open("w", encoding="utf-8")
                command = [
                    sys.executable,
                    "scripts/run_update_budget.py",
                    "--session",
                    str(session),
                    "--phase",
                    "test",
                    "--seed",
                    str(seed),
                ]
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                process = subprocess.Popen(
                    command,
                    cwd=ROOT,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=flags,
                )
                active[seed] = (process, log)
                print(f"START seed={seed} pid={process.pid}", flush=True)
            for seed in list(active):
                process, log = active[seed]
                code = process.poll()
                if code is None:
                    continue
                log.close()
                del active[seed]
                if code != 0:
                    raise RuntimeError(f"Worker seed{seed} failed, exit={code}; inspect saved log")
                done = json.loads(
                    (session / "test" / f"seed{seed}" / "completion.json").read_text()
                )
                if done["logical_runs"] != 30:
                    raise ValueError("Incomplete seed matrix")
                finished.append(seed)
                print(f"FINISHED seed={seed} 30runs", flush=True)
            write_json(
                dict(
                    active={str(s): p.pid for s, (p, _) in active.items()},
                    completed=finished,
                    pending=pending,
                    elapsed_seconds=time.monotonic() - started,
                ),
                session / "controller_status.json",
            )
            if active:
                time.sleep(2)
        write_json(
            dict(
                completed=True,
                seeds=finished,
                logical_runs=150,
                elapsed_seconds=time.monotonic() - started,
            ),
            session / "test_gate.json",
        )
        print("TEST_GATE complete:150 logical runs", flush=True)
    except BaseException as exc:
        for process, log in active.values():
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        check=False,
                        capture_output=True,
                    )
                else:
                    process.terminate()
                process.wait(timeout=30)
            log.close()
        write_json(
            dict(
                error=str(exc),
                completed=finished,
                pending=pending,
                elapsed_seconds=time.monotonic() - started,
            ),
            session / "controller_failure.json",
        )
        raise


if __name__ == "__main__":
    main()
