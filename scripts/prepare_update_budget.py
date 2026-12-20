"""Seal critical inputs and reconstructed checkpoints before scientific execution."""

from __future__ import annotations

import csv
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from run_ablation import sha

from adaptive_lad.config import load_yaml
from adaptive_lad.io import environment_manifest, write_json

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/update_budget_v1.yaml")
    protected_path = ROOT / "artifacts/v2_plan/07/final_validation_v2_r1/protected_source_index.csv"
    with protected_path.open(encoding="utf-8-sig", newline="") as handle:
        protected = {r["path"].replace("\\", "/"): r for r in csv.DictReader(handle)}
    for rel in config["validation_reference_metrics"].values():
        if sha(ROOT / rel) != protected[rel]["sha256"].lower():
            raise ValueError(f"Validation fidelity reference missing or changed: {rel}")
    checkpoints = {}
    for phase, seeds in [("test", config["test_seeds"]), ("validation", [101])]:
        for seed in seeds:
            folder = ROOT / "artifacts/bgl/ablation_v1/20261118T112556+0700" / phase / f"seed{seed}"
            files = {}
            for name in [
                "initial_checkpoint.pt",
                "initial_replay.parquet",
                "initial_state.json",
                "worker_manifest.json",
            ]:
                path = folder / name
                rel = path.relative_to(ROOT).as_posix()
                actual = sha(path)
                if actual != protected[rel]["sha256"].lower():
                    raise ValueError(f"Checkpoint differs from scientific closure: {rel}")
                files[name] = actual
            metadata = json.loads((folder / "initial_state.json").read_text())
            checkpoints[f"{phase}/seed{seed}"] = dict(
                source=folder.relative_to(ROOT).as_posix(),
                files=files,
                fingerprint=metadata["fingerprint"],
            )
    registry = dict(
        provenance="Reconstructed D2-04, byte-matched against scientific closure index",
        protected_index_sha256=sha(protected_path),
        checkpoints=checkpoints,
    )
    registry_path = ROOT / config["checkpoint_registry"]
    if registry_path.exists():
        if json.loads(registry_path.read_text()) != registry:
            raise ValueError("Existing budget checkpoint registry differs")
    else:
        write_json(registry, registry_path)
    input_path = ROOT / config["input_events"]
    if sha(input_path) != config["input_sha256"]:
        raise ValueError("Frozen input events differ")
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%dT%H%M%S+0700")
    session = ROOT / "artifacts/bgl/update_budget_v1" / stamp
    session.mkdir(parents=True, exist_ok=False)
    sealed = {}
    for directory in ["src", "configs"]:
        for path in sorted((ROOT / directory).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                rel = path.relative_to(ROOT).as_posix()
                actual = sha(path)
                if rel in protected and actual != protected[rel]["sha256"].lower():
                    raise ValueError(f"Prior source/config changed: {rel}")
                sealed[rel] = actual
    for rel in [
        config["protocol"],
        "scripts/run_update_budget.py",
        "scripts/prepare_update_budget.py",
        "scripts/run_ablation.py",
        "tests/test_update_budget.py",
        "uv.lock",
        "reports/tables/per_seed_results.csv",
        "artifacts/bgl/test_primary_fixed/results_raw.csv",
    ]:
        sealed[rel] = sha(ROOT / rel)
    for rel in config["validation_reference_metrics"].values():
        sealed[rel] = sha(ROOT / rel)
    freeze = dict(
        **environment_manifest(),
        classification="post-primary exploratory extension",
        user_authorization="oke thực hiện thôi, after advisor feedback and template confirmation",
        config=config,
        sealed_files=sealed,
        input_events_sha256=config["input_sha256"],
        protected_index_sha256=sha(protected_path),
        checkpoint_registry=registry,
        expected_test_runs=150,
        expected_validation_runs=15,
        initial_model_fits=0,
        git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        git_state=subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        full_repository_ruff_note=(
            "Historical reports/advisor_2026-11-26/build_charts.py has7 pre-existing "
            "lint findings; preserved. src/scripts/tests checked separately."
        ),
        holdout_access=False,
    )
    write_json(freeze, session / "freeze.json")
    write_json(
        dict(
            session=session.relative_to(ROOT).as_posix(), freeze_sha256=sha(session / "freeze.json")
        ),
        session.parent / "LATEST.json",
    )
    print(
        json.dumps(
            dict(session=str(session), sealed_files=len(sealed), checkpoints=len(checkpoints)),
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
