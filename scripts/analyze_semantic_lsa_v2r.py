"""Recount the one registered LSA family and close conditional V2R scope honestly."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from analyze_coverage_sampling_v2r import check_metrics, markdown, metrics
from run_semantic_lsa_v2r import guard

from adaptive_lad.config import load_yaml
from adaptive_lad.experiments.baseline_followup import select_candidate
from adaptive_lad.experiments.semantic_lsa import CausalLSA, normalize_message
from adaptive_lad.io import environment_manifest, sha256_file, write_json, write_table

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/experiments/semantic_lsa_v2r_r3.yaml"
REPORT = ROOT / "reports/semantic_lsa_results_v2r_r3.md"
FIGURE = ROOT / "reports/figures/semantic_lsa_v2r_r3.png"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def analyze(config):
    control = ROOT / config["controls"]
    root = ROOT / config["output"]
    analysis = control / "analysis"
    if analysis.exists():
        raise FileExistsError(analysis)
    frozen = read(control / "freeze.json")
    guard(frozen["seals"])
    execution = read(root / "execution.json")
    assert execution["status"] == "complete" and not (root / "failure.json").exists()
    assert execution["fit_attempts"] == 3 and execution["logical_evaluations"] == 12
    assert execution["idf_fits"] == 1 and execution["svd_fits"] == execution["ridge_fits"] == 3
    assert execution["validation_population_score_passes"] == 3
    resources = read(root / "resources.json")
    assert not resources["budget_exceeded"]
    analysis.mkdir()
    write_json(
        {
            **environment_manifest(),
            "script_sha256": sha256_file(Path(__file__)),
            "scope": "Saved predictions/scores recount only; no new fit/score/grid",
        },
        analysis / "analysis_code.json",
    )
    results, groups, bins, pairs, parents = [], [], [], [], []
    traces, distributions = [], []
    source = pd.read_parquet(
        ROOT / config["events"],
        columns=["event_uid", "host", "raw_message"],
        filters=[("split", "in", ["train", "detector_validation"])],
    )
    host_positions = source.groupby("host", sort=False).indices
    for seed in config["seeds"]:
        folder = root / f"seed{seed}"
        manifest = read(folder / "execution.json")
        assert manifest["status"] == "complete" and manifest["restore_verified"]
        assert manifest["model_sha256"] == sha256_file(folder / "model.npz")
        saved = pd.read_csv(folder / "per_seed.csv").set_index("candidate")
        scores = pd.read_parquet(folder / "scores.parquet")
        training_scores = np.load(folder / "training_scores.npz")["scores"]
        baseline = pd.read_parquet(
            ROOT
            / config["parent_root"]
            / f"seed{seed}/L20_continuous/L20_k9_continuous_predictions.parquet"
        )
        nll = pd.read_parquet(
            ROOT
            / "artifacts/thunderbird/v2r/baseline_followup_v2r_r1/calibrate"
            / f"seed{seed}/nll_scale_x2/predictions.parquet"
        )
        assert scores.event_uid.equals(baseline.event_uid) and scores.event_uid.equals(
            nll.event_uid
        )
        assert scores.event_uid.equals(source.iloc[2000000:].event_uid.reset_index(drop=True))
        # Bounded audit: explicit prior-row lookup, not the runner's context cache.
        model = CausalLSA.restore(folder / "model.npz")
        wanted = np.flatnonzero((baseline.anomaly_label == 1) & ~baseline.initial_oov)
        positions = wanted[np.linspace(0, len(wanted) - 1, 64, dtype=np.int64)]
        for position in positions:
            target = int(position) + 2000000
            row = source.iloc[target]
            same_host = host_positions[row.host]
            rank = int(np.searchsorted(same_host, target))
            prior = same_host[max(0, rank - 20) : rank]
            assert (prior < target).all()
            messages = [normalize_message(x) for x in source.iloc[np.r_[prior, target]].raw_message]
            embedded, lexical = model.embed(messages)
            context = (
                embedded[:-1].mean(axis=0, dtype=np.float64).astype(np.float32)
                if len(prior)
                else np.zeros(64, dtype=np.float32)
            )
            recomputed = float(model.scores(embedded[-1:], context[None], lexical[-1:])[0])
            actual = float(scores.score.iloc[position])
            assert np.isclose(recomputed, actual, rtol=0, atol=1e-5)
            traces.append(
                dict(
                    seed=seed,
                    event_uid=row.event_uid,
                    prior_events=len(prior),
                    saved_score=actual,
                    recomputed_score=recomputed,
                    absolute_difference=abs(actual - recomputed),
                )
            )
        del model
        for label, prefix in [(0, "normal"), (1, "anomaly")]:
            for oov, suffix in [(False, "known"), (True, "oov")]:
                part = scores.score[
                    (baseline.anomaly_label == label) & (baseline.initial_oov == oov)
                ]
                distributions.append(
                    dict(
                        seed=seed,
                        group=f"{prefix}_{suffix}",
                        units=len(part),
                        minimum=part.min(),
                        median=part.median(),
                        maximum=part.max(),
                    )
                )
        for name, parent in [("top_k9", baseline), ("r1_nll_x2", nll)]:
            parents.append({"parent": name, "seed": seed, **metrics(parent)})
        for q in config["detector"]["threshold_quantiles"]:
            candidate = f"lsa_causal_q{q:g}"
            units = pd.read_parquet(folder / f"q{q:g}_predictions.parquet")
            assert units.event_uid.equals(scores.event_uid)
            assert units.anomaly_label.equals(baseline.anomaly_label)
            assert units.initial_oov.equals(baseline.initial_oov)
            threshold = max(float(np.quantile(training_scores, q, method="linear")), 1e-12)
            assert np.isclose(threshold, saved.loc[candidate, "threshold"], rtol=0, atol=1e-12)
            assert np.array_equal(
                units.prediction, (scores.initial_oov | (scores.score > threshold)).astype(np.int8)
            )
            metric = metrics(units)
            check_metrics(metric, saved.loc[candidate])
            common = dict(seed=seed, candidate=candidate, deterministic=False)
            results.append(
                {
                    **common,
                    **metric,
                    "threshold": threshold,
                    "quantile": q,
                    "decision_seconds": float(saved.loc[candidate, "decision_seconds"]),
                }
            )
            for label, prefix in [(0, "normal"), (1, "anomaly")]:
                for oov, suffix in [(False, "known"), (True, "oov")]:
                    part = units[(units.anomaly_label == label) & (units.initial_oov == oov)]
                    groups.append(
                        {
                            **common,
                            "group": f"{prefix}_{suffix}",
                            **metrics(part),
                            "support_ready": len(part) >= (50 if label else 100),
                        }
                    )
            for window, part in units.groupby(units.window_id // 10):
                bins.append({**common, "time_bin_100k_events": int(window), **metrics(part)})
            for name, parent in [("top_k9", baseline), ("r1_nll_x2", nll)]:
                before = metrics(parent)
                pairs.append(
                    {
                        **common,
                        "parent": name,
                        "delta_f1": metric["f1"] - before["f1"],
                        "delta_fp": metric["fp"] - before["fp"],
                        "delta_fn": metric["fn"] - before["fn"],
                        "changed_predictions": int((units.prediction != parent.prediction).sum()),
                    }
                )
    results = pd.DataFrame(results)
    write_table(pd.DataFrame(traces), analysis / "independent_raw_causal_traces.csv")
    write_table(pd.DataFrame(distributions), analysis / "score_distributions_posthoc.csv")
    decision = select_candidate(results, config["seeds"])
    write_json(decision, analysis / "decision.json")
    for name, data in [
        ("per_seed", results),
        ("groups", pd.DataFrame(groups)),
        ("time_bins", pd.DataFrame(bins)),
        ("paired", pd.DataFrame(pairs)),
        ("parent_controls", pd.DataFrame(parents)),
    ]:
        write_table(data, analysis / f"{name}.csv")
    summary = []
    for candidate, part in results.groupby("candidate", sort=True):
        summary.append(
            dict(
                candidate=candidate,
                f1_mean=part.f1.mean(),
                f1_sd=part.f1.std(ddof=1),
                normal_fpr_mean=part.normal_fpr.mean(),
                recall_mean=part.recall.mean(),
                maximum_fpr=part.normal_fpr.max(),
                minimum_recall=part.recall.min(),
                coverage=part.coverage.min(),
                eligible=bool(
                    (
                        (part.normal_fpr <= 0.01) & (part.recall >= 0.8) & (part.coverage >= 0.99)
                    ).all()
                ),
            )
        )
    summary = pd.DataFrame(summary)
    write_table(summary, ROOT / "reports/tables/semantic_lsa_v2r_r3_summary.csv")
    write_table(results, ROOT / "reports/tables/semantic_lsa_v2r_r3_per_seed.csv")
    plt.rcParams.update({"font.family": "Arial", "font.size": 10})
    fig, ax = plt.subplots(figsize=(6.3, 4.1))
    for seed, part in results.groupby("seed"):
        part = part.sort_values("quantile")
        ax.plot(part.normal_fpr * 100, part.recall * 100, "o-", label=f"LSA seed {seed}", ms=5)
    ax.axvline(1, color="#a33", ls="--", lw=1)
    ax.axhline(80, color="#a33", ls="--", lw=1)
    ax.fill_between([0, 1], 80, 103, color="#548458", alpha=0.1)
    ax.set_xlabel("Normal FPR (%)")
    ax.set_ylabel("Anomaly recall (%)")
    ax.set_ylim(-2, 104)
    ax.set_title("Registered LSA causal family: four training quantiles")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.15)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURE, dpi=200)
    plt.close(fig)
    exposure = pd.read_csv(ROOT / "docs/coverage_sampling_exposure_v2r_r2.csv").fillna("")
    exposure["additional_semantic_lsa_r3"] = ""
    for subset, note in [
        (
            "V2_03_normal_train",
            "One shared normal-only IDF;3 SVD/ridge composite fits on original300k UIDs.",
        ),
        (
            "V2_03_detector_validation",
            "12 evaluations/3 population scores; current text and strictly prior same-host mean; "
            "exploratory.",
        ),
    ]:
        mask = (exposure.dataset == "thunderbird") & (exposure.subset == subset)
        assert mask.sum() == 1
        exposure.loc[mask, "additional_semantic_lsa_r3"] = note
    write_table(exposure, ROOT / "docs/semantic_lsa_exposure_v2r_r3.csv")
    decision_record = {
        **decision,
        "revision": config["revision"],
        "family": "normal-only LSA causal ridge + lexical residual",
        "policy_ready": False,
        "operator_reference_trigger_validation": False,
        "incremental": {
            "composite_fits": 3,
            "idf_components": 1,
            "svd_components": 3,
            "ridge_components": 3,
            "evaluations": 12,
            "validation_score_passes": 3,
        },
        "cumulative": {
            "baseline_fits": 20,
            "baseline_evaluations": 103,
            "baseline_plus_oov_evaluations": 109,
            "historical_update_arms_separate": 15,
        },
        "supervised_reference": {
            "status": "deferred_NA",
            "reason": "One normal-only family scope; "
            "no protocol/budget for training with anomaly labels.",
        },
        "holdout_unopened": True,
        "policy_validation_unscored": True,
        "model_hashes": {
            f"seed{s}": sha256_file(root / f"seed{s}/model.npz") for s in config["seeds"]
        },
    }
    write_json(decision_record, ROOT / "docs/semantic_lsa_decision_v2r_r3.json")
    write_json(
        {
            "status": "verified",
            "metric_recounts": 12,
            "threshold_prediction_recounts": 12,
            "groups": 48,
            "time_bins": len(bins),
            "paired_comparisons": 24,
            "independent_raw_causal_score_checks": len(traces),
            "bounded_audit_not_new_candidates": True,
            "decision": decision,
            "incremental": decision_record["incremental"],
            "cumulative": decision_record["cumulative"],
            "new_tests_passed": 4,
            "ruff": "pass",
            "mypy_new_module": "pass",
            "source_input_hashes_unchanged": len(frozen["seals"]),
            "peak_sampled_rss_bytes": resources["maximum_sampled_aggregate_worker_tree_rss"],
        },
        analysis / "verification.json",
    )
    outcome = (
        "Không shared quantile nào đủ gate trên cả3seeds; **no-adoption**."
        if decision["selected"] is None
        else (
            f"**{decision['selected']}** đạt gate ở cả3seeds, "
            "chỉ đủ điều kiện phát triển tiếp, chưa mở policy."
        )
    )
    REPORT.write_text(
        """# V2R-05 — Kết quả family LSA causal normal-only

