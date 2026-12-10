"""Preserve the verified HDFS block baseline on the user's E drive."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    base = Path("E:/backups").resolve()
    target = (
        base / "adaptive-lad/hdfs-baseline" / datetime.now().strftime("%Y%m%dT%H%M%S")
    ).resolve()
    if base not in target.parents or target.exists():
        raise ValueError("Backup must be new and within E:/backups")
    required = [
        "artifacts/hdfs_v1/baseline_v1/verification.json",
        "reports/hdfs_baseline_v1.md",
        "data/metadata/dataset_registry/hdfs_v1.yaml",
    ]
    if not all((ROOT / path).is_file() for path in required):
        raise ValueError("Verify baseline and report before copying")
    paths = set()
    for folder in [
        "src",
        "tests",
        "configs",
        "docs",
        "data/bronze/hdfs_v1",
        "data/silver/hdfs_v1",
        "data/metadata/dataset_registry",
        "artifacts/hdfs_v1/baseline_v1",
    ]:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and p.name != "hdfs_backup_verification.json"
        )
    paths.update(
        ROOT / path
        for path in [
            "README.md",
            ".gitignore",
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "scripts/prepare_hdfs.py",
            "scripts/run_hdfs_baseline.py",
            "scripts/build_hdfs_analysis.py",
            "scripts/backup_hdfs.py",
            "reports/hdfs_baseline_v1.md",
            "reports/tables/hdfs_baseline_v1_raw_results.csv",
            "reports/tables/hdfs_baseline_v1_summary.csv",
            "reports/tables/hdfs_baseline_v1_oov_diagnostics.csv",
        ]
    )
    target.mkdir(parents=True)
    records = []
    for source in sorted(paths):
        relative = source.relative_to(ROOT)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        original = sha256_file(source)
        shutil.copy2(source, destination)
        if sha256_file(destination) != original or sha256_file(source) != original:
            raise AssertionError(f"Backup mismatch: {relative}")
        records.append(
            {"path": relative.as_posix(), "bytes": source.stat().st_size, "sha256": original}
        )
    write_table(pd.DataFrame(records), target / "payload_manifest.csv")
    verification = {
        "created_at": datetime.now().astimezone().isoformat(),
        "destination": str(target),
        "files_verified": len(records),
        "bytes_verified": sum(r["bytes"] for r in records),
        "method": "source SHA-256 before/after copy, destination SHA-256 readback",
        "location": "E drive on same machine; not off-machine/cloud backup",
        "manifest_sha256": sha256_file(target / "payload_manifest.csv"),
    }
    write_json(verification, target / "backup_verification.json")
    write_json(verification, ROOT / "docs/hdfs_backup_verification.json")
    print(verification)


if __name__ == "__main__":
    main()
