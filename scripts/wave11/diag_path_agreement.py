#!/usr/bin/env python3
"""第十一波 · 两路一致性诊断（**只读产物**，不改臂）：量化「融合是否把峰砍掉」。

对每个臂扫 results/*_diag.csv 的双路帧（tta_paths ≥ 2），统计：
  - 两路在融合峰值处的分数差 |s0 − s_other|（s_other = s1 或 sf）分布；
  - 融合后峰值 / 融合前峰值（< 0.8 记为「峰被砍」）；
  - |Δ| > 0.2 的帧上 norm_score 与非 TRACK 占比（对照其余帧）。

用法（服务器 out/harness 下）：
    python3 wave11/diag_path_agreement.py --arms T1,T2,T3,T4
"""
import argparse
import csv
import glob
import os

import numpy as np


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--root", default=".")
    p.add_argument("--arms", required=True)
    p.add_argument("--thr", type=float, default=0.2)
    return p.parse_args()


def main():
    args = parse_args()
    for arm in [a.strip() for a in args.arms.split(",") if a.strip()]:
        rows = []
        for f in sorted(glob.glob(os.path.join(args.root, arm, "results", "*_diag.csv"))):
            seq = os.path.basename(f)[: -len("_diag.csv")]
            with open(f, newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    if r.get("frame") == "0" or r.get("tta_paths") in (None, "1"):
                        continue
                    try:
                        s0 = float(r["tta_s0"])
                        s1 = float(r.get("tta_s1") or "nan")
                        sf = float(r.get("tta_sf") or "nan")
                        pk0 = float(r["tta_peak_s0"])
                        pkf = float(r["tta_peak_fused"])
                        ns = float(r["norm_score"])
                    except (KeyError, ValueError):
                        continue
                    other = s1 if np.isfinite(s1) else sf
                    if not np.isfinite(other):
                        continue
                    rows.append((seq, int(r["frame"]), s0, other, pk0, pkf, ns, r.get("state", "?")))
        if not rows:
            print(f"== {arm}: 无双路帧")
            continue
        a = np.array([(x[2], x[3], x[4], x[5], x[6]) for x in rows], dtype=np.float64)
        d = np.abs(a[:, 0] - a[:, 1])
        ratio = a[:, 3] / np.maximum(a[:, 2], 1e-9)
        hi = d > args.thr
        non_track = np.array([x[7] != "TRACK" for x in rows])
        print(f"== {arm}: 双路帧 {len(rows)}（{len({x[0] for x in rows})} 条序列）")
        print(f"   |s0−s_other| p50 {np.median(d):.3f} / p90 {np.percentile(d, 90):.3f} / max {d.max():.3f}")
        print(f"   融合峰/原峰 p50 {np.median(ratio):.3f}；峰被砍到 <0.8 的帧占比 {np.mean(ratio < 0.8) * 100:.1f}%")
        print(f"   |Δ|>{args.thr} 的帧占比 {np.mean(hi) * 100:.1f}%：norm_score p50 {np.median(a[hi, 4]):.3f}"
              f"（其余 {np.median(a[~hi, 4]):.3f}）；非 TRACK 占比 {np.mean(non_track[hi]) * 100:.1f}%"
              f"（其余 {np.mean(non_track[~hi]) * 100:.1f}%）")


if __name__ == "__main__":
    main()
