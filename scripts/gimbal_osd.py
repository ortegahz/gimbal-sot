#!/usr/bin/env python3
"""吊舱片段（**无 GT**）的 OSD 渲染：把 harness 的逐帧框 + 状态 + 诊断画到视频上。

只吃产物：``<results>/<tag>.txt``（coast/track 框）、``<tag>_out.txt``（是否输出）、
``<tag>_score.txt``（best/norm/window）、``<tag>_diag.csv``（状态 / factor / GMC / p1 / p2 / 冻结 / 触边 / 重捕）。

用法：
    python gimbal_osd.py --clip <mp4> --results <dir> --tag v13_rider --out <mp4> [--sheet <jpg>] [--fps 30]
"""
import argparse
import csv
import os
import subprocess

import cv2
import numpy as np


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--clip", required=True, help="原始片段 mp4（帧源）")
    p.add_argument("--results", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--out", required=True, help="输出 mp4")
    p.add_argument("--sheet", default=None, help="12 宫格 jpg（默认 <out>_sheet.jpg）")
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--arm", default="")
    return p.parse_args()


def load_boxes(path):
    for d in ("\t", ",", " "):
        try:
            return np.atleast_2d(np.loadtxt(path, delimiter=d, dtype=np.float64))
        except Exception:
            continue
    raise ValueError(path)


def draw_text(img, lines, origin=(8, 22), scale=0.55, thickness=1):
    y = origin[1]
    for text, color in lines:
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
        cv2.rectangle(img, (origin[0] - 4, y - th - 4), (origin[0] + tw + 4, y + 4), (0, 0, 0), -1)
        # cv2.putText 签名是 (img, text, org, fontFace, fontScale, color, thickness, lineType)
        cv2.putText(img, text, (origin[0], y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA)
        y += th + 12


def main():
    args = parse_args()
    boxes = load_boxes(os.path.join(args.results, f"{args.tag}.txt"))
    out_flag = np.ones(len(boxes), dtype=np.int64)
    p_out = os.path.join(args.results, f"{args.tag}_out.txt")
    if os.path.isfile(p_out):
        try:
            a = np.loadtxt(p_out, dtype=np.float64)
            out_flag = np.atleast_1d(a).astype(np.int64)[:len(boxes)]
        except Exception:
            pass
    diag = []
    p_diag = os.path.join(args.results, f"{args.tag}_diag.csv")
    if os.path.isfile(p_diag):
        with open(p_diag, newline="", encoding="utf-8") as fh:
            diag = list(csv.DictReader(fh))

    cap = cv2.VideoCapture(args.clip)
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()
    n = min(len(frames), len(boxes))
    if n == 0:
        raise SystemExit("no frames")
    h, w = frames[0].shape[:2]
    sheet_path = args.sheet or (os.path.splitext(args.out)[0] + "_sheet.jpg")

    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w}x{h}", "-r", str(args.fps), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast",
           "-movflags", "+faststart", "-an", args.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    sheet_idx = set(int(round(v)) for v in np.linspace(0, n - 1, 12))
    thumbs = []
    try:
        for i in range(n):
            img = frames[i].copy()
            x, y, bw, bh = [float(v) for v in boxes[i]]
            d = diag[i] if i < len(diag) else {}
            state = d.get("state", "TRACK")
            output = int(out_flag[i]) if i < len(out_flag) else 1

            # 预测/外推框：有输出才画（no-output 策略下 HOLD/REDETECT 不画框）
            if output == 1 and np.isfinite([x, y, bw, bh]).all() and bw > 0 and bh > 0:
                color = (0, 0, 255) if state == "TRACK" else (0, 165, 255)
                cv2.rectangle(img, (int(round(x)), int(round(y))),
                              (int(round(x + bw)), int(round(y + bh))), color, 2)

            def f(key, default=float("nan")):
                try:
                    return float(d.get(key, default))
                except (TypeError, ValueError):
                    return default

            lines = [
                (f"{args.tag}  #{i}/{n - 1}  [{args.arm}]  state={state}"
                 + ("" if output == 1 else "  NO-OUTPUT"), (255, 255, 255)),
                (f"norm={f('norm_score'):.3f}  best={f('best_score'):.3f}  uniq={f('uniqueness'):.3f}",
                 (200, 200, 200)),
                (f"factor={f('factor'):.1f}  crop={f('crop_sz'):.0f}px  gmc=({f('gmc_dx'):.1f},{f('gmc_dy'):.1f}) "
                 f"a={f('alpha'):.3f}  valid={d.get('gmc_valid', '-')}", (200, 200, 200)),
                (f"frozen={d.get('size_frozen', '-')}  ambig={d.get('ambiguous', '-')}  edge={d.get('edge', '-')}  "
                 f"recapture={d.get('recaptured', '-')}  global={d.get('is_global_candidate', '-')}",
                 (0, 255, 255) if state == "TRACK" else (0, 0, 255)),
                ("Pred=red(TRACK) / orange(HOLD-REDETECT coast) / none=NO-OUTPUT", (160, 160, 160)),
            ]
            draw_text(img, lines)
            proc.stdin.write(img.tobytes())
            if i in sheet_idx:
                thumbs.append(cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA))
    finally:
        proc.stdin.close()
        proc.wait()

    while len(thumbs) < 12:
        thumbs.append(np.zeros_like(thumbs[0]))
    rows = [np.hstack(thumbs[r * 3:(r + 1) * 3]) for r in range(4)]
    cv2.imwrite(sheet_path, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"[osd] {args.tag}: {n} 帧 → {args.out} + {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
