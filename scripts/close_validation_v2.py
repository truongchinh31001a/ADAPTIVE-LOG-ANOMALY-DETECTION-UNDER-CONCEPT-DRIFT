"""Close exploratory V2-07 from saved evidence; no scientific fitting or scoring."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "artifacts/v2_plan/07/final_validation_v2_r1"
MUTABLE = {
    "checklist.md",
    "docs/checklist_external_validation_v2.md",
    "docs/checklist_baseline_followup_v2.md",
}
RECORDS = [
    "v2_baseline_preservation.json",
    "v2_02_05_backup_verification.json",
    "v2_03_backup_verification.json",
    "v2_04_backup_verification.json",
    "v2r_01_backup_verification.json",
    "v2r_results_backup_verification.json",
    "coverage_sampling_backup_v2r_r2.json",
    "semantic_lsa_backup_v2r_r3.json",
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def contained(base, relative):
    result = (base / relative).resolve()
    if base.resolve() not in result.parents:
        raise ValueError(f"Path escapes scope: {relative}")
    return result


def audit():
    if CONTROL.exists():
        raise FileExistsError(CONTROL)
    CONTROL.mkdir(parents=True)
    packages = []
    latest = {}
    file_checks = 0
    bytes_checked = 0
    for number, name in enumerate(RECORDS):
        record_path = ROOT / "docs" / name
        record = read(record_path)
        destination = Path(
            record["backup_root"] if number == 0 else record["destination"]
        ).resolve()
        assert Path("E:/backups").resolve() in destination.parents
        manifest = destination / (
            "metadata/baseline_inventory.csv" if number == 0 else "payload_manifest.csv"
        )
        expected = record["inventory_sha256"] if number == 0 else record["manifest_sha256"]
        assert sha256_file(manifest) == expected
        payload = destination / "payload" if number == 0 else destination
        rows = pd.read_csv(manifest)
        print(f"VERIFY archive{number + 1}/8:{destination.name}, {len(rows)}files", flush=True)
        for i, row in enumerate(rows.itertuples(index=False)):
            target = contained(payload, row.path)
            assert target.is_file() and target.stat().st_size == int(row.bytes), target
            assert sha256_file(target) == row.sha256, target
            canonical = Path(row.path).as_posix()
            latest[canonical] = {
                "path": canonical,
                "bytes": int(row.bytes),
                "sha256": row.sha256,
                "backup_path": str(target),
                "package": str(destination),
            }
            file_checks += 1
            bytes_checked += int(row.bytes)
            if (i + 1) % 750 == 0:
                print(f"  readback {i + 1}/{len(rows)}", flush=True)
        packages.append(
            {
                "order": number + 1,
                "record": record_path.relative_to(ROOT).as_posix(),
                "record_sha256": sha256_file(record_path),
                "package": str(destination),
                "payload_root": str(payload),
                "manifest": str(manifest),
                "manifest_sha256": expected,
                "files_verified": len(rows),
                "bytes_verified": int(rows.bytes.sum()),
            }
        )
        print(f"ARCHIVE OK {number + 1}/8", flush=True)
    write_table(pd.DataFrame(packages), CONTROL / "archive_packages.csv")
    protected = []
    for i, (name, item) in enumerate(sorted(latest.items())):
        if name not in MUTABLE:
            source = contained(ROOT, name)
            assert (
                source.stat().st_size == item["bytes"] and sha256_file(source) == item["sha256"]
            ), name
            protected.append(item)
        if (i + 1) % 1000 == 0:
            print(f"SOURCE preserved {i + 1}/{len(latest)}", flush=True)
    write_table(pd.DataFrame(protected), CONTROL / "protected_source_index.csv")
    # The restore map includes historical progress docs; final payload overrides them.
    write_table(pd.DataFrame(list(latest.values())), CONTROL / "upstream_restore_index.csv")
    table_names = [
        "baseline_validation_v2_summary.csv",
        "baseline_followup_v2r_summary.csv",
        "coverage_sampling_v2r_r2_summary.csv",
        "semantic_lsa_v2r_r3_summary.csv",
    ]
    summaries = []
    for name in table_names:
        table = pd.read_csv(ROOT / "reports/tables" / name)
        assert table.eligible.eq(False).all(), name
        summaries.append(
            {
                "path": f"reports/tables/{name}",
                "sha256": sha256_file(ROOT / "reports/tables" / name),
                "configurations": len(table),
                "eligible": 0,
            }
        )
    holdout = read(
        ROOT / "artifacts/v2_plan/02/validation_design_v2_r1/thunderbird_holdout_reservation.json"
    )
    assert holdout["labels_opened"] is False and holdout["predictions_accessed"] is False
    decision = read(ROOT / "docs/semantic_lsa_decision_v2r_r3.json")
    assert decision["cumulative"]["baseline_fits"] == 20
    assert decision["cumulative"]["baseline_evaluations"] == 103
    assert decision["cumulative"]["baseline_plus_oov_evaluations"] == 109
    write_json(
        {
            **environment_manifest(),
            "status": "verified",
            "archive_packages": 8,
            "archive_payload_file_checks": file_checks,
            "archive_payload_bytes_read": bytes_checked,
            "protected_current_source_files": len(protected),
            "mismatches": 0,
            "all_frozen_candidate_summaries_no_eligible": summaries,
            "scientific_new_fits": 0,
            "new_logical_evaluations": 0,
            "new_model_forwards": 0,
            "new_holdout_or_policy_score_access": False,
            "historical_BGL_primary_checkpoint_identity_gap_not_resolved": True,
        },
        CONTROL / "audit.json",
    )
    print(
        f"AUDIT PASS:{file_checks}archive checks,{len(protected)}current files;0scientific runs",
        flush=True,
    )


def preserved():
    audit_data = read(CONTROL / "audit.json")
    assert audit_data["status"] == "verified" and audit_data["mismatches"] == 0
    for row in pd.read_csv(CONTROL / "protected_source_index.csv").itertuples(index=False):
        assert sha256_file(contained(ROOT, row.path)) == row.sha256, row.path


def links(path, pending=False):
    for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
        target = target.split("#")[0].strip("<>")
        if not target or "://" in target:
            continue
        resolved = (path.parent / target).resolve()
        if pending and resolved == ROOT / "docs/final_validation_v2_backup.json":
            continue
        assert resolved.is_file(), (path, target)


def publish():
    preserved()
    if (CONTROL / "publication_freeze.json").exists():
        raise FileExistsError(CONTROL / "publication_freeze.json")
    git_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    git_status = subprocess.check_output(["git", "status", "--porcelain=v1"], cwd=ROOT, text=True)
    (CONTROL / "git_status.txt").write_text(git_status, encoding="utf-8")
    readiness = {
        "reported_on": "2026-12-08",
        "classification": "exploratory_development_scope_closure",
        "selected_detectors": {"thunderbird": None, "hdfs_v1": None},
        "selected_update_operator": None,
        "each_run_gates": {
            "maximum_normal_fpr": 0.01,
            "minimum_anomaly_recall": 0.8,
            "minimum_coverage": 0.99,
        },
        "diagnostic_TB_NLL_x2": {
            "mean_f1": 0.9473258381395088,
            "mean_fpr": 0.008960006769228432,
            "mean_recall": 0.994806955609703,
            "per_seed_fpr": [0.010370262692710117, 0.0101071957223683, 0.0064025618926068],
            "eligible": False,
        },
        "operator_validation": False,
        "new_score_reference_trigger_calibration": False,
        "controlled_external_adaptation_ground_truth": False,
        "hdfs_online_completion_protocol": False,
        "V2_06_policy_matrix": "not_run_prerequisites_failed",
        "confirmatory_test": "not_run",
        "holdout": {
            "thunderbird": (
                "2005-12-01inclusive_to2005-12-08exclusiveUTC;reserved_unopened;support_unknown"
            ),
            "hdfs_v1": "no_independent_holdout_in_current_scope",
        },
        "scoring_unopened": [
            "policy_validation",
            "hdfs_exploratory_evaluation",
            "thunderbird_reserved_holdout",
        ],
        "checkpoint_strategy": (
            "Preserve every actual checkpoint and saved predictions; "
            "no adopted deployment checkpoint"
        ),
        "seeds": {
            "controlled_BGL_primary": [1101, 1202, 1303, 1404, 1505],
            "stress": [1101, 1202, 1303],
            "external_V1": [1101, 1202, 1303],
            "V2_development": [101, 202, 303],
            "PCA": "two actual deterministic fits; no artificial seed replications",
        },
        "current_capture_git_head": git_head,
        "workspace_dirty": bool(git_status.strip()),
        "new_scientific_work_today": {"fits": 0, "evaluations": 0, "model_forwards": 0},
        "V2_V2R_cumulative": {
            "detector_fits": 20,
            "baseline_evaluations": 103,
            "OOV_study_evaluations": 6,
            "combined_evaluations": 109,
            "historical_update_arms_separate": 15,
        },
        "V2R_scope": "27addressed;supervised05.3deferred/NA;no supervised experiment claimed",
        "historical_BGL_gaps": "Primary checkpoint/parser identity and telemetry gaps retained",
        "permission_scope": (
            "Current user instruction continues V2-07 closure; no new models/test access"
        ),
    }
    write_json(readiness, ROOT / "docs/final_validation_v2_decision.json")
    reproduction = """# Khôi phục phạm vi V2/V2R đã chốt

