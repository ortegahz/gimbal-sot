#!/usr/bin/env python3
"""三级业务门（交付红线）判定 —— 2026-12-10 用户拍板的四项硬指标（机器生成，勿手改）。

| # | 指标 | 门限 | 本脚本能否测 |
|---|------|------|--------------|
| 1 | 跟丢率（脱靶帧占比） | ≤ 10.0% | ✅ lost_any / 有效 GT 帧 |
| 2 | 假重捕 / 换目标误锁率 | ≤ 3.0% | ⚠️ 只能测「TRACK 态但与 GT 完全不重叠」的帧；**「与独立目标碰撞」不可测**（DTB70/UAV123 只有单目标 GT） |
| 3 | 框面积异常膨胀率（A_t/A_0 > 3.0，非变焦） | ≤ 2.0% | ✅ 用 diag 的 zoom_event 排除变焦帧 |
| 4 | 端侧实时性：端到端 ≤ 33.0 ms（RK3588/Hi3519A INT8，≥30 fps），外挂控制环 ≤ 5 ms（光流 160×90） | — | ❌ **未测**（未导出、未上板）；只报服务器 GPU FP32 的 ms/帧 作参考 |

口径说明：
- 分母 = **有效 GT 帧**（GT 为 NaN 的帧按 `--gt-nan-policy exclude` 剔除）；
- 指标 2 的代理定义：预测框与 GT 的 IoU == 0 且状态机处于 TRACK（自称在跟、实际锁错）⇒ 计为误锁帧；
- 指标 3 的 A_0 = 该序列第 0 帧的预测框面积（与 harness_metrics 的 area_ratio_max 同源）。

用法（服务器）：
  python3 harness_business_gate.py --arm-dir <...>/A9 --gt-root <DTB70 或 blind 根> \
      [--gt-nan-policy exclude] --out <...>/business_gate_A9.json --md <...>/business_gate_A9.md
"""
import argparse
import csv
import json
import os

import numpy as np

LOST_THR = 0.100
WRONG_LOCK_THR = 0.030
AREA_THR = 3.0
AREA_RATE_THR = 0.020
BOARD_MS_THR = 33.0
LOOP_MS_THR = 5.0


def load_boxes(path):
    for d in ("\t", ",", " "):
        try:
            return np.atleast_2d(np.loadtxt(path, delimiter=d, dtype=np.float64))
        except Exception:
            continue
    return None


def load_col(path):
    if not os.path.isfile(path):
        return None
    try:
        return np.atleast_1d(np.loadtxt(path, dtype=np.float64)).reshape(-1)
    except Exception:
        return None