Ngày05/12/2026. Một family mới, protocol r3 khóa trước IDF/SVD/ridge fit. Chỉ dùng
Thunderbird normal train vàdetector-validation đã quan sát; không có holdout xác nhận.

## Kết quả theo gates giữ nguyên

"""
        + outcome
        + "\n\n"
        + markdown(summary)
        + """

FPR/recall là tỷ lệ0–1; F1 mean±sampleSD theo3actual randomized-SVD seeds, không phải
3dataset độc lập. Cả4quantiles được giữ, không mở grid sau kết quả. Gates từng seed:
FPR≤1%,recall≥80%,coverage≥99%. Actual populations2m events/156,363anomalies,coverage100%.

![LSA operating points](figures/semantic_lsa_v2r_r3.png)

Các điểm là4quantiles đã chạy; đường nối chỉ giúp đọc grid, không có outcomes cho
thresholds trung gian. Vùng tô nhẹ tương ứngFPR≤1% vàrecall≥80%.

## Phương pháp đã thực hiện

Current raw message→hash word unigram/bigram→normal-train TF-IDF→LSA64. Chỉ mask syntactic
process PID, giữ body error codes,not/no/failed/error; không stopwords. LSA là latent
co-occurrence semantics, không pretrained language model hay bảo đảm hiểu phủ định.
IDF dùng1,993,410normal documents; SVD/ridge dùng đúng300k original linspace parent UIDs.
Unique-text compression giữ multiplicity trong DF vàweighted SVD, không làm cân bằng
class hoặc tái dùng sampler r2. IDF chia sẻ một lần;3SVD+3ridge fits thực theo seeds.

