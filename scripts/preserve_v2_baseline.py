"""Capture the pre-V2 working baseline and finalize V2-01 without fitting models."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = Path("E:/backups").resolve()
CONTROLS = ROOT / "artifacts/v2_plan/01"
MUTABLE_DOCS = {"checklist.md", "docs/checklist_external_validation_v2.md"}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(value: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def exposure(control: Path) -> None:
    columns = [
        "dataset",
        "subset",
        "identity",
        "fit",
        "tune",
        "labels_eda",
        "prediction_metrics",
        "adaptation",
        "v2_eligibility",
        "evidence",
    ]
    rows = [
        [
            "bgl",
            "full_source_and_studies",
            "4,747,963 events; 475 windows",
            "validation fits windows<95; primary refit windows<190 includes earlier validation",
            "policy/scenario choices tuned on controlled validation",
            "full source labels/EDA inspected",
            "primary 190-259 and other saved studies observed",
            "label-free selected subsets used by adaptive methods; labels joined offline",
            "reference/diagnostic/development, not fresh confirmatory",
            "reports/reproducibility_audit.md; reports/validation_tuning.md",
        ],
        [
            "thunderbird",
            "train",
            "source lines 1-400000; windows 0-39",
            "400000 normal inputs/vocabulary/context; capped 300000 SGD targets, 3 seeds",
            "no domain-specific tuning",
            "zero alerts and template stats observed",
            "fit score scale uses training targets; no separate reported train benchmark",
            "initial replay comes from normal train",
            "used train/reference",
            "artifacts/thunderbird/pilot_v1/seed*/worker_manifest.json; coverage.json",
        ],
        [
            "thunderbird",
            "validation",
            "source lines 400001-800000; windows 40-79",
            "not fitted",
            "not tuned",
            "labels/EDA observed: zero alerts, about 8 minutes",
            "not model-scored in pilot",
            "not used for pilot online update",
            "old normal diagnostic probe; no recall support; not new holdout",
            "docs/thunderbird_pilot_protocol_v1.md; scripts/run_thunderbird.py",
        ],
        [
            "thunderbird",
            "test",
            "source lines 800001-2000000; windows 80-199",
            "not offline fitted; adaptive branches later learn selected past test observations",
            "no V1 tuning; results subsequently inspected to plan V2",
            "6590 alerts and group/template stats observed",
            "all 12 methods/seed results observed",
            "proposed first/only update window85; score-before-update, selection label-free",
            "diagnostic/development only, not confirmatory",
            "reports/thunderbird_pilot_v1.md; artifacts/thunderbird/pilot_v1/verification.json",
        ],
        [
            "thunderbird",
            "unprocessed_remainder",
            "physical source lines >2000000 in compressed archive",
            "no fit artifact found",
            "no tuning artifact found",
            "no parse/label-EDA artifact found beyond prefix in recorded scope",
            "no prediction artifact found beyond prefix",
            "no update artifact found beyond prefix",
            "candidate only; not reserved or certified independent; "
            "V2-02 must define access/cutoffs",
            "data/bronze/thunderbird/Thunderbird_prefix_2000000.source.json; data inventory",
        ],
        [
            "hdfs_v1",
            "retained_train",
            "6021 blocks: 3327 normal, 2694 anomalous",
            "only 3327 normal blocks/64378 targets fit; vocab15, all targets below cap",
            "no tuning",
            "all labels/lifetimes observed; parser scanned whole source causally",
            "fit score scale on normal train; no reported full train benchmark",
            "none, static only",
            "used train/reference",
            "artifacts/hdfs_v1/baseline_v1/seed*/worker_manifest.json",
        ],
        [
            "hdfs_v1",
            "retained_validation",
            "2634 blocks; 392 anomalous",
            "not fitted",
            "descriptive only, no parameter selection",
            "all labels/EDA observed",
            "all three static seed metrics/predictions observed",
            "none",
            "development/diagnostic, not fresh confirmatory",
            "reports/hdfs_baseline_v1.md; reports/tables/hdfs_baseline_v1_oov_diagnostics.csv",
        ],
        [
            "hdfs_v1",
            "retained_test",
            "415034 blocks; 10012 anomalous",
            "not fitted",
            "not tuned in V1; results observed to motivate V2",
            "all labels/EDA observed",
            "all three static seed metrics/predictions observed",
            "none",
            "development/diagnostic; new seeds/resplit do not restore independence",
            "artifacts/hdfs_v1/baseline_v1/verification.json",
        ],
        [
            "hdfs_v1",
            "purged",
            "151372 blocks; 3740 anomalous",
            "not fitted as retained block traces; parser observes source messages causally",
            "no model tuning",
            "full labels/lifetimes and aggregate counts inspected",
            "not model-scored as purged blocks",
            "none",
            "development/diagnostic with disclosure, not automatically an unseen test",
            "data/silver/hdfs_v1/baseline_v1/block_inventory.parquet; scan_stats.json",
        ],
    ]
    with (ROOT / "docs/v2_exposure_ledger.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)
    actions = []
    for seed in [1101, 1202, 1303]:
        folder = ROOT / f"artifacts/thunderbird/pilot_v1/seed{seed}"
        manifest = json.loads((folder / "worker_manifest.json").read_text())
        assert manifest["status"] == "complete"
        events = pd.read_parquet(folder / "proposed/adaptation_events.parquet")
        selected = events[events.decision]
        assert len(selected) == 1 and int(selected.iloc[0].window_id) == 85
        assert int(selected.iloc[0].selected_true_anomalies_offline) == 0
        candidates_path = folder / "proposed/candidates_offline.parquet"
        candidates = pd.read_parquet(candidates_path)
        uids = sorted(candidates.loc[candidates.selected, "event_uid"].astype(str))
        assert len(uids) == int(selected.iloc[0].adaptation_selected_count)
        actions.append(
            {
                "seed": seed,
                "window": 85,
                "selected_events": len(uids),
                "selected_uid_sha256": hashlib.sha256("\n".join(uids).encode()).hexdigest(),
                "candidates_file": str(candidates_path.relative_to(ROOT)),
                "candidates_sha256": sha(candidates_path),
                "initial_fingerprint": manifest["initial_fingerprint"],
                "m0_identity": "first/only update, initial weights/vocabulary/replay "
                "before window85 update",
            }
        )
    write_json(
        {
            "rows": [dict(zip(columns, row, strict=True)) for row in rows],
            "thunderbird_update_anchors": actions,
            "provenance_limit": "repository/manifests and recorded session; "
            "not external user activity",
            "hash_copy_does_not_decode_new_labels": True,
        },
        control / "exposure_evidence.json",
    )
    summary = json.loads(
        (ROOT / "reports/external_validation_summary_v1_evidence.json").read_text()
    )
    for path, expected in summary["source_sha256"].items():
        assert sha(ROOT / path) == expected, path


def payload_paths() -> list[Path]:
    paths = {ROOT / raw.decode() for raw in git("ls-files", "-z").split(b"\0") if raw}
    for name in [
        "src",
        "configs",
        "docs",
        "scripts",
        "tests",
        "reports",
        "data",
        "artifacts",
        "literature",
        "notebooks",
        ".github",
    ]:
        paths.update(p for p in (ROOT / name).rglob("*") if p.is_file())
    result = []
    for path in sorted(paths):
        rel = path.relative_to(ROOT)
        if "__pycache__" in rel.parts or path.suffix == ".pyc" or path.name == ".env":
            continue
        if any(
            part in {".git", ".venv", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
            for part in rel.parts
        ) or rel.parts[:2] == ("artifacts", "v2_plan"):
            continue
        if path.is_symlink() or ROOT not in path.resolve().parents or not path.is_file():
            raise ValueError(f"Unexpected snapshot path: {rel}")
        result.append(path)
    return result


def checkpoint_readback(payload: Path) -> list[dict[str, Any]]:
    code = r"""
