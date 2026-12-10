"""Persist covered-only HDFS metrics and append verified files to the V2-03 backup."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, recall_score

from adaptive_lad.experiments.baseline_validation import population_metrics
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    control = ROOT / "artifacts/v2_plan/03/baseline_validation_v2_r1"
    verification_path = ROOT / "docs/v2_03_backup_verification.json"
    backup_verification = json.loads(verification_path.read_text())
    backup = Path(backup_verification["destination"]).resolve()
    assert Path("E:/backups").resolve() in backup.parents
    manifest_path = backup / "payload_manifest.csv"
    before = sha256_file(manifest_path)
    assert before == backup_verification["manifest_sha256"]
    table_path = ROOT / "reports/tables/baseline_validation_v2_covered_only.csv"
    json_path = control / "covered_only_metrics.json"
    provenance_path = control / "covered_metrics_finalization.json"
    assert not any(p.exists() for p in [table_path, json_path, provenance_path])
    base = pd.read_csv(ROOT / "reports/tables/baseline_validation_v2_per_seed.csv")
    rows = []
    for path in sorted(
        (control / "reductions").glob("hdfs_v1_seed*_full_context_predictions.parquet")
    ):
        units = pd.read_parquet(path)
        seed = int(path.name.split("_")[2][4:])
        reference = base[
            (base.dataset == "hdfs_v1")
            & (base.seed == seed)
            & base.variant.str.endswith("_full_context")
        ].iloc[0]
        full = population_metrics(
            units.block_anomaly_label.to_numpy(),
            units.prediction.to_numpy(),
            units.covered.to_numpy(),
        )
        covered = units[units.covered]
        covered_metrics = population_metrics(
            covered.block_anomaly_label.to_numpy(), covered.prediction.to_numpy()
        )
        # Independent covered-population recount, separate from the shared helper.
        tn, fp, fn, tp = confusion_matrix(
            covered.block_anomaly_label, covered.prediction, labels=[0, 1]
        ).ravel()
        for name, actual in zip(["tn", "fp", "fn", "tp"], [tn, fp, fn, tp], strict=True):
            assert covered_metrics[name] == actual
            assert full[name] == reference[name]
        assert np.isclose(
            covered_metrics["f1"], f1_score(covered.block_anomaly_label, covered.prediction)
        )
        assert np.isclose(
            covered_metrics["recall"], recall_score(covered.block_anomaly_label, covered.prediction)
        )
        rows.append(
            {
                "dataset": "hdfs_v1",
                "seed": seed,
                "variant": reference.variant,
                "full_population": full,
                "covered_only": covered_metrics,
                "source_sha256": sha256_file(path),
            }
        )
    assert len(rows) == 3 and {r["seed"] for r in rows} == {101, 202, 303}
    write_json(rows, json_path)
    write_table(
        pd.DataFrame(
            [
                {
                    "dataset": r["dataset"],
                    "seed": r["seed"],
                    "variant": r["variant"],
                    "population_coverage": r["full_population"]["coverage"],
                    "full_population_units": r["full_population"]["units"],
                    **r["covered_only"],
                }
                for r in rows
            ]
        ),
        table_path,
    )
    write_json(
        {
            **environment_manifest(),
            "purpose": "covered-only persistence completion",
            "reason": "Report builder retained reduction covered-only metrics in memory "
            "but omitted them when writing flat per-seed CSV. "
            "Supplement adds required covered-population view; "
            "all full-population confusion counts remain exact.",
            "source_code_sha256": sha256_file(Path(__file__)),
            "models_fit_or_inferred": 0,
            "new_source_data_access": False,
            "independent_covered_metric_recount": True,
            "whole_population_metrics_unchanged": True,
            "seeds": [101, 202, 303],
        },
        provenance_path,
    )
    additions = [
        Path(__file__),
        json_path,
        table_path,
        provenance_path,
        control / "quality/covered_metrics_finalizer.log",
    ]
    manifest = pd.read_csv(manifest_path)
    assert len(manifest) == backup_verification["files_verified"]
    appended = []
    for source in additions:
        relative = source.relative_to(ROOT).as_posix()
        assert relative not in set(manifest.path)
        target = backup / relative
        assert not target.exists()
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source)
        appended.append({"path": relative, "bytes": source.stat().st_size, "sha256": digest})
    combined = pd.concat([manifest, pd.DataFrame(appended)], ignore_index=True).sort_values("path")
    write_table(combined, manifest_path)
    backup_verification.update(
        files_verified=len(combined),
        bytes_verified=int(combined.bytes.sum()),
        manifest_sha256=sha256_file(manifest_path),
        covered_metrics_supplement={
            "previous_manifest_sha256": before,
            "added_files": appended,
            "reason": "complete required covered-only evidence, no model rerun",
        },
    )
    write_json(backup_verification, backup / "backup_verification.json")
    write_json(backup_verification, verification_path)
    print(
        json.dumps(
            {
                "covered_seeds_verified": 3,
                "added_files": len(appended),
                "backup_files_verified": len(combined),
                "backup": str(backup),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
