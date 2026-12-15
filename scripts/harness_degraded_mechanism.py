#!/usr/bin/env python3
"""A3 退化序列机理表（机器生成，勿手改）。

用途：R4「不退化」红线里 A3 有 5 条序列 AUC 掉 > 5 pp。本脚本只做**诊断**，
不改任何门限 / 判据 / 代码逻辑：把「哪道防线把这条序列打下去」用中间量摆出来。

数据来源（全部是已有产物，只读）：
  <root>/<ARM>/metrics_per_sequence.csv   逐序列汇总（harness_metrics 口径）
  <root>/<ARM>/results/<seq>_diag.csv      逐帧诊断（p1/p2、scale_clipped、dist_ok、gmc_dx …）

用法（服务器）：
  python3 harness_degraded_mechanism.py --root /mnt/data/siping/gimbal_sot/out/harness \
      --arms A0,A1,A2,A3 --out /mnt/data/siping/gimbal_sot/out/harness/A3_degraded_mechanism.md
"""
import argparse
import csv
import math
import os
from collections import Counter

DEGRADED = ["Yacht2", "Animal2", "Surfing04", "Kiting", "Animal3"]
TUNING = ["Gull2", "Animal1", "Car2", "RcCar6"]


def load_per_seq(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["seq"]: r for r in csv.DictReader(fh)}


def fnum(v, default=float("nan")):
    try:
        return float(v)
    except Exception:
        return default


def pct(vals, q):
    vals = sorted(v for v in vals if v == v)  # drop nan
    if not vals:
        return float("nan")
    k = (len(vals) - 1) * q
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    if lo == hi:
        return vals[lo]
    return vals[lo] + (vals[hi] - vals[lo]) * (k - lo)


def diag_extra(diag_path):
    """从逐帧 diag 里取 per-seq csv 没有的中间量。"""
    out = {
        "frames": 0,
        "scale_clipped_frames": 0,
        "p2p1_p50": float("nan"),
        "p2p1_p95": float("nan"),
        "dist_ok_false": 0,
        "gmc_dx_abs_p95": float("nan"),
        "gmc_valid_rate": float("nan"),
        "state_counts": {},
        "recaptured": 0,
        "global_search": 0,
    }
    if not os.path.exists(diag_path):
        return out
    rows = list(csv.DictReader(open(diag_path, newline="", encoding="utf-8")))
    out["frames"] = len(rows)
    st = Counter()
    ratios, dxs, gvalid = [], [], []
    for r in rows:
        st[r.get("state", "")] += 1
        if fnum(r.get("scale_clipped_w", 0), 0) > 0 or fnum(r.get("scale_clipped_h", 0), 0) > 0:
            out["scale_clipped_frames"] += 1
        p1, p2 = fnum(r.get("p1")), fnum(r.get("p2"))
        if p1 == p1 and p1 > 1e-9 and p2 == p2:
            ratios.append(p2 / p1)
        if str(r.get("dist_ok", "1")).strip() in ("0", "False", "false"):
            out["dist_ok_false"] += 1
        dxs.append(abs(fnum(r.get("gmc_dx"), 0.0)))
        gvalid.append(fnum(r.get("gmc_valid", 0), 0.0))
        out["recaptured"] += int(fnum(r.get("recaptured", 0), 0))
        out["global_search"] += int(fnum(r.get("global_search", 0), 0))
    out["state_counts"] = dict(st)
    out["p2p1_p50"] = pct(ratios, 0.50)
    out["p2p1_p95"] = pct(ratios, 0.95)
    out["gmc_dx_abs_p95"] = pct(dxs, 0.95)
    if gvalid:
        out["gmc_valid_rate"] = sum(gvalid) / len(gvalid)
    return out


