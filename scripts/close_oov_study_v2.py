"""Finalize V2-04 lineage checks, exposure, report and evidence-backed checklist."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from adaptive_lad.config import load_yaml
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def verify_lineage(config: dict, control: Path) -> dict:
    results = {}
    for dataset, spec in config["datasets"].items():
        requests = pd.read_parquet(control / dataset / "requests_label_free.parquet")
        if dataset == "thunderbird":
            frame = pd.read_parquet(
                ROOT / spec["events"],
                columns=["source_line", "template_id", "split"],
                filters=[("split", "in", ["train", "detector_validation"])],
            )
            train = frame[frame.split == "train"]
            horizon = int(train.source_line.max())
            train_ids = set(train.template_id)
            first = frame.groupby("template_id").source_line.min().to_dict()
        else:
            train = pq.read_table(
                ROOT / spec["sessions"],
                columns=["template_ids", "source_lines"],
                filters=[("split", "==", "train")],
            )
            train_ids = {
                f"HF_D{int(i):08d}"
                for i in np.unique(
                    train.column("template_ids").combine_chunks().flatten().to_numpy()
                )
            }
            horizon = int(train.column("source_lines").combine_chunks().flatten().to_numpy().max())
            all_ids = pq.read_table(
                ROOT / spec["sessions"], columns=["template_ids", "source_lines"]
            )
            flat = pd.DataFrame(
                {
                    "id": all_ids.column("template_ids").combine_chunks().flatten().to_numpy(),
                    "source": all_ids.column("source_lines").combine_chunks().flatten().to_numpy(),
                }
            )
            first = {
                f"HF_D{int(i):08d}": int(n) for i, n in flat.groupby("id").source.min().items()
            }
        for row in requests.itertuples(index=False):
            expected = (
                "train_seen_excluded_from_normal_fit"
                if row.template_id in train_ids
                else (
                    "parser_cluster_created_after_train_source_cutoff"
                    if first[row.template_id] > horizon
                    else "preexisting_parser_id_outside_available_train_traces"
                )
            )
            assert row.first_parser_source_line == first[row.template_id]
            assert row.lineage == expected and row.train_parser_id_seen == (
                row.template_id in train_ids
            )
        results[dataset] = {
            "source_horizon": horizon,
            "all_train_parser_ids": len(train_ids),
            "requests_verified": len(requests),
            "first_occurrences_recomputed": True,
            "block_availability_is_retrospective": dataset == "hdfs_v1",
        }
    write_json(results, control / "lineage_verification.json")
    return results


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/oov_study_v2.yaml")
    control = ROOT / config["controls"]
    verified = json.loads((control / "verification.json").read_text())
    assert verified["status"] == "verified" and verified["evaluations"] == 6
    quality = json.loads((control / "quality/summary.json").read_text())
    assert quality["passed"]
    lineages = verify_lineage(config, control)
    decision = json.loads((control / "decision.json").read_text())
    catalogues = {
        d: json.loads((control / d / "catalogue_freeze.json").read_text())
        for d in config["datasets"]
    }
    write_json(
        {
            **environment_manifest(),
            "decisions": decision["decisions"],
            "variant": config["variant"],
            "config": "configs/experiments/oov_study_v2.yaml",
            "config_sha256": sha256_file(ROOT / "configs/experiments/oov_study_v2.yaml"),
            "execution_freeze_sha256": sha256_file(control / "freeze.json"),
            "catalogue_versions": catalogues,
            "seeds": config["seeds"],
            "normalization_code_sha256": sha256_file(
                ROOT / "src/adaptive_lad/experiments/oov_study.py"
            ),
            "initial_current_vocabulary_identical": True,
            "no_policy_adoption": True,
            "full_fits": 0,
        },
        ROOT / "docs/oov_variant_decision_v2.json",
    )
    ledger = pd.read_csv(ROOT / "docs/baseline_exposure_v2.csv").fillna("")
    ledger["additional_exposure_v2_04"] = ""
    new_rows = []
    for dataset in config["datasets"]:
        new_rows.append(
            {
                "dataset": dataset,
                "subset": "V2_04_catalogue_and_OOV_diagnostic",
                "identity": "frozen normal train + detector-validation; same V2-03 population",
                "fit": "normal train signature catalogue only;no detector fit/SGD",
                "tune": "one preregistered normalizer, rejected;no post-result variant search",
                "labels_eda": "offline catalogue-lineage and group audit;HDFS block truth only",
                "prediction_metrics": "three paired seed evaluations;all predictions unchanged",
                "adaptation": "none",
                "v2_eligibility": "diagnostic/development only",
                "evidence": "reports/oov_study_v2.md;" + config["controls"] + "/verification.json",
                "additional_exposure_v2_04": "raw OOV signature audit;HDFS full numeric ID/source "
                "metadata for first occurrences;policy/holdout unscored",
            }
        )
    ledger = pd.concat([ledger, pd.DataFrame(new_rows)], ignore_index=True).fillna("")
    write_table(ledger, ROOT / "docs/oov_exposure_v2.csv")
    report_path = ROOT / "reports/oov_study_v2.md"
    report = report_path.read_text(encoding="utf-8")
    assert "## Kiểm chứng cuối và bảo toàn" not in report
    report += (
        "\n\n## Kiểm chứng cuối và bảo toàn\n\n"
        f"Catalogue có {catalogues['thunderbird']['eligible_signatures']:,} "
        "chữ ký train đủ điều kiện "
        f"ở Thunderbird và {catalogues['hdfs_v1']['eligible_signatures']:,} ở HDFS; "
        "không phải catalogue rỗng. Chỉ 48 Thunderbird requests có chữ ký trùng nhiều ID, "
        "bị reject thay vì ép chọn; 2.040 Thunderbird và 953 HDFS không có train signature.\n\n"
        f"{quality['pytest']}; Ruff check/format, mypy 37 source files, 47 YAML configs đạt. "
        "Sáu parent checkpoints restore, sáu metric recounts, source/raw-signature checks "
        "và first-occurrence lineage recomputation đạt. Model state/vocabulary không đổi. "
        "Resource sampling đo actual Python worker PID; không phát hiện vượt budget.\n\n"
        "[Exposure r4](../docs/oov_exposure_v2.csv), "
        "[variant decision](../docs/oov_variant_decision_v2.json), "
        "[backup verification](../docs/v2_04_backup_verification.json). "
        "E là backup cùng máy; predecessor packages được nêu rõ để phục hồi.\n"
    )
    report_path.write_text(report, encoding="utf-8")
    checklist_path = ROOT / "docs/checklist_external_validation_v2.md"
    text = checklist_path.read_text(encoding="utf-8")
    assert "V2-04/06/07 chưa thực hiện." in text
    text = text.replace("V2-03 hoàn tất 6/6, ", "V2-03 hoàn tất 6/6, V2-04 hoàn tất 6/6, ", 1)
    text = text.replace("V2-04/06/07 chưa thực hiện.", "V2-06/07 chưa thực hiện.", 1)
    for i in range(1, 7):
        old = f"- [ ] **V2-04.{i}**"
        assert old in text
        text = text.replace(old, f"- [x] **V2-04.{i}**", 1)
    evidence = """
