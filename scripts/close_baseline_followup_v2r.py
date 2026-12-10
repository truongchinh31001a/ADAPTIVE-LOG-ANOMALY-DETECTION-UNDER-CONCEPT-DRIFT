"""Close V2R-01 with evidence, mutable checklist updates and verified E backup."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from importlib.metadata import distributions
from pathlib import Path

import pandas as pd

from adaptive_lad.config import load_yaml
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/baseline_followup_v2r.yaml")
    control = ROOT / config["controls"]
    verification = json.loads((control / "verification.json").read_text())
    freeze = json.loads((control / "freeze.json").read_text())
    assert verification["status"] == "verified" and verification["new_evaluations"] == 0
    for name, digest in {**freeze["sealed_files"], **freeze["inputs"]}.items():
        assert sha256_file(ROOT / name) == digest, name
    quality_root = control / "quality"
    checks = {p.stem: p.read_text(encoding="utf-8") for p in quality_root.glob("*.log")}
    assert "88 passed" in checks["pytest"] and "All checks passed!" in checks["ruff_check"]
    assert "files already formatted" in checks["ruff_format"]
    assert "38 source files" in checks["mypy"] and "PASS 48" in checks["configs"]
    quality = {
        "passed": True,
        "pytest": re.search(r"88 passed[^\n]*", checks["pytest"]).group(),
        "ruff": "pass",
        "format": "pass",
        "mypy_source_files": 38,
        "yaml_configs": 48,
    }
    write_json(quality, quality_root / "summary.json")
    write_json(
        {d.metadata["Name"]: d.version for d in distributions() if d.metadata["Name"]},
        control / "environment_distributions.json",
    )
    if (control / "completion.json").exists():
        raise FileExistsError(control / "completion.json")
    followup_path = ROOT / "docs/checklist_baseline_followup_v2.md"
    followup = followup_path.read_text(encoding="utf-8")
    assert "**0/27 đầu việc đã thực hiện**" in followup
    followup = followup.replace(
        "**0/27 đầu việc đã thực hiện**", "**4/27 đầu việc đã thực hiện**", 1
    )
    followup = followup.replace(
        "Đây là vòng bổ sung theo kết quả V2 và đối chiếu nghiên cứu; chưa phải protocol\n"
        "thí nghiệm đã freeze. Yêu cầu hiện tại chỉ cập nhật checklist, chưa chạy variant mới.",
        "V2R-01 đã hoàn tất4/4: [protocol](baseline_followup_protocol_v2r.md), "
        "[freeze report](../reports/baseline_followup_freeze_v2r.md).\n"
        "Protocol/config/execution code cho NLL, count PCA và coverage audit đã khóa;\n"
        "V2R-02/03/04 chưa chạy, không có fit/evaluation mới trên dữ liệu nghiên cứu.",
        1,
    )
    for i in range(1, 5):
        needle = f"- [ ] **V2R-01.{i}**"
        assert needle in followup
        followup = followup.replace(needle, f"- [x] **V2R-01.{i}**", 1)
    evidence = """
**Evidence 19/11/2026 — V2R-01:** [freeze report](../reports/baseline_followup_freeze_v2r.md),
[protocol](baseline_followup_protocol_v2r.md), `configs/experiments/baseline_followup_v2r.yaml`,
`artifacts/v2r/01/baseline_followup_v2r_r1/`.

- 01.1: H-NLL/H-COUNT/H-COVER có parent controls và failure outcomes riêng trong protocol.
- 01.2:74 input hashes và45 execution files sealed;6 cached populations/UID–truth–OOV
  alignments đạt;6 source +6 upstream E checkpoint restores khớp. NLL finite/nonnegative,
  scale normal-train positive; normal-training target schema/membership và block source
  mapping đạt. Exposure r4 pin nguyên trạng, chưa tạo threshold hoặc predictions mới.
- 01.3: additive cap2 detector fits/26 evaluations: TB6 multipliers×3seeds=18,
  HDFS2 feature views×4 quantiles=8. Cumulative V2/V2R baseline14 fits/85 evaluations,
  baseline+OOV91;15 historical arms ghi riêng. Coverage audit0 fits/0 evaluations;
  sampler retraining/model family mới chưa có allowance trong revision này.
- 01.4: engine và CLI cho calibrate/count/coverage đã implement, unit fixtures/quality
  đạt;88 tests, mypy38,48 YAML configs. Gates/split/units/OOV/support giữ nguyên.
  Raw length=sum counts; contrast HDFS khóa relative counts vs relative counts+log1p(length),
  StandardScaler normal-only/full-SVD PCA95%; không gọi là raw-count LogAnomaly reproduction.

**Trạng thái:** hoàn tất4/4 freeze/preflight, chưa thực hiện V2R-02/03/04. Toy model
fits trong tests không phải scientific runs. Backup mới với source/control evidence,
upstream data/checkpoint references và SHA-256 readback: `v2r_01_backup_verification.json`.

