#!/usr/bin/env python3
"""第九波 B：回退 + 几何一致 / 共识 组合规则（**离线，只吃产物**，不跑推理）。

预注册规则见 `docs/20-第九波B-组合规则二.md` §4（跑前落盘，跑后不改）：
  fb_geom       F1  主臂 TRACK 且 norm_score ≥ θ ⇒ 主臂；否则在 {回退臂, 主臂} 里取与上一帧已输出框 IoU 更大者（平局取回退臂）
  fb_state      F2  主臂 TRACK 且 norm_score ≥ θ 且 ambiguous=0 且（t=0 或 gmc_valid=1）⇒ 主臂；否则回退臂
  fb_hyst       F3  带回差的回退：连续 n_bad 帧 bad ⇒ 切回退臂；连续 n_good 帧 good ⇒ 切回主臂；中间区保持并清零计数
  geom_only     M1  每帧在 {回退臂, 主臂} 里取与上一帧已输出框 IoU 更大者（平局取主臂）；不用分数
  medoid        M2/M3  候选池里取「与其余候选平均 IoU 最大」者；平局取与上一帧已输出框 IoU 更大者；再平局取候选表靠前者
  medoid_track  M4  只在 state=TRACK 的候选里取 medoid；一个都没有 ⇒ 输出上一帧已输出框（保持，diag 沿用上一输出帧那一行）

合成臂产物与真臂同格式：results/<seq>.txt / _out.txt / _score.txt / _diag.csv（末尾加 src_arm 列）
+ results/track_summary.json。⛔ 不写 _time.txt（合成臂没有单一执行机时延）；⛔ 不用 GT；⛔ 不读 best_score。

用法（服务器）：
  python3 wave9/offline_select_b.py --root <out/harness> --name F1 --rule fb_geom --arms A3,A0h --theta 0.35 --out <out/harness/F1>
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from offline_select import fnum, iou, load_boxes, read_diag, read_lines, state_used  # noqa: E402

RULES = ["fb_geom", "fb_state", "fb_hyst", "geom_only", "medoid", "medoid_track"]


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, help="含各真臂目录的根（out/harness 或 out/harness_blind）")
    p.add_argument("--name", required=True, help="合成臂名（F1… / M1…）")
    p.add_argument("--rule", required=True, choices=RULES)
    p.add_argument("--arms", required=True, help="候选臂，逗号分隔，顺序即最后平局优先级")
    p.add_argument("--out", required=True)
    p.add_argument("--primary", default="A3", help="主臂（fb_* / geom_only 用；默认 A3）")
    p.add_argument("--fallback", default="A0h", help="回退臂（fb_* / geom_only 用；默认 A0h）")
    p.add_argument("--theta", type=float, default=0.35)
    p.add_argument("--theta-out", type=float, default=0.45)
    p.add_argument("--n-bad", type=int, default=2)
    p.add_argument("--n-good", type=int, default=3)
    return p.parse_args()


def flag(row, key):
    return int(fnum(row.get(key, 0), 0) or 0)


def healthy(row, s, theta):
    return state_used(row) == "TRACK" and np.isfinite(s) and s >= theta


def medoid(boxes_t, cands, prev_box, order):
    """cands 内取与其余候选平均 IoU 最大者；平局取与 prev_box IoU 更大者；再平局取 order 靠前者。"""
    best, best_key = None, None
    for i in cands:
        others = [j for j in cands if j != i]
        mean_iou = float(np.mean([iou(boxes_t[i], boxes_t[j]) for j in others])) if others else 0.0
        cont = iou(boxes_t[i], prev_box) if prev_box is not None else 0.0
        key = (round(mean_iou, 9), round(cont, 9), -order[i])
        if best_key is None or key > best_key:
            best, best_key = i, key
    return best


def main():
    a = parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    if a.rule in ("fb_geom", "fb_state", "fb_hyst", "geom_only"):
        for x in (a.primary, a.fallback):
            if x not in arms:
                raise SystemExit(f"{a.rule}: {x} 不在候选臂 {arms} 里")
    ip = arms.index(a.primary) if a.primary in arms else 0
    ifb = arms.index(a.fallback) if a.fallback in arms else (1 if len(arms) > 1 else 0)
    order = {i: i for i in range(len(arms))}
    root, out = a.root, a.out
    res_out = os.path.join(out, "results")
    os.makedirs(res_out, exist_ok=True)

    seqs = sorted(f[:-4] for f in os.listdir(os.path.join(root, arms[0], "results"))
                  if f.endswith(".txt") and not f.endswith(("_out.txt", "_score.txt", "_time.txt")))
    labels = list(arms) + ["HOLD"]
    stats = {"arm": a.name, "rule": a.rule, "arms": arms, "primary": a.primary, "fallback": a.fallback,
             "theta": a.theta, "theta_out": a.theta_out, "n_bad": a.n_bad, "n_good": a.n_good,
             "per_seq": {}, "frames": 0, "source_count": {x: 0 for x in labels},
             "healthy_frames": 0, "episode_lengths": []}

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

        def boxes_t(t):
            return [data[arm]["boxes"][t] for arm in arms]

        sel = np.full(n, -1, dtype=int)          # -1 = HOLD
        prev_box, prev_row, prev_score, prev_out = None, None, None, None
        mode, bad_run, good_run = ip, 0, 0
        healthy_n = 0
        for t in range(n):
            bt = boxes_t(t)
            r_p = data[arms[ip]]["rows"][t]
            s_p = data[arms[ip]]["norm"][t]
            idx = None
            if a.rule == "fb_geom":
                if healthy(r_p, s_p, a.theta):
                    idx = ip
                elif prev_box is None:
                    idx = ip
                else:
                    idx = ifb if iou(bt[ifb], prev_box) >= iou(bt[ip], prev_box) else ip
            elif a.rule == "fb_state":
                ok = (healthy(r_p, s_p, a.theta) and flag(r_p, "ambiguous") == 0
                      and (t == 0 or flag(r_p, "gmc_valid") == 1))
                idx = ip if ok else ifb
            elif a.rule == "fb_hyst":
                st = state_used(r_p)
                bad = st != "TRACK" or not np.isfinite(s_p) or s_p < a.theta
                good = st == "TRACK" and np.isfinite(s_p) and s_p >= a.theta_out
                if bad:
                    bad_run, good_run = bad_run + 1, 0
                elif good:
                    bad_run, good_run = 0, good_run + 1
                else:
                    bad_run, good_run = 0, 0
                if mode == ip and bad_run >= a.n_bad:
                    mode, bad_run, good_run = ifb, 0, 0
                elif mode == ifb and good_run >= a.n_good:
                    mode, bad_run, good_run = ip, 0, 0
                idx = mode
            elif a.rule == "geom_only":
                if prev_box is None:
                    idx = ip
                else:
                    idx = ip if iou(bt[ip], prev_box) >= iou(bt[ifb], prev_box) else ifb
            elif a.rule == "medoid":
                idx = medoid(bt, list(range(len(arms))), prev_box, order)
            else:  # medoid_track
                cands = [i for i in range(len(arms)) if state_used(data[arms[i]]["rows"][t]) == "TRACK"]
                if not cands:
                    idx = -1 if prev_box is not None else 0
                elif len(cands) == 1:
                    idx = cands[0]
                else:
                    idx = medoid(bt, cands, prev_box, order)
            if a.rule in ("fb_geom", "fb_state") and healthy(r_p, s_p, a.theta):
                healthy_n += 1
            if a.rule == "fb_hyst" and state_used(r_p) == "TRACK" and np.isfinite(s_p) and s_p >= a.theta_out:
                healthy_n += 1
            sel[t] = idx

        # ---- 写产物 ----
        with open(os.path.join(res_out, f"{seq}.txt"), "w", encoding="utf-8") as fh, \
             open(os.path.join(res_out, f"{seq}_out.txt"), "w", encoding="utf-8") as fo, \
             open(os.path.join(res_out, f"{seq}_score.txt"), "w", encoding="utf-8") as fs, \
             open(os.path.join(res_out, f"{seq}_diag.csv"), "w", newline="", encoding="utf-8") as fd:
            w = csv.DictWriter(fd, fieldnames=union)
            w.writeheader()
            for t in range(n):
                idx = int(sel[t])
                if idx < 0:                                   # HOLD：输出上一帧已输出框
                    box, row, sc, oc = prev_box, dict(prev_row), prev_score, prev_out
                    row["frame"] = t
                    row["src_arm"] = "HOLD"
                else:
                    arm = arms[idx]
                    box = data[arm]["boxes"][t]
                    row = dict(data[arm]["rows"][t])
                    row["src_arm"] = arm
                    src = data[arm]["score"]
                    sc = src[t] if src and len(src) == n else "nan\tnan\tnan"
                    src = data[arm]["out"]
                    oc = src[t] if src and len(src) == n else "1"
                fh.write("\t".join(f"{v:.2f}" for v in box) + "\n")
                fo.write(oc + "\n")
                fs.write(sc + "\n")
                w.writerow({k: row.get(k, "") for k in union})
                prev_box, prev_row, prev_score, prev_out = box, row, sc, oc

        lab = [arms[i] if i >= 0 else "HOLD" for i in sel]
        cnt = {x: int(sum(1 for v in lab if v == x)) for x in labels}
        for x in labels:
            stats["source_count"][x] += cnt[x]
        stats["frames"] += n
        stats["healthy_frames"] += healthy_n
        switches = int(sum(1 for t in range(1, n) if lab[t] != lab[t - 1]))
        # 回退片段（来源 ≠ 主臂的连续帧）
        eps, run = [], 0
        for v in lab:
            if v != arms[ip]:
                run += 1
            elif run:
                eps.append(run)
                run = 0
        if run:
            eps.append(run)
        stats["episode_lengths"].extend(eps)
        stats["per_seq"][seq] = {"frames": n, "source_count": cnt, "switches": switches,
                                  "episodes": len(eps), "episode_max": max(eps) if eps else 0,
                                  "healthy_frac": round(healthy_n / n, 4) if n else None}

    cfg = {"synthetic": True, "rule": a.rule, "source_arms": arms, "primary": a.primary, "fallback": a.fallback,
           "theta": a.theta, "theta_out": a.theta_out, "n_bad": a.n_bad, "n_good": a.n_good,
           "dynamic_factor_on_zoom": False, "output_policy": "coast"}
    with open(os.path.join(res_out, "track_summary.json"), "w", encoding="utf-8") as fh:
        json.dump({"arm": a.name, "config": cfg, "synthetic": True,
                   "note": "第九波 B 离线合成臂（GT-free 回退 + 几何一致 / 共识）；判据与真臂同一套"},
                  fh, ensure_ascii=False, indent=2)

    tot = max(stats["frames"], 1)
    stats["source_share"] = {x: round(stats["source_count"][x] / tot, 6) for x in labels}
    el = np.array(stats["episode_lengths"], dtype=float)
    stats["episodes"] = {"n": int(el.size),
                          "p50": round(float(np.median(el)), 1) if el.size else None,
                          "p90": round(float(np.percentile(el, 90)), 1) if el.size else None,
                          "max": int(el.max()) if el.size else 0}
    stats["healthy_frac"] = round(stats["healthy_frames"] / tot, 6)
    stats["switches"] = int(sum(v["switches"] for v in stats["per_seq"].values()))
    del stats["episode_lengths"]
    with open(os.path.join(out, "selection_stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=1)
    print(f"[offline_select_b] {a.name} rule={a.rule} arms={arms} seqs={len(seqs)} frames={stats['frames']} "
          f"share={stats['source_share']} switches={stats['switches']} episodes={stats['episodes']}", flush=True)


if __name__ == "__main__":
    main()
