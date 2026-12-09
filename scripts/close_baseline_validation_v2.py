"""Publish V2-03 exposure, frozen baseline decision and evidence-backed checklist."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/baseline_validation_v2.yaml")
    control = ROOT / config["controls"]
    verified = json.loads((control / "verification.json").read_text())
    assert verified["status"] == "verified" and verified["metric_rows"] == 59
    decision = json.loads((control / "baseline_decision.json").read_text())
    summary = pd.read_csv(ROOT / "reports/tables/baseline_validation_v2_summary.csv")
    quality = json.loads((control / "quality/summary.json").read_text())
    assert quality["passed"]
    resources = json.loads((control / "worker_tree_resources.json").read_text())
    assert not resources["budget_exceeded"]
    report_path = ROOT / "reports/baseline_validation_v2.md"
    report = report_path.read_text(encoding="utf-8")
    assert "## Quality và bảo toàn" not in report
    report += (
        "\n## Quality và bảo toàn\n\n"
        f"{quality['pytest']}; Ruff check/format đạt, mypy36 source files đạt, "
        "46 YAML configs parse được. Unique12 checkpoints restore và sample predictions/context "
        "lineage verified;59 metrics independent recount.\n\n"
        "Giữ tối đa2 dispatched CPU workers,1 Torch thread/worker. "
        f"RAM worker-tree sampled peak từ khi observer bổ sung chạy: "
        f"{resources['maximum_sampled_worker_tree_rss'] / 1024**3:.3f}GiB. "
        "Supervisor ban đầu chỉ đo Windows venv launcher, chưa đo descendants; không dùng các "
        "launcher-only samples để chứng nhận RAM model, không chứng nhận peak toàn lượt trước "
        "observer. Source observer thực thi được giữ riêng trước lint-only cleanup.\n\n"
        "[Exposure r3](../docs/baseline_exposure_v2.csv), "
        "[baseline freeze](../docs/baseline_detector_freeze_v2.json). "
        "V1/V2 predecessors được kiểm tra theo manifests trước đóng backup. "
        "[Backup verification](../docs/v2_03_backup_verification.json) ghi destination, "
        "file counts và SHA-256 readback. E là bản sao cùng máy; incremental package cần "
        "các predecessor packages được nêu trong verification.\n"
    )
    report_path.write_text(report, encoding="utf-8")
    # R1 and R2 remain immutable historical exposure records.
    ledger = pd.read_csv(ROOT / "docs/validation_exposure_v2.csv").fillna("")
    ledger["additional_exposure_v2_03"] = ""
    additions = []
    for dataset in config["datasets"]:
        if dataset == "thunderbird":
            train_id = "source lines1-2000000;1993410 normal fit rows;300k sampled targets/fit"
            val_id = "source lines2000001-4000000;2m events;156363 anomalies"
        else:
            train_id = (
                "114922 assigned train blocks;108683 normal fit;2589194 events;300k targets/fit"
            )
            val_id = "114932 assigned detector-validation blocks;2579 anomalous"
        for role, identity, fit, tune, scores in [
            (
                "V2_03_normal_train",
                train_id,
                "6 fits:2 contexts x3 seeds;normal only",
                "no validation refit",
                "train-only NLL scale;normal sampled targets saved",
            ),
            (
                "V2_03_detector_validation",
                val_id,
                "none",
                "frozen8-grid settings plus registered contrasts/OOV-only;all3seeds selection",
                "all predictions/metrics observed;development only",
            ),
        ]:
            additions.append(
                {
                    "dataset": dataset,
                    "subset": role,
                    "identity": identity,
                    "fit": fit,
                    "tune": tune,
                    "labels_eda": "previously exposed;offline metric truth only",
                    "prediction_metrics": scores,
                    "adaptation": "none",
                    "v2_eligibility": "development/exploratory;not independent confirmatory",
                    "evidence": "reports/baseline_validation_v2.md;"
                    + config["controls"]
                    + "/verification.json",
                    "additional_exposure_v2_03": "completed V2-03;"
                    "policy-validation/holdout unscored",
                }
            )
    ledger = pd.concat([ledger, pd.DataFrame(additions)], ignore_index=True).fillna("")
    write_table(ledger, ROOT / "docs/baseline_exposure_v2.csv")
    snapshots = {}
    for dataset in config["datasets"]:
        checkpoints = []
        root = ROOT / config["output"].format(dataset=dataset)
        for path in sorted(root.glob("seed*/L[12]0/initial/state.json")):
            state = json.loads(path.read_text())
            checkpoints.append(
                {
                    "path": str(path.parent.relative_to(ROOT)),
                    "fingerprint": state["fingerprint"],
                    "state_sha256": sha256_file(path),
                    "weights_sha256": sha256_file(path.parent / "weights.pt"),
                }
            )
        snapshots[dataset] = {
            **decision["decisions"][dataset],
            "checkpoint_catalog": checkpoints,
            "fixed_anchor_config": {
                **load_yaml(ROOT / config["detector_config"]),
                **config["training"],
                "sequence_length": 10,
                "top_k": 9,
            },
            "selection_summary": summary[summary.dataset == dataset]
            .astype(object)
            .where(pd.notna(summary[summary.dataset == dataset]), None)
            .to_dict("records"),
        }
    write_json(
        {
            **environment_manifest(),
            "decision": snapshots,
            "seeds": config["seeds"],
            "source_config": "configs/experiments/baseline_validation_v2.yaml",
            "source_config_sha256": sha256_file(
                ROOT / "configs/experiments/baseline_validation_v2.yaml"
            ),
            "execution_freeze_sha256": sha256_file(control / "freeze.json"),
            "report_pipeline": {
                str(p.relative_to(ROOT)): sha256_file(p)
                for p in [ROOT / "scripts/build_baseline_validation_v2.py", Path(__file__)]
            },
            "selection_split": "detector_validation_only",
            "no_refit": True,
            "OOV_rules_unchanged": True,
            "adaptation": False,
            "policy_matrix_authorized_by_this_freeze": False,
        },
        ROOT / "docs/baseline_detector_freeze_v2.json",
    )
    checklist_path = ROOT / "docs/checklist_external_validation_v2.md"
    checklist = checklist_path.read_text(encoding="utf-8")
    old = (
        "**V2-01 hoàn tất 5/5, V2-02 hoàn tất 7/7 thiết kế, "
        "V2-05 hoàn tất 7/7 scope diagnostic**;\n"
        "V2-03/04/06/07 chưa thực hiện."
    )
    new = (
        "**V2-01 hoàn tất 5/5, V2-02 hoàn tất 7/7 thiết kế, V2-03 hoàn tất 6/6, "
        "V2-05 hoàn tất 7/7 scope diagnostic**;\nV2-04/06/07 chưa thực hiện."
    )
    assert old in checklist and "Evidence 19/11/2026 — V2-03" not in checklist
    checklist = checklist.replace(old, new, 1)
    for index in range(1, 7):
        old_task = f"- [ ] **V2-03.{index}**"
        assert old_task in checklist
        checklist = checklist.replace(old_task, f"- [x] **V2-03.{index}**", 1)
    evidence = """
