#!/usr/bin/env python3
"""DTB70 指标 + OSD 渲染（**tracker 无关**：只吃 <results>/<seq>.txt + DTB70 GT）。

口径见 scripts/dtb70_eval_spec.md（分母 = GT 行数 n；序列等权平均；绝不加权求和成综合分）。

示例（服务器）：
    python dtb70_metrics_osd.py \
        --taco-root /mnt/data/siping/gimbal_sot/code/TaCo-Tracker \
        --data-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \
        --results   /mnt/data/siping/gimbal_sot/out/dtb70/results \
        --out       /mnt/data/siping/gimbal_sot/out/dtb70 \
        --model-name TaCo-T --fps 30
"""
import argparse
import csv
import json
import math
import os
import subprocess
import sys

import cv2
import numpy as np

TH_OVERLAP = np.arange(0.0, 1.0 + 0.05, 0.05, dtype=np.float64)
TH_CENTER = np.arange(0, 51, dtype=np.float64)
TH_CENTER_NORM = np.arange(0, 51, dtype=np.float64) / 100.0


def parse_args():
    p = argparse.ArgumentParser(description="DTB70 metrics + OSD video rendering.")
    p.add_argument("--taco-root", required=True, help="TaCo-Tracker 目录（用其 datasets/ 与 metrics.py）")
    p.add_argument("--data-root", required=True, help="DTB70 根目录")
    p.add_argument("--results", required=True, help="跟踪结果目录（<seq>.txt，可选 <seq>_score.txt / <seq>_time.txt）")
    p.add_argument("--out", required=True, help="输出目录（metrics_*.csv/json/txt + osd/）")
    p.add_argument("--model-name", default="TaCo-T", help="只用于报告标注")
    p.add_argument("--fps", type=float, default=30.0, help="OSD 视频帧率（仅影响观看）")
    p.add_argument("--search-factor", type=float, default=4.0, help="上游 search_factor（用于跳出搜索窗统计）")
    p.add_argument("--sequences", default=None, help="逗号分隔，只处理这些序列")
    p.add_argument("--skip-render", action="store_true", help="只算指标，不渲染 OSD")
    p.add_argument("--force", action="store_true", help="已存在 mp4 也重渲染")
    return p.parse_args()


def load_boxes(path):
    for d in ("\t", ",", " "):
        try:
            return np.atleast_2d(np.loadtxt(path, delimiter=d, dtype=np.float64))
        except Exception:
            continue
    raise ValueError(f"could not parse prediction file: {path}")


def load_optional(path, cols):
    """读可选的逐帧附加文件；单列文件会被 atleast_2d 变成 (1, N)，这里统一成 (N, cols)。"""
    if not os.path.isfile(path):
        return None
    try:
        a = np.loadtxt(path, dtype=np.float64)
        if a.ndim == 1:
            a = a.reshape(-1, 1)          # 单列：必须竖着摆，否则 shape[0]=1 会被误判为「只有 1 帧」
        if a.shape[1] < cols:
            return None
        return a
    except Exception:
        return None


