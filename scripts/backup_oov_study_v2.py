"""Guard all predecessor snapshots and copy V2-04 with SHA-256 readback to E."""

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
    control = ROOT / "artifacts/v2_plan/04/oov_study_v2_r1"
    assert json.loads((control / "completion.json").read_text())["tasks_complete"] == 6
    preservation = json.loads((ROOT / "docs/v2_baseline_preservation.json").read_text())
    predecessors = [preservation["backup_root"]]
    manifests = [Path(preservation["control_root"]) / "baseline_inventory.csv"]
    for name in ["v2_02_05_backup_verification.json", "v2_03_backup_verification.json"]:
        item = json.loads((ROOT / "docs" / name).read_text())
        destination = Path(item["destination"])
        manifest = destination / "payload_manifest.csv"
        assert sha256_file(manifest) == item["manifest_sha256"]
        predecessors.append(str(destination))
        manifests.append(manifest)
    protected = {}
    for manifest in manifests:
        with manifest.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if row["path"] not in {"checklist.md", "docs/checklist_external_validation_v2.md"}:
                    protected[row["path"]] = row["sha256"]
    for name, digest in protected.items():
        assert sha256_file(ROOT / name) == digest, name
    write_json(
        {
            "protected_files": len(protected),
            "mismatches": 0,
            "allowed_mutable_checklists": [
                "checklist.md",
                "docs/checklist_external_validation_v2.md",
            ],
            "predecessor_packages": predecessors,
        },
        control / "predecessor_guard.json",
    )
    print(f"PREDECESSOR GUARD PASS {len(protected)}", flush=True)
    paths = set()
    for folder in [
        "src",
        "scripts",
        "configs",
        "tests",
        "docs",
        "artifacts/v2_plan/04",
        "artifacts/thunderbird/v2/oov_study_v2_r1",
        "artifacts/hdfs_v1/v2/oov_study_v2_r1",
    ]:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and p.name != "v2_04_backup_verification.json"
        )
    paths.update(
        ROOT / p
        for p in [
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "reports/oov_study_v2.md",
            "artifacts/v2_plan/04_oov_execution.log",
            "artifacts/v2_plan/04_oov_build.log",
        ]
    )
    paths.update((ROOT / "reports/tables").glob("oov_study_v2_*.csv"))
    total = sum(p.stat().st_size for p in paths)
    base = Path("E:/backups").resolve()
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    target_root = (
        base / "adaptive-lad/v2-oov-study" / datetime.now().strftime("%Y%m%dT%H%M%S")
    ).resolve()
    assert base in target_root.parents and not target_root.exists()
    target_root.mkdir(parents=True)
    records = []
    for index, source in enumerate(sorted(paths), 1):
        relative = source.relative_to(ROOT)
        target = target_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source)
        records.append(
            {"path": relative.as_posix(), "bytes": source.stat().st_size, "sha256": digest}
        )
        if index % 100 == 0:
            print(f"BACKUP READBACK VERIFIED {index}/{len(paths)}", flush=True)
    write_table(pd.DataFrame(records), target_root / "payload_manifest.csv")
    result = {
        "destination": str(target_root),
        "files_verified": len(records),
        "bytes_verified": sum(r["bytes"] for r in records),
        "manifest_sha256": sha256_file(target_root / "payload_manifest.csv"),
        "method": "source SHA-256 before/after copy and destination readback",
        "predecessor_files_preserved": len(protected),
        "mismatches": 0,
        "required_predecessor_packages": predecessors,
        "off_machine": False,
        "scope": "V2-04 incremental; "
        "source raw/development/checkpoints referenced in prior packages",
    }
    write_json(result, target_root / "backup_verification.json")
    write_json(result, ROOT / "docs/v2_04_backup_verification.json")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