**Evidence 19/11/2026 — V2-03:** [baseline report](../reports/baseline_validation_v2.md),
[protocol](baseline_validation_protocol_v2.md),
[baseline decision/checkpoints](baseline_detector_freeze_v2.json),
`configs/experiments/baseline_validation_v2.yaml` và
`artifacts/v2_plan/03/baseline_validation_v2_r1/`.

- 03.1: fixed-V1 hyperparameter anchor L10/k9 được refit normal train V2; không gọi
  checkpoint V1 transfer. Adaptation tắt, top-k/context contrasts pairing cùng weights.
- 03.2: OOV-only cùng vocabulary/population, deterministic1 evaluation/domain;
  template-frequency deferred đúng scope, không thêm detector family.
- 03.3: freeze trước fit: contexts10/20, top-k1/3/5/9, five epochs/cap300k,
  seeds101/202/303 và gate/tie rule.12 fits,48 grid+9 contrasts+2 OOV=59 evaluations;
  training budget cố định, không tune seed. Smoke retained, không fit lặp.
- 03.4: Thunderbird reset-window vs continuous causal same-host history trên cùng
  parent weights; warm chỉ prior observed train không đọc label cho inference.
  Context/padding/host/boundary coverage và actual sample arrays đã lưu.
- 03.5: HDFS dựng lại đủ575.061 traces từ raw,423.689 retained sequences khớp V1,
  source memberships disjoint. Prefix-only và fraction>=0.10 contrasts tách riêng;
  short-known abstention explicit, metrics toàn population và coverage/length groups.
- 03.6: per-seed precision/recall/F1/FPR/support/OOV/runtime/variance,59 metric recounts
  và12 unique checkpoint restores đạt. Quyết định gate được ghi trong report/JSON;
  nếu không eligible thì no-adoption, không nới gate hoặc tự mở adaptation.

**Trạng thái:** hoàn tất6/6 đánh giá baseline theo phạm vi; không đồng nghĩa đạt gate.
Chỉ detector-validation dùng selection; policy-validation, HDFS exploratory-eval và
Thunderbird holdout chưa score. HDFS offline exploratory, anomaly-OOV TB n18 chưa đủ
subgroup recall claim. [Exposure r3](baseline_exposure_v2.csv), quality/backup ở
`artifacts/v2_plan/03/baseline_validation_v2_r1/quality/` và `v2_03_backup_verification.json`.
Giám sát RAM ban đầu chỉ đo Windows launcher; observer bổ sung đo descendants từ thời
điểm phát hiện, không chứng nhận peak toàn lượt trước đó. Không thay execution model code.

"""
    checklist = checklist.replace("## V2-04 —", evidence + "## V2-04 —", 1)
    checklist_path.write_text(checklist, encoding="utf-8")
    root_checklist = ROOT / "checklist.md"
    with root_checklist.open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Cập nhật 19/11/2026 — V2-03 baseline validation\n\n"
            "Đã hoàn tất6/6 V2-03:12 normal-train fits,59 logical evaluations; "
            "grid top-k/context, OOV-only và context/prefix/aggregation contrasts. "
            "[Report](reports/baseline_validation_v2.md), "
            "[decision/checkpoints](docs/baseline_detector_freeze_v2.json), "
            "[checklist V2](docs/checklist_external_validation_v2.md). "
            "Selection chỉ detector-validation, giữ gates FPR≤1%/recall≥80%/coverage≥99%. "
            "Kết quả không đạt gate vẫn được giữ; không tự bật adaptation. "
            "Policy-validation và Thunderbird holdout chưa score; HDFS offline exploratory. "
            "Backup E: `docs/v2_03_backup_verification.json` (cùng máy).\n"
        )
    write_json(
        {
            **environment_manifest(),
            "stage": "V2-03",
            "complete_tasks": 6,
            "evidence": verified,
            "exposure_revision": "docs/baseline_exposure_v2.csv",
            "future_stages_unexecuted": ["V2-04", "V2-06", "V2-07"],
        },
        control / "completion.json",
    )
    print("V2-03 CHECKLIST / EXPOSURE / BASELINE FREEZE COMPLETE", flush=True)


if __name__ == "__main__":
    main()
