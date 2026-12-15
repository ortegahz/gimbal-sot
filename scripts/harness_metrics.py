#!/usr/bin/env python3
"""harness 臂指标（**只吃产物**，不重跑推理）。

口径见 ``docs/07-吊舱harness规格与判据.md`` §4：
- AUC / P@20px / P_Norm 用**上游 TaCo metrics.py** 的 ``calc_seq_err_robust``（与 docs/06 完全同口径）；
- **跟丢帧** = ``CE > 20 px`` **或** 该帧无输出（``_out.txt`` = 0），**分母 = GT 帧数**；
  同时报「只按 CE」的 coverage-preserving 口径，供同锚点密度对照；
- **跳出搜索窗帧** 用 **diag 里该帧实际使用的 crop**（``crop_cx/crop_cy/crop_sz``），不是固定 4.0；
- 重捕命中率 / 假重检率 / 重捕延迟 按 REDETECT 进入事件统计（命中窗口 N=10 帧）；
- 无 GT（吊舱片段）时只出 proxy 指标，**不得当精度指标**。

用法：
    python harness_metrics.py --arm-dir <out>/A3 --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \
        --taco-root /mnt/data/siping/gimbal_sot/code/TaCo-Tracker
    python harness_metrics.py --arm-dir <out>/A3            # 无 GT ⇒ proxy
"""
import argparse
import csv
import json
import math
import os
import sys

import numpy as np

TH_OVERLAP = np.arange(0.0, 1.0 + 0.05, 0.05, dtype=np.float64)
TH_CENTER = np.arange(0, 51, dtype=np.float64)
TH_CENTER_NORM = np.arange(0, 51, dtype=np.float64) / 100.0
RECAPTURE_WINDOW = 10


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--arm-dir", required=True, help="含 results/ 的臂目录")
    p.add_argument("--out", default=None, help="默认写回 --arm-dir")
    p.add_argument("--gt-root", default=None, help="DTB70 根（有 GT 时给）")
    p.add_argument("--taco-root", default=None, help="TaCo-Tracker 目录（用其 metrics.py）")
    p.add_argument("--model-name", default=None)
    p.add_argument("--gt-nan-policy", default="keep", choices=["keep", "exclude"],
                   help="keep = DTB70 口径（分母 = 全部帧）；exclude = UAV123 口径（GT 为 NaN 的帧从分母剔除）")
    return p.parse_args()


def load_boxes(path):
    for d in ("\t", ",", " "):
        try:
            return np.atleast_2d(np.loadtxt(path, delimiter=d, dtype=np.float64))
        except Exception:
            continue
    raise ValueError(f"cannot parse {path}")


def load_col(path, default=None):
    if not os.path.isfile(path):
        return default
    try:
        a = np.loadtxt(path, dtype=np.float64)
        return np.atleast_1d(a).reshape(-1)
    except Exception:
        return default