def iou(a, b):
    ax1, ay1, ax2, ay2 = a[0], a[1], a[0] + a[2], a[1] + a[3]
    bx1, by1, bx2, by2 = b[0], b[1], b[0] + b[2], b[1] + b[3]
    ix = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    iy = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = ix * iy
    ua = a[2] * a[3] + b[2] * b[3] - inter
    return inter / ua if ua > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-dir", required=True)
    ap.add_argument("--gt-root", required=True)
    ap.add_argument("--gt-nan-policy", default="keep", choices=["keep", "exclude"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    args = ap.parse_args()

    res_dir = os.path.join(args.arm_dir, "results")
    seqs = sorted(f[:-4] for f in os.listdir(res_dir) if f.endswith(".txt")
                  and not f.endswith(("_out.txt", "_score.txt", "_time.txt")))

    tot = {"valid_frames": 0, "lost_any": 0, "wrong_lock": 0, "out_frames": 0,
           "area_blowup": 0, "area_den": 0, "ms_sum": 0.0, "ms_n": 0,
           "area_blowup_gtnorm": 0, "area_gt_den": 0}
    per_seq = []
    for seq in seqs:
        pred = load_boxes(os.path.join(res_dir, f"{seq}.txt"))
        if pred is None:
            continue
        out = load_col(os.path.join(res_dir, f"{seq}_out.txt"))
        if out is None or out.size != pred.shape[0]:
            out = np.ones(pred.shape[0], dtype=np.float64)
        times = load_col(os.path.join(res_dir, f"{seq}_time.txt"))
        gt_path = os.path.join(args.gt_root, seq, "groundtruth_rect.txt")
        gt = load_boxes(gt_path) if os.path.isfile(gt_path) else None
        diag_path = os.path.join(res_dir, f"{seq}_diag.csv")
        diag = list(csv.DictReader(open(diag_path, newline="", encoding="utf-8"))) \
            if os.path.isfile(diag_path) else []

        m = pred.shape[0] if gt is None else min(pred.shape[0], gt.shape[0])
        valid = np.ones(m, dtype=bool)
        if gt is not None and args.gt_nan_policy == "exclude":
            valid = ~np.isnan(gt[:m]).any(axis=1) & (gt[:m, 2:] > 0).all(axis=1)
        n_valid = int(valid.sum())
        if n_valid == 0:
            continue

        lost_any = 0
        wrong_lock = 0
        for t in range(m):
            if not valid[t]:
                continue
            ce = float(np.hypot((pred[t, 0] + 0.5 * pred[t, 2]) - (gt[t, 0] + 0.5 * gt[t, 2]),
                                (pred[t, 1] + 0.5 * pred[t, 3]) - (gt[t, 1] + 0.5 * gt[t, 3])))
            no_out = out[t] < 0.5
            if ce > 20.0 or no_out:
                lost_any += 1
            st = (diag[t].get("state_used") or diag[t].get("state") or "TRACK") if t < len(diag) else "TRACK"
            if st == "TRACK" and iou(pred[t], gt[t]) == 0.0:
                wrong_lock += 1

        area0 = max(float(pred[0, 2] * pred[0, 3]), 1e-6)
        blow, aden, blow_gt, aden_gt = 0, 0, 0, 0
        for t in range(m):
            if out[t] < 0.5:
                continue
            aden += 1
            zoom = 0
            if t < len(diag):
                try:
                    zoom = int(float(diag[t].get("zoom_event", 0) or 0))
                except Exception:
                    zoom = 0
            if zoom == 0 and (pred[t, 2] * pred[t, 3]) / area0 > AREA_THR:
                blow += 1
            # 诊断用（**不是门限**）：预测面积 / GT 面积 > 3.0 ⇒ 才是「病态膨胀」；
            # A_t/A_0 口径在 DTB70 上会被「目标合法靠近/远离」主导，必须两个数一起看。
            if valid[t] and gt is not None:
                ga = float(gt[t, 2] * gt[t, 3])
                if ga > 0:
                    aden_gt += 1
                    if zoom == 0 and (pred[t, 2] * pred[t, 3]) / ga > AREA_THR:
                        blow_gt += 1

        ms = float(1000.0 * np.mean(times[1:])) if times is not None and times.size > 1 else float("nan")
        per_seq.append({
            "seq": seq, "valid_frames": n_valid,
            "lost_any": lost_any, "lost_any_rate": round(lost_any / n_valid, 6),
            "wrong_lock": wrong_lock, "wrong_lock_rate": round(wrong_lock / n_valid, 6),
            "area_blowup": blow, "area_den": aden,
            "area_blowup_rate": round(blow / max(aden, 1), 6),
            "area_blowup_gtnorm": blow_gt, "area_gt_den": aden_gt,
            "area_blowup_gtnorm_rate": round(blow_gt / max(aden_gt, 1), 6),
            "ms_per_frame": round(ms, 3) if ms == ms else "",
        })
        tot["valid_frames"] += n_valid
        tot["lost_any"] += lost_any
        tot["wrong_lock"] += wrong_lock
        tot["area_blowup"] += blow
        tot["area_den"] += aden
        tot["area_blowup_gtnorm"] += blow_gt
        tot["area_gt_den"] += aden_gt
        if ms == ms:
            tot["ms_sum"] += ms
            tot["ms_n"] += 1

    nv = max(tot["valid_frames"], 1)
    lost_rate = tot["lost_any"] / nv
    wrong_rate = tot["wrong_lock"] / nv
    area_rate = tot["area_blowup"] / max(tot["area_den"], 1)
    area_gt_rate = tot["area_blowup_gtnorm"] / max(tot["area_gt_den"], 1)
    ms_mean = tot["ms_sum"] / max(tot["ms_n"], 1)

    checks = [
        {"id": "B1", "name": "跟丢率（脱靶帧占比）", "value": round(lost_rate, 6),
         "thr": LOST_THR, "pass": bool(lost_rate <= LOST_THR), "measurable": True,
         "note": f"lost_any={tot['lost_any']} / 有效 GT 帧 {nv}"},
        {"id": "B2", "name": "假重捕/换目标误锁率（代理：TRACK 态且与 GT IoU=0 的帧占比）",
         "value": round(wrong_rate, 6), "thr": WRONG_LOCK_THR, "pass": bool(wrong_rate <= WRONG_LOCK_THR),
         "measurable": True,
         "note": f"wrong_lock={tot['wrong_lock']} / {nv}；🔴「与独立目标碰撞」**不可测**（单目标 GT）"},
        {"id": "B3", "name": f"框面积异常膨胀率（A_t/A_0 > {AREA_THR}，非变焦帧）",
         "value": round(area_rate, 6), "thr": AREA_RATE_THR, "pass": bool(area_rate <= AREA_RATE_THR),
         "measurable": True,
         "note": f"blowup={tot['area_blowup']} / 有输出帧 {tot['area_den']}；"
                 f"🔍 诊断（**非门限**）：预测面积/GT 面积 > {AREA_THR} 的帧占比 = {area_gt_rate * 100:.2f}% "
                 f"（{tot['area_blowup_gtnorm']}/{tot['area_gt_den']}）—— A_t/A_0 口径会被「目标合法靠近/远离」主导"},
        {"id": "B4", "name": "端侧实时性（RK3588/Hi3519A INT8）：端到端 ≤ 33.0 ms 且外挂控制环 ≤ 5 ms",
         "value": None, "thr": BOARD_MS_THR, "pass": None, "measurable": False,
         "note": "🔴 **未测**（未导出、未上板）；服务器 RTX 4090 D FP32 均值 "
                 f"{ms_mean:.2f} ms/帧 仅作参考，**不是板卡数**"},
    ]
    measurable = [c for c in checks if c["measurable"]]
    verdict = ("PASS" if all(c["pass"] for c in measurable) and len(measurable) == len(checks)
               else ("PARTIAL（可测项全过，但 B4 未测 ⇒ 业务门未完整）" if all(c["pass"] for c in measurable)
                     else "FAIL"))

    out = {
        "arm_dir": args.arm_dir, "gt_root": args.gt_root, "gt_nan_policy": args.gt_nan_policy,
        "n_sequences": len(per_seq), "totals": tot,
        "metrics": {"lost_any_rate": round(lost_rate, 6), "wrong_lock_rate": round(wrong_rate, 6),
                    "area_blowup_rate": round(area_rate, 6),
                    "area_blowup_gtnorm_rate_diagnostic": round(area_gt_rate, 6),
                    "server_ms_per_frame": round(ms_mean, 3)},
        "checks": checks, "verdict": verdict, "per_sequence": per_seq,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)

    if args.md:
        L = ["# 三级业务门判定（机器生成，勿手改）", "",
             f"- 臂目录：`{args.arm_dir}`；GT 根：`{args.gt_root}`；GT NaN 口径：`{args.gt_nan_policy}`",
             f"- 序列数：**{len(per_seq)}**；有效 GT 帧：**{nv}**",
             f"- 判定：**{verdict}**", "",
             "| 门 | 指标 | 实测 | 门限 | 结果 | 备注 |", "|---|---|---|---|---|---|"]
        for c in checks:
            val = "未测" if not c["measurable"] else f"{c['value'] * 100:.2f}%"
            thr = f"≤ {c['thr'] * 100:.1f}%" if c["measurable"] else f"≤ {c['thr']} ms / 控制环 ≤ {LOOP_MS_THR} ms"
            res = "未测" if not c["measurable"] else ("PASS" if c["pass"] else "FAIL")
            L.append(f"| {c['id']} | {c['name']} | {val} | {thr} | {res} | {c['note']} |")
        L += ["", "## 逐序列", "",
              "| 序列 | 有效帧 | lost_any | lost率 | 误锁帧 | 误锁率 | 面积膨胀帧 | 膨胀率 | ms/帧 |",
              "|---|---|---|---|---|---|---|---|---|"]
        for r in per_seq:
            L.append(f"| {r['seq']} | {r['valid_frames']} | {r['lost_any']} | {r['lost_any_rate'] * 100:.2f}% | "
                     f"{r['wrong_lock']} | {r['wrong_lock_rate'] * 100:.2f}% | {r['area_blowup']} | "
                     f"{r['area_blowup_rate'] * 100:.2f}% | {r['ms_per_frame']} |")
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write("\n".join(L) + "\n")
    print(f"[business-gate] verdict={verdict} lost={lost_rate * 100:.2f}% wrong_lock={wrong_rate * 100:.2f}% "
          f"area_blowup={area_rate * 100:.2f}% server_ms={ms_mean:.2f}")


if __name__ == "__main__":
    main()