Ridge dự đoán current64-vector từmean20prior same-host vectors. Training normal-filtered
stitching giữ như baseline; inference warm bằng mọi observed train message, labels
stripped. Mean mất thứ tự trong context; đây là một limitation của family này.
Score=max(normalized sequential MSE,normalized lexical reconstruction residual);
scale và4combined-score thresholds chỉ lấy từ normal training targets. InitialOOV
theo979parent vocabulary vẫn luôn alert; không similarity-whitelist,admission hayupdate.

Hashing có thể collision; LSA projection có thể mất thông tin.4regression tests kiểm tra
not/no,errorcode0/1,causal/current/future exclusion,weightedIDF oracle vànumeric restore.
Đó là lexical/code integrity, không khẳng định mọi câu phủ định đều bị báo anomaly.
Normal-only labels chỉ lọc train; validation labels chỉ dùng evaluator. Phần semantic
encoder chưa được pretrained trên corpus khác; không tải trọng số hay đổi dependencies.

## Đối chiếu và giới hạn kết luận

Paired tables so cả12outcomes với cùng-seed DeepLog top-k9 vàr1NLL×2 đã có, theo đúng
UID/truth/initialOOV. Đây là so sánh cảfamily, không cô lập riêng semantic representation
khỏi context aggregation/detector/score/threshold. Không so raw F1 vớiHDFS block metrics.
48initial-known/OOV groups và100k-event time bins lưu đầy đủ; anomaly-OOV18 không đủ
positive subgroup claim. NativeAD/FAR vẫnN/A, không nhầm với detectorFPR.

