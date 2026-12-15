#!/usr/bin/env python3
"""第九波 A：GT-free 多臂逐帧择优（**离线，只吃产物**，不跑推理）。

预注册规则见 `docs/18-第九波-离线组合研究.md` §4（跑前落盘）：
  argmax         候选臂集合内逐帧取 diag.norm_score 最高者
  argmax_geom    argmax + 几何一致性（与上一帧已选框 IoU ≥ min_iou；都不满足 ⇒ 沿用上一帧所选臂）
  fallback_thr   主臂处于 TRACK 且 norm_score ≥ θ ⇒ 主臂，否则回退臂
  state_fallback 主臂 diag 触发任一风险（state_used≠TRACK / ambiguous / t≥1 且 gmc_valid=0 /
                 size_frozen 连续 ≥ N 帧）⇒ 回退臂，否则主臂

合成臂产物与真臂同格式：results/<seq>.txt / _out.txt / _score.txt / _diag.csv（末尾加 src_arm 列）
+ results/track_summary.json。⛔ 不写 _time.txt（合成臂没有单一执行机时延）；⛔ 不用 GT；⛔ 不读 best_score。

用法（服务器）：
  python3 wave9/offline_select.py --root <out/harness> --name C1 --rule argmax --arms A0h,A3 --out <out/harness/C1>
"""
import argparse
import csv
import json
import os

import numpy as np


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, help="含各真臂目录的根（out/harness 或 out/harness_blind）")
    p.add_argument("--name", required=True, help="合成臂名（C1…）")
    p.add_argument("--rule", required=True, choices=["argmax", "argmax_geom", "fallback_thr", "state_fallback"])
    p.add_argument("--arms", required=True, help="候选臂，逗号分隔，顺序即并列优先级")
    p.add_argument("--out", required=True)
    p.add_argument("--primary", default=None, help="fallback_* 规则的主臂（默认候选表第一个）")
    p.add_argument("--fallback", default=None, help="fallback_* 规则的回退臂（默认候选表第二个）")
    p.add_argument("--theta", type=float, default=0.45)
    p.add_argument("--min-iou", type=float, default=0.1)
    p.add_argument("--n-frozen", type=int, default=3)
    return p.parse_args()


def load_boxes(path):
    for d in ("\t", ",", " "):
        try:
            return np.atleast_2d(np.loadtxt(path, delimiter=d, dtype=np.float64))
        except Exception:
            continue
    raise ValueError(f"cannot parse {path}")


def read_diag(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        return list(rd.fieldnames or []), list(rd)


def read_lines(path):
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return [ln.rstrip("\n") for ln in fh if ln.strip() != ""]


def fnum(s, default=float("nan")):
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def iou(a, b):
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax1 + aw, bx1 + bw), min(ay1 + ah, by1 + bh)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


def state_used(row):
    return row.get("state_used") or row.get("state") or "TRACK"


def argmax_score(arms, data, t, cand):
    best, best_s = None, -float("inf")
    for i in cand:
        s = data[arms[i]]["norm"][t]
        if np.isfinite(s) and s > best_s:
            best, best_s = i, s
    return best if best is not None else (cand[0] if cand else 0)


