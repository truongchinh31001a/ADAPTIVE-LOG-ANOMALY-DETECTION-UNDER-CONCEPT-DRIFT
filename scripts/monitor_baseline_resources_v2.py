"""Monitor actual Windows worker descendants in addition to venv launcher stubs."""

from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import psutil

from adaptive_lad.io import environment_manifest, write_json

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver-pid", type=int, required=True)
    args = parser.parse_args()
    control = ROOT / "artifacts/v2_plan/03/baseline_validation_v2_r1"
    started_at = environment_manifest()["created_at_utc"]
    root = psutil.Process(args.driver_pid)
    peak = 0
    records = []
    while root.is_running():
        descendants = root.children(recursive=True)
        workers = []
        for process in descendants:
            try:
                if any(Path(s).name == "run_baseline_validation_v2.py" for s in process.cmdline()):
                    workers.append(
                        {
                            "pid": process.pid,
                            "ppid": process.ppid(),
                            "rss": process.memory_info().rss,
                        }
                    )
            except psutil.NoSuchProcess:
                continue
        rss = sum(p["rss"] for p in workers)
        peak = max(peak, rss)
        record = {
            "at": environment_manifest()["created_at_utc"],
            "workers": workers,
            "aggregate_worker_tree_rss": rss,
            "free_d": shutil.disk_usage("D:/").free,
            "free_e": shutil.disk_usage("E:/").free,
        }
        records.append(record)
        over_budget = rss > 22 * 1024**3 or record["free_d"] < 15 * 1024**3
        over_budget = over_budget or record["free_e"] < 20 * 1024**3
        write_json(
            {
                "started_at": started_at,
                "maximum_sampled_worker_tree_rss": peak,
                "sampling_interval_seconds": 2,
                "pre_monitor_interval_not_certified": True,
                "reason": "Original supervisor RSS measured Windows venv launcher only; "
                "this additive observer measures actual descendants "
                "without changing frozen execution.",
                "budget_exceeded": over_budget,
                "samples": records,
            },
            control / "worker_tree_resources.json",
        )
        if over_budget:
            for process in reversed(descendants):
                try:
                    process.terminate()
                except psutil.NoSuchProcess:
                    pass
            root.terminate()
            raise RuntimeError("Worker-tree resource budget exceeded")
        time.sleep(2)


if __name__ == "__main__":
    main()
