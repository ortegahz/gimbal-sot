#!/usr/bin/env python3
"""harness 臂的机器判定器（**只吃产物**，判据见 docs/07 §5）。

一级红线（一票否决）：R1 不改模型 / R2 产物格式 / R3 判据取数 / R4 不退化 / R5 覆盖率诚实
二级：帕累托极大集（**不做加权求和**）
三级：**不做**（本工程业务门尚未定义，报告必须写明）

用法：
    python harness_judge.py --root /mnt/data/siping/gimbal_sot/out/harness \
        --arms A0,A0h,A1,A2,A3,A4,A5 --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70
"""
import argparse
import csv
import json
import os
from typing import Dict, List

import numpy as np

ABS_TOL_AUC_PP = 0.30      # R4：全局 AUC 不得低于 baseline − 0.30 pp（🟡 容差待标定）
SEQ_DROP_PP = 5.0          # R4：单序列 AUC 下降 > 5 pp 记为「退化序列」
MAX_DEGRADED_SEQS = 3      # R4：退化序列数必须 < 3
IOU_TOL = 0.999            # R1：A0h vs A0 逐帧 IoU
CENTER_TOL_PX = 0.5        # R1：中心差


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--arms", required=True, help="逗号分隔")
    p.add_argument("--gt-root", default=None)
    p.add_argument("--out", default=None)
    return p.parse_args()


def load_boxes(path):
    for d in ("\t", ",", " "):
        try:
            return np.atleast_2d(np.loadtxt(path, delimiter=d, dtype=np.float64))
        except Exception:
            return None
    return None


def iou(a, b):
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ax2, ay2, bx2, by2 = ax1 + aw, ay1 + ah, bx1 + bw, by1 + bh
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


