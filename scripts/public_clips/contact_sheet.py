#!/usr/bin/env python3
"""均匀抽 N 帧拼联系表（带帧号 / 时间戳，可选画候选 bbox），用于人工核对视频内容。

只读视频、只写一张 jpg；逐帧读取（不整段进内存）。
用法（服务器 track env）：
    python contact_sheet.py VIDEO OUT.jpg [--n 24] [--cols 6] [--w 320] [--start F] [--end F] [--bbox x,y,w,h]
"""
import argparse

import cv2
import numpy as np


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--n", type=int, default=24)
    p.add_argument("--cols", type=int, default=6)
    p.add_argument("--w", type=int, default=320)
    p.add_argument("--start", type=int, default=None)
    p.add_argument("--end", type=int, default=None)
    p.add_argument("--bbox", default=None, help="x,y,w,h —— 画在每帧上（核对初始化框）")
    return p.parse_args()


def main():
    a = parse_args()
    cap = cv2.VideoCapture(a.video)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    lo = 0 if a.start is None else max(0, a.start)
    hi = (total - 1) if a.end is None else min(total - 1, a.end)
    idxs = sorted(set(int(round(v)) for v in np.linspace(lo, hi, max(1, a.n))))
    thumbs = []
    for idx in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, img = cap.read()
        if not ok:
            continue
        h, w = img.shape[:2]
        if a.bbox:
            bx, by, bw, bh = [float(v) for v in a.bbox.split(",")]
            cv2.rectangle(img, (int(round(bx)), int(round(by))), (int(round(bx + bw)), int(round(by + bh))),
                          (0, 0, 255), max(2, w // 500))
        tw = a.w
        th = int(round(h * tw / float(w)))
        t = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
        label = f"f{idx} t={idx / fps:.2f}s"
        cv2.rectangle(t, (0, 0), (tw, 18), (0, 0, 0), -1)
        cv2.putText(t, label, (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        thumbs.append(t)
    cap.release()
    if not thumbs:
        raise SystemExit("no frames read")
    cols = max(1, a.cols)
    rows = (len(thumbs) + cols - 1) // cols
    th, tw = thumbs[0].shape[:2]
    canvas = np.zeros((rows * th, cols * tw, 3), dtype=np.uint8)
    for k, t in enumerate(thumbs):
        r, c = divmod(k, cols)
        canvas[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = t
    cv2.imwrite(a.out, canvas, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"[sheet] {len(thumbs)} frames (total {total}, fps {fps:.3f}) -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