Ngày08/12/2026. Đây là gói tổng hợp source/control/report vàtham chiếu8payload cũ đã
readback SHA-256, không phải standalone copy mọi dataset. E cùng máy, không off-machine.

1. Giữ đủ8packages theo `archive_packages.csv` ởcontrol cuối, cùng gói đóng hiện tại.
2. Khôi phục vào một workspace trống riêng. Gói baseline đầu có source dưới `payload/`;
   các incremental packages có source ngay dưới package root. Không ghép nhầm hai layout.
3. Áp dụng packages theo thứ tự trong bảng, sau cùng payload của gói đóng cuối để nhận
   source/report/checklist mới. Không ghi đè workspace hiện tại để kiểm tra phục hồi.
4. Dùng `upstream_restore_index.csv` để tìm chính xác checkpoint/prediction/data ởgói
   nào, và`protected_source_index.csv` để kiểm tra SHA-256/bytes. Final payload manifest
   bổ sung source/control/report hiện tại; progress docs cũ được override bởi final payload.
5. Môi trường theo pyproject/uv.lock vàcác dependency snapshots đã lưu. Seed-specific
   checkpoints,config,training UIDs/arrays vàsaved predictions là evidence; không tự
   chạy các runner khi mục tiêu chỉ là đọc report. Old checkpoints đã có restore
   verification trong các lượt gốc; lượt đóng này chỉ kiểm tra bytes vàevidence.

