#!/usr/bin/env python3
"""DTB70 跟踪（AVTrack / ORTrack 系 repo，PyTorch 后端）——只跑跟踪并落逐帧结果，不算指标、不渲染。

输出格式与 ``dtb70_track_taco.py`` **同构**（``<seq>.txt`` / ``<seq>_score.txt`` / ``<seq>_time.txt``，
tab 分隔），因此可直接复用 ``dtb70_metrics_osd.py`` 做指标 + OSD（tracker 无关）。

口径见 ``scripts/dtb70_eval_spec.md``。铁律：
- **不改上游 repo**（只 import；relative yaml 路径用绝对路径补丁解析）；
- 上游 ``__init__`` 里硬编码的 ONNX 导出在本脚本里被置为 no-op
  （服务器上的 AVTrack 副本甚至在导出后 ``return``，tracker 残缺不可用）；
- 串行、单序列连续失败 2 次即停；已存在且行数正确的 ``<seq>.txt`` 自动跳过（幂等可续跑）；
- 权重与产物不入库；结果落 ``--out``。

示例（服务器）：
    python dtb70_track_repo.py \
        --repo   /mnt/data/siping/gimbal_sot/code/AVTrack \
        --tracker avtrack --param deit_tiny_patch16_224 \
        --ckpt   /mnt/data/siping/datasets/manu/AVTrack/Model/deit_tiny_patch16_224/AVTrack_ep0300.pth.tar \
        --data-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \
        --out    /mnt/data/siping/gimbal_sot/out/dtb70_AVTrack-deit_tiny/results \
        --gpu-id 0 --threads 4
"""
import argparse
import hashlib
import importlib
import json
import os
import sys
import time

import cv2
import numpy as np


def parse_args():
    p = argparse.ArgumentParser(description="Run an AVTrack/ORTrack-family tracker on DTB70 and dump per-frame results.")
    p.add_argument("--repo", required=True, help="上游 repo 根目录（含 lib/ 与 experiments/）")
    p.add_argument("--tracker", required=True, help="tracker 模块名（lib/test/tracker/<name>.py），如 avtrack / ortrack")
    p.add_argument("--param", default=None,
                   help="experiments/<tracker>/<param>.yaml 的名字（--tracker aba 时不需要，可填 -）")
    p.add_argument("--ckpt", required=True, help="权重绝对路径（.pth.tar / .pth）")
    p.add_argument("--data-root", required=True, help="DTB70 根目录（其下直接是 <seq>/img + groundtruth_rect.txt）")
    p.add_argument("--out", required=True, help="结果目录（<seq>.txt / <seq>_score.txt / <seq>_time.txt）")
    p.add_argument("--gpu-id", type=int, default=0, help="CUDA 设备号（内部转成 CUDA_VISIBLE_DEVICES）")
    p.add_argument("--threads", type=int, default=4, help="torch CPU 线程数")
    p.add_argument("--sequences", default=None, help="逗号分隔，只跑这些序列")
    p.add_argument("--force", action="store_true", help="忽略已有结果，重跑")
    p.add_argument("--work-dir", default=None,
                   help="运行期 cwd（上游会往 cwd / ../ 写 onnx 与 network.txt）；默认 <out>/../work")
    p.add_argument("--no-score", action="store_true", help="不抓 score（_score.txt 写 NaN）")
    p.add_argument("--allow-pretrained-download", action="store_true",
                   help="允许 timm 下载 ImageNet 预训练骨干（默认关闭：强制 pretrained=False，"
                        "因为随后会用 --ckpt 的完整权重 strict 覆盖，离线可跑）")
    return p.parse_args()


def read_rgb(path):
    im = cv2.imread(path)
    if im is None:
        raise FileNotFoundError(f"Failed to read frame image: {path}")
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def list_sequences(data_root):
    seqs = []
    for name in sorted(os.listdir(data_root)):
        d = os.path.join(data_root, name)
        if not os.path.isdir(d):
            continue
        img_dir = os.path.join(d, "img")
        gt = os.path.join(d, "groundtruth_rect.txt")
        if not os.path.isdir(img_dir) or not os.path.isfile(gt):
            continue
        frames = [f for f in os.listdir(img_dir) if f.endswith(".jpg")]
        frames.sort(key=lambda f: int(os.path.splitext(f)[0]))
        seqs.append((name, [os.path.join(img_dir, f) for f in frames], gt))
    return seqs