def draw_text(img, lines, origin=(8, 22), scale=0.55, thickness=1):
    y = origin[1]
    for text, color in lines:
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
        cv2.rectangle(img, (origin[0] - 4, y - th - 4), (origin[0] + tw + 4, y + 4), (0, 0, 0), -1)
        cv2.putText(img, text, (origin[0], y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)
        y += th + 12


def load_diag(path):
    """可选：读 <seq>_diag.csv（harness 逐帧诊断），用于在 OSD 上叠画状态机标签。"""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except Exception:
        return None


STATE_LABEL = {"TRACK": "TRACK", "HOLD": "SEARCH(HOLD)", "REDETECT": "SEARCH(REDETECT)"}
STATE_COLOR = {"TRACK": (0, 255, 0), "HOLD": (0, 165, 255), "REDETECT": (0, 0, 255)}


def render_sequence(seq, pred, scores, ce, iou, escape, out_mp4, out_sheet, fps, model_name, diag=None):
    n = len(seq.frames)
    first = cv2.imread(seq.frames[0])
    if first is None:
        raise FileNotFoundError(seq.frames[0])
    height, width = first.shape[:2]
    cmd = [
        "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast",
        "-movflags", "+faststart", "-an", out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    sheet_idx = set(int(round(v)) for v in np.linspace(0, n - 1, 12))
    thumbs = []
    try:
        for i, frame_path in enumerate(seq.frames):
            img = cv2.imread(frame_path)
            if img is None:
                raise FileNotFoundError(frame_path)
            if img.shape[0] != height or img.shape[1] != width:
                img = cv2.resize(img, (width, height), interpolation=cv2.INTER_LINEAR)

            gx, gy, gw, gh = [float(v) for v in seq.ground_truth_rect[i]]
            if np.isfinite([gx, gy, gw, gh]).all() and gw > 0 and gh > 0:
                cv2.rectangle(img, (int(round(gx)), int(round(gy))),
                              (int(round(gx + gw)), int(round(gy + gh))), (0, 255, 0), 2)
            px, py, pw, ph = [float(v) for v in pred[i]]
            if np.isfinite([px, py, pw, ph]).all() and pw > 0 and ph > 0:
                cv2.rectangle(img, (int(round(px)), int(round(py))),
                              (int(round(px + pw)), int(round(py + ph))), (0, 0, 255), 2)

            ce_i = float(ce[i]) if i < len(ce) else float("inf")
            iou_i = float(iou[i]) if i < len(iou) else 0.0
            lost = (not math.isfinite(ce_i)) or ce_i > 20.0
            lines = [
                (f"{seq.name}  #{i}/{n - 1}  [{model_name}]", (255, 255, 255)),
                (f"CE={ce_i:.1f}px  IoU={iou_i:.2f}  {'LOST' if lost else 'OK'}"
                 + ("  ESCAPE" if escape[i] else ""), (0, 0, 255) if lost else (0, 255, 255)),
            ]
            if diag is not None and i < len(diag):
                d = diag[i]
                st = (d.get("state_used") or d.get("state") or "").strip() or "?"
                extra = f"state={STATE_LABEL.get(st, st)}"
                try:
                    extra += f"  norm={float(d.get('norm_score')):.3f}"
                except (TypeError, ValueError):
                    pass
                if str(d.get("recaptured", "0")).strip() == "1":
                    extra += "  RECAPTURED"
                rj = str(d.get("gmc_reject", "0")).strip()
                if rj not in ("0", "", "-"):
                    extra += f"  gmc_reject={rj}"
                if str(d.get("size_frozen", "0")).strip() == "1":
                    extra += "  size_frozen"
                lines.append((extra, STATE_COLOR.get(st, (200, 200, 200))))
            if scores is not None and i < scores.shape[0]:
                lines.insert(1, (f"score={scores[i, 0]:.3f}  norm={scores[i, 1]:.3f}", (200, 200, 200)))
            lines.append(("GT=green  Pred=red", (160, 160, 160)))
            draw_text(img, lines)

            proc.stdin.write(img.tobytes())
            if i in sheet_idx:
                thumbs.append(cv2.resize(img, (320, 180), interpolation=cv2.INTER_AREA))
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed (rc={rc}) for {seq.name}")

    if thumbs:
        while len(thumbs) % 4:
            thumbs.append(np.zeros_like(thumbs[0]))
        rows = [np.hstack(thumbs[k:k + 4]) for k in range(0, len(thumbs), 4)]
        cv2.imwrite(out_sheet, np.vstack(rows), [int(cv2.IMWRITE_JPEG_QUALITY), 88])


def main():
    args = parse_args()
    sys.path.insert(0, args.taco_root)
    import metrics as taco_metrics
    from datasets import get_dataset

    os.makedirs(args.out, exist_ok=True)
    osd_dir = os.path.join(args.out, "osd")
    if not args.skip_render:
        os.makedirs(osd_dir, exist_ok=True)

    dataset = get_dataset("dtb70", {"dtb70_path": args.data_root})
    wanted = set(args.sequences.split(",")) if args.sequences else None

    rows = []
    curves_ov, curves_c, curves_cn = [], [], []
    rendered, skipped_render, missing = [], [], []
    total_frames = total_lost = total_escape = 0

    for seq in dataset:
        if wanted is not None and seq.name not in wanted:
            continue
        pred_file = os.path.join(args.results, f"{seq.name}.txt")
        gt = np.asarray(seq.ground_truth_rect, dtype=np.float64).reshape(-1, 4)
        n = gt.shape[0]
        if not os.path.isfile(pred_file):
            missing.append(seq.name)
            rows.append({"seq": seq.name, "status": "MISSING_PRED", "frames": len(seq.frames), "gt_rows": n})
            continue

        pred_raw = load_boxes(pred_file)
        pred_rows = pred_raw.shape[0]
        err_ov, err_c, err_cn, valid = taco_metrics.calc_seq_err_robust(pred_raw, gt, "dtb70", None)
        pred = np.full((n, 4), np.nan, dtype=np.float64)
        m = min(n, pred_rows)
        pred[:m] = pred_raw[:m]

        auc = float(((err_ov[:, None] > TH_OVERLAP[None, :]).sum(axis=0) / n).mean())
        p20 = float(((err_c[:, None] <= TH_CENTER[None, :]).sum(axis=0) / n)[20])
        pn20 = float(((err_cn[:, None] <= TH_CENTER_NORM[None, :]).sum(axis=0) / n)[20])
        curves_ov.append(((err_ov[:, None] > TH_OVERLAP[None, :]).sum(axis=0) / n))
        curves_c.append(((err_c[:, None] <= TH_CENTER[None, :]).sum(axis=0) / n))
        curves_cn.append(((err_cn[:, None] <= TH_CENTER_NORM[None, :]).sum(axis=0) / n))

        ce_valid = err_c[valid]
        ce_p50 = float(np.median(ce_valid)) if ce_valid.size else float("nan")
        ce_p95 = float(np.percentile(ce_valid, 95)) if ce_valid.size else float("nan")
        lost_frames = int((err_c > 20.0).sum())
        total_frames += n
        total_lost += lost_frames

        escape = np.zeros(n, dtype=bool)
        for t in range(1, n):
            if not valid[t] or not np.isfinite(pred[t - 1]).all():
                continue
            px, py, pw, ph = pred[t - 1]
            if pw <= 0 or ph <= 0:
                continue
            crop = int(math.ceil(math.sqrt(max(pw * ph, 1e-6)) * args.search_factor))
            x1 = int(round(px + 0.5 * pw - crop * 0.5))
            y1 = int(round(py + 0.5 * ph - crop * 0.5))
            gcx = gt[t, 0] + 0.5 * gt[t, 2]
            gcy = gt[t, 1] + 0.5 * gt[t, 3]
            if gcx < x1 or gcx > x1 + crop or gcy < y1 or gcy > y1 + crop:
                escape[t] = True
        esc_n = int(escape.sum())
        total_escape += esc_n

        times = load_optional(os.path.join(args.results, f"{seq.name}_time.txt"), 1)
        ms = float(1000.0 * np.mean(times[1:])) if times is not None and times.shape[0] > 1 else float("nan")
        scores = load_optional(os.path.join(args.results, f"{seq.name}_score.txt"), 2)

        rows.append({
            "seq": seq.name, "status": "ok", "frames": len(seq.frames), "gt_rows": n, "pred_rows": pred_rows,
            "valid_frames": int(valid.sum()), "auc": round(auc, 6), "p20": round(p20, 6),
            "pnorm20": round(pn20, 6), "ce_p50": round(ce_p50, 3), "ce_p95": round(ce_p95, 3),
            "lost_frames": lost_frames, "lost_rate": round(lost_frames / n, 6),
            "escape_frames": esc_n, "ms_per_frame": round(ms, 3) if math.isfinite(ms) else "",
        })

        if not args.skip_render:
            out_mp4 = os.path.join(osd_dir, f"{seq.name}.mp4")
            out_sheet = os.path.join(osd_dir, f"{seq.name}_sheet.jpg")
            if os.path.isfile(out_mp4) and not args.force:
                skipped_render.append(seq.name)
            else:
                render_sequence(seq, pred, scores, err_c, err_ov, escape, out_mp4, out_sheet,
                                args.fps, args.model_name,
                                diag=load_diag(os.path.join(args.results, f"{seq.name}_diag.csv")))
                rendered.append(seq.name)
        print(f"[metric] {seq.name}: AUC={auc * 100:.2f} P={p20 * 100:.2f} Pn={pn20 * 100:.2f} "
              f"CE p50={ce_p50:.1f} p95={ce_p95:.1f} lost={lost_frames}/{n} escape={esc_n}", flush=True)

    # ---- 全局（上游口径：逐序列等权平均；分母 = GT 行数）----
    global_metrics = {"model": args.model_name, "dataset": "dtb70", "num_sequences": len(curves_ov)}
    if curves_ov:
        ov = np.stack(curves_ov).mean(axis=0)
        cc = np.stack(curves_c).mean(axis=0)
        cn = np.stack(curves_cn).mean(axis=0)
        global_metrics.update({
            "auc": float(ov.mean()),
            "precision": float(cc[20]),
            "p_norm": float(cn[20]),
            "total_gt_frames": int(total_frames),
            "total_lost_frames": int(total_lost),
            "lost_rate_frame_weighted": float(total_lost / max(total_frames, 1)),
            "total_escape_frames": int(total_escape),
            "missing_sequences": missing,
        })

    csv_path = os.path.join(args.out, "metrics_per_sequence.csv")
    if rows:
        keys = sorted({k for r in rows for k in r})
        order = ["seq", "status", "frames", "gt_rows", "pred_rows", "valid_frames", "auc", "p20", "pnorm20",
                 "ce_p50", "ce_p95", "lost_frames", "lost_rate", "escape_frames", "ms_per_frame"]
        keys = [k for k in order if k in keys] + [k for k in keys if k not in order]
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)

    with open(os.path.join(args.out, "metrics_global.json"), "w", encoding="utf-8") as fh:
        json.dump(global_metrics, fh, ensure_ascii=False, indent=2)

    lines = [
        f"== {args.model_name} on DTB70 ==",
        f"序列数（有结果）: {global_metrics.get('num_sequences')} / 缺失: {len(missing)}",
        f"分母口径: GT 行数 n（逐序列），序列等权平均；预测行数与 n 不一致时按上游规则截断/补零",
    ]
    if curves_ov:
        lines += [
            f"AUC (success)      : {global_metrics['auc'] * 100:.2f}%",
            f"P  (20 px)         : {global_metrics['precision'] * 100:.2f}%",
            f"P_Norm (0.20)      : {global_metrics['p_norm'] * 100:.2f}%",
            f"跟丢帧(CE>20px)    : {total_lost} / {total_frames} = {100.0 * total_lost / max(total_frames, 1):.2f}%（帧加权）",
            f"跳出搜索窗帧       : {total_escape}",
        ]
    lines += [f"渲染 OSD: {len(rendered)} 条（跳过已存在 {len(skipped_render)}）", f"逐序列表: {csv_path}"]
    summary = "\n".join(lines)
    with open(os.path.join(args.out, "metrics_summary.txt"), "w", encoding="utf-8") as fh:
        fh.write(summary + "\n")
    print(summary, flush=True)


if __name__ == "__main__":
    main()