Không chạy policy/holdout từ các lệnh ví dụ cũ: chưa có acceptedbaseline/operator
vàprotocol availability. Restore thành công không đồng nghĩa primary BGL historical
checkpoint identity đã được khôi phục. Không gọi workspace dirty/currentHEAD là
release commit chứa toàn bộ source mới; git-state capture đi cùng byte-level manifests.

Evidence: [report](../reports/final_validation_v2.md),
[readiness](final_validation_v2_decision.json),
[backup](final_validation_v2_backup.json). Các kết quả đều development/exploratory.
"""
    (ROOT / "docs/final_validation_v2_reproduction.md").write_text(reproduction, encoding="utf-8")
    path = ROOT / "docs/checklist_external_validation_v2.md"
    text = path.read_text(encoding="utf-8")
    assert len(re.findall(r"^- \[x\]", text, re.M)) == 31
    for i in range(1, 5):
        needle = f"- [ ] **V2-07.{i}**"
        assert needle in text
        text = text.replace(needle, f"- [x] **V2-07.{i}**", 1)
    text = text.replace("cập nhật **05/12/2026**", "cập nhật **08/12/2026**", 1)
    text = text.replace(
        "V2-06/07 chưa thực hiện.",
        "V2-06 giữ chưa chạy (5mục);V2-07 đangđóng exploratory(4/5,pendingbackup07.5).",
        1,
    )
    text += """

## Chốt08/12/2026 — V2-07 theo scope exploratory đã thực chạy

[Báo cáo cuối](../reports/final_validation_v2.md),
[readiness freeze](final_validation_v2_decision.json),
[RQ update](rq_traceability_v2_closure.md),[restore](final_validation_v2_reproduction.md).