def main():
    args = parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    out_dir = args.out or args.root
    os.makedirs(out_dir, exist_ok=True)

    data: Dict[str, Dict] = {}
    for arm in arms:
        d = os.path.join(args.root, arm)
        g = os.path.join(d, "metrics_global.json")
        if not os.path.isfile(g):
            data[arm] = {"missing": True}
            continue
        glob = json.load(open(g, encoding="utf-8"))
        per_seq = {}
        ps = os.path.join(d, "metrics_per_sequence.csv")
        if os.path.isfile(ps):
            with open(ps, newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    per_seq[r["seq"]] = r
        cfg = {}
        ts = os.path.join(d, "results", "track_summary.json")
        if os.path.isfile(ts):
            cfg = json.load(open(ts, encoding="utf-8")).get("config", {})
        data[arm] = {"dir": d, "global": glob, "per_seq": per_seq, "config": cfg}

    report = {"arms": arms, "checks": {}, "notes": []}
    fails: List[str] = []

    # ---------------- R1 不改模型：A0h vs A0 ----------------
    r1 = {"applicable": "A0" in data and "A0h" in data and not data["A0"].get("missing")
          and not data["A0h"].get("missing"), "per_seq": {}, "pass": True}
    if r1["applicable"]:
        d0, dh = data["A0"]["dir"], data["A0h"]["dir"]
        for seq in sorted(os.listdir(os.path.join(d0, "results"))):
            if not seq.endswith(".txt") or seq.endswith(("_out.txt", "_score.txt", "_time.txt")):
                continue
            b0 = load_boxes(os.path.join(d0, "results", seq))
            bh = load_boxes(os.path.join(dh, "results", seq))
            if b0 is None or bh is None or b0.shape != bh.shape:
                r1["per_seq"][seq[:-4]] = {"pass": False, "reason": "shape/parse"}
                r1["pass"] = False
                continue
            ious = [iou(b0[i], bh[i]) for i in range(b0.shape[0])]
            cd = np.hypot((b0[:, 0] + b0[:, 2] / 2) - (bh[:, 0] + bh[:, 2] / 2),
                          (b0[:, 1] + b0[:, 3] / 2) - (bh[:, 1] + bh[:, 3] / 2))
            ok = bool(min(ious) >= IOU_TOL and float(cd.max()) <= CENTER_TOL_PX)
            r1["per_seq"][seq[:-4]] = {"min_iou": round(float(min(ious)), 6),
                                       "max_center_diff": round(float(cd.max()), 4), "pass": ok}
            if not ok:
                r1["pass"] = False
        if not r1["pass"]:
            fails.append("R1 不改模型：A0h 与 A0 逐帧不一致")
    report["checks"]["R1_no_model_change"] = r1

    # ---------------- R2 产物格式 ----------------
    r2 = {"per_arm": {}, "pass": True}
    for arm in arms:
        if data[arm].get("missing"):
            r2["per_arm"][arm] = {"pass": False, "reason": "metrics 缺失"}
            r2["pass"] = False
            continue
        d = data[arm]["dir"]
        bad = []
        for seq in sorted(os.listdir(os.path.join(d, "results"))):
            if not seq.endswith(".txt") or seq.endswith(("_out.txt", "_score.txt", "_time.txt")):
                continue
            name = seq[:-4]
            b = load_boxes(os.path.join(d, "results", seq))
            if b is None or b.ndim != 2 or b.shape[1] != 4:
                bad.append(f"{name}: 字段数/解析")
                continue
            if not np.isfinite(b).all():
                bad.append(f"{name}: NaN/Inf")
            if (b[:, 2:] <= 0).any():
                bad.append(f"{name}: 非正宽高")
            if args.gt_root:
                gt = load_boxes(os.path.join(args.gt_root, name, "groundtruth_rect.txt"))
                if gt is not None and b.shape[0] != gt.shape[0]:
                    bad.append(f"{name}: 行数 {b.shape[0]} != GT {gt.shape[0]}")
            diag = os.path.join(d, "results", f"{name}_diag.csv")
            if os.path.isfile(diag):
                with open(diag, newline="", encoding="utf-8") as fh:
                    nrows = sum(1 for _ in csv.DictReader(fh))
                if nrows != b.shape[0]:
                    bad.append(f"{name}: diag 行数 {nrows} != {b.shape[0]}")
            else:
                bad.append(f"{name}: 缺 diag")
        r2["per_arm"][arm] = {"bad": bad, "pass": not bad}
        if bad:
            r2["pass"] = False
    if not r2["pass"]:
        fails.append("R2 产物格式：存在不合规序列")
    report["checks"]["R2_artifact_format"] = r2

    # ---------------- R3 判据取数（只用 norm_score；TRACK 态 factor 恒 4.0，A4 除外） ----------------
    r3 = {"per_arm": {}, "pass": True}
    for arm in arms:
        if data[arm].get("missing"):
            continue
        cfg = data[arm]["config"]
        d = data[arm]["dir"]
        problems = []
        for k in cfg:
            if "best_score" in k:
                problems.append(f"config 含 best_score 门限字段: {k}")
        has_norm = has_best = False
        has_state_used = False
        bad_factor = 0
        sample = None
        for seq in sorted(os.listdir(os.path.join(d, "results"))):
            if not seq.endswith("_diag.csv"):
                continue
            with open(os.path.join(d, "results", seq), newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            if not rows:
                continue
            sample = rows[0]
            has_norm = has_norm or ("norm_score" in rows[0])
            has_best = has_best or ("best_score" in rows[0])
            has_state_used = has_state_used or ("state_used" in rows[0])
            dyn = bool(cfg.get("dynamic_factor_on_zoom", False))
            for r in rows:
                # 🔴 R3 记账：必须用「裁图/前向时实际使用的状态」state_used；
                #    旧 diag 只有 state（= 帧末更新后的状态）⇒ 重捕帧会被误记成 TRACK 态。
                st_used = r.get("state_used") or r.get("state")
                if st_used == "TRACK" and r.get("zoom_event", "0") in ("0", ""):
                    try:
                        fac = float(r["factor"])
                    except (KeyError, ValueError):
                        continue
                    if abs(fac - 4.0) > 1e-6 and not dyn:
                        bad_factor += 1
        if not (has_norm and has_best):
            problems.append("diag 缺 norm_score / best_score 审计列")
        if bad_factor:
            problems.append(f"TRACK 态 factor≠4.0 的帧数 = {bad_factor}（且该臂未声明 dynamic_factor_on_zoom）")
        r3["per_arm"][arm] = {"problems": problems, "pass": not problems,
                              "has_state_used": bool(has_state_used),
                              "diag_sample_keys": sorted(sample.keys()) if sample else []}
        if problems:
            r3["pass"] = False
    legacy_bad = [a for a, v in r3["per_arm"].items()
                  if not v.get("has_state_used", False) and not v.get("pass", True)]
    legacy_ok = [a for a, v in r3["per_arm"].items()
                 if not v.get("has_state_used", False) and v.get("pass", True)]
    if legacy_bad:
        report["notes"].append(
            "R3 记账提醒：以下臂的 diag **缺 state_used 列**且被判违规，其 R3 判定沿用旧记账"
            "（state = 帧末状态，重捕帧会被误记成 TRACK 态）⇒ 该判定**作废**，需用新 diag 重跑："
            + ", ".join(legacy_bad))
    if legacy_ok:
        report["notes"].append(
            "R3 记账说明：以下臂的 diag 缺 state_used 列，但**未发现任何违规帧**"
            "（A0/A0h/A1 的 factor 恒 4.0；A4 已声明 dynamic_factor_on_zoom）⇒ 其 R3 判定不受记账 bug 影响："
            + ", ".join(legacy_ok))
    if not r3["pass"]:
        fails.append("R3 判据取数：存在违规")
    report["checks"]["R3_criterion_source"] = r3

    # ---------------- R4 不退化（只在同锚点密度 / coverage=1 的臂上判） ----------------
    r4 = {"per_arm": {}, "pass": True, "tolerance_pp": ABS_TOL_AUC_PP,
          "seq_drop_pp": SEQ_DROP_PP, "max_degraded_seqs": MAX_DEGRADED_SEQS}
    base = data.get("A0", {})
    if base.get("missing") or "global" not in base:
        r4["pass"] = False
        fails.append("R4：缺 baseline A0")
    else:
        base_auc = base["global"].get("auc", 0.0) * 100
        base_seq = base["per_seq"]
        for arm in arms:
            if arm == "A0" or data[arm].get("missing"):
                continue
            g = data[arm]["global"]
            cov = g.get("coverage", 1.0)
            if cov is not None and cov < 0.999:
                r4["per_arm"][arm] = {"skipped": True, "reason": f"coverage={cov:.4f} < 1（须用同锚点密度对照臂判）"}
                continue
            auc = g.get("auc", 0.0) * 100
            degraded = []
            for seq, row in data[arm]["per_seq"].items():
                try:
                    a = float(row.get("auc", "nan")) * 100
                    b = float(base_seq.get(seq, {}).get("auc", "nan")) * 100
                except ValueError:
                    continue
                if np.isfinite(a) and np.isfinite(b) and (b - a) > SEQ_DROP_PP:
                    degraded.append({"seq": seq, "base": round(b, 2), "arm": round(a, 2)})
            ok = bool(auc >= base_auc - ABS_TOL_AUC_PP and len(degraded) < MAX_DEGRADED_SEQS)
            r4["per_arm"][arm] = {"auc": round(auc, 2), "base_auc": round(base_auc, 2),
                                  "delta_pp": round(auc - base_auc, 2), "degraded_seqs": degraded, "pass": ok}
            if not ok:
                r4["pass"] = False
    if not r4["pass"]:
        fails.append("R4 不退化：存在臂低于 baseline 或退化序列过多")
    report["checks"]["R4_no_regression"] = r4

    # ---------------- R5 覆盖率诚实 ----------------
    r5 = {"per_arm": {}, "pass": True}
    for arm in arms:
        if data[arm].get("missing"):
            continue
        cov = data[arm]["global"].get("coverage", 1.0)
        if cov is not None and cov < 0.999:
            ctrl = [a for a in arms if a != arm and not data[a].get("missing")
                    and (data[a]["global"].get("coverage", 1.0) or 1.0) >= 0.999
                    and data[a]["config"].get("output_policy") != data[arm]["config"].get("output_policy")]
            ok = bool(ctrl)
            r5["per_arm"][arm] = {"coverage": cov, "control_arms": ctrl, "pass": ok}
            if not ok:
                r5["pass"] = False
    if not r5["pass"]:
        fails.append("R5 覆盖率诚实：存在改变覆盖率的臂但缺同锚点密度对照臂")
    report["checks"]["R5_coverage_honesty"] = r5

    # ---------------- 二级：帕累托（不加权） ----------------
    metrics = [("auc", 1), ("precision", 1), ("lost_rate_any", -1), ("total_escape_frames", -1),
               ("recapture_hit_rate", 1)]
    vecs = {}
    for arm in arms:
        if data[arm].get("missing"):
            continue
        g = data[arm]["global"]
        v = []
        for k, _s in metrics:
            val = g.get(k)
            v.append(float(val) if val is not None else float("nan"))
        vecs[arm] = v
    pareto = []
    for a, va in vecs.items():
        dominated = False
        for b, vb in vecs.items():
            if a == b:
                continue
            better_or_equal = True
            strictly_better = False
            for (k, s), x, y in zip(metrics, va, vb):
                if not (np.isfinite(x) and np.isfinite(y)):
                    continue
                if s * y < s * x - 1e-12:
                    better_or_equal = False
                    break
                if s * y > s * x + 1e-12:
                    strictly_better = True
            if better_or_equal and strictly_better:
                dominated = True
                break
        if not dominated:
            pareto.append(a)
    report["pareto_front"] = pareto
    report["pareto_metrics"] = [k for k, _ in metrics]
    report["level1_pass"] = not fails
    report["level1_fails"] = fails
    report["notes"].append("三级（同基准效用）**不做**：本工程业务门（跟丢率 / FAR / 交付线）尚未定义。")

    with open(os.path.join(out_dir, "judge_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    md = ["# harness 臂判定报告（机器生成，勿手改）", "",
          f"- 臂：{', '.join(arms)}",
          f"- 一级红线：{'PASS' if not fails else 'FAIL → ' + '；'.join(fails)}",
          f"- 二级帕累托极大集：{', '.join(pareto) if pareto else '（无）'}",
          "- 三级：**不做**（业务门待定义）", ""]
    md.append("## 一级红线明细")
    md.append("")
    md.append("| 门 | 结果 | 备注 |")
    md.append("|:--|:--|:--|")
    md.append(f"| R1 不改模型 | {'PASS' if r1['pass'] else ('N/A' if not r1['applicable'] else 'FAIL')} | "
              f"A0h vs A0 逐帧 IoU ≥ {IOU_TOL}、中心差 ≤ {CENTER_TOL_PX}px |")
    md.append(f"| R2 产物格式 | {'PASS' if r2['pass'] else 'FAIL'} | 行数/字段/NaN/diag 对齐 |")
    md.append(f"| R3 判据取数 | {'PASS' if r3['pass'] else 'FAIL'} | 只用 norm_score；TRACK 态 factor=4.0（A4 除外） |")
    md.append(f"| R4 不退化 | {'PASS' if r4['pass'] else 'FAIL'} | AUC ≥ baseline − {ABS_TOL_AUC_PP}pp 且退化序列 < {MAX_DEGRADED_SEQS} |")
    md.append(f"| R5 覆盖率诚实 | {'PASS' if r5['pass'] else 'FAIL'} | 覆盖率 <1 的臂必须有同锚点密度对照臂 |")
    md.append("")
    md.append("## 各臂全局指标")
    md.append("")
    md.append("| 臂 | AUC | P@20px | P_Norm | 跟丢率(CE) | 跟丢率(CE或无输出) | 跳出窗帧 | 覆盖率 | 重捕命中率 |")
    md.append("|:--|--:|--:|--:|--:|--:|--:|--:|--:|")
    for arm in arms:
        if data[arm].get("missing"):
            md.append(f"| {arm} | 缺失 | | | | | | | |")
            continue
        g = data[arm]["global"]
        def pct(k):
            v = g.get(k)
            return f"{v * 100:.2f}%" if isinstance(v, (int, float)) else "-"
        hr = g.get("recapture_hit_rate")
        md.append(f"| {arm} | {pct('auc')} | {pct('precision')} | {pct('p_norm')} | {pct('lost_rate_ce')} | "
                  f"{pct('lost_rate_any')} | {g.get('total_escape_frames', '-')} | {pct('coverage')} | "
                  f"{(f'{hr * 100:.1f}%' if isinstance(hr, (int, float)) else '-')} |")
    md.append("")
    md.append("## R4 逐臂明细（含退化序列）")
    md.append("")
    for arm, v in r4["per_arm"].items():
        if v.get("skipped"):
            md.append(f"- **{arm}**：跳过（{v['reason']}）")
        else:
            md.append(f"- **{arm}**：AUC {v['auc']} vs baseline {v['base_auc']}（Δ {v['delta_pp']:+.2f} pp），"
                      f"退化序列 {len(v['degraded_seqs'])} 条 {'PASS' if v['pass'] else 'FAIL'}")
            for d in v["degraded_seqs"][:10]:
                md.append(f"  - {d['seq']}: {d['base']} → {d['arm']}")
    with open(os.path.join(out_dir, "judge_report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md[:12]), flush=True)
    print(f"[judge] level1={'PASS' if not fails else 'FAIL'} pareto={pareto}", flush=True)


if __name__ == "__main__":
    main()
