#!/usr/bin/env python3
"""第十二波 · 翻转对齐**修复后**自检（规格 docs/28 §7；只诊断，不改臂）。

与 `scripts/wave11/diag_flip_equivariance.py` 的差别只有一处：翻回用 **harness 自己的**
`flip_back_aligned()`（与 `tta_mode=flip_aligned / dual_flip_aligned` 完全同一份代码），
并逐组打印「修复前 corr（不位移）/ 修复后 corr（不位移）」+ 两路解码框 IoU（offset 符号的旁证）。

通过条件：6 组裁剪平移 × 全部帧，修复后 `corr(s0, sf_aligned) ≥ --thr`（默认 0.95）。

用法（服务器 code/）：
    python3 wave12/diag_flip_aligned.py --seq BMX3 --frames 1,20,40 --gpu-id 0
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src")))
from gimbal_harness import make_config, flip_back_aligned, _iou_xywh, _map_corr  # noqa: E402
import gimbal_harness_run as runner  # noqa: E402

SHIFTS = [(0, 0), (37, 23), (90, -55), (-40, -30), (20, 60), (-70, 45)]   # 6 组裁剪平移（像素）


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--seq", default="BMX3")
    p.add_argument("--frames", default="1,20,40")
    p.add_argument("--thr", type=float, default=0.95)
    p.add_argument("--gpu-id", default="0")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--repo", default="/mnt/data/siping/code/ORTrack-2025SOTA")
    p.add_argument("--param", default="deit_tiny_patch16_224")
    p.add_argument("--ckpt", default="/mnt/data/siping/code/ORTrack-2025SOTA/output/checkpoints-1/"
                                      "train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar")
    p.add_argument("--data-root", default="/mnt/data/siping/datasets/manu/DTB70/DTB70")
    p.add_argument("--work-dir", default="/mnt/data/siping/gimbal_sot/out/harness/wave12_backup/diag_work")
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

    def decode(s, sz, off):
        return tracker.network.box_head.cal_bbox(tracker.output_window * s, sz, off).view(-1, 4)[0].tolist()

    print(f"# seq={args.seq} frames={len(frames)} search={search_size} tpl={int(tracker.params.template_size)} "
          f"tta_mode={cfg.tta_mode}（默认 none；本脚本不改臂）thr={args.thr}")
    print("# 列：修复前 corr(s0, flip(sf)) ｜ 修复后 corr(s0, roll(flip(sf),+1)) ｜ 最佳平移(参照) ｜ 两路解码框 IoU / 中心差(格)")
    n_ok = n_tot = 0
    worst = 1.0
    for (sdx, sdy) in SHIFTS:
        print(f"########## crop shift={sdx},{sdy} px")
        for fi in [int(v) for v in args.frames.split(",") if v.strip()]:
            img = runner.read_rgb(frames[fi])
            box = [float(gt[fi][0]) + sdx, float(gt[fi][1]) + sdy, float(gt[fi][2]), float(gt[fi][3])]
            x_patch, _rf, att = sample_target(img, box, float(tracker.params.search_factor), output_sz=search_size)
            search = tracker.preprocessor.process(x_patch, att).tensors
            s0, sz0, off0 = fwd(z, search)
            sf, szf, offf = fwd(z.flip(-1), search.flip(-1))
            # 修复前（第十一波 flip 路径）：只翻回
            sfb = sf.flip(-1)
            c_pre = _map_corr(s0, sfb)
            # 修复后（第十二波 flip_aligned）：翻回 + x roll +1（harness 同一函数）
            sfa, szfa, offfa = flip_back_aligned(sf, szf, offf)
            c_post = _map_corr(s0, sfa)
            # 参照：sf 与 flip(s0) 的最佳 x 平移
            n = s0.shape[-1]
            a_f = sf.flatten().cpu().numpy().astype(np.float64)
            b_f = np.flip(s0.flatten().cpu().numpy().astype(np.float64).reshape(n, n), axis=1)
            align = max(((float(np.corrcoef(a_f, np.roll(b_f, k, axis=1).flatten())[0, 1]), k) for k in range(-2, 3)))
            b0 = decode(s0, sz0, off0)
            bfa = decode(sfa, szfa, offfa)
            iou = _iou_xywh(b0, bfa)
            dcx = (bfa[0] - b0[0]) * n
            dcy = (bfa[1] - b0[1]) * n
            ok = c_post >= args.thr
            n_tot += 1
            n_ok += int(ok)
            worst = min(worst, c_post)
            print(f"[frame {fi}] 修复前 corr={c_pre:.4f} | 修复后 corr={c_post:.4f} | 最佳平移 x={align[1]} (r={align[0]:.4f}) "
                  f"| 峰 s0={peak(s0)[:2]} 修复后 sf={peak(sfa)[:2]} | IoU={iou:.4f} 中心差=({dcx:+.3f},{dcy:+.3f}) 格 "
                  f"| {'PASS' if ok else 'FAIL'}")
    print(f"# 汇总：{n_ok}/{n_tot} 组通过（阈值 {args.thr}），修复后最低 corr={worst:.4f}")
    print("# 结论：" + ("PASS（可上全量）" if n_ok == n_tot else "FAIL（不许带病上全量）"))


if __name__ == "__main__":
    main()