-07.1:freeze archive/readiness của phạmvi thựcchạy,không tạo confirmatory test giả;
  TBholdout reserved/unopened supportunknown,HDFS chưa cóholdout độc lập.
-07.2:đối chiếu các ma trận đã đăng ký/chạy ởV2/V2R cùngquality/restore/recount logs;
  không tạo policy matrix hoặc modelruns mới. Lượt đóng0fits/0evals/0forwards.
-07.3/07.4:báo riêngBGL,V1transfer,V2development,A–E vàV2R;giữnegative/null outcomes,
  sample/unit/support vàhistorical primarycheckpoint gaps. RQcanonical giữ nguyên.
-07.5:pending SHA-256 backupreadback;không đánh dấu trước xác minh.

V2-06.1…06.5 giữ[]:baseline/operator/reference/availability/adaptationGT chưa đủ.
V2R27scopeđã xửlý có05.3deferred/N/A;không cósupervisedfit hoặcpolicy/holdout mới.
"""
    path.write_text(text, encoding="utf-8")
    with (ROOT / "checklist.md").open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Chốt08/12/2026 — V2-07 exploratory\n\n"
            "[Báo cáo thống nhất](reports/final_validation_v2.md),"
            "[RQ update](docs/rq_traceability_v2_closure.md),"
            "[readiness](docs/final_validation_v2_decision.json). "
            "Không mởV2-06 vìchưa cóeligiblebaseline/operator. V2/V2R20fits/109evals "
            "(103baseline+6OOV) và15historicalarms ghi riêng;hômnay0scientificruns. "
            "Backup finalpending;chốt07.5 saureadback.\n"
        )
    for file in [
        ROOT / "reports/final_validation_v2.md",
        ROOT / "docs/rq_traceability_v2_closure.md",
        ROOT / "docs/final_validation_v2_reproduction.md",
    ]:
        links(file, pending=True)
    evidence_files = []
    for folder in ["configs", "src", "scripts", "tests"]:
        evidence_files.extend(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        )
    evidence_files.extend(
        [
            ROOT / "reports/final_validation_v2.md",
            ROOT / "docs/rq_traceability_v2_closure.md",
            ROOT / "docs/final_validation_v2_decision.json",
            ROOT / "docs/final_validation_v2_reproduction.md",
            ROOT / "docs/semantic_lsa_exposure_v2r_r3.csv",
            ROOT / "pyproject.toml",
            ROOT / "uv.lock",
        ]
    )
    write_json(
        {
            **environment_manifest(),
            "classification": "exploratory_final_archive_not_confirmatory_test",
            "evidence_hashes": {
                p.relative_to(ROOT).as_posix(): sha256_file(p) for p in evidence_files
            },
            "new_scientific_fits": 0,
            "new_logical_evaluations": 0,
            "new_model_forwards": 0,
            "adopted_detector": None,
            "adopted_operator": None,
            "confirmatory_dispatch": False,
        },
        CONTROL / "publication_freeze.json",
    )
    print(
        "PUBLISHED exploratory report/readiness/RQ;V2-06 still unrun;07.5 pendingbackup", flush=True
    )


def close():
    record = ROOT / "docs/final_validation_v2_backup.json"
    if record.exists():
        raise FileExistsError(record)
    preserved()
    frozen = read(CONTROL / "publication_freeze.json")
    for name, digest in frozen["evidence_hashes"].items():
        assert sha256_file(contained(ROOT, name)) == digest, name
    paths = set()
    for folder in [
        ROOT / "src",
        ROOT / "scripts",
        ROOT / "configs",
        ROOT / "tests",
        ROOT / "docs",
        CONTROL,
    ]:
        paths.update(
            p
            for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        )
    paths.update(
        ROOT / name
        for name in [
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "reports/final_validation_v2.md",
            "reports/advisor_2026-11-26/fig1_bgl_primary_stress.png",
            "reports/figures/baseline_followup_v2r_frontier.png",
        ]
    )
    base = Path("E:/backups").resolve()
    total = sum(p.stat().st_size for p in paths)
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    destination = (
        base
        / "adaptive-lad/v2-final-closure"
        / datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%dT%H%M%S%z")
    ).resolve()
    assert base in destination.parents and not destination.exists()
    destination.mkdir(parents=True)
    for source in sorted(paths):
        target = contained(destination, source.relative_to(ROOT))
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source), source
    # Final task is checked only after the new payload has passed readback.
    path = ROOT / "docs/checklist_external_validation_v2.md"
    text = path.read_text(encoding="utf-8")
    assert "- [ ] **V2-07.5**" in text
    text = text.replace("- [ ] **V2-07.5**", "- [x] **V2-07.5**", 1)
    text = text.replace(
        "V2-07 đangđóng exploratory(4/5,pendingbackup07.5).",
        "V2-07 hoàn tất5/5 đóng exploratory;V2 tổng36/41,5mụcV2-06 chưa chạy.",
        1,
    )
    text = text.replace(
        "-07.5:pending SHA-256 backupreadback;không đánh dấu trước xác minh.",
        "-07.5:đãreadback SHA-256 toàn8archives vàgóimới;"
        "[verification](final_validation_v2_backup.json).",
        1,
    )
    path.write_text(text, encoding="utf-8")
    assert len(re.findall(r"^- \[x\]", text, re.M)) == 36
    assert all(f"- [ ] **V2-06.{i}**" in text for i in range(1, 6))
    progress = ROOT / "checklist.md"
    text = progress.read_text(encoding="utf-8").replace(
        "Backup finalpending;chốt07.5 saureadback.",
        "V2-07 hoàn tất5/5;V2 tổng36/41,V2-06 vẫnchưa chạy. "
        "[Verified E backup](docs/final_validation_v2_backup.json).",
        1,
    )
    progress.write_text(text, encoding="utf-8")
    for source in [path, progress]:
        shutil.copy2(source, contained(destination, source.relative_to(ROOT)))
    inventory = []
    for source in sorted(paths):
        digest = sha256_file(source)
        assert sha256_file(contained(destination, source.relative_to(ROOT))) == digest
        inventory.append(
            dict(
                path=source.relative_to(ROOT).as_posix(), bytes=source.stat().st_size, sha256=digest
            )
        )
    write_table(pd.DataFrame(inventory), destination / "payload_manifest.csv")
    packages = pd.read_csv(CONTROL / "archive_packages.csv")
    backup = {
        "destination": str(destination),
        "reported_on": "2026-12-08",
        "files_verified": len(inventory),
        "bytes_verified": sum(i["bytes"] for i in inventory),
        "mismatches": 0,
        "off_machine": False,
        "manifest_sha256": sha256_file(destination / "payload_manifest.csv"),
        "required_upstream_packages": packages.package.tolist(),
        "scope": (
            "Final source/control/report plus referenced8payloads;not a standalone raw-data backup"
        ),
        "V2_progress": "36/41;07closed_exploratory;06five_tasks_unrun",
        "new_fits": 0,
        "new_evaluations": 0,
        "new_model_forwards": 0,
    }
    write_json(backup, record)
    write_json(backup, destination / "backup_verification.json")
    for file in [
        ROOT / "reports/final_validation_v2.md",
        ROOT / "docs/rq_traceability_v2_closure.md",
        ROOT / "docs/final_validation_v2_reproduction.md",
    ]:
        links(file)
    write_json(
        {
            **environment_manifest(),
            "status": "complete_exploratory_closure",
            "V2_completed_tasks": 36,
            "V2_unrun_policy_tasks": 5,
            "V2R_scope_addressed": 27,
            "V2R_supervised_05_3": "deferred_NA_not_run",
            "backup": backup,
            "local_links_valid": True,
            "new_fits": 0,
            "new_evaluations": 0,
            "new_model_forwards": 0,
        },
        CONTROL / "completion.json",
    )
    shutil.copy2(CONTROL / "completion.json", destination / "completion.json")
    assert sha256_file(CONTROL / "completion.json") == sha256_file(destination / "completion.json")
    preserved()
    print(json.dumps(backup, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["audit", "publish", "close"], required=True)
    args = parser.parse_args()
    {"audit": audit, "publish": publish, "close": close}[args.stage]()


if __name__ == "__main__":
    main()