def main():
    a = parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    primary = a.primary or arms[0]
    fallback = a.fallback or (arms[1] if len(arms) > 1 else arms[0])
    if a.rule in ("fallback_thr", "state_fallback"):
        for x in (primary, fallback):
            if x not in arms:
                raise SystemExit(f"{a.rule}: {x} 不在候选臂 {arms} 里")
    ip, ifb = arms.index(primary), arms.index(fallback)
    root, out = a.root, a.out
    res_out = os.path.join(out, "results")
    os.makedirs(res_out, exist_ok=True)

    seqs = sorted(f[:-4] for f in os.listdir(os.path.join(root, arms[0], "results"))
                  if f.endswith(".txt") and not f.endswith(("_out.txt", "_score.txt", "_time.txt")))
    stats = {"arm": a.name, "rule": a.rule, "arms": arms, "primary": primary, "fallback": fallback,
             "theta": a.theta, "min_iou": a.min_iou, "n_frozen": a.n_frozen,
             "per_seq": {}, "frames": 0, "source_count": {x: 0 for x in arms}}
    margins_all = []
    for seq in seqs:
        data = {}
        n = None
        for arm in arms:
            boxes = load_boxes(os.path.join(root, arm, "results", f"{seq}.txt"))
            fields, rows = read_diag(os.path.join(root, arm, "results", f"{seq}_diag.csv"))
            if len(rows) != boxes.shape[0]:
                raise SystemExit(f"{arm}/{seq}: diag 行数 {len(rows)} != bbox 行数 {boxes.shape[0]}")
            data[arm] = {"boxes": boxes, "fields": fields, "rows": rows,
                         "out": read_lines(os.path.join(root, arm, "results", f"{seq}_out.txt")),
                         "score": read_lines(os.path.join(root, arm, "results", f"{seq}_score.txt")),
                         "norm": np.array([fnum(r.get("norm_score", "")) for r in rows])}
            n = boxes.shape[0] if n is None else n
            if boxes.shape[0] != n:
                raise SystemExit(f"{arm}/{seq}: 帧数 {boxes.shape[0]} != {n}")
        union = []
        for arm in arms:
            for f in data[arm]["fields"]:
                if f not in union:
                    union.append(f)
        union.append("src_arm")

        sel = np.zeros(n, dtype=int)
        prev_idx, prev_box, frozen_run = None, None, 0
        margins = []
        for t in range(n):
            if a.rule == "argmax":
                idx = argmax_score(arms, data, t, list(range(len(arms))))
            elif a.rule == "argmax_geom":
                cand = list(range(len(arms)))
                if prev_box is not None:
                    cand = [i for i in cand if iou(data[arms[i]]["boxes"][t], prev_box) >= a.min_iou]
                idx = argmax_score(arms, data, t, cand) if cand else (prev_idx if prev_idx is not None else 0)
            elif a.rule == "fallback_thr":
                st, s = state_used(data[primary]["rows"][t]), data[primary]["norm"][t]
                idx = ip if (st == "TRACK" and np.isfinite(s) and s >= a.theta) else ifb
            else:  # state_fallback
                r = data[primary]["rows"][t]
                fz = int(fnum(r.get("size_frozen", 0), 0) or 0)
                frozen_run = frozen_run + 1 if fz == 1 else 0
                risk = (state_used(r) != "TRACK"
                        or int(fnum(r.get("ambiguous", 0), 0) or 0) == 1
                        or (t >= 1 and int(fnum(r.get("gmc_valid", 0), 0) or 0) == 0)
                        or frozen_run >= a.n_frozen)
                idx = ifb if risk else ip
            if a.rule in ("argmax", "argmax_geom"):
                ss = sorted((data[arms[i]]["norm"][t] for i in range(len(arms)) if np.isfinite(data[arms[i]]["norm"][t])),
                            reverse=True)
                if len(ss) >= 2:
                    margins.append(ss[0] - ss[1])
            sel[t] = idx
            prev_idx = idx
            prev_box = data[arms[idx]]["boxes"][t]

        with open(os.path.join(res_out, f"{seq}.txt"), "w", encoding="utf-8") as fh:
            for t in range(n):
                fh.write("\t".join(f"{v:.2f}" for v in data[arms[sel[t]]]["boxes"][t]) + "\n")
        with open(os.path.join(res_out, f"{seq}_out.txt"), "w", encoding="utf-8") as fh:
            for t in range(n):
                src = data[arms[sel[t]]]["out"]
                fh.write((src[t] if src and len(src) == n else "1") + "\n")
        with open(os.path.join(res_out, f"{seq}_score.txt"), "w", encoding="utf-8") as fh:
            for t in range(n):
                src = data[arms[sel[t]]]["score"]
                fh.write((src[t] if src and len(src) == n else "nan\tnan\tnan") + "\n")
        with open(os.path.join(res_out, f"{seq}_diag.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=union)
            w.writeheader()
            for t in range(n):
                arm = arms[sel[t]]
                row = dict(data[arm]["rows"][t])
                row["src_arm"] = arm
                w.writerow({k: row.get(k, "") for k in union})

        cnt = {x: int((sel == i).sum()) for i, x in enumerate(arms)}
        for x in arms:
            stats["source_count"][x] += cnt[x]
        stats["frames"] += n
        m = np.array(margins) if margins else np.array([])
        margins_all.extend(margins)
        stats["per_seq"][seq] = {
            "frames": n, "source_count": cnt,
            "switches": int((sel[1:] != sel[:-1]).sum()) if n > 1 else 0,
            "margin_p50": round(float(np.median(m)), 4) if m.size else None,
        }

    cfg = {"synthetic": True, "rule": a.rule, "source_arms": arms, "primary": primary, "fallback": fallback,
           "theta": a.theta, "min_iou": a.min_iou, "n_frozen": a.n_frozen,
           "dynamic_factor_on_zoom": False, "output_policy": "coast"}
    with open(os.path.join(res_out, "track_summary.json"), "w", encoding="utf-8") as fh:
        json.dump({"arm": a.name, "config": cfg, "synthetic": True,
                   "note": "第九波 A 离线合成臂（GT-free 逐帧择优）；判据与真臂同一套"}, fh, ensure_ascii=False, indent=2)

    tot = max(stats["frames"], 1)
    stats["source_share"] = {x: round(stats["source_count"][x] / tot, 6) for x in arms}
    mm = np.array(margins_all) if margins_all else np.array([])
    stats["margin"] = ({"n": int(mm.size), "p10": round(float(np.percentile(mm, 10)), 4),
                        "p50": round(float(np.percentile(mm, 50)), 4),
                        "p90": round(float(np.percentile(mm, 90)), 4),
                        "frac_lt_0.02": round(float((mm < 0.02).mean()), 4)} if mm.size else None)
    with open(os.path.join(out, "selection_stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=1)
    print(f"[offline_select] {a.name} rule={a.rule} arms={arms} seqs={len(seqs)} frames={stats['frames']} "
          f"share={stats['source_share']}", flush=True)


if __name__ == "__main__":
    main()