**Evidence 19/11/2026 — V2-04:** [OOV report](../reports/oov_study_v2.md),
[protocol](oov_study_protocol_v2.md), [decision](oov_variant_decision_v2.json),
`configs/experiments/oov_study_v2.yaml`, `artifacts/v2_plan/04/oov_study_v2_r1/`.
Seeds101/202/303; code/config/data hashes trong freeze trước catalogue/scoring.

- 04.1: TB56/HDFS21 OOV parser IDs. Train-seen nhưng excluded khỏi normal fit:
  TB2 IDs/10 events; HDFS17 IDs/943 memberships. Parser mới sau source horizon:
  TB54 IDs/2.078 events; HDFS2 IDs/2 memberships; HDFS2 IDs/8 memberships là preexisting
  parser IDs ngoài available train traces. First-source recomputation đạt. Chưa coi
  unresolved canonical signatures là semantic novelty ground truth.
- 04.2: bốn initial groups giữ nguyên denominators, initial/current vocabulary979/18
  không đổi; HDFS truth theo block/OOV presence, không gán block truth cho event truth.
- 04.3: một variant frozen/domain — narrow parameter signature, normal-train-only,
  exact component/signature, >=5 quan sát, >=2 host/block, unique train template.
  Alias chỉ current target trong original logits/context, không thay history/SGD.
