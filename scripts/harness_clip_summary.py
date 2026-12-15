#!/usr/bin/env python3
"""吊舱片段（**无 GT**）逐臂定性对照表（机器生成，勿手改）。

只读 `<clips_root>/<ARM>/results/<tag>_{diag.csv,txt,out.txt,time.txt}`，
输出「每条片段 × 每个臂」的 proxy 量：覆盖率 / 状态分布 / 重捕 / 检测器 / 框面积 / 位移 / norm_score / ms 每帧。

🔴 片段**没有 GT** ⇒ 这里**没有任何精度指标**，只有 proxy（框面积、位移、状态机行为、score）。

用法（服务器）：
  python3 harness_clip_summary.py --clips-root /mnt/data/siping/gimbal_sot/out/harness/clips_wave3 \
      --arms A0,A3,A6 --out /mnt/data/siping/gimbal_sot/out/harness/clips_wave3/summary.md
"""
import argparse
import csv
import math
import os

TAGS = ["v11_suv", "v13_whitecar", "v13_rider", "v15_rider", "v09_ir_car"]


def fnum(v, d=float("nan")):
    try:
        return float(v)
    except Exception:
        return d


def pct(vals, q):
    vals = sorted(v for v in vals if v == v)
    if not vals:
        return float("nan")
    k = (len(vals) - 1) * q
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return vals[lo] if lo == hi else vals[lo] + (vals[hi] - vals[lo]) * (k - lo)


