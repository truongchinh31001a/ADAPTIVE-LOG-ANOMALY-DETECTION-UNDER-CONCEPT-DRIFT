"""Verify V1/V2 predecessors and back up V2-03 with destination SHA-256 readback."""

from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    control = ROOT / "artifacts/v2_plan/03/baseline_validation_v2_r1"
    verification = json.loads((control / "verification.json").read_text())
    assert verification["status"] == "verified"
    prior = json.loads((ROOT / "docs/v2_02_05_backup_verification.json").read_text())
    baseline = json.loads((ROOT / "docs/v2_baseline_preservation.json").read_text())
    protected = {}
    for manifest, field in [
        (Path(baseline["control_root"]) / "baseline_inventory.csv", "path"),
        (Path(prior["destination"]) / "payload_manifest.csv", "path"),
    ]:
        with manifest.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if row[field] in {"checklist.md", "docs/checklist_external_validation_v2.md"}:
                    continue
                protected[row[field]] = row["sha256"]
    for name, digest in protected.items():
        assert sha256_file(ROOT / name) == digest, name
    write_json(
        {
            "protected_files": len(protected),
            "mismatches": 0,
            "previous_baseline_package": baseline["backup_root"],
            "previous_v2_package": prior["destination"],
            "allowed_mutable_checklists": [
                "checklist.md",
                "docs/checklist_external_validation_v2.md",
            ],
        },
        control / "predecessor_guard.json",
    )
    print(f"PREDECESSOR GUARD PASS {len(protected)} files", flush=True)
    paths = set()
    for folder in [
        "src",
        "scripts",
        "tests",
        "configs",
        "docs",
        "artifacts/v2_plan/03",
        "artifacts/thunderbird/v2/baseline_validation_v2_r1",
        "artifacts/hdfs_v1/v2/baseline_validation_v2_r1",
        "data/silver/hdfs_v1/v2/baseline_validation_v2_r1",
    ]:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and p.name != "v2_03_backup_verification.json"
        )
    paths.update(
        ROOT / p
        for p in [
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "reports/baseline_validation_v2.md",
            "artifacts/v2_plan/03_batch.log",
            "artifacts/v2_plan/03_hdfs_materialization.log",
        ]
    )
    paths.update((ROOT / "reports/tables").glob("baseline_validation_v2_*.csv"))
    total = sum(p.stat().st_size for p in paths)
    base = Path("E:/backups").resolve()
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    backup = (
        base / "adaptive-lad/v2-baseline-detector" / datetime.now().strftime("%Y%m%dT%H%M%S")
    ).resolve()
    assert base in backup.parents and not backup.exists()
    backup.mkdir(parents=True)
    records = []
    for index, source in enumerate(sorted(paths), 1):
        relative = source.relative_to(ROOT)
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source)
        records.append(
            {"path": relative.as_posix(), "bytes": source.stat().st_size, "sha256": digest}
        )
        if index % 100 == 0:
            print(f"BACKUP READBACK VERIFIED {index}/{len(paths)}", flush=True)
    write_table(pd.DataFrame(records), backup / "payload_manifest.csv")
    result = {
        "destination": str(backup),
        "files_verified": len(records),
        "bytes_verified": sum(r["bytes"] for r in records),
        "manifest_sha256": sha256_file(backup / "payload_manifest.csv"),
        "method": "SHA-256 source before/after copy and destination readback",
        "off_machine": False,
        "predecessor_guard_files": len(protected),
        "mismatches": 0,
        "required_prior_packages": [baseline["backup_root"], prior["destination"]],
        "scope": "V2-03 incremental package; "
        "frozen Thunderbird development referenced in prior V2 backup",
    }
    write_json(result, backup / "backup_verification.json")
    write_json(result, ROOT / "docs/v2_03_backup_verification.json")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