import sys,json
from pathlib import Path
payload=Path(sys.argv[1])
sys.path.insert(0,str(payload/'src'))
from adaptive_lad.experiments.diagnostics import restore_snapshot,state_fingerprint
records=[]
for dataset,folder,expected_count in [
 ('thunderbird','artifacts/thunderbird/pilot_v1',15),
 ('hdfs_v1','artifacts/hdfs_v1/baseline_v1',3)]:
 states=sorted((payload/folder).rglob('state.json'))
 assert len(states)==expected_count,(dataset,len(states))
 for state_path in states:
  relative=state_path.relative_to(payload/folder)
  worker=json.loads((payload/folder/relative.parts[0]/'worker_manifest.json').read_text())
  config=(worker['resolved_configs']['detector'] if dataset=='thunderbird'
          else worker['detector_config'])
  model=restore_snapshot(config,state_path.parent)
  fp=state_fingerprint(model)[0]
  if state_path.parent.name=='initial':
   assert fp==worker['initial_fingerprint']
  else:
   metrics=json.loads((state_path.parent.parent/'metrics.json').read_text())
   assert fp==metrics['final_fingerprint']
  records.append(dict(dataset=dataset,state=str(state_path.relative_to(payload)),fingerprint=fp,restored=True))
print(json.dumps(records))
"""
    result = subprocess.run(
        [sys.executable, "-c", code, str(payload)],
        cwd=ROOT,
        capture_output=True,
        check=True,
        text=True,
    )
    return json.loads(result.stdout)


def capture() -> None:
    capture_id = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    control = CONTROLS / capture_id
    backup = (BACKUPS / "adaptive-lad/v2-baseline" / capture_id).resolve()
    assert BACKUPS in backup.parents and not backup.exists() and not control.exists()
    control.mkdir(parents=True)
    exposure(control)
    paths = payload_paths()
    total = sum(p.stat().st_size for p in paths)
    if shutil.disk_usage(BACKUPS).free < total + 20 * 1024**3:
        raise RuntimeError("Insufficient E capacity plus reserve")
    metadata = backup / "metadata"
    metadata.mkdir(parents=True)
    (metadata / "git_status.txt").write_bytes(git("status", "--short", "--untracked-files=all"))
    (metadata / "git_diff.patch").write_bytes(git("diff", "--binary", "HEAD"))
    bundle = metadata / "baseline.bundle"
    git("bundle", "create", str(bundle), "--all")
    git("bundle", "verify", str(bundle))
    write_json(
        {
            "head": git("rev-parse", "HEAD").decode().strip(),
            "branch": git("branch", "--show-current").decode().strip(),
            "bundle_sha256": sha(bundle),
            "working_tree_snapshot_not_only_head": True,
            "packages": {p: version(p) for p in ["torch", "pandas", "numpy", "drain3", "pyarrow"]},
        },
        metadata / "environment_and_git.json",
    )
    records = []
    print(f"CAPTURE {capture_id} files={len(paths)} bytes={total}", flush=True)
    for index, source in enumerate(paths, start=1):
        rel = source.relative_to(ROOT)
        target = backup / "payload" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        original = sha(source)
        shutil.copy2(source, target)
        if sha(target) != original or sha(source) != original:
            raise AssertionError(f"Snapshot mismatch/source changed: {rel}")
        records.append({"path": rel.as_posix(), "bytes": source.stat().st_size, "sha256": original})
        if index % 250 == 0 or source.stat().st_size > 100 * 1024**2:
            print(f"VERIFIED {index}/{len(paths)} {rel}", flush=True)
    inventory = control / "baseline_inventory.csv"
    with inventory.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "bytes", "sha256"])
        writer.writeheader()
        writer.writerows(records)
    shutil.copy2(inventory, metadata / inventory.name)
    restored = checkpoint_readback(backup / "payload")
    write_json(restored, control / "checkpoint_readback.json")
    result = {
        "capture_id": capture_id,
        "source_root": str(ROOT),
        "backup_root": str(backup),
        "control_root": str(control),
        "payload_files": len(records),
        "payload_bytes": sum(row["bytes"] for row in records),
        "preflight_estimated_bytes": total,
        "inventory_sha256": sha(inventory),
        "snapshot_readback_verified": True,
        "git_bundle_verified": True,
        "external_checkpoints_restored": len(restored),
        "scope_config_sha256": sha(ROOT / "configs/experiments/v2_scope_v1.yaml"),
        "excluded": [
            "environment/caches/secrets",
            ".git working metadata",
            "artifacts/v2_plan controls (saved separately)",
        ],
        "off_machine_backup": False,
        "no_model_fitting_or_new_predictions": True,
        "historical_bgl_checkpoint_parser_telemetry_gaps_still_open": True,
        "status": "captured; await checklist completion and source guard",
    }
    write_json(result, control / "capture.json")
    for path in control.iterdir():
        if path.is_file():
            shutil.copy2(path, metadata / path.name)
            assert sha(path) == sha(metadata / path.name)
    print(json.dumps(result), flush=True)


def finalize(control: Path) -> None:
    control = control.resolve()
    if CONTROLS not in control.parents:
        raise ValueError("Control must be inside this workspace V2-01 directory")
    captured = json.loads((control / "capture.json").read_text())
    backup = Path(captured["backup_root"]).resolve()
    if BACKUPS not in backup.parents or not captured["snapshot_readback_verified"]:
        raise ValueError("Unverified or unexpected backup")
    git_state = json.loads((backup / "metadata/environment_and_git.json").read_text())
    assert git("rev-parse", "HEAD").decode().strip() == git_state["head"]
    assert git("branch", "--show-current").decode().strip() == git_state["branch"]
    assert sha(backup / "metadata/baseline.bundle") == git_state["bundle_sha256"]
    git("bundle", "verify", str(backup / "metadata/baseline.bundle"))
    inventory = control / "baseline_inventory.csv"
    assert sha(inventory) == captured["inventory_sha256"]
    assert sha(backup / "metadata/baseline_inventory.csv") == captured["inventory_sha256"]
    changes, verified, actual_bytes, actual_files = [], 0, 0, 0
    with inventory.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            actual_files += 1
            actual_bytes += int(row["bytes"])
            current = sha(ROOT / row["path"])
            if current != row["sha256"]:
                if row["path"] not in MUTABLE_DOCS:
                    raise AssertionError(f"Protected baseline file changed: {row['path']}")
                changes.append(
                    {"path": row["path"], "before_sha256": row["sha256"], "after_sha256": current}
                )
            else:
                verified += 1
    assert actual_files == captured["payload_files"]
    body = (ROOT / "docs/checklist_external_validation_v2.md").read_text(encoding="utf-8")
    completed = re.findall(r"^- \[x\] \*\*(V2-01\.\d+)\*\*", body, re.M)
    assert set(completed) == {f"V2-01.{n}" for n in range(1, 6)}
    assert not re.search(r"^- \[x\] \*\*V2-0[2-7]", body, re.M)
    scope = yaml.safe_load((ROOT / "configs/experiments/v2_scope_v1.yaml").read_text())
    assert scope["execution_authorized_in_this_step"] == "V2-01"
    assert scope["selection"]["natural_ad_far"] is None
    assert len(json.loads((control / "checkpoint_readback.json").read_text())) == 18
    result = {
        **captured,
        "status": "complete",
        "payload_bytes": actual_bytes,
        "preflight_estimated_bytes": captured.get(
            "preflight_estimated_bytes", captured["payload_bytes"]
        ),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "completed_items": sorted(completed),
        "baseline_head": git_state["head"],
        "working_branch": git_state["branch"],
        "baseline_files_unchanged": verified,
        "allowed_documentation_changes": changes,
        "protected_baseline_mismatches": 0,
        "scope_document": "docs/v2_scope_and_exposure.md",
        "exposure_ledger": "docs/v2_exposure_ledger.csv",
        "evidence": [str(p.relative_to(ROOT)) for p in sorted(control.iterdir()) if p.is_file()],
        "completion_root": str(backup / "completion"),
    }
    write_json(result, ROOT / "docs/v2_baseline_preservation.json")
    final_paths = [
        ROOT / path
        for path in [
            "checklist.md",
            "docs/checklist_external_validation_v2.md",
            "docs/v2_baseline_preservation.json",
            "docs/v2_scope_and_exposure.md",
            "docs/v2_exposure_ledger.csv",
            "configs/experiments/v2_scope_v1.yaml",
        ]
    ]
    completion = []
    for source in final_paths:
        target = backup / "completion" / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        assert sha(target) == sha(source)
        completion.append({"path": source.relative_to(ROOT).as_posix(), "sha256": sha(source)})
    write_json(
        {"files": completion, "all_destination_sha256_verified": True},
        backup / "completion/verification.json",
    )
    shutil.copy2(ROOT / "docs/v2_baseline_preservation.json", control / "completion.json")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finalize", type=Path)
    arguments = parser.parse_args()
    if arguments.finalize:
        finalize(arguments.finalize)
    else:
        capture()