def read_diag(path):
    if not os.path.isfile(path):
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fval(row, key, default=float("nan")):
    v = row.get(key, "")
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def main():
    args = parse_args()
    arm_dir = os.path.abspath(args.arm_dir)
    res_dir = os.path.join(arm_dir, "results")
    out_dir = os.path.abspath(args.out) if args.out else arm_dir
    os.makedirs(out_dir, exist_ok=True)
    model_name = args.model_name or os.path.basename(arm_dir)

    taco_metrics = None
    if args.gt_root:
        taco_root = args.taco_root or "/mnt/data/siping/gimbal_sot/code/TaCo-Tracker"
        if not os.path.isdir(taco_root):
            taco_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "third_party", "TaCo-Tracker"))
        sys.path.insert(0, taco_root)
        import metrics as taco_metrics  # noqa: WPS433

    seqs = sorted(f[:-4] for f in os.listdir(res_dir) if f.endswith(".txt") and not f.endswith("_out.txt")
                  and not f.endswith("_score.txt") and not f.endswith("_time.txt"))

    rows = []
    curves_ov, curves_c, curves_cn = [], [], []
    tot = {"gt": 0, "lost_ce": 0, "lost_any": 0, "escape": 0, "out": 0,
           "redetect_triggers": 0, "recapture_ok": 0, "recapture_false": 0, "recapture_lat": []}

    for seq in seqs:
        pred = load_boxes(os.path.join(res_dir, f"{seq}.txt"))
        n_pred = pred.shape[0]
        out = load_col(os.path.join(res_dir, f"{seq}_out.txt"))
        if out is None or out.size != n_pred:
            out = np.ones(n_pred, dtype=np.float64)
        diag = read_diag(os.path.join(res_dir, f"{seq}_diag.csv"))
        times = load_col(os.path.join(res_dir, f"{seq}_time.txt"))
        ms = float(1000.0 * np.mean(times[1:])) if times is not None and times.size > 1 else float("nan")

        # ---- proxy（无 GT 也能算） ----
        cx = pred[:, 0] + 0.5 * pred[:, 2]
        cy = pred[:, 1] + 0.5 * pred[:, 3]
        disp = np.hypot(np.diff(cx), np.diff(cy)) if n_pred > 1 else np.array([0.0])
        area = np.maximum(pred[:, 2] * pred[:, 3], 1e-6)
        area_ratio_max = float((area / area[0]).max()) if n_pred else float("nan")
        norm = np.array([fval(r, "norm_score") for r in diag]) if diag else np.array([])
        norm_valid = norm[np.isfinite(norm)]
        states = [r.get("state", "TRACK") for r in diag] if diag else ["TRACK"] * n_pred
        transitions = sum(1 for i in range(1, len(states)) if states[i] != states[i - 1])

        row = {
            "seq": seq, "status": "ok", "frames": n_pred, "pred_rows": n_pred,
            "coverage": round(float(out.mean()), 6), "ms_per_frame": round(ms, 3) if math.isfinite(ms) else "",
            "disp_p50": round(float(np.median(disp)), 3), "disp_p95": round(float(np.percentile(disp, 95)), 3),
            "area_ratio_max": round(area_ratio_max, 3),
            "norm_p50": round(float(np.median(norm_valid)), 4) if norm_valid.size else "",
            "norm_p05": round(float(np.percentile(norm_valid, 5)), 4) if norm_valid.size else "",
            "state_transitions": transitions,
            "hold_frames": int(sum(1 for s in states if s == "HOLD")),
            "redetect_frames": int(sum(1 for s in states if s == "REDETECT")),
        }

        # ---- 重捕统计（按进入 REDETECT 的事件） ----
        entries = [i for i in range(len(states)) if states[i] == "REDETECT" and (i == 0 or states[i - 1] != "REDETECT")]
        rec_flags = [int(fval(r, "recaptured", 0)) for r in diag] if diag else []
        ok_cnt = false_cnt = 0
        lats = []
        for i in entries:
            hit = None
            for j in range(i + 1, min(len(rec_flags), i + 1 + RECAPTURE_WINDOW)):
                if rec_flags[j] == 1:
                    hit = j
                    break
            if hit is not None:
                ok_cnt += 1
                lats.append(hit - i)
            else:
                false_cnt += 1
        row.update({
            "redetect_triggers": len(entries), "recapture_ok": ok_cnt, "recapture_false": false_cnt,
            "recapture_latency_mean": round(float(np.mean(lats)), 2) if lats else "",
        })
        tot["redetect_triggers"] += len(entries)
        tot["recapture_ok"] += ok_cnt
        tot["recapture_false"] += false_cnt
        tot["recapture_lat"] += lats

        # ---- GMC 统计 ----
        if diag:
            gv = np.array([fval(r, "gmc_valid", 0) for r in diag])[1:] if len(diag) > 1 else np.array([])
            al = np.array([fval(r, "alpha", 1.0) for r in diag])[1:] if len(diag) > 1 else np.array([])
            row["gmc_fail_rate"] = round(float(1.0 - gv.mean()), 4) if gv.size else ""
            row["alpha_absdev_mean"] = round(float(np.abs(al - 1.0).mean()), 5) if al.size else ""
            row["zoom_events"] = int(sum(int(fval(r, "zoom_event", 0)) for r in diag))
            row["size_frozen_frames"] = int(sum(int(fval(r, "size_frozen", 0)) for r in diag))
            row["ambiguous_frames"] = int(sum(int(fval(r, "ambiguous", 0)) for r in diag))
            row["template_rebuilds"] = int(sum(int(fval(r, "template_rebuilt", 0)) for r in diag))

        # ---- 有 GT：精度口径 ----
        if args.gt_root:
            gt_path = os.path.join(args.gt_root, seq, "groundtruth_rect.txt")
            if not os.path.isfile(gt_path):
                row["status"] = "NO_GT"
                rows.append(row)
                continue
            gt = load_boxes(gt_path)
            n = gt.shape[0]
            m = min(n, n_pred)
            pred_m = pred[:m]
            gt_m = gt[:m]
            nan_gt = int(np.isnan(gt_m).any(axis=1).sum())
            excl = (args.gt_nan_policy == "exclude")
            # 🔴 UAV123 的 GT 有 NaN（目标不在画内）：TaCo 的 calc_seq_err_robust 对 dataset!="uav" 会直接抛异常；
            #    且 NaN 帧**必须从精度分母剔除**，否则会被算成「跟丢」或「成功」⇒ 指标不可信。
            ds_kind = "uav" if excl else "dtb70"
            err_ov, err_c, err_cn, valid = taco_metrics.calc_seq_err_robust(pred_m, gt_m, ds_kind, None)
            valid = valid.astype(bool)
            out_m = out[:m]
            if excl:
                sel = valid
                m_den = max(int(sel.sum()), 1)
                ov_curve = ((err_ov[sel][:, None] > TH_OVERLAP[None, :]).sum(axis=0) / m_den)
                c_curve = ((err_c[sel][:, None] <= TH_CENTER[None, :]).sum(axis=0) / m_den)
                cn_curve = ((err_cn[sel][:, None] <= TH_CENTER_NORM[None, :]).sum(axis=0) / m_den)
                auc = float(ov_curve.mean())
                p20 = float(c_curve[20])
                pn20 = float(cn_curve[20])
                lost_ce = int((err_c[sel] > 20.0).sum())
                lost_any = int(((err_c[sel] > 20.0) | (out_m[sel] < 0.5)).sum())
            else:
                m_den = m
                ov_curve = ((err_ov[:, None] > TH_OVERLAP[None, :]).sum(axis=0) / m)
                c_curve = ((err_c[:, None] <= TH_CENTER[None, :]).sum(axis=0) / m)
                cn_curve = ((err_cn[:, None] <= TH_CENTER_NORM[None, :]).sum(axis=0) / m)
                auc = float(ov_curve.mean())
                p20 = float(c_curve[20])
                pn20 = float(cn_curve[20])
                lost_ce = int((err_c > 20.0).sum())
                lost_any = int(((err_c > 20.0) | (out_m < 0.5)).sum())
            curves_ov.append(ov_curve)
            curves_c.append(c_curve)
            curves_cn.append(cn_curve)

            ce_valid = err_c[valid]

            escape = np.zeros(m, dtype=bool)
            for t in range(1, m):
                if not valid[t]:
                    continue
                ccx, ccy, csz = float("nan"), float("nan"), float("nan")
                if diag and t < len(diag):
                    ccx, ccy, csz = fval(diag[t], "crop_cx"), fval(diag[t], "crop_cy"), fval(diag[t], "crop_sz")
                if not np.isfinite(csz) or csz <= 0:
                    px, py, pw, ph = pred_m[t - 1]
                    fac = fval(diag[t], "factor", 4.0) if diag and t < len(diag) else 4.0
                    csz = float(math.ceil(math.sqrt(max(pw * ph, 1e-6)) * fac))
                    ccx, ccy = px + 0.5 * pw, py + 0.5 * ph
                gcx = gt_m[t, 0] + 0.5 * gt_m[t, 2]
                gcy = gt_m[t, 1] + 0.5 * gt_m[t, 3]
                if gcx < ccx - csz / 2 or gcx > ccx + csz / 2 or gcy < ccy - csz / 2 or gcy > ccy + csz / 2:
                    escape[t] = True

            row.update({
                "gt_rows": n, "valid_frames": int(valid.sum()), "gt_nan_frames": nan_gt,
                "auc": round(auc, 6), "p20": round(p20, 6), "pnorm20": round(pn20, 6),
                "ce_p50": round(float(np.median(ce_valid)), 3) if ce_valid.size else "",
                "ce_p95": round(float(np.percentile(ce_valid, 95)), 3) if ce_valid.size else "",
                "lost_ce": lost_ce, "lost_any": lost_any,
                "lost_rate_ce": round(lost_ce / m_den, 6), "lost_rate_any": round(lost_any / m_den, 6),
                "escape_frames": int(escape.sum()),
            })
            tot["gt"] += m_den
            tot["lost_ce"] += lost_ce
            tot["lost_any"] += lost_any
            tot["escape"] += int(escape.sum())
            tot["out"] += int((out_m[valid] > 0.5).sum()) if excl else int((out_m > 0.5).sum())
            print(f"[metric] {seq}: AUC={auc * 100:.2f} P={p20 * 100:.2f} Pn={pn20 * 100:.2f} "
                  f"lost_ce={lost_ce} lost_any={lost_any}/{m_den} nan_gt={nan_gt} "
                  f"escape={int(escape.sum())} cov={out_m.mean():.3f}",
                  flush=True)
        rows.append(row)

    # ---- 全局 ----
    g = {"arm": model_name, "num_sequences": len(rows), "has_gt": bool(args.gt_root)}
    if curves_ov:
        ov = np.stack(curves_ov).mean(axis=0)
        cc = np.stack(curves_c).mean(axis=0)
        cn = np.stack(curves_cn).mean(axis=0)
        g.update({
            "auc": float(ov.mean()), "precision": float(cc[20]), "p_norm": float(cn[20]),
            "total_gt_frames": tot["gt"], "total_lost_ce": tot["lost_ce"], "total_lost_any": tot["lost_any"],
            "lost_rate_ce": float(tot["lost_ce"] / max(tot["gt"], 1)),
            "lost_rate_any": float(tot["lost_any"] / max(tot["gt"], 1)),
            "total_escape_frames": tot["escape"],
            "coverage": float(tot["out"] / max(tot["gt"], 1)),
        })
    g.update({
        "redetect_triggers": tot["redetect_triggers"],
        "recapture_ok": tot["recapture_ok"],
        "recapture_false": tot["recapture_false"],
        "recapture_hit_rate": (tot["recapture_ok"] / tot["redetect_triggers"]) if tot["redetect_triggers"] else None,
        "false_redetect_rate": (tot["recapture_false"] / tot["redetect_triggers"]) if tot["redetect_triggers"] else None,
        "recapture_latency_mean": float(np.mean(tot["recapture_lat"])) if tot["recapture_lat"] else None,
    })

    if rows:
        keys = sorted({k for r in rows for k in r})
        order = ["seq", "status", "frames", "gt_rows", "pred_rows", "valid_frames", "auc", "p20", "pnorm20",
                 "ce_p50", "ce_p95", "lost_ce", "lost_any", "lost_rate_ce", "lost_rate_any", "escape_frames",
                 "coverage", "ms_per_frame", "redetect_triggers", "recapture_ok", "recapture_false",
                 "recapture_latency_mean", "hold_frames", "redetect_frames", "state_transitions",
                 "disp_p50", "disp_p95", "area_ratio_max", "norm_p50", "norm_p05",
                 "gmc_fail_rate", "alpha_absdev_mean", "zoom_events", "size_frozen_frames",
                 "ambiguous_frames", "template_rebuilds"]
        keys = [k for k in order if k in keys] + [k for k in keys if k not in order]
        with open(os.path.join(out_dir, "metrics_per_sequence.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
    with open(os.path.join(out_dir, "metrics_global.json"), "w", encoding="utf-8") as fh:
        json.dump(g, fh, ensure_ascii=False, indent=2)

    lines = [f"== {model_name} ==", f"序列数: {g['num_sequences']}（有 GT: {g['has_gt']}）"]
    if curves_ov:
        lines += [
            f"AUC (success)      : {g['auc'] * 100:.2f}%",
            f"P  (20 px)         : {g['precision'] * 100:.2f}%",
            f"P_Norm (0.20)      : {g['p_norm'] * 100:.2f}%",
            f"跟丢帧 CE>20px     : {g['total_lost_ce']} / {g['total_gt_frames']} = {g['lost_rate_ce'] * 100:.2f}%",
            f"跟丢帧 CE>20 或无输出: {g['total_lost_any']} / {g['total_gt_frames']} = {g['lost_rate_any'] * 100:.2f}%",
            f"跳出搜索窗帧       : {g['total_escape_frames']}",
            f"覆盖率             : {g['coverage'] * 100:.2f}%",
        ]
    lines += [
        f"REDETECT 触发 / 命中 / 假重检: {g['redetect_triggers']} / {g['recapture_ok']} / {g['recapture_false']}",
        f"重捕命中率 / 假重检率 / 平均重捕延迟(帧): "
        f"{(g['recapture_hit_rate'] * 100 if g['recapture_hit_rate'] is not None else float('nan')):.1f}% / "
        f"{(g['false_redetect_rate'] * 100 if g['false_redetect_rate'] is not None else float('nan')):.1f}% / "
        f"{(g['recapture_latency_mean'] if g['recapture_latency_mean'] is not None else float('nan')):.2f}",
    ]
    summary = "\n".join(lines)
    with open(os.path.join(out_dir, "metrics_summary.txt"), "w", encoding="utf-8") as fh:
        fh.write(summary + "\n")
    print(summary, flush=True)


if __name__ == "__main__":
    main()
