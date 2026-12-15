#!/usr/bin/env python3
"""在视频的指定帧上画带坐标标注的网格，供人工定 init bbox（无 GT 素材用）。

只读视频、只写一张 jpg；不改任何既有脚本。
用法（服务器 track env）：
    python grid_frame.py VIDEO OUT.jpg [--frame N | --time SEC] [--step 100] [--bbox x,y,w,h]
"""
import argparse

import cv2


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--frame", type=int, default=None)
    p.add_argument("--time", type=float, default=None)
    p.add_argument("--step", type=int, default=100)
    p.add_argument("--bbox", default=None, help="x,y,w,h —— 画回候选框以便复核")
    p.add_argument("--crop", default=None, help="x,y,w,h —— 只输出该区域（放大看小目标）")
    return p.parse_args()


def main():
    a = parse_args()
    cap = cv2.VideoCapture(a.video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if a.frame is not None:
        idx = max(0, min(n - 1, a.frame))
    elif a.time is not None:
        idx = max(0, min(n - 1, int(round(a.time * fps))))
    else:
        idx = 0
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ok, img = cap.read()
    cap.release()
    if not ok:
        raise SystemExit(f"read frame {idx} failed")
    h, w = img.shape[:2]
    if a.crop:
        cx, cy, cw, ch = [int(round(float(v))) for v in a.crop.split(",")]
        cx = max(0, min(w - 1, cx))
        cy = max(0, min(h - 1, cy))
        img = img[cy:cy + ch, cx:cx + cw].copy()
        h, w = img.shape[:2]
    s = a.step
    for x in range(0, w, s):
        cv2.line(img, (x, 0), (x, h - 1), (0, 255, 255), 1)
        cv2.putText(img, str(x), (x + 2, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(img, str(x), (x + 2, h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
    for y in range(0, h, s):
        cv2.line(img, (0, y), (w - 1, y), (0, 255, 255), 1)
        cv2.putText(img, str(y), (2, y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(img, str(y), (max(2, w - 44), y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(img, f"frame={idx}/{n - 1} fps={fps:.3f} {w}x{h}", (max(2, w // 2 - 150), 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    if a.bbox:
        bx, by, bw, bh = [float(v) for v in a.bbox.split(",")]
        cv2.rectangle(img, (int(round(bx)), int(round(by))), (int(round(bx + bw)), int(round(by + bh))),
                      (0, 0, 255), 2)
        cv2.putText(img, f"bbox={a.bbox}", (int(bx), max(18, int(by) - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 0, 255), 1, cv2.LINE_AA)
    cv2.imwrite(a.out, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"[grid] frame {idx}/{n - 1} fps={fps:.3f} {w}x{h} -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