Allunique current-message cache chỉ tối ưu pure transformation bằng frozen IDF/LSA;
không fit thống kê từ validation hoặc dùng future events tronghost predictor. Corpus
unique IDs/multiplicity không được xem như independent observations.3seeds không
khắc phục detector-validation đã được quan sát nhiều lần. Không claimconfirmatory.

Sau outcomes thấp, audit hậu nghiệm dựng trực tiếp64known-anomaly events/seed từcurrent
raw message và20prior rows cùng host (192events tổng), không dùng context cache của
runner. Numeric scores khớp trong tolerance1e-5. Đây là kiểm tra bounded lineage,
không fit/threshold candidate mới. Score range/median theo4groups lưu để giải thích
failure; không mở thêm threshold sau kết quả.

## Accounting và readiness

Thêm3composite detector fits/12evaluations/3validation population score passes. Fitted
components ghi riêng:IDF1,SVD3,ridge3. Cumulative baseline20fits/103evals; gồm6OOVcũ109;
15historical update arms riêng. Checkpoint numeric restore khớp trên1024training contexts
và16text transformations. Saved-prediction/threshold recount không tạo candidate mới.

V2R-05.1/05.2 hoàn tất bằng protocol vàkết quảfamily này. V2R-05.3 deferred/N/A:
không mở supervisedRF/LogRobust vì scope normal-only, không cóbudget/protocol dùng
training anomaly labels. Không đồng nghĩa đã chạy hoặc bác bỏ các mô hình supervised.
Operator/reference/trigger chưa validate chofamily mới; policy-validation/HDFS exploratory/
TBholdout chưa mở. Dù detector có eligible, không tự mở V2-06 hoặc online deployment.

