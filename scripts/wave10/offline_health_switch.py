#!/usr/bin/env python3
"""第十波 A：序列级「健康度回退」离线合成（**只吃产物，不跑推理**）。

预注册规则见 `docs/22-第十波A-序列级健康度回退.md` §3（跑前落盘，跑后不改）：
  once     第 N 帧算一次前窗（帧 1..N）诊断量；任一超阈值 ⇒ 从第 N 帧起整段改用回退臂（单向）
  rolling  每 50 帧用最近 100 帧重判；不健康 ⇒ 回退臂；连续 100 帧健康 ⇒ 切回主臂

判定量（全部来自**主臂**的 diag，运行时 GT-free）：
  amb_rate     窗内 ambiguous == 1 占比
  frozen_rate  窗内 size_frozen == 1 占比
  gmc_rej_rate 窗内 frame ≥ 1 且 gmc_valid == 0 占比

⛔ 不用 GT / AUC 参与判定；⛔ 不读 best_score；⛔ 不改 scripts/wave9 既有脚本。
合成臂产物与真臂同格式：results/<seq>.txt / _out.txt / _score.txt / _diag.csv（末尾加 src_arm 列）
+ results/track_summary.json + selection_stats.json + health_stats.json。⛔ 不写 _time.txt。

用法（服务器）：
  python3 wave10/offline_health_switch.py --root <out/harness> --name K1 --rule once \
      --primary A3 --fallback A0h --n 100 --thr 0.05,0.30,0.30 --out <out/harness/K1>
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "wave9")))
from offline_select import fnum, load_boxes, read_diag, read_lines  # noqa: E402


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--rule", required=True, choices=["once", "rolling"])
    p.add_argument("--primary", default="A3")
    p.add_argument("--fallback", default="A0h")
    p.add_argument("--n", type=int, default=100, help="once: 判定帧 N；rolling: 窗口长度")
    p.add_argument("--step", type=int, default=50, help="rolling: 重判步长")
    p.add_argument("--thr", default="0.05,0.30,0.30", help="amb,frozen,gmc_rej 阈值")
    p.add_argument("--out", required=True)
    return p.parse_args()


def flags(rows):
    """逐行判定标志；第 0 行是 init stub（不计入任何窗口）。"""
    n = len(rows)
    amb = np.zeros(n, dtype=int)
    frz = np.zeros(n, dtype=int)
    rej = np.zeros(n, dtype=int)
    for t, r in enumerate(rows):
        if t == 0:
            continue
        amb[t] = int(fnum(r.get("ambiguous", 0), 0) or 0) == 1
        frz[t] = int(fnum(r.get("size_frozen", 0), 0) or 0) == 1
        fr = int(fnum(r.get("frame", t), t) or t)
        rej[t] = int(fr >= 1 and int(fnum(r.get("gmc_valid", 0), 0) or 0) == 0)
    return amb, frz, rej


def rates(amb, frz, rej, lo, hi):
    """帧 lo..hi（含）的占比；空窗口返回 nan。"""
    if hi < lo:
        return {"amb_rate": float("nan"), "frozen_rate": float("nan"), "gmc_rej_rate": float("nan")}
    m = max(hi - lo + 1, 1)
    return {"amb_rate": float(amb[lo:hi + 1].sum()) / m,
            "frozen_rate": float(frz[lo:hi + 1].sum()) / m,
            "gmc_rej_rate": float(rej[lo:hi + 1].sum()) / m}


def unhealthy(rt, thr):
    return bool(rt["amb_rate"] > thr[0] or rt["frozen_rate"] > thr[1] or rt["gmc_rej_rate"] > thr[2])


def main():
    a = parse_args()
    thr = [float(x) for x in a.thr.split(",")]
    if len(thr) != 3:
        raise SystemExit("--thr 需要 3 个值：amb,frozen,gmc_rej")
    arms = [a.primary, a.fallback]
    root, out = a.root, a.out
    res_out = os.path.join(out, "results")
    os.makedirs(res_out, exist_ok=True)
    seqs = sorted(f[:-4] for f in os.listdir(os.path.join(root, arms[0], "results"))
                  if f.endswith(".txt") and not f.endswith(("_out.txt", "_score.txt", "_time.txt")))
    stats = {"arm": a.name, "rule": a.rule, "primary": a.primary, "fallback": a.fallback,
             "n": a.n, "step": a.step, "thr": thr, "per_seq": {}, "frames": 0,
             "source_count": {x: 0 for x in arms}, "switched_seqs": [], "n_switched": 0}
    health = {"arm": a.name, "primary": a.primary, "thr": thr, "per_seq": {}}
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
                         "score": read_lines(os.path.join(root, arm, "results", f"{seq}_score.txt"))}
            n = boxes.shape[0] if n is None else n
            if boxes.shape[0] != n:
                raise SystemExit(f"{arm}/{seq}: 帧数 {boxes.shape[0]} != {n}")
        amb, frz, rej = flags(data[a.primary]["rows"])
        union = []
        for arm in arms:
            for f in data[arm]["fields"]:
                if f not in union:
                    union.append(f)
        union.append("src_arm")

        sel = np.zeros(n, dtype=int)          # 0 = primary, 1 = fallback
        switch_frame = None
        decisions = []
        if a.rule == "once":
            if n - 1 > a.n:                   # 真实帧数（不含 init stub）> N 才判定
                rt = rates(amb, frz, rej, 1, a.n)
                bad = unhealthy(rt, thr)
                decisions.append({"frame": a.n, **rt, "unhealthy": bad})
                if bad:
                    switch_frame = a.n
                    sel[a.n:] = 1
        else:                                 # rolling
            mode, healthy_run = 0, 0
            for t in range(1, n):
                if t % a.step == 0:
                    rt = rates(amb, frz, rej, max(1, t - a.n + 1), t)
                    bad = unhealthy(rt, thr)
                    if bad:
                        mode, healthy_run = 1, 0
                    else:
                        healthy_run += a.step
                        if mode == 1 and healthy_run >= a.n:
                            mode = 0
                    decisions.append({"frame": t, **rt, "unhealthy": bad, "mode": "fallback" if mode else "primary",
                                      "healthy_run": healthy_run})
                    if mode == 1 and switch_frame is None:
                        switch_frame = t
                sel[t] = mode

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
        if switch_frame is not None:
            stats["switched_seqs"].append({"seq": seq, "switch_frame": int(switch_frame), "frames": int(n)})
            stats["n_switched"] += 1
        stats["per_seq"][seq] = {"frames": n, "source_count": cnt, "switch_frame": switch_frame,
                                 "decisions": decisions}
        health["per_seq"][seq] = {"frames": n,
                                  "w100": rates(amb, frz, rej, 1, min(100, n - 1)),
                                  "w200": rates(amb, frz, rej, 1, min(200, n - 1)),
                                  "full": rates(amb, frz, rej, 1, n - 1)}

    cfg = {"synthetic": True, "rule": f"health_switch_{a.rule}", "source_arms": arms,
           "primary": a.primary, "fallback": a.fallback, "n": a.n, "step": a.step, "thr": thr,
           "dynamic_factor_on_zoom": False, "output_policy": "coast"}
    with open(os.path.join(res_out, "track_summary.json"), "w", encoding="utf-8") as fh:
        json.dump({"arm": a.name, "config": cfg, "synthetic": True,
                   "note": "第十波 A 离线合成臂（序列级健康度回退，GT-free）；判据与真臂同一套"},
                  fh, ensure_ascii=False, indent=2)
    tot = max(stats["frames"], 1)
    stats["source_share"] = {x: round(stats["source_count"][x] / tot, 6) for x in arms}
    with open(os.path.join(out, "selection_stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "health_stats.json"), "w", encoding="utf-8") as fh:
        json.dump(health, fh, ensure_ascii=False, indent=1)
    print(f"[offline_health_switch] {a.name} rule={a.rule} n={a.n} thr={thr} seqs={len(seqs)} "
          f"frames={stats['frames']} switched={stats['n_switched']} share={stats['source_share']}", flush=True)


if __name__ == "__main__":
    main()
