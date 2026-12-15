#!/usr/bin/env python3
"""SOT 批量 run 的**本地复核**脚本（只读产物，不碰 third_party / 服务器）。

用途：把「目视判定」补上可复现的量化证据——
  1. 单目标判据：txt 行数 == mp4 帧数 == 窗口帧数，且每行恰好 4 字段（x,y,w,h，无 id 列）。
  2. 轨迹连续性：逐帧中心位移（中位 / p95 / 最大）、>50 px 跳变帧、框面积变化。
  3. 画面突变（区分「硬切」与「快速变焦/摇镜」）：160x90 灰度逐帧平均绝对差。
  4. `--pair A B`：两条 run 的框中心距 / IoU 序列（判定「是否锁到同一个目标」）。
  5. `--zoom TAG --frames 0,30,...`：按框中心放大裁剪拼图，供目视复核。

用法：
    python3 scripts/verify_sot_runs.py                       # 全部 run 的统计
    python3 scripts/verify_sot_runs.py --pair v11_suv v11_hatch
    python3 scripts/verify_sot_runs.py --zoom v15_rider --frames 0,60,110,125,150,179

默认路径（本机产物区，仓库外）：
    render: ../cache/gimbal-sot/render   frames: ../cache/gimbal-sot/frames
"""

from __future__ import annotations

import argparse
import os
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_RENDER = HERE.parent.parent / "cache" / "gimbal-sot" / "render"
DEFAULT_FRAMES = HERE.parent.parent / "cache" / "gimbal-sot" / "frames"
W, H, SKIP_ROWS = 160, 90, 20  # 灰度差分口径；跳过顶部 20 行（OSD 文本）


def load_boxes(path: Path) -> list[tuple[float, float, float, float]]:
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            rows.append(tuple(float(v) for v in line.strip().split(",")))  # type: ignore[arg-type]
    return rows


def center(b):
    return (b[0] + b[2] / 2, b[1] + b[3] / 2)


def iou(a, b) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    uni = a[2] * a[3] + b[2] * b[3] - inter
    return inter / uni if uni > 0 else 0.0