"""
    followup = followup.replace("## V2R-02 —", evidence + "## V2R-02 —", 1)
    followup = followup.replace(
        "Dựng features từ toàn recorded trace: count từng template và độ dài\n  block;",
        "Dựng features từ toàn recorded trace: relative template counts và\n  "
        "log1p(block length) theo protocol r1;",
        1,
    )
    followup = followup.replace(
        "So count-only với count+length theo contrast đã freeze, cùng detector",
        "So relative-count-only với relative-count+log-length theo contrast đã freeze, "
        "cùng detector",
        1,
    )
    followup_path.write_text(followup, encoding="utf-8")
    main_path = ROOT / "docs/checklist_external_validation_v2.md"
    main_text = main_path.read_text(encoding="utf-8")
    main_text = main_text.replace(
        "27 đầu việc mới chưa chạy. Bắt đầu V2R-01; ưu tiên NLL calibration Thunderbird và\n"
        "count/length baseline HDFS.",
        "V2R-01 hoàn tất4/4 (4/27 của vòng bổ sung);23 đầu việc còn mở. "
        "Tiếp theo V2R-02/03:\nNLL calibration Thunderbird và count/length baseline HDFS.",
        1,
    )
    main_text = main_text.replace(
        "Vòng bổ sung đã lập checklist, chưa freeze experiment hoặc chạy",
        "V2R-01 đã freeze/preflight4/4; chưa chạy02/03/coverage",
        1,
    )
    main_text = main_text.replace(
        "Budget bổ sung phải được khóa ở V2R-01,\n"
        "không dùng lại trần fits/evaluations V2 r1 như chưa tiêu thụ.",
        "Budget V2R-01 đã khóa:2 fits/26 evaluations\n"
        "bổ sung, không dùng lại trần fits/evaluations V2 r1 như chưa tiêu thụ.",
        1,
    )
    main_path.write_text(main_text, encoding="utf-8")
    with (ROOT / "checklist.md").open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Cập nhật 19/11/2026 — V2R-01 freeze/preflight\n\n"
            "Hoàn tất4/4 V2R-01, tương ứng4/27 follow-up tasks. "
            "[Report](reports/baseline_followup_freeze_v2r.md), "
            "[protocol](docs/baseline_followup_protocol_v2r.md), "
            "[checklist V2R](docs/checklist_baseline_followup_v2.md). "
            "Pin74 inputs/45 execution files;6 source và6 E checkpoint restores, "
            "UID/NLL/truth/source-membership checks đạt. Additive budget2 PCA fits/26 "
            "evaluations cho bước sau; chưa fit/sweep/score mới trên dữ liệu project. "
            "V2R-02/03/04 và adaptation/holdout chưa mở. "
            "Backup: `docs/v2r_01_backup_verification.json`.\n"
        )
    report = f"""# V2R-01 — Freeze và kiểm tra đầu vào

Ngày 19/11/2026. **Hoàn tất4/4**, trước chạy variant mới trên dữ liệu nghiên cứu.
[Checklist](../docs/checklist_baseline_followup_v2.md),
[protocol](../docs/baseline_followup_protocol_v2r.md),
[config](../configs/experiments/baseline_followup_v2r.yaml).

## Thiết kế đã khóa

| Nhánh | Control và thay đổi | Fit mới tối đa | Evaluations mới tối đa |
|---|---|---:|---:|
| Thunderbird |6 NLL multipliers ×3 seeds; reuse cached scores |0|18|
| HDFS |2 feature views ×4 train-score quantiles; deterministic PCA |2|8|
| Coverage |2 domain train-only audits; actual saved300k targets |0|0|

Đây là **budget bổ sung**, chưa phải số runs đã chạy. V2/V2R baseline cumulative
cap14 fits/85 evaluations; cộng6 OOV evaluations thành91. Historical15 update arms
(9 SGD interventions) ghi riêng; không cộng các population thành một kết quả thống kê.
Sampler retraining, semantic/LogSD và supervised extensions chưa có allowance.

Raw length là tổng raw counts. Contrast HDFS được cụ thể hóa thành composition
(relative counts) vs composition+explicit size, tránh gọi cột tổng là thông tin độc lập.
Initial18 template columns+OTHER; scaler/PCA/threshold fit normal train only, không
thêm feature columns theo validation. PCA deterministic chỉ một run thực/view,
không nhân ba predictions để tạo seed variance. Không tái hiện đầy đủ LogAnomaly.

TB dùng một multiplier config chung cho ba seeds, ngưỡng số khác nhau chỉ do train-only
parent score_scale; strict NLL>threshold, initial OOV luôn alert. Không tối ưu ngưỡng
riêng cho seed tốt nhất. Cached-score thresholding không cần model forward hoặc fit mới.

## Input verification

- **74 input files** pin SHA-256 với bản upstream E; **45 execution/config/protocol/test
  files** sealed. Input manifest giữ cả source path và upstream backup reference.
- **6 source và6 upstream-backup checkpoint restores** khớp fingerprint, cùng vocab,
  score_scale finite/positive và sampled normal-training target order/schema.
- **6 cached populations** khớp event/block IDs, source memberships, labels/initial-OOV
  groups và chronology; NLL finite/nonnegative. TB2m validation events, HDFS114.932
  blocks/2.413.445 event memberships. Không tạo event truth từ HDFS block labels.