def fmt(v, nd=2):
    if isinstance(v, float):
        if v != v:
            return "-"
        return f"{v:.{nd}f}"
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--arms", default="A0,A1,A2,A3")
    ap.add_argument("--base", default="A0", help="baseline 臂目录名（默认 A0）")
    ap.add_argument("--cand", default="A3", help="待诊断臂目录名（默认 A3）")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]

    per = {}
    for a in arms:
        p = os.path.join(args.root, a, "metrics_per_sequence.csv")
        if os.path.exists(p):
            per[a] = load_per_seq(p)
    base_arm = args.base
    cand_arm = args.cand
    if base_arm not in per or cand_arm not in per:
        raise SystemExit(f"need {base_arm} and {cand_arm} per-seq csv under {args.root}; got {sorted(per)}")
    lines = []
    lines.append("# A3 退化序列机理表（机器生成，勿手改）")
    lines.append("")
    lines.append(f"- 产物根：`{args.root}`；臂：{', '.join(arms)}")
    lines.append("- 口径：逐序列 AUC 来自各臂 `metrics_per_sequence.csv`（harness_metrics 权威口径，"
                 "分母 = 该序列 GT 帧；coverage / lost_any 另列）")
    lines.append("- **本表只做诊断，不改任何门限 / 判据 / 代码**；R4 容差（退化序列 < 3 条）仍是 docs/07 的 🟡 待标定值")
    lines.append("")
    lines.append("## 1. AUC 对照（定位是哪一步开始掉）")
    lines.append("")
    head = "| 序列 | " + " | ".join(arms) + " | Δ(A3−A0) |"
    lines.append(head)
    lines.append("|" + "---|" * (len(arms) + 2))
    for seq in DEGRADED + TUNING:
        vals = []
        for a in arms:
            r = per.get(a, {}).get(seq)
            vals.append(fnum(r["auc"]) * 100 if r else float("nan"))
        d = fnum(per[cand_arm][seq]["auc"]) * 100 - fnum(per[base_arm][seq]["auc"]) * 100
        lines.append(f"| {seq} | " + " | ".join(fmt(v) for v in vals) + f" | {fmt(d)} |")
    lines.append("")
    lines.append("## 2. A3 逐序列机理中间量")
    lines.append("")
    cols = [
        ("AUC", lambda r: fnum(r["auc"]) * 100),
        ("ce_p50", lambda r: fnum(r["ce_p50"])),
        ("ce_p95", lambda r: fnum(r["ce_p95"])),
        ("lost_ce", lambda r: fnum(r["lost_ce"], 0)),
        ("lost_any", lambda r: fnum(r["lost_any"], 0)),
        ("coverage", lambda r: fnum(r["coverage"])),
        ("escape", lambda r: fnum(r["escape_frames"], 0)),
        ("hold", lambda r: fnum(r["hold_frames"], 0)),
        ("redetect", lambda r: fnum(r["redetect_frames"], 0)),
        ("trig", lambda r: fnum(r["redetect_triggers"], 0)),
        ("recap_ok", lambda r: fnum(r["recapture_ok"], 0)),
        ("recap_false", lambda r: fnum(r["recapture_false"], 0)),
        ("size_frozen", lambda r: fnum(r["size_frozen_frames"], 0)),
        ("ambiguous", lambda r: fnum(r["ambiguous_frames"], 0)),
        ("zoom", lambda r: fnum(r["zoom_events"], 0)),
        ("gmc_fail", lambda r: fnum(r["gmc_fail_rate"])),
        ("alpha_dev", lambda r: fnum(r["alpha_absdev_mean"])),
        ("area_max", lambda r: fnum(r["area_ratio_max"])),
        ("norm_p50", lambda r: fnum(r["norm_p50"])),
        ("norm_p05", lambda r: fnum(r["norm_p05"])),
        ("ms/帧", lambda r: fnum(r["ms_per_frame"])),
    ]
    lines.append("| 序列 | " + " | ".join(c[0] for c in cols) + " |")
    lines.append("|" + "---|" * (len(cols) + 1))
    for seq in DEGRADED + TUNING:
        r = per[cand_arm][seq]
        lines.append(f"| {seq} | " + " | ".join(fmt(f(r)) for _, f in cols) + " |")
    lines.append("")
    lines.append("## 3. A3 逐帧 diag 补充量（per-seq csv 里没有的）")
    lines.append("")
    lines.append("| 序列 | frames | state 分布 | scale_clipped 帧 | p2/p1 p50 | p2/p1 p95 | dist_ok=False 帧 | "
                 "|gmc_dx| p95 | gmc_valid 率 | recaptured | global_search |")
    lines.append("|" + "---|" * 11)
    extra = {}
    for seq in DEGRADED + TUNING:
        e = diag_extra(os.path.join(args.root, cand_arm, "results", f"{seq}_diag.csv"))
        extra[seq] = e
        lines.append(
            f"| {seq} | {e['frames']} | {e['state_counts']} | {e['scale_clipped_frames']} | "
            f"{fmt(e['p2p1_p50'], 3)} | {fmt(e['p2p1_p95'], 3)} | {e['dist_ok_false']} | "
            f"{fmt(e['gmc_dx_abs_p95'])} | {fmt(e['gmc_valid_rate'], 3)} | {e['recaptured']} | {e['global_search']} |")
    lines.append("")
    lines.append("## 4. A0 同序列对照（无防线 ⇒ 用来确认是 harness 引入的差异）")
    lines.append("")
    lines.append("| 序列 | AUC | ce_p50 | ce_p95 | lost_ce | escape | area_max | ms/帧 |")
    lines.append("|" + "---|" * 8)
    for seq in DEGRADED + TUNING:
        r = per[base_arm][seq]
        lines.append(f"| {seq} | {fmt(fnum(r['auc']) * 100)} | {fmt(fnum(r['ce_p50']))} | {fmt(fnum(r['ce_p95']))} | "
                     f"{fmt(fnum(r['lost_ce'], 0))} | {fmt(fnum(r['escape_frames'], 0))} | "
                     f"{fmt(fnum(r['area_ratio_max']))} | {fmt(fnum(r['ms_per_frame']))} |")
    lines.append("")
    lines.append("## 5. 读法（**不是结论，只是判读线索**）")
    lines.append("")
    lines.append("- `hold` / `redetect` 帧占比高 + `recap_ok` 低 ⇒ 状态机把序列长时间挂起（coast 外推），"
                 "AUC 掉分主要来自外推段；")
    lines.append("- `size_frozen` / `scale_clipped` 帧多 + `area_max` 远小于 A0 ⇒ 尺度守卫在目标真实变大/变小时把框锁死；")
    lines.append("- `p2/p1` p95 高 + `ambiguous` 多 ⇒ 双峰竞争（同类干扰物）触发冻结；")
    lines.append("- `gmc_fail` 高 / `|gmc_dx|` p95 大 / `zoom` 多 ⇒ GMC 在这条序列上不可靠或变焦剧烈；")
    lines.append("- `dist_ok=False` 帧多 ⇒ 运动门控把真目标判成「偏离预测」而压制；")
    lines.append("- 若 A1（只 GMC）已掉 ⇒ 掉分来自 GMC；若 A1 正常、A2 掉 ⇒ 来自状态机；A2 正常、A3 掉 ⇒ 来自门控/尺度守卫。")
    lines.append("")
    lines.append("## 6. 未验证 / 局限")
    lines.append("")
    lines.append("- 本表**没有**做因果干预（没有逐条关掉某道防线重跑），只能给出相关性线索；")
    lines.append("- 判定 A3 的 `state` 列是**帧末状态**（重捕帧会记成 TRACK），逐帧归因时请结合 `recaptured` / `global_search`；")
    lines.append("- 5 条吊舱片段无 GT，不在本表范围内。")
    lines.append("")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"[ok] wrote {args.out} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
