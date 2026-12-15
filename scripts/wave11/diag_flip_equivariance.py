#!/usr/bin/env python3
"""第十一波 · 翻转路自检（**只诊断，不改臂**）：确认「翻转 → 前向 → 翻回」实现是否自洽。

对 DTB70 的若干序列首帧 + 第 k 帧：同一裁剪分别过「原路 / 模板+搜索都翻转」两条前向，
打印两条 score_map 的峰值位置、峰值、在对方峰值处的分数、逐元素相关系数。
若翻回后峰值位置与原路一致 ⇒ 翻转/翻回方向正确；分数差 = 模型本身的翻转不对称性。

用法（服务器 code/）：
    python3 wave11/diag_flip_equivariance.py --seq BMX3 --frames 1,20,40 --gpu-id 0
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src")))
from gimbal_harness import make_config  # noqa: E402
import gimbal_harness_run as runner  # noqa: E402


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--seq", default="BMX3")
    p.add_argument("--frames", default="1,20,40")
    p.add_argument("--shift", default="0,0", help="裁剪中心相对 GT 的平移 dx,dy（像素）⇒ 目标在裁剪内偏心")
    p.add_argument("--gpu-id", default="0")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--repo", default="/mnt/data/siping/code/ORTrack-2025SOTA")
    p.add_argument("--param", default="deit_tiny_patch16_224")
    p.add_argument("--ckpt", default="/mnt/data/siping/code/ORTrack-2025SOTA/output/checkpoints-1/"
                                      "train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar")
    p.add_argument("--data-root", default="/mnt/data/siping/datasets/manu/DTB70/DTB70")
    p.add_argument("--work-dir", default="/mnt/data/siping/gimbal_sot/out/harness/wave11_backup/diag_work")
    return p.parse_args()


def main():
    args = parse_args()
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu_id)
    os.makedirs(args.work_dir, exist_ok=True)
    args.tracker = "ortrack"
    tracker_cls, params, _patched, torch = runner.build_tracker(args, args.work_dir)
    from lib.train.data.processing_utils import sample_target

    seq_dir = os.path.join(args.data_root, args.seq, "img")
    frames = sorted(os.path.join(seq_dir, f) for f in os.listdir(seq_dir))
    gt = runner.load_gt(os.path.join(args.data_root, args.seq, "groundtruth_rect.txt"))
    tracker = tracker_cls(params, "dtb70")
    image0 = runner.read_rgb(frames[0])
    tracker.initialize(image0, {"init_bbox": [float(v) for v in gt[0]]})
    cfg = make_config("A3")
    search_size = int(tracker.params.search_size)
    tpl_size = int(tracker.params.template_size)
    z = tracker.z_dict1.tensors

    def fwd(tpl, search):
        with torch.no_grad():
            od = tracker.network.forward(template=tpl, search=search, is_distill=tracker.is_distill)
        if isinstance(od, dict):
            return od["score_map"], od["size_map"], od["offset_map"]
        return od[1], od[2], od[3]

    def peak(m):
        f = m.flatten()
        i = int(torch.argmax(f))
        n = m.shape[-1]
        return i // n, i % n, float(f[i])

    print(f"# seq={args.seq} frames={len(frames)} feat_sz=? search={search_size} tpl={tpl_size}")
    sdx, sdy = [float(v) for v in args.shift.split(",")]
    print(f"# crop shift dx={sdx} dy={sdy} px（目标在裁剪内偏心 ⇒ 检验翻回是否半格偏置）")
    for fi in [int(v) for v in args.frames.split(",") if v.strip()]:
        img = runner.read_rgb(frames[fi])
        box = [float(gt[fi][0]) + sdx, float(gt[fi][1]) + sdy, float(gt[fi][2]), float(gt[fi][3])]
        x_patch, _rf, att = sample_target(img, box, float(tracker.params.search_factor), output_sz=search_size)
        search = tracker.preprocessor.process(x_patch, att).tensors
        s0, _sz0, off0 = fwd(z, search)
        sf, _szf, offf = fwd(z.flip(-1), search.flip(-1))
        sfb = sf.flip(-1)
        y0, x0, v0 = peak(s0)
        yf, xf, vf = peak(sfb)
        a = s0.flatten().cpu().numpy().astype(np.float64)
        b = sfb.flatten().cpu().numpy().astype(np.float64)
        corr = float(np.corrcoef(a, b)[0, 1])
        n = s0.shape[-1]
        # 目标中心在裁剪内的像素位置 → 几何期望 cell（仅诊断用）
        px_x = search_size / 2.0 - sdx * float(_rf)
        px_y = search_size / 2.0 - sdy * float(_rf)
        cell_x, cell_y = int(px_x // 16), int(px_y // 16)
        # 原始（未翻回）翻转路的峰值 + sf 与 flip(s0) 在不同 x 平移下的最佳对齐
        sy0, sx0, sv0 = peak(sf)
        a_f = sf.flatten().cpu().numpy().astype(np.float64)
        b_f = np.flip(a.reshape(n, n), axis=1)
        align = max(((float(np.corrcoef(a_f, np.roll(b_f, k, axis=1).flatten())[0, 1]), k) for k in range(-2, 3)))
        print(f"[frame {fi}] shape={tuple(s0.shape)} 几何期望 cell(y,x)=({cell_y},{cell_x}) | 翻转路原始峰值=({sy0},{sx0}) val={sv0:.4f}"
              f" | corr(sf, flip(s0)) 最佳对齐 x 平移={align[1]} (r={align[0]:.4f})")
        s0c, sfbc = s0[0, 0], sfb[0, 0]
        print(f"  s0  peak(y,x)=({y0},{x0}) val={v0:.4f} | s0@mirror({y0},{n-1-x0})={float(s0c[y0, n-1-x0]):.4f}")
        print(f"  sfb peak(y,x)=({yf},{xf}) val={vf:.4f} | sfb@(y0,x0)={float(sfbc[y0, x0]):.4f} | sfb@mirror({y0},{n-1-x0})={float(sfbc[y0, n-1-x0]):.4f}")
        print(f"  corr(s0, sfb)={corr:.4f} | off0@(peak)={off0[0, :, y0, x0].tolist()} | offf_raw@(peak)={offf[0, :, y0, x0].tolist()}")
        # 对照：只翻转搜索 / 只翻转模板（仅诊断，不进任何臂）
        sx, _a, _b = fwd(z, search.flip(-1))
        st, _c, _d = fwd(z.flip(-1), search)
        print(f"  [对照] 只翻搜索: 翻回后峰值={peak(sx.flip(-1))} 分数@s0峰={float(sx.flip(-1)[0, 0, y0, x0]):.4f} | "
              f"只翻模板: 峰值={peak(st)} 分数@s0峰={float(st[0, 0, y0, x0]):.4f}")


if __name__ == "__main__":
    main()
