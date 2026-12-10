"""Verify protected V1 source and back up completed V2-02/05 as an incremental package."""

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
    preservation = json.loads((ROOT / "docs/v2_baseline_preservation.json").read_text())
    assert preservation["status"] == "complete"
    checks = []
    with (Path(preservation["control_root"]) / "baseline_inventory.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        for row in csv.DictReader(handle):
            if row["path"] in {"checklist.md", "docs/checklist_external_validation_v2.md"}:
                continue
            assert sha256_file(ROOT / row["path"]) == row["sha256"], row["path"]
            checks.append(row["path"])
    control = ROOT / "artifacts/v2_plan/02_05_completion"
    write_json(
        {
            "protected_files_checked": len(checks),
            "mismatches": 0,
            "baseline_snapshot": preservation["backup_root"],
            "allowed_changes": ["checklist.md", "docs/checklist_external_validation_v2.md"],
            "new_v2_paths_are_additions": True,
        },
        control / "baseline_guard.json",
    )
    print(f"V1 GUARD PASS {len(checks)} protected files", flush=True)
    for required in [
        "artifacts/thunderbird/v2/update_intervention/diagnostic/verification.json",
        "artifacts/v2_plan/02/validation_design_v2_r1/verification.json",
    ]:
        assert (ROOT / required).is_file()
    base = Path("E:/backups").resolve()
    backup = (
        base / "adaptive-lad/v2-validation-update" / datetime.now().strftime("%Y%m%dT%H%M%S")
    ).resolve()
    assert base in backup.parents and not backup.exists()
    folders = [
        "src",
        "scripts",
        "tests",
        "configs",
        "docs",
        "artifacts/v2_plan",
        "artifacts/thunderbird/v2",
        "data/bronze/thunderbird/v2",
        "data/silver/thunderbird/v2",
        "data/silver/hdfs_v1/v2",
    ]
    paths = set()
    for folder in folders:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and p.name != "v2_02_05_backup_verification.json"
        )
    paths.update(
        ROOT / p
        for p in [
            "README.md",
            "checklist.md",
            ".gitignore",
            "pyproject.toml",
            "uv.lock",
            "reports/update_intervention_v2.md",
            "reports/validation_design_v2.md",
            "data/bronze/thunderbird/README.md",
            "data/bronze/hdfs_v1/README.md",
        ]
    )
    for prefix in ["validation_v2_", "update_intervention_v2_"]:
        paths.update((ROOT / "reports/tables").glob(prefix + "*.csv"))
    total = sum(p.stat().st_size for p in paths)
    assert shutil.disk_usage(base).free > total + 20 * 1024**3
    backup.mkdir(parents=True)
    records = []
    for index, source in enumerate(sorted(paths), start=1):
        relative = source.relative_to(ROOT)
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        before = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == before == sha256_file(source)
        records.append(
            {"path": relative.as_posix(), "bytes": source.stat().st_size, "sha256": before}
        )
        if index % 100 == 0 or source.stat().st_size > 100 * 1024**2:
            print(f"BACKUP VERIFIED {index}/{len(paths)} {relative}", flush=True)
    write_table(pd.DataFrame(records), backup / "payload_manifest.csv")
    verification = {
        "created_at": datetime.now().astimezone().isoformat(),
        "destination": str(backup),
        "files_verified": len(records),
        "bytes_verified": sum(row["bytes"] for row in records),
        "method": "source SHA-256 before/after copy and destination readback",
        "baseline_guard_files": len(checks),
        "baseline_mismatches": 0,
        "baseline_package_required": preservation["backup_root"],
        "scope": "incremental V2-02/05 + source/config/docs/tests; "
        "V1 raw referenced in baseline package",
        "off_machine": False,
        "manifest_sha256": sha256_file(backup / "payload_manifest.csv"),
    }
    write_json(verification, backup / "backup_verification.json")
    write_json(verification, ROOT / "docs/v2_02_05_backup_verification.json")
    print(verification, flush=True)


if __name__ == "__main__":
    main()
