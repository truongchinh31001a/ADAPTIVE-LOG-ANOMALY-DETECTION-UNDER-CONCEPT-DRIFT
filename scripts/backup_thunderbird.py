"""Copy the completed pilot to the user's E:\\backups and verify every payload file."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    base = Path("E:/backups").resolve()
    destination = base / "adaptive-lad/thunderbird-pilot" / datetime.now().strftime("%Y%m%dT%H%M%S")
    destination = destination.resolve()
    if base not in destination.parents or destination.exists():
        raise ValueError("Backup must be a new directory within E:/backups")
    required = [
        "artifacts/thunderbird/pilot_v1/verification.json",
        "reports/thunderbird_pilot_v1.md",
        "data/metadata/dataset_registry/thunderbird.yaml",
    ]
    if not all((ROOT / p).is_file() for p in required):
        raise ValueError("Complete and verify the pilot before backup")
    paths = set()
    for folder in [
        "src",
        "tests",
        "configs",
        "docs",
        "data/bronze/thunderbird",
        "data/silver/thunderbird",
        "data/metadata/dataset_registry",
        "artifacts/thunderbird/pilot_v1",
    ]:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and p.name != "thunderbird_backup_verification.json"
        )
    paths.update(
        ROOT / p
        for p in [
            "README.md",
            ".gitignore",
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "scripts/prepare_thunderbird.py",
            "scripts/run_thunderbird.py",
            "scripts/build_thunderbird_analysis.py",
            "scripts/backup_thunderbird.py",
            "reports/thunderbird_pilot_v1.md",
            "reports/tables/thunderbird_pilot_v1_raw_results.csv",
            "reports/tables/thunderbird_pilot_v1_summary.csv",
            "reports/tables/thunderbird_pilot_v1_coverage.csv",
        ]
    )
    destination.mkdir(parents=True)
    rows = []
    for source in sorted(paths):
        relative = source.relative_to(ROOT)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        original = sha256_file(source)
        shutil.copy2(source, target)
        copied = sha256_file(target)
        if copied != original or sha256_file(source) != original:
            raise AssertionError(f"Backup mismatch or source changed: {relative}")
        rows.append({"path": relative.as_posix(), "size": source.stat().st_size, "sha256": copied})
    write_table(pd.DataFrame(rows), destination / "payload_manifest.csv")
    result = {
        "created_at": datetime.now().astimezone().isoformat(),
        "destination": str(destination),
        "files_verified": len(rows),
        "bytes_verified": sum(r["size"] for r in rows),
        "method": "SHA-256 of source before/after copy and destination readback",
        "scope": "Thunderbird pilot, compressed source, prefix, processed data, code/configs/tests",
        "location": "E drive on this machine; not an off-machine/cloud backup",
        "manifest_sha256": sha256_file(destination / "payload_manifest.csv"),
    }
    write_json(result, destination / "backup_verification.json")
    write_json(result, ROOT / "docs/thunderbird_backup_verification.json")
    print(result)


if __name__ == "__main__":
    main()
