#!/usr/bin/env python3
"""给 gimbal_osd.py 产出的 OSD 视频加「演示用·非交付配置」横幅，并重出 12 宫格联系表。

**不改 gimbal_osd.py**：这里只做后处理（逐帧读 mp4 → 底部叠横幅 → ffmpeg 重编码 → 抽 12 帧拼表）。
横幅用 PIL + 服务器自带 CJK 字体；找不到字体时退化为 ASCII（cv2.putText）。
用法（服务器 track env）：
    python annotate_demo.py IN.mp4 OUT.mp4 --sheet OUT_sheet.jpg --label "演示用 · A3 臂 · R4 FAIL · 非交付配置" --fps 30
"""
import argparse
import os
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/usr/share/fonts/winFonts/msjh.ttc",
]


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("--sheet", default=None)
    p.add_argument("--label", required=True)
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--threads", type=int, default=4)
    return p.parse_args()


def pick_font(size):
    for path in FONTS:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size), path
            except Exception:  # noqa: BLE001
                continue
    return None, None


def make_banner(text, w, h):
    """返回 (banner_bgr float32, alpha float32[h,w,1], y0)；画不出文字时返回 (None, None, None)。"""
    size = max(16, int(round(h * 0.030)))
    bh = size + 16
    y0 = h - bh
    font, path = pick_font(size)
    if font is not None:
        img = Image.new("RGB", (w, bh), (0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((10, 6), text, font=font, fill=(255, 255, 255))
        banner = np.asarray(img, dtype=np.float32)[:, :, ::-1].copy()
        alpha = np.full((bh, w, 1), 0.72, dtype=np.float32)
        return banner, alpha, y0
    # ASCII 退化：只保留可打印 ASCII
    ascii_text = text.encode("ascii", "ignore").decode("ascii").strip() or "DEMO ONLY - NOT A DELIVERY CONFIG"
    banner = np.zeros((bh, w, 3), dtype=np.uint8)
    cv2.putText(banner, ascii_text, (10, size + 4), cv2.FONT_HERSHEY_SIMPLEX, size / 32.0, (255, 255, 255), 1, cv2.LINE_AA)
    return banner.astype(np.float32), np.full((bh, w, 1), 0.72, dtype=np.float32), y0


def main():
    a = parse_args()
    cap = cv2.VideoCapture(a.src)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    banner, alpha, y0 = make_banner(a.label, w, h)
    sheet_path = a.sheet or (os.path.splitext(a.out)[0] + "_sheet.jpg")
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w}x{h}", "-r", str(a.fps), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast",
           "-threads", str(a.threads), "-movflags", "+faststart", "-an", a.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    sheet_idx = set(int(round(v)) for v in np.linspace(0, max(0, n - 1), 12))
    tw = 480 if w >= h else 270
    th = int(round(h * tw / float(w)))
    thumbs = []
    i = 0
    try:
        while True:
            ok, img = cap.read()
            if not ok:
                break
            if banner is not None:
                roi = img[y0:y0 + banner.shape[0]].astype(np.float32)
                img[y0:y0 + banner.shape[0]] = (roi * (1.0 - alpha) + banner * alpha).astype(np.uint8)
            proc.stdin.write(img.tobytes())
            if i in sheet_idx:
                thumbs.append(cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA))
            i += 1
    finally:
        cap.release()
        proc.stdin.close()
        proc.wait()
    if not thumbs:
        raise SystemExit("no frames")
    while len(thumbs) < 12:
        thumbs.append(np.zeros_like(thumbs[0]))
    rows = [np.hstack(thumbs[r * 4:(r + 1) * 4]) for r in range(3)]
    cv2.imwrite(sheet_path, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"[annot] {i} frames {w}x{h} -> {a.out} + {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