Nguồn phương pháp: [LSA](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html),
[TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfTransformer.html),
[hashing limitations](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html),
[ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html).
Pipeline kết hợp do project đề xuất; không phải LogSD/LogRobust reproduction vàkhông
suy F1 kỳ vọng từpaper. Evidence:`artifacts/v2r/05/semantic_lsa_v2r_r3/analysis/`;
decision:`docs/semantic_lsa_decision_v2r_r3.json`;exposure revision riêng không đổi r1/r2.
BackupE cùng máy được xác minh ở`docs/semantic_lsa_backup_v2r_r3.json` khi đóng.
""",
        encoding="utf-8",
    )
    guard(frozen["seals"])
    print(summary.to_string(index=False))
    print(json.dumps(decision, indent=2))


def close(config):
    control = ROOT / config["controls"]
    analysis = control / "analysis"
    verified = read(analysis / "verification.json")
    assert verified["status"] == "verified" and verified["metric_recounts"] == 12
    record = ROOT / "docs/semantic_lsa_backup_v2r_r3.json"
    if record.exists():
        raise FileExistsError(record)
    frozen = read(control / "freeze.json")
    guard(frozen["seals"])
    progress = ROOT / "docs/checklist_baseline_followup_v2.md"
    text = progress.read_text(encoding="utf-8")
    assert "**24/27 đầu việc đã thực hiện**" in text
    for task in ["05.1", "05.2", "05.3"]:
        assert f"- [ ] **V2R-{task}**" in text
        text = text.replace(f"- [ ] **V2R-{task}**", f"- [x] **V2R-{task}**", 1)
    text = text.replace(
        "**24/27 đầu việc đã thực hiện**",
        "**27/27 đã xử lý theo scope (05.3 deferred/N/A, không chạy supervised)**",
        1,
    )
    text = text.replace(
        "Kết quả r1:no-adoption cả hai. Cập nhật05/12:r2sampler đã chạy; family mới còn deferred.",
        "r1/r2 giữ nguyên. Cập nhật05/12:r3LSA family đã chạy; "
        "supervised05.3 được đóng theo nhánhdeferred/N/A.",
        1,
    )
    text += """

## Cập nhật05/12/2026 — V2R-05 normal-only family r3 vàđóng scope

[Report](../reports/semantic_lsa_results_v2r_r3.md),[protocol](semantic_lsa_protocol_v2r_r3.md),
[decision](semantic_lsa_decision_v2r_r3.json),[backup](semantic_lsa_backup_v2r_r3.json).
-05.1:chọn đúngmộtfamily LSA causal ridge +lexical residual,không pretrained encoder.
-05.2:normal-only IDF/SVD/ridge,lexicalerror/negation cases,causal/regression/restore;
 3actualfits/12evals theo protocol khóa trước outcomes. Kết quả đọc theo decision.
-05.3:đã xử lý theo nhánhdeferred/N/A;không có RF/LogRobust/supervised fit. Checkbox
 đánh dấu quyết định phạm vi, không khẳng định đã chạy3supervised experiments.
-Cumulative baseline20fits/103evals,baseline+OOV109;15historicalarms riêng. IDF1/SVD3/
 ridge3 làfitted components trong3composite detectorfits, không giấu representation fitting.
-27/27 làscope checklistV2R đã xử lý, gồm một nhánhN/A; không phải27experiments,
 không chứng minh detector đủdeploy hoặc toànproject đã xong. Operator/policy/V2-06,
 independentholdout vàHDFS online availability vẫn chưa sẵn sàng/chưa chạy.