def load_gt(path):
    for d in (",", "\t", " "):
        try:
            return np.loadtxt(path, delimiter=d, dtype=np.float64, ndmin=2)
        except Exception:
            continue
    raise ValueError(f"could not parse GT file: {path}")


def main():
    args = parse_args()
    repo = os.path.abspath(args.repo)
    ckpt = os.path.abspath(args.ckpt)
    data_root = os.path.abspath(args.data_root)
    out_dir = os.path.abspath(args.out)
    work_dir = os.path.abspath(args.work_dir) if args.work_dir else os.path.join(os.path.dirname(out_dir), "work")
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)

    if not os.path.isdir(repo):
        raise SystemExit(f"repo not found: {repo}")
    if not os.path.isfile(ckpt):
        raise SystemExit(f"ckpt not found: {ckpt}")

    # CUDA 设备必须在 import torch 之前定好
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu_id)
    sys.path.insert(0, repo)
    os.chdir(work_dir)  # 上游会往 cwd / ../ 写 onnx、network.txt —— 落在 work_dir，不污染 repo

    import torch
    torch.set_num_threads(max(1, args.threads))

    # ---- 上游 __init__ 里的 ONNX 导出全部置为 no-op（不改 repo 文件） ----
    torch.onnx.export = lambda *a, **k: None

    aba_extra = {}
    if args.tracker == "aba":
        # ---- Aba-ViTrack：独立 repo（model/ + Tracker.py），无 lib/test 体系 ----
        from model.AbaViTrack import AbaViTrack
        from model.head import CenterPredictor
        from model.AbaViT import abavit_patch16_224
        from Tracker import Tracker as AbaTracker

        backbone = abavit_patch16_224()
        box_head = CenterPredictor(inplanes=backbone.embed_dim, channel=256, feat_sz=256 / 16, stride=16)
        net = AbaViTrack(backbone, box_head)
        sd = torch.load(ckpt, map_location="cpu")
        missing, unexpected = net.load_state_dict(sd, strict=False)
        aba_extra = {"load_missing": len(missing), "load_unexpected": len(unexpected)}
        print(f"[aba] load_state_dict strict=False：missing={len(missing)} unexpected={len(unexpected)}", flush=True)

        shared_last = {"sm": None}
        orig_fwd = net.forward

        def _aba_fwd(*a, **k):
            out = orig_fwd(*a, **k)
            try:
                shared_last["sm"] = out[1].detach()      # out = (coord, score_map, size_map, offset_map)
            except Exception:
                shared_last["sm"] = None
            return out

        net.forward = _aba_fwd

        class _AbaFactory:
            def __call__(self, _params, _dataset_name):
                t = AbaTracker(net)
                t._gimbal_last = shared_last
                return t

        tracker_cls = _AbaFactory()

        class _P:
            pass

        params = _P()
        params.checkpoint = ckpt
        params.debug = 0
        params.save_all_boxes = False
        params.search_factor = 4.0
        params.search_size = 256
        params.template_size = 128
        params.template_factor = 2.0
    else:
        if not args.param or args.param == "-":
            raise SystemExit("--param 必填（--tracker aba 除外）")

        # ---- env_settings 补丁：prj_dir / save_dir 指向本 repo（AVTrack 用它找 yaml） ----
        env_mod = importlib.import_module("lib.test.evaluation.environment")

        class _Settings:
            pass

        def _env_settings():
            s = _Settings()
            s.prj_dir = repo
            s.save_dir = os.path.join(repo, "output")
            s.network_path = os.path.join(repo, "output", "test", "networks")
            s.results_path = os.path.join(work_dir, "tracking_results")
            return s

        env_mod.env_settings = _env_settings

        param_mod = importlib.import_module(f"lib.test.parameter.{args.tracker}")
        if hasattr(param_mod, "env_settings"):
            param_mod.env_settings = _env_settings
        # ---- relative yaml 路径（ORTrack 的 prj_dir='.'）→ 绝对路径 ----
        orig_update = param_mod.update_config_from_file

        def _update(yaml_file, *a, **k):
            if not os.path.isabs(yaml_file):
                yaml_file = os.path.join(repo, yaml_file)
            if not os.path.isfile(yaml_file):
                raise SystemExit(f"yaml not found: {yaml_file}")
            return orig_update(yaml_file, *a, **k)

        param_mod.update_config_from_file = _update

        tracker_mod = importlib.import_module(f"lib.test.tracker.{args.tracker}")
        if hasattr(tracker_mod, "simplify_onnx"):
            tracker_mod.simplify_onnx = lambda *a, **k: None
        tracker_cls = tracker_mod.get_tracker_class()

        # ---- 强制 pretrained=False：上游 build_*() 把 pretrained=True 写死，
        #      离线机器上 eva02 等骨干会 URLError；随后 --ckpt 会 strict 覆盖全部权重，语义等价 ----
        if not args.allow_pretrained_download:
            patched = []
            for mod_name, mod in list(sys.modules.items()):
                if not mod_name.startswith(f"lib.models.{args.tracker}."):
                    continue
                f = getattr(mod, "build_model_with_cfg", None)
                if f is None or getattr(f, "_gimbal_no_pretrained", False):
                    continue

                def _wrap(*a, _f=f, **k):
                    if len(a) >= 3:
                        a = (a[0], a[1], False) + tuple(a[3:])
                    if "pretrained" in k:
                        k["pretrained"] = False
                    return _f(*a, **k)

                _wrap._gimbal_no_pretrained = True
                mod.build_model_with_cfg = _wrap
                patched.append(mod_name)
            print(f"[patch] build_model_with_cfg pretrained=False：{patched}", flush=True)

        params = param_mod.parameters(args.param)
        params.checkpoint = ckpt
        params.debug = 0
        params.save_all_boxes = False

    meta = {
        "repo": repo,
        "tracker": args.tracker,
        "param": args.param,
        "ckpt": ckpt,
        "ckpt_sha256": sha256_of(ckpt),
        "ckpt_bytes": os.path.getsize(ckpt),
        "data_root": data_root,
        "gpu_id": args.gpu_id,
        "threads": args.threads,
        "work_dir": work_dir,
        "search_factor": float(getattr(params, "search_factor", float("nan"))),
        "search_size": int(getattr(params, "search_size", -1)),
        "template_size": int(getattr(params, "template_size", -1)),
        "template_factor": float(getattr(params, "template_factor", float("nan"))),
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "pretrained_download": bool(args.allow_pretrained_download),
    }
    meta.update(aba_extra)
    print("[meta] " + json.dumps(meta, ensure_ascii=False), flush=True)

    wanted = set(args.sequences.split(",")) if args.sequences else None
    summary = dict(meta)
    summary["sequences"] = {}
    summary["failed"] = {}
    fail_path = os.path.join(out_dir, "failed.txt")

    total_frames = 0
    total_time = 0.0
    for seq_name, frames, gt_path in list_sequences(data_root):
        if wanted is not None and seq_name not in wanted:
            continue
        n_frames = len(frames)
        gt = load_gt(gt_path)
        if gt.shape[0] != n_frames:
            print(f"[warn] {seq_name}: GT 行 {gt.shape[0]} != 帧数 {n_frames}，跳过", flush=True)
            summary["failed"][seq_name] = f"gt_rows={gt.shape[0]} frames={n_frames}"
            continue

        out_txt = os.path.join(out_dir, f"{seq_name}.txt")
        if os.path.isfile(out_txt) and not args.force:
            try:
                arr = np.loadtxt(out_txt, delimiter="\t", dtype=np.float64, ndmin=2)
                if arr.shape[0] == n_frames:
                    print(f"[skip] {seq_name}: 已有 {n_frames} 行结果", flush=True)
                    summary["sequences"][seq_name] = {"frames": n_frames, "status": "skipped_existing"}
                    continue
            except Exception:
                pass

        ok = False
        last_err = None
        for attempt in (1, 2):  # 连续失败 2 次即停（铁律七）
            try:
                tracker = tracker_cls(params, "dtb70")
                last = getattr(tracker, "_gimbal_last", None)
                if last is None:
                    last = {"sm": None}
                    if not args.no_score:
                        orig_fwd = tracker.network.forward

                        def _fwd(*a, **k):
                            out = orig_fwd(*a, **k)
                            try:
                                sm = out["score_map"] if isinstance(out, dict) else out[1]
                                last["sm"] = sm.detach()
                            except Exception:
                                last["sm"] = None
                            return out

                        tracker.network.forward = _fwd

                image = read_rgb(frames[0])
                init_bbox = [float(v) for v in gt[0]]
                init_info = {"init_bbox": init_bbox}
                t0 = time.perf_counter()
                if args.tracker == "aba":
                    # Aba-ViTrack 的 initialize(image, init_bbox) 直接吃数组（内部 target_bb.tolist()）
                    tracker.initialize(image, np.asarray(init_bbox, dtype=np.float64))
                else:
                    tracker.initialize(image, init_info)
                t_init = time.perf_counter() - t0

                boxes = [list(map(float, init_bbox))]
                scores = [[float("nan"), float("nan"), float("nan")]]
                times = [t_init]

                for frame_path in frames[1:]:
                    image = read_rgb(frame_path)
                    t0 = time.perf_counter()
                    out = tracker.track(image)
                    times.append(time.perf_counter() - t0)
                    box = out["target_bbox"] if isinstance(out, dict) else out
                    boxes.append([float(v) for v in box])

                    best = norm = wpeak = float("nan")
                    sm = last["sm"]
                    if sm is not None:
                        try:
                            win = tracker.output_window
                            resp = (sm * win).flatten()
                            idx = int(torch.argmax(resp))
                            best = float(resp[idx])
                            norm = float(sm.flatten()[idx])
                            wpeak = float(win.flatten()[idx])
                        except Exception:
                            pass
                    scores.append([best, norm, wpeak])

                np.savetxt(out_txt, np.asarray(boxes, dtype=np.float64), delimiter="\t", fmt="%.2f")
                np.savetxt(os.path.join(out_dir, f"{seq_name}_score.txt"),
                           np.asarray(scores, dtype=np.float64), delimiter="\t", fmt="%.6f")
                np.savetxt(os.path.join(out_dir, f"{seq_name}_time.txt"),
                           np.asarray(times, dtype=np.float64), delimiter="\t", fmt="%.6f")

                ms = 1000.0 * float(np.mean(times[1:])) if len(times) > 1 else float("nan")
                fps = (len(times) - 1) / sum(times[1:]) if len(times) > 1 and sum(times[1:]) > 0 else 0.0
                total_frames += len(times) - 1
                total_time += sum(times[1:])
                summary["sequences"][seq_name] = {
                    "frames": n_frames,
                    "status": "ok",
                    "ms_per_frame": round(ms, 3),
                    "fps": round(fps, 2),
                    "init_ms": round(1000.0 * t_init, 3),
                }
                print(f"[ok]   {seq_name}: {n_frames} 帧 | {ms:.2f} ms/帧 | {fps:.1f} FPS", flush=True)
                ok = True
                break
            except Exception as exc:  # noqa: BLE001
                last_err = repr(exc)
                print(f"[warn] {seq_name}: 第 {attempt} 次失败 -> {last_err}", flush=True)
                import traceback
                print(traceback.format_exc(), flush=True)
                try:
                    del tracker
                except Exception:
                    pass
                torch.cuda.empty_cache()
        if not ok:
            summary["failed"][seq_name] = last_err
            with open(fail_path, "a", encoding="utf-8") as fh:
                fh.write(f"{seq_name}\t{last_err}\n")
            print(f"[FAIL] {seq_name}: 连续 2 次失败，已跳过", flush=True)

    with open(os.path.join(out_dir, "track_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    if total_time > 0:
        print(f"== 跟踪完成：{len(summary['sequences'])} 条序列（失败 {len(summary['failed'])}）"
              f" | 累计 {total_frames} 帧 | 平均 {1000.0 * total_time / max(total_frames, 1):.2f} ms/帧", flush=True)
    else:
        print(f"== 跟踪完成：{len(summary['sequences'])} 条序列（失败 {len(summary['failed'])}）", flush=True)


if __name__ == "__main__":
    main()
