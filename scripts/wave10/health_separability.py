#!/usr/bin/env python3
"""第十波 A 中间量：诊断量区分度 + 漏切 / 误切清单（**只读产物**；GT 只用于事后对账，不参与规则）。

用法（服务器）：
  python3 wave10/health_separability.py --root ../out/harness --judge ../out/harness/judge_wave10a/judge_report.json \
      --arms K1,K2,K3,K4,K5 --out ../out/harness/wave10a_separability.md
"""
import argparse
import csv
import json
import os

import numpy as np


def per_seq_auc(root, arm):
    out = {}
    with open(os.path.join(root, arm, "metrics_per_sequence.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["seq"]] = float(r["auc"]) * 100.0
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--judge", required=True)
    p.add_argument("--arms", default="K1,K2,K3,K4,K5")
    p.add_argument("--health-from", default="K1", help="读诊断量窗口统计的臂目录（各臂的 health_stats.json 相同）")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    arms = [x for x in a.arms.split(",") if x]
    auc3, auc0 = per_seq_auc(a.root, "A3"), per_seq_auc(a.root, "A0h")
    j = json.load(open(a.judge, encoding="utf-8"))
    r4 = j["checks"]["R4_no_regression"]["per_arm"]
    deg3 = {d["seq"] if isinstance(d, dict) else d for d in r4["A3"]["degraded_seqs"]}
    hs = json.load(open(os.path.join(a.root, a.health_from, "health_stats.json"), encoding="utf-8"))["per_seq"]
    sw = {}
    for k in arms:
        st = json.load(open(os.path.join(a.root, k, "selection_stats.json"), encoding="utf-8"))
        sw[k] = {x["seq"]: x["switch_frame"] for x in st["switched_seqs"]}
    seqs = sorted(auc3)
    lines = []
    lines.append("# 第十波 A 中间量：诊断量区分度 + 漏切 / 误切（机器生成）\n")
    lines.append(f"- A3 退化序列（判据 R4，> 5 pp）：{sorted(deg3)}")
    lines.append(f"- 规则臂：{arms}；诊断量窗口统计取自 `{a.health_from}/health_stats.json`\n")

    # ---- 区分度：退化 vs 其余 ----
    lines.append("## 1. 诊断量区分度（A3 退化序列 vs 其余；中位数 / p25–p75）\n")
    lines.append("| 窗口 | 量 | A3 退化（n=%d） | 其余（n=%d） |" % (len(deg3), len(seqs) - len(deg3)))
    lines.append("|:--|:--|:--|:--|")
    for win in ("w100", "w200", "full"):
        for key in ("amb_rate", "frozen_rate", "gmc_rej_rate"):
            d = np.array([hs[s][win][key] for s in seqs if s in deg3 and np.isfinite(hs[s][win][key])])
            o = np.array([hs[s][win][key] for s in seqs if s not in deg3 and np.isfinite(hs[s][win][key])])
            def q(x):
                return f"{np.median(x):.3f}（{np.percentile(x,25):.3f}–{np.percentile(x,75):.3f}）" if x.size else "n/a"
            lines.append(f"| {win} | {key} | {q(d)} | {q(o)} |")
    lines.append("")

    # ---- 逐规则：命中 / 误切 / 漏切 ----
    lines.append("## 2. 逐规则命中 / 误切 / 漏切\n")
    lines.append("| 臂 | 切换序列数 | 命中（A3 退化且被切） | 误切（A3 未退化却被切） | 漏切（A3 退化但未切） | 被切序列 A0h−A3 AUC 合计(pp) |")
    lines.append("|:--|--:|--:|--:|--:|--:|")
    for k in arms:
        s = set(sw[k])
        hit, false, miss = sorted(s & deg3), sorted(s - deg3), sorted(deg3 - s)
        gain = sum(auc0[x] - auc3[x] for x in s)
        lines.append(f"| {k} | {len(s)} | {len(hit)} {hit} | {len(false)} {false} | {len(miss)} {miss} | {gain:+.2f} |")
    lines.append("")

    # ---- 逐序列明细 ----
    lines.append("## 3. 逐序列明细\n")
    lines.append("| seq | A3 AUC | A0h AUC | A3 退化 | w100 amb/frozen/gmc_rej | w200 amb/frozen/gmc_rej | full amb/frozen/gmc_rej | " + " | ".join(f"{k} 切换帧" for k in arms) + " |")
    lines.append("|:--|--:|--:|:--|:--|:--|:--|" + ":--|" * len(arms))
    for s in seqs:
        h = hs[s]
        def f(win):
            return "/".join(f"{h[win][x]:.2f}" if np.isfinite(h[win][x]) else "nan" for x in ("amb_rate", "frozen_rate", "gmc_rej_rate"))
        lines.append(f"| {s} | {auc3[s]:.2f} | {auc0[s]:.2f} | {'是' if s in deg3 else ''} | {f('w100')} | {f('w200')} | {f('full')} | "
                     + " | ".join(str(sw[k].get(s, "")) for k in arms) + " |")
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()
