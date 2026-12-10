"""Preserve completed approved V2R scope and verify a new same-machine E backup."""

from __future__ import annotations

import csv
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from adaptive_lad.io import sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "artifacts/v2r/analysis_2026-12-04_r1"
CONTROL = ROOT / "artifacts/v2r/01/baseline_followup_v2r_r1"
MUTABLE = [
    "checklist.md",
    "docs/checklist_external_validation_v2.md",
    "docs/checklist_baseline_followup_v2.md",
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    verification = read(ANALYSIS / "verification.json")
    assert verification["status"] == "verified" and verification["metric_recounts"] == 26
    assert set(verification["decisions"].values()) == {"no_adoption"}
    backup_record = ROOT / "docs/v2r_results_backup_verification.json"
    if backup_record.exists():
        raise FileExistsError(backup_record)
    freeze = read(CONTROL / "freeze.json")
    for name, digest in {**freeze["sealed_files"], **freeze["inputs"]}.items():
        assert sha256_file(ROOT / name) == digest, name
    old = read(ROOT / "docs/v2_baseline_preservation.json")
    inventory = Path(old["control_root"]) / "baseline_inventory.csv"
    index = {}
    with inventory.open(encoding="utf-8", newline="") as handle:
        index.update({row["path"]: row["sha256"] for row in csv.DictReader(handle)})
    guard = read(CONTROL / "predecessor_guard.json")
    for package in guard["packages"][1:]:
        with (Path(package) / "payload_manifest.csv").open(encoding="utf-8", newline="") as f:
            index.update({row["path"]: row["sha256"] for row in csv.DictReader(f)})
    preserved = 0
    for name, digest in index.items():
        if name.replace("\\", "/") not in MUTABLE:
            assert sha256_file(ROOT / name) == digest, name
            preserved += 1
    write_json(
        {
            "status": "verified",
            "protected_files": preserved,
            "mismatches": 0,
            "sealed_execution_and_inputs": len(freeze["sealed_files"]) + len(freeze["inputs"]),
            "mutable_progress_docs": MUTABLE,
        },
        ANALYSIS / "preservation.json",
    )
    readiness = {
        "status": "no_adoption_both_domains",
        "reported_on": "2026-12-04",
        "baseline_decisions": verification["decisions"],
        "adopted_baseline": None,
        "gates": {"each_run_maximum_fpr": 0.01, "minimum_recall": 0.8, "minimum_coverage": 0.99},
        "operator_validated_for_new_scores": False,
        "policy_readiness": False,
        "hdfs_scope": "offline complete recorded-trace classification",
        "controlled_adaptation_ground_truth": "Not established for external domains",
        "deferred": [
            "V2R-04.3/04.4 sampler retraining/results",
            "V2R-05 new family",
            "operator/reference/trigger validation",
            "policy matrix",
            "holdout scoring",
        ],
        "reason": "Approved r1 finite grid exhausted; no candidate meets every-run gates. "
        "Coverage deficits support a future registered hypothesis, not causal proof.",
        "candidate_config_state_sha256": {
            name: digest
            for name, digest in freeze["sealed_files"].items()
            if "baseline_followup" in name
        },
        "actual_incremental": {
            "fits": 2,
            "evaluations": 26,
            "tb_forward_passes": 0,
            "training_only_audit_jobs": 2,
        },
        "cumulative": {
            "baseline_fits": 14,
            "baseline_evaluations": 85,
            "baseline_plus_oov_evaluations": 91,
            "historical_update_arms_separate": 15,
        },
    }
    write_json(readiness, ROOT / "docs/baseline_followup_decision_v2r.json")
    path = ROOT / MUTABLE[2]
    text = path.read_text(encoding="utf-8")
    assert "**4/27 đầu việc đã thực hiện**" in text
    tasks = (
        [f"02.{i}" for i in range(1, 5)]
        + [f"03.{i}" for i in range(1, 6)]
        + ["04.1", "04.2"]
        + [f"06.{i}" for i in range(1, 5)]
        + ["07.1", "07.2"]
    )
    for task in tasks:
        needle = f"- [ ] **V2R-{task}**"
        assert needle in text
        text = text.replace(needle, f"- [x] **V2R-{task}**", 1)
    text = text.replace("**4/27 đầu việc đã thực hiện**", "**21/27 đầu việc đã thực hiện**", 1)
    text = text.replace(
        "V2R-02/03/04 chưa chạy, không có fit/evaluation mới trên dữ liệu nghiên cứu.",
        "Cập nhật04/12/2026: V2R-02/03 và04.1 audit đã chạy; thêm2 fits/26 evaluations.\n"
        "Cả hai domain no-adoption; sampler/model-family experiments deferred.",
        1,
    )
    text += """

## Cập nhật 04/12/2026 — Scope đã được người dùng xác nhận cho tiếp tục

[Kết quả](../reports/baseline_followup_results_v2r.md),
[decision/readiness](baseline_followup_decision_v2r.json),
[exposure revision mới](baseline_followup_exposure_v2r.csv).

-02:18 cached-NLL evaluations,0fits/forwards. NLL×2 F1mean0,947326; recall99,4807%;
  meanFPR0,8960%, nhưng seeds101/202 FPR1,0370%/1,0107%. No-adoption từng-seed gate.
-03:2 actual deterministic PCA fits/8evaluations. q0,95 recall97,8286% nhưngFPR2,8001%;
  q0,99 đạtFPR nhưng recall47,93–49,24%. Không feature view nào đủ gate.
-04.1:2training-only audits; TB mất170/979train templates, HDFS giữ18/18 nhưng
  thiếu context/block sampling coverage. Hash64 không chứng minh uniqueness tuyệt đối.
-04.2:đã quyết định chưa mở retraining trong r1. Có deficits cần điều tra, chưa có
  evidence nhân quả; sampler rule/budget mới chưa đăng ký.04.3/04.4 giữ mở/deferred.
-05:cả3tasks deferred, không mở family mới trong scope được phép. Chưa đánh dấu x.
-06:đánh giá readiness hoàn tất theo nhánh failure:không chọn/freeze baseline mới,
  không đổi gates. Operator/reference/availability/adaptationGT chưa sẵn sàng;
  V2-06,policy-validation,HDFS exploratory-eval vàTB holdout chưa mở.
-07:report,26metric/104group recounts,42paired checks,exposure vàpreservation đã có.
  Cumulative baseline14fits/85evals; baseline+OOV91evals;15historicalarms ghi riêng.
  Backup/readback được ghi tại `v2r_results_backup_verification.json` sau khi hoàn tất.

Các đoạn Evidence19/11 ở trên mô tả mốc freeze lịch sử, không phải trạng thái thực thi hiện tại.
Checklist còn5tasks conditional/deferred sau khi backup hoàn tất; không gọi27/27.
"""
    path.write_text(text, encoding="utf-8")
    main_path = ROOT / MUTABLE[1]
    main_text = main_path.read_text(encoding="utf-8").replace(
        "**Vòng bổ sung đã lập kế hoạch, chưa thực hiện:**",
        "**Vòng bổ sung đã chạy scope NLL/PCA/coverage ngày04/12/2026:**",
    )
    main_text += "\n\n### V2R kết quả04/12/2026\n\n" + (
        "[Report](../reports/baseline_followup_results_v2r.md):2fits/26evals và2train-only audits; "
        "no-adoption cả hai domain theo gates cũ. V2R-04 sampler và05 family deferred; "
        "V2-06 chưa chạy. Policy-validation/holdout giữ chưa score. "
        "[Readiness](baseline_followup_decision_v2r.json); "
        "[backup](v2r_results_backup_verification.json). V2 lịch sử31/41 giữ nguyên; "
        "tiến độ bổ sung xem checklistV2R.\n"
    )
    main_path.write_text(main_text, encoding="utf-8")
    with (ROOT / MUTABLE[0]).open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Cập nhật04/12/2026 — V2R kết quả sau khi được phép tiếp tục\n\n"
            "[Report](reports/baseline_followup_results_v2r.md), "
            "[checklist](docs/checklist_baseline_followup_v2.md). "
            "Đã chạy18TB NLL evaluations,2PCA fits/8HDFS evaluations,2coverage audits. "
            "NLL cải thiệnF1 nhưng2/3seeds trượtFPR1%; PCA chưa đủFPR/recall gates. "
            "No-adoption cả hai; không mởsampler/family/operator/policy/holdout. "
            "BackupE cùng máy:[verification](docs/v2r_results_backup_verification.json).\n"
        )
    paths = set()
    for folder in [
        "src",
        "scripts",
        "configs",
        "tests",
        "docs",
        str(CONTROL.relative_to(ROOT)),
        str(ANALYSIS.relative_to(ROOT)),
        "artifacts/thunderbird/v2r/baseline_followup_v2r_r1/calibrate",
        "artifacts/hdfs_v1/v2r/baseline_followup_v2r_r1/count",
        "artifacts/training_audit/v2r/baseline_followup_v2r_r1/coverage",
    ]:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        )
    paths.update(
        ROOT / name
        for name in [
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "reports/baseline_followup_results_v2r.md",
            "reports/baseline_followup_freeze_v2r.md",
            "reports/tables/baseline_followup_v2r_summary.csv",
            "reports/tables/baseline_followup_v2r_coverage.csv",
            "reports/figures/baseline_followup_v2r_frontier.png",
        ]
    )
    base = Path("E:/backups").resolve()
    total = sum(p.stat().st_size for p in paths)
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    destination = (
        base
        / "adaptive-lad/v2r-results"
        / datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%dT%H%M%S%z")
    ).resolve()
    assert base in destination.parents and not destination.exists()
    destination.mkdir(parents=True)
    for source in sorted(paths):
        target = destination / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source)
    # Complete backup checkbox only after a successful payload readback, then snapshot final docs.
    text = path.read_text(encoding="utf-8").replace(
        "**21/27 đầu việc đã thực hiện**", "**22/27 đầu việc đã thực hiện**", 1
    )
    text = text.replace("- [ ] **V2R-07.3**", "- [x] **V2R-07.3**", 1)
    path.write_text(text, encoding="utf-8")
    shutil.copy2(path, destination / path.relative_to(ROOT))
    rows = []
    for source in sorted(paths):
        digest = sha256_file(source)
        assert sha256_file(destination / source.relative_to(ROOT)) == digest
        rows.append(
            dict(
                path=source.relative_to(ROOT).as_posix(), bytes=source.stat().st_size, sha256=digest
            )
        )
    assert len(re.findall(r"^- \[x\]", text, flags=re.MULTILINE)) == 22
    write_table(pd.DataFrame(rows), destination / "payload_manifest.csv")
    result = dict(
        destination=str(destination),
        files_verified=len(rows),
        bytes_verified=sum(r["bytes"] for r in rows),
        mismatches=0,
        manifest_sha256=sha256_file(destination / "payload_manifest.csv"),
        method="source SHA-256 before/after copy and destination readback",
        protected_files_unchanged=preserved,
        off_machine=False,
        followup_progress="22/27",
        actual_incremental=readiness["actual_incremental"],
        required_upstream_packages=[
            read(ROOT / "docs/v2r_01_backup_verification.json")["destination"],
            *guard["packages"],
        ],
        scope=(
            "Completed NLL/PCA/coverage outputs, source/control/report; "
            "old input data referenced upstream"
        ),
    )
    write_json(result, backup_record)
    write_json(result, destination / "backup_verification.json")
    write_json(
        {
            **verification,
            "status": "complete_approved_scope",
            "backup": result,
            "deferred_tasks": 5,
        },
        ANALYSIS / "completion.json",
    )
    # Completion record is an additional verified sidecar to avoid a circular manifest hash.
    shutil.copy2(ANALYSIS / "completion.json", destination / "completion.json")
    assert sha256_file(ANALYSIS / "completion.json") == sha256_file(destination / "completion.json")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
