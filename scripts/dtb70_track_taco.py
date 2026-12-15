#!/usr/bin/env python3
"""DTB70 跟踪（TaCo-Tracker / PyTorch 后端）——只跑跟踪并落逐帧结果，不算指标、不渲染。

口径见 scripts/dtb70_eval_spec.md。铁律：third_party 只读（本脚本只 import，不改上游文件）；
串行、单序列连续失败 2 次即停；已存在且行数正确的 <seq>.txt 自动跳过（幂等可续跑）。

示例（服务器）：
    python dtb70_track_taco.py \
        --taco-root /mnt/data/siping/gimbal_sot/code/TaCo-Tracker \
        --data-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \
        --weights   /mnt/data/siping/gimbal_sot/weights/TaCo-T.pth \
        --model TaCo-T --out /mnt/data/siping/gimbal_sot/out/dtb70/results \
        --device cuda --gpu-id 0 --threads 4
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np


def parse_args():
    p = argparse.ArgumentParser(description="Run TaCo tracking on DTB70 and dump per-frame results.")
    p.add_argument("--taco-root", required=True, help="TaCo-Tracker 目录（含 config.py / tracker.py / datasets/）")
    p.add_argument("--data-root", required=True, help="DTB70 根目录（其下直接是 <seq>/img + groundtruth_rect.txt）")
    p.add_argument("--weights", required=True, help="TaCo .pth 权重绝对路径")
    p.add_argument("--model", default="TaCo-T", help="TaCo 变体名（须与权重匹配）：TaCo-T / TaCo-S / TaCo-B")
    p.add_argument("--out", required=True, help="结果目录（<seq>.txt / <seq>_score.txt / <seq>_time.txt）")
    p.add_argument("--device", default="cuda", choices=["cuda", "cpu"], help="执行设备")
    p.add_argument("--gpu-id", type=int, default=0)
    p.add_argument("--threads", type=int, default=4, help="CPU 线程数（PyTorch CPU 或 CUDA 时的 torch 线程）")
    p.add_argument("--fp16", action="store_true", help="CUDA FP16 autocast（默认关闭 = FP32）")
    p.add_argument("--sequences", default=None, help="逗号分隔，只跑这些序列")
    p.add_argument("--force", action="store_true", help="忽略已有结果，重跑")
    return p.parse_args()


def read_rgb(path):
    im = cv2.imread(path)
    if im is None:
        raise FileNotFoundError(f"Failed to read frame image: {path}")
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


def main():
    args = parse_args()
    sys.path.insert(0, args.taco_root)
    import tracker as taco_tracker
    from config import MODELS
    from datasets import get_dataset

    # ---- 捕获位置归一化分数（docs/04 §3.2：best_score 被 Hann 窗污染，不能当判据）----
    last = {"norm_score": float("nan"), "window_peak": float("nan")}
    _orig_decode = taco_tracker.decode_center_head

    def _decode_and_record(score_logits, size_map, offset_map, window):
        box, best = _orig_decode(score_logits, size_map, offset_map, window)
        score_prob = taco_tracker.clamped_sigmoid(score_logits)[0, 0]
        response = score_prob * window
        idx = int(np.argmax(response))
        iy, ix = divmod(idx, response.shape[1])
        last["norm_score"] = float(score_prob[iy, ix])
        last["window_peak"] = float(window[iy, ix])
        return box, best

    taco_tracker.decode_center_head = _decode_and_record

    if args.model not in MODELS:
        raise SystemExit(f"unknown model {args.model}; available: {sorted(MODELS)}")
    model_cfg = dict(MODELS[args.model])

    os.makedirs(args.out, exist_ok=True)
    dataset = get_dataset("dtb70", {"dtb70_path": args.data_root})
    wanted = set(args.sequences.split(",")) if args.sequences else None

    summary = {
        "model": args.model,
        "weights": args.weights,
        "device": args.device,
        "gpu_id": args.gpu_id,
        "threads": args.threads,
        "fp16": bool(args.fp16),
        "data_root": args.data_root,
        "sequences": {},
        "failed": {},
    }
    fail_path = os.path.join(args.out, "failed.txt")

    total_frames = 0
    total_time = 0.0
    for seq in dataset:
        if wanted is not None and seq.name not in wanted:
            continue
        n_frames = len(seq.frames)
        out_txt = os.path.join(args.out, f"{seq.name}.txt")
        if os.path.isfile(out_txt) and not args.force:
            try:
                arr = np.loadtxt(out_txt, delimiter="\t", dtype=np.float64, ndmin=2)
                if arr.shape[0] == n_frames:
                    print(f"[skip] {seq.name}: 已有 {n_frames} 行结果", flush=True)
                    summary["sequences"][seq.name] = {"frames": n_frames, "status": "skipped_existing"}
                    continue
            except Exception:
                pass

        ok = False
        last_err = None
        for attempt in (1, 2):  # 连续失败 2 次即停（铁律七）
            try:
                tracker = taco_tracker.create_tracker(
                    model_cfg,
                    backend="pytorch",
                    device_id=args.gpu_id,
                    provider=args.device,
                    fp16=args.fp16,
                    num_threads=args.threads,
                    weights=args.weights,
                )
                image = read_rgb(seq.frames[0])
                init_info = seq.init_info()
                t0 = time.perf_counter()
                tracker.initialize(image, init_info)
                t_init = time.perf_counter() - t0

                boxes = [list(map(float, init_info["init_bbox"]))]
                scores = [[float("nan"), float("nan"), float("nan")]]  # best / norm / window_peak（第 0 帧无 score）
                times = [t_init]

                for frame_path in seq.frames[1:]:
                    image = read_rgb(frame_path)
                    t0 = time.perf_counter()
                    out = tracker.track(image)
                    times.append(time.perf_counter() - t0)
                    boxes.append([float(v) for v in out["target_bbox"]])
                    scores.append([float(out["best_score"]), last["norm_score"], last["window_peak"]])

                np.savetxt(out_txt, np.asarray(boxes, dtype=np.float64), delimiter="\t", fmt="%.2f")
                np.savetxt(os.path.join(args.out, f"{seq.name}_score.txt"),
                           np.asarray(scores, dtype=np.float64), delimiter="\t", fmt="%.6f")
                np.savetxt(os.path.join(args.out, f"{seq.name}_time.txt"),
                           np.asarray(times, dtype=np.float64), delimiter="\t", fmt="%.6f")

                ms = 1000.0 * float(np.mean(times[1:])) if len(times) > 1 else float("nan")
                fps = (len(times) - 1) / sum(times[1:]) if len(times) > 1 and sum(times[1:]) > 0 else 0.0
                total_frames += len(times) - 1
                total_time += sum(times[1:])
                summary["sequences"][seq.name] = {
                    "frames": n_frames,
                    "status": "ok",
                    "ms_per_frame": round(ms, 3),
                    "fps": round(fps, 2),
                    "init_ms": round(1000.0 * t_init, 3),
                }
                print(f"[ok]   {seq.name}: {n_frames} 帧 | {ms:.2f} ms/帧 | {fps:.1f} FPS", flush=True)
                ok = True
                break
            except Exception as exc:  # noqa: BLE001
                last_err = repr(exc)
                print(f"[warn] {seq.name}: 第 {attempt} 次失败 -> {last_err}", flush=True)
        if not ok:
            summary["failed"][seq.name] = last_err
            with open(fail_path, "a", encoding="utf-8") as fh:
                fh.write(f"{seq.name}\t{last_err}\n")
            print(f"[FAIL] {seq.name}: 连续 2 次失败，已跳过", flush=True)

    with open(os.path.join(args.out, "track_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    if total_time > 0:
        print(f"== 跟踪完成：{len(summary['sequences'])} 条序列（失败 {len(summary['failed'])}）"
              f" | 累计 {total_frames} 帧 | 平均 {1000.0 * total_time / max(total_frames, 1):.2f} ms/帧", flush=True)
    else:
        print(f"== 跟踪完成：{len(summary['sequences'])} 条序列（失败 {len(summary['failed'])}）", flush=True)


if __name__ == "__main__":
    main()