def nframes(video: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
         "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return int(out)


def frame_diffs(video: Path) -> list[float]:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={W}:{H}",
         "-pix_fmt", "gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout
    size = W * H
    n = len(raw) // size
    off, span = SKIP_ROWS * W, W * (H - SKIP_ROWS)
    frames = [raw[i * size + off:i * size + off + span] for i in range(n)]
    return [sum(abs(a - b) for a, b in zip(frames[i], frames[i - 1])) / span for i in range(1, n)]


def stat_run(render: Path, tag: str, expect: int | None) -> None:
    txt, mp4 = render / f"{tag}_TaCoT.txt", render / f"{tag}_TaCoT_h264.mp4"
    lines = [ln for ln in txt.read_text().splitlines() if ln.strip()]
    bad = [i for i, ln in enumerate(lines) if len(ln.split(",")) != 4]
    boxes = load_boxes(txt)
    steps = [((center(boxes[i])[0] - center(boxes[i - 1])[0]) ** 2
              + (center(boxes[i])[1] - center(boxes[i - 1])[1]) ** 2) ** 0.5
             for i in range(1, len(boxes))]
    areas = [b[2] * b[3] for b in boxes]
    jumps = [(i + 1, round(s)) for i, s in enumerate(steps) if s > 50]
    diffs = frame_diffs(mp4)
    nfr = nframes(mp4)
    single = (len(lines) == nfr) and not bad and (expect is None or nfr == expect)
    print(f"{tag:13s} frames={nfr} txt_lines={len(lines)} bad4={len(bad)} "
          f"单目标SOT={'✅' if single else '❌'}（期望 {expect if expect is not None else 'frames==lines'}）")
    print(f"   init={tuple(round(v) for v in boxes[0])} end={tuple(round(v) for v in boxes[-1])}")
    print(f"   逐帧位移 px: 中位={statistics.median(steps):.1f} "
          f"p95={sorted(steps)[int(.95 * len(steps))]:.1f} 最大={max(steps):.1f} | "
          f">50px 跳变 {len(jumps)} 次 {jumps[:8]}")
    print(f"   框面积: {areas[0]:.0f} → {areas[-1]:.0f}（末/初={areas[-1] / areas[0]:.2f}×）")
    print(f"   画面帧差(0-255): 中位={statistics.median(diffs):.2f} "
          f"p95={sorted(diffs)[int(.95 * len(diffs))]:.2f} 最大={max(diffs):.1f} "
          f"⇒ {'无硬切' if max(diffs) < 40 else '疑似硬切'}")


def stat_pair(render: Path, a: str, b: str, every: int = 6) -> None:
    ba, bb = load_boxes(render / f"{a}_TaCoT.txt"), load_boxes(render / f"{b}_TaCoT.txt")
    print(f"== pair {a} vs {b} ==")
    print("frame  中心距px   IoU")
    for i in range(0, min(len(ba), len(bb)), every):
        ca, cb = center(ba[i]), center(bb[i])
        dist = ((ca[0] - cb[0]) ** 2 + (ca[1] - cb[1]) ** 2) ** 0.5
        print(f"{i:5d}  {dist:8.1f}  {iou(ba[i], bb[i]):.2f}")


def zoom(render: Path, outdir: Path, tag: str, frames: list[int], tile: int = 320) -> Path:
    from PIL import Image, ImageDraw  # 仅放大拼图需要

    tmp = Path(f"/tmp/verify_sot_{tag}")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(render / f"{tag}_TaCoT_h264.mp4"),
                    "-start_number", "0", str(tmp / "%04d.jpg")], check=True)
    boxes = load_boxes(render / f"{tag}_TaCoT.txt")
    tiles = []
    for fr in frames:
        im = Image.open(tmp / f"{fr:04d}.jpg").convert("RGB")
        x, y, w, h = boxes[fr]
        cx, cy = x + w / 2, y + h / 2
        s = max(w, h) * 1.6 + 20
        box = (max(0, int(cx - s / 2)), max(0, int(cy - s / 2)),
               min(im.width, int(cx + s / 2)), min(im.height, int(cy + s / 2)))
        c = im.crop(box).resize((tile, tile), Image.LANCZOS)
        d = ImageDraw.Draw(c)
        d.rectangle([0, 0, tile - 1, 18], fill=(0, 0, 0))
        d.text((4, 3), f"#{fr} box=({int(x)},{int(y)},{int(w)},{int(h)})", fill=(255, 255, 0))
        tiles.append(c)
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile, rows * tile), (20, 20, 20))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * tile, (i // cols) * tile))
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / f"zoom_{tag}.jpg"
    sheet.save(out, quality=88)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--render-dir", type=Path, default=DEFAULT_RENDER)
    ap.add_argument("--frames-dir", type=Path, default=DEFAULT_FRAMES)
    ap.add_argument("--expect-frames", type=int, default=None,
                    help="窗口帧数；不给则只校验 frames==txt_lines（整段渲染的 run 用这个）")
    ap.add_argument("--pair", nargs=2, metavar=("A", "B"))
    ap.add_argument("--zoom", metavar="TAG")
    ap.add_argument("--frames", default="0,44,88,132,176", help="--zoom 的帧号列表")
    args = ap.parse_args()

    if not args.render_dir.is_dir():
        print(f"[FATAL] 找不到产物目录 {args.render_dir}", file=sys.stderr)
        return 2
    if args.pair:
        stat_pair(args.render_dir, *args.pair)
        return 0
    if args.zoom:
        out = zoom(args.render_dir, args.frames_dir, args.zoom,
                   [int(v) for v in args.frames.split(",") if v.strip()])
        print(f"wrote {out}")
        return 0
    tags = sorted(p.name[: -len("_TaCoT.txt")] for p in args.render_dir.glob("v*_TaCoT.txt"))
    for tag in tags:
        stat_run(args.render_dir, tag, args.expect_frames)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