- **5.543 predecessor files** unchanged; chỉ ba progress checklists được cập nhật.
- **{quality["pytest"]}**, Ruff check/format đạt, mypy38 source files,48 YAML configs đạt.
  New engine tests dùng fixture tổng hợp; không phải detector fit trên dataset nghiên cứu.

## Trạng thái thực thi và giới hạn

Scientific new fits=0; new evaluations=0; new model forward passes=0; threshold sweeps=0.
Coverage audit chưa chạy. Đây là kiểm tra cached inputs và restore, không phải kết quả
calibration/PCA/coverage mới. Các nhánh có failure outcome riêng; không hứa đạt gates.

Giữ normal FPR≤1%, recall≥80%, coverage≥99% mỗi seed/run, tie rule trong protocol,
support floors50 anomaly/100 normal-OOV. TB anomaly-OOV18/HDFS normal-OOV3 vẫn không
đủ positive subgroup claims. Detector-validation đã quan sát, mọi kết quả sau vẫn
development exploratory; policy-val/HDFS exploratory-eval chưa score, TB holdout
[01/12,08/12/2005) UTC chưa mở. HDFS vẫn offline retrospective block availability.

Tối đa2 workers,1 Torch/BLAS thread/worker, actual aggregate worker-tree RSS≤22GiB,
Dfree≥15GiB/Efree≥20GiB, thêm workspace≤12GiB, smoke≤10min,run≤30min,stage≤2h.
Runtime slots và resource watchdog đã có trong CLI; refuse-overwrite và kiểm tra
code/input hashes trước/sau chạy. Source hoặc grid đổi cần revision trước outcome mới.

## Evidence và phục hồi

`artifacts/v2r/01/baseline_followup_v2r_r1/`: input_manifest, freeze, predecessor guard,
per-domain input verification, quality logs, environment distributions và completion.
New executable engine: `src/adaptive_lad/experiments/baseline_followup.py`.
Runner: `scripts/run_baseline_followup_v2r.py --stage calibrate|count|coverage`.
Các lệnh này **chưa được dispatch**; bước sau cần yêu cầu riêng theo checklist.

[Backup verification](../docs/v2r_01_backup_verification.json) ghi source/code/control
payload SHA-256 readback và các upstream packages cần để có data/checkpoints/caches.
E là bản sao cùng máy; không sửa backups cũ. Baseline đạt gate vẫn cần operator,
score/reference/trigger và causal-availability validation riêng trước V2-06.
"""
    (ROOT / "reports/baseline_followup_freeze_v2r.md").write_text(report, encoding="utf-8")
    write_json(
        {
            **environment_manifest(),
            "stage": "V2R-01",
            "tasks_complete": 4,
            "verification": verification,
            "quality": quality,
            "new_scientific_runs": 0,
            "future_stages_unexecuted": ["V2R-02", "V2R-03", "V2R-04"],
            "closure_script_sha256": sha256_file(Path(__file__)),
        },
        control / "completion.json",
    )
    backup(config, control)


def backup(config: dict, control: Path) -> None:
    paths = set()
    for folder in ["src", "scripts", "configs", "tests", "docs", config["controls"]]:
        paths.update(
            p
            for p in (ROOT / folder).rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix != ".pyc"
            and p.name != "v2r_01_backup_verification.json"
        )
    paths.update(
        ROOT / p
        for p in [
            "checklist.md",
            "pyproject.toml",
            "uv.lock",
            "reports/baseline_followup_freeze_v2r.md",
            "artifacts/v2_plan/v2r_01_preflight.log",
        ]
    )
    base = Path("E:/backups").resolve()
    total = sum(p.stat().st_size for p in paths)
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    destination = (
        base / "adaptive-lad/v2r-freeze" / datetime.now().strftime("%Y%m%dT%H%M%S")
    ).resolve()
    assert base in destination.parents and not destination.exists()
    destination.mkdir(parents=True)
    rows = []
    for path in sorted(paths):
        relative = path.relative_to(ROOT)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(path)
        shutil.copy2(path, target)
        assert sha256_file(target) == digest == sha256_file(path)
        rows.append({"path": relative.as_posix(), "bytes": path.stat().st_size, "sha256": digest})
    write_table(pd.DataFrame(rows), destination / "payload_manifest.csv")
    guard = json.loads((control / "predecessor_guard.json").read_text())
    result = {
        "destination": str(destination),
        "files_verified": len(rows),
        "bytes_verified": sum(r["bytes"] for r in rows),
        "manifest_sha256": sha256_file(destination / "payload_manifest.csv"),
        "method": "source SHA-256 before/after copy and destination readback",
        "required_upstream_packages": guard["packages"],
        "protected_files_unchanged": guard["protected_files"],
        "mismatches": 0,
        "scope": "V2R-01 source/config/control snapshot; "
        "old data/checkpoints/caches referenced upstream",
        "off_machine": False,
        "new_scientific_fits_or_evaluations": 0,
    }
    write_json(result, destination / "backup_verification.json")
    write_json(result, ROOT / "docs/v2r_01_backup_verification.json")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