def read_boxes(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            p = line.split()
            if len(p) < 4:
                continue
            rows.append([fnum(x) for x in p[:4]])
    return rows


def read_col(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(fnum(line))
    return out


def summarize(arm_dir, tag):
    res = os.path.join(arm_dir, "results")
    d = {"tag": tag, "exists": False}
    diag_p = os.path.join(res, f"{tag}_diag.csv")
    box_p = os.path.join(res, f"{tag}.txt")
    out_p = os.path.join(res, f"{tag}_out.txt")
    time_p = os.path.join(res, f"{tag}_time.txt")
    if not (os.path.exists(diag_p) and os.path.exists(box_p)):
        return d
    d["exists"] = True
    boxes = read_boxes(box_p)
    outs = read_col(out_p) if os.path.exists(out_p) else []
    times = read_col(time_p) if os.path.exists(time_p) else []
    rows = list(csv.DictReader(open(diag_p, newline="", encoding="utf-8")))
    d["frames"] = len(rows)
    d["ms_per_frame"] = (sum(times[1:]) / max(len(times) - 1, 1) * 1000.0) if len(times) > 1 else float("nan")
    d["coverage"] = (sum(1 for v in outs if v >= 0.5) / len(outs)) if outs else float("nan")
    st_key = "state_used" if rows and rows[0].get("state_used") not in (None, "") else "state"
    states = [r.get(st_key, "") or r.get("state", "") for r in rows]
    d["state_counts"] = {s: states.count(s) for s in sorted(set(states))}
    d["hold_frames"] = states.count("HOLD")
    d["redetect_frames"] = states.count("REDETECT")
    trig = 0
    for i in range(1, len(states)):
        if states[i] == "REDETECT" and states[i - 1] != "REDETECT":
            trig += 1
    d["redetect_triggers"] = trig
    d["recaptured"] = sum(int(fnum(r.get("recaptured", 0), 0)) for r in rows)
    for k in ("det_ran", "det_boxes", "det_used", "det_rejected", "global_search"):
        d[k] = sum(int(fnum(r.get(k, 0), 0)) for r in rows)
    areas = [b[2] * b[3] for b in boxes if b[2] == b[2] and b[3] == b[3]]
    if areas:
        d["area_first"] = areas[0]
        d["area_last"] = areas[-1]
        d["area_max"] = max(areas)
        d["area_min"] = min(areas)
        d["area_max_over_first"] = max(areas) / areas[0] if areas[0] > 0 else float("nan")
        d["area_last_over_first"] = areas[-1] / areas[0] if areas[0] > 0 else float("nan")
    disps = []
    for i in range(1, len(boxes)):
        a, b = boxes[i - 1], boxes[i]
        ca = (a[0] + a[2] / 2.0, a[1] + a[3] / 2.0)
        cb = (b[0] + b[2] / 2.0, b[1] + b[3] / 2.0)
        disps.append(math.hypot(cb[0] - ca[0], cb[1] - ca[1]))
    d["disp_p50"] = pct(disps, 0.50)
    d["disp_p95"] = pct(disps, 0.95)
    d["disp_max"] = max(disps) if disps else float("nan")
    ns = [fnum(r.get("norm_score")) for r in rows]
    d["norm_p50"] = pct(ns, 0.50)
    d["norm_p05"] = pct(ns, 0.05)
    return d


def f(v, nd=2):
    if isinstance(v, float):
        return "-" if v != v else f"{v:.{nd}f}"
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips-root", required=True)
    ap.add_argument("--arms", default="A0,A3,A6")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]

    data = {}
    for a in arms:
        for t in TAGS:
            data[(a, t)] = summarize(os.path.join(args.clips_root, a), t)

    L = []
    L.append("# 吊舱片段 × 臂 定性对照（机器生成，勿手改）")
    L.append("")
    L.append(f"- 产物根：`{args.clips_root}`；臂：{', '.join(arms)}")
    L.append("- 🔴 **5 条片段全部无 GT** ⇒ 本表**没有任何精度指标**，只有 proxy（覆盖率 / 状态机行为 / 框面积 / 位移 / norm_score / ms 每帧）")
    L.append("- `ms/帧` = 服务器 RTX 4090 D FP32，**不是板卡**")
    L.append("- `state` 口径：优先用 `state_used`（裁图时实际状态），旧 diag 回落到 `state`（帧末状态）")
    L.append("")
    L.append("## 1. 逐片段 × 逐臂")
    L.append("")
    cols = ["frames", "coverage", "ms_per_frame", "hold_frames", "redetect_frames", "redetect_triggers",
            "recaptured", "global_search", "det_ran", "det_boxes", "det_used", "det_rejected",
            "area_max_over_first", "area_last_over_first", "disp_p50", "disp_p95", "disp_max",
            "norm_p50", "norm_p05"]
    L.append("| 片段 | 臂 | " + " | ".join(cols) + " |")
    L.append("|" + "---|" * (len(cols) + 2))
    for t in TAGS:
        for a in arms:
            d = data[(a, t)]
            if not d.get("exists"):
                L.append(f"| {t} | {a} | " + " | ".join("-" for _ in cols) + " |")
                continue
            L.append(f"| {t} | {a} | " + " | ".join(f(d.get(c)) for c in cols) + " |")
    L.append("")
    L.append("## 2. 头条对照（每条片段：框面积倍数 / 位移 p95 / REDETECT 帧 / 重捕 / ms 每帧）")
    L.append("")
    L.append("| 片段 | 指标 | " + " | ".join(arms) + " |")
    L.append("|" + "---|" * (len(arms) + 2))
    for t in TAGS:
        for label, key in [("框面积 max/first", "area_max_over_first"), ("位移 p95 (px)", "disp_p95"),
                           ("REDETECT 帧", "redetect_frames"), ("重捕命中帧", "recaptured"),
                           ("覆盖率", "coverage"), ("ms/帧", "ms_per_frame")]:
            vals = []
            for a in arms:
                d = data[(a, t)]
                vals.append(f(d.get(key)) if d.get("exists") else "-")
            L.append(f"| {t} | {label} | " + " | ".join(vals) + " |")
    L.append("")
    L.append("## 3. 状态分布")
    L.append("")
    L.append("| 片段 | 臂 | state 分布 |")
    L.append("|---|---|---|")
    for t in TAGS:
        for a in arms:
            d = data[(a, t)]
            L.append(f"| {t} | {a} | {d.get('state_counts', '-') if d.get('exists') else '-'} |")
    L.append("")
    L.append("## 4. 局限")
    L.append("")
    L.append("- 无 GT ⇒ 「是否跟的是原目标」**不可判**；`recaptured` 只说明状态机重锁成功，不说明锁对了；")
    L.append("- 位移 / 面积是**框的**运动，不是目标真值运动；")
    L.append("- A6 的 `det_used` 是「被拿去验证的候选数」（每个候选 = 1 次 search 图前向），**不是**命中数。")
    L.append("")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {args.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