- 04.4: N/A admission/quarantine vì variant không có nhánh này. Regression checks:
  repeated unknown không mở catalogue, future observations không sửa mapping,
  severity/status/count giữ nguyên; recurrence audit không dùng làm normal GT.
- 04.5: đủ6 evaluations,0 new detector fits;0/2.088 TB và0/953 HDFS aliases accepted.
  Predictions/known decisions/coverage100% giữ nguyên; groups, FP/FN, bounds, request
  lineage, raw signature proof và source labels joined offline đã lưu. Wait0;
  selected contamination N/A vì không selection/admission/SGD. TB anomaly-OOV18<50,
  HDFS normal-OOV3<100: safety/improvement nhóm này inconclusive, không pass.
- 04.6: reject variant cả2 domains vì không cải thiện OOV FPR, baseline gates vẫn fail.
  TB loại hết normal-OOV FP vẫn FPR2,21–4,43% từng seed; HDFS OOV-only contrast không
  sửa FN known-only, recall tối đa54,26% mean. Không nới normalizer/support sau kết quả.

**Trạng thái:** hoàn tất6/6 phạm vi audit/variant đã đăng ký, là negative/no-op result,
không phải OOV đã được giải quyết. [Exposure r4](oov_exposure_v2.csv);83 tests và
quality logs trong controls. Backup E với SHA-256 readback: `v2_04_backup_verification.json`.
V2-06 chưa đủ prerequisites; V2-07 chưa thực hiện. Holdout/policy-val vẫn chưa score.

"""
    text = text.replace("## V2-05 —", evidence + "## V2-05 —", 1)
    checklist_path.write_text(text, encoding="utf-8")
    with (ROOT / "checklist.md").open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Cập nhật 19/11/2026 — V2-04 OOV audit\n\n"
            "Hoàn tất6/6 V2-04: train-only parameter-signature variant được freeze và "
            "đánh giá trên3 seeds/domain, không fit/SGD/admission. Không alias nào đủ điều kiện "
            "(TB0/2.088,HDFS0/953 memberships); predictions giữ nguyên, reject variant. "
            "[Report](reports/oov_study_v2.md), [decision](docs/oov_variant_decision_v2.json), "
            "[checklist V2](docs/checklist_external_validation_v2.md). Baseline gates còn fail; "
            "V2-06 chưa mở. Holdout/policy-validation chưa score, HDFS offline exploratory. "
            "Backup E: `docs/v2_04_backup_verification.json`.\n"
        )
    write_json(
        {
            **environment_manifest(),
            "stage": "V2-04",
            "tasks_complete": 6,
            "verification": verified,
            "quality": quality,
            "lineage_verification": lineages,
            "report_pipeline": {
                str(p.relative_to(ROOT)): sha256_file(p)
                for p in [Path(__file__), ROOT / "scripts/build_oov_study_v2.py"]
            },
            "future_stages_unexecuted": ["V2-06", "V2-07"],
        },
        control / "completion.json",
    )
    print("V2-04 CHECKLIST / EXPOSURE / REPORT COMPLETE", flush=True)


if __name__ == "__main__":
    main()