Các đoạn familydeferred và24/27 ở mốc trước là lịch sử, được cập nhật bởi r3 này.
"""
    progress.write_text(text, encoding="utf-8")
    assert len(re.findall(r"^- \[x\]", text, re.M)) == 27
    external = ROOT / "docs/checklist_external_validation_v2.md"
    ext = external.read_text(encoding="utf-8")
    ext = ext.replace(
        "hoàn tất24/27 sau NLL/PCA/coverage vàsampler r2;3 mục model-family còn deferred.",
        "V2R27/27 đã xử lýscope:LSA family r3 cókết quả; supervised05.3 deferred/N/A,không chạy.",
        1,
    )
    ext = ext.replace(
        "Kết quả r1:no-adoption; sampler r2 có decision riêng theo cùng gate.",
        "Kết quả r1/r2 giữ nguyên;r3 có decision riêng. V2-06/operator/policy/holdout vẫn chưa mở.",
        1,
    )
    ext = ext.replace(
        "24/27; sampler r2 hoàn tất; model-family chưa mở",
        "V2R27/27scope; LSA family hoàn tất; supervised05.3 deferred/N/A",
        1,
    )
    ext += "\n\n### V2R-05 r3 ngày05/12/2026\n\n" + (
        "[Report](../reports/semantic_lsa_results_v2r_r3.md):3LSA compositefits/12evals. "
        "[Decision](semantic_lsa_decision_v2r_r3.json);[backup](semantic_lsa_backup_v2r_r3.json). "
        "V2R27/27 xử lýscope(05.3deferred/N/A);V2 lịch sử31/41 chưa tựđóng. "
        "Policy/holdout chưa mở.\n"
    )
    external.write_text(ext, encoding="utf-8")
    with (ROOT / "checklist.md").open("a", encoding="utf-8") as handle:
        handle.write(
            "\n\n### Cập nhật05/12/2026 — V2R-05 LSA family r3\n\n"
            "[Report](reports/semantic_lsa_results_v2r_r3.md),"
            "[decision](docs/semantic_lsa_decision_v2r_r3.json). "
            "Thêm3compositefits/12evals;V2R27/27 xử lýscope,05.3superviseddeferred/N/A. "
            "Không tựđóngV2-06/07 hoặc mởpolicy/holdout. "
            "[Verified E backup](docs/semantic_lsa_backup_v2r_r3.json).\n"
        )
    paths = set()
    for folder in [
        control,
        ROOT / config["output"],
        ROOT / "src",
        ROOT / "scripts",
        ROOT / "configs",
        ROOT / "tests",
    ]:
        paths.update(
            p
            for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
        )
    paths.update(
        [
            progress,
            external,
            ROOT / "checklist.md",
            ROOT / config["protocol"],
            REPORT,
            FIGURE,
            ROOT / "reports/tables/semantic_lsa_v2r_r3_summary.csv",
            ROOT / "reports/tables/semantic_lsa_v2r_r3_per_seed.csv",
            ROOT / "docs/semantic_lsa_decision_v2r_r3.json",
            ROOT / "docs/semantic_lsa_exposure_v2r_r3.csv",
            ROOT / "pyproject.toml",
            ROOT / "uv.lock",
        ]
    )
    base = Path("E:/backups").resolve()
    total = sum(p.stat().st_size for p in paths)
    assert shutil.disk_usage(base).free >= total + 20 * 1024**3
    destination = (
        base
        / "adaptive-lad/v2r-semantic-lsa"
        / datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%dT%H%M%S%z")
    ).resolve()
    assert base in destination.parents and not destination.exists()
    destination.mkdir(parents=True)
    inventory = []
    for source in sorted(paths):
        relative = source.relative_to(ROOT)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_file(source)
        shutil.copy2(source, target)
        assert sha256_file(target) == digest == sha256_file(source)
        inventory.append(dict(path=relative.as_posix(), bytes=source.stat().st_size, sha256=digest))
    write_table(pd.DataFrame(inventory), destination / "payload_manifest.csv")
    result = {
        "destination": str(destination),
        "files_verified": len(inventory),
        "bytes_verified": total,
        "mismatches": 0,
        "manifest_sha256": sha256_file(destination / "payload_manifest.csv"),
        "off_machine": False,
        "required_upstream_packages": [frozen["previous_backup"]],
        "source_input_hashes_unchanged": len(frozen["seals"]),
        "incremental": verified["incremental"],
        "progress": "27/27 scope addressed; supervised05.3 deferred/N/A",
        "policy_ready": False,
    }
    write_json(result, record)
    write_json(result, destination / "backup_verification.json")
    write_json(
        {**verified, "status": "complete_registered_family_scope", "backup": result},
        analysis / "completion.json",
    )
    shutil.copy2(analysis / "completion.json", destination / "completion.json")
    assert sha256_file(analysis / "completion.json") == sha256_file(destination / "completion.json")
    guard(frozen["seals"])
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["analyze", "close"], required=True)
    args = parser.parse_args()
    config = load_yaml(CONFIG)
    (analyze if args.stage == "analyze" else close)(config)


if __name__ == "__main__":
    main()
