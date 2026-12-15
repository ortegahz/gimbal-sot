#!/usr/bin/env python3
"""吊舱 harness runner：在 DTB70（有 GT）或吊舱片段（无 GT）上跑「上游 tracker + 可选 harness 臂」。

臂定义与门限见 ``docs/07-吊舱harness规格与判据.md``；harness 实现在 ``src/gimbal_harness.py``。
**不改上游 repo**（只 import + 运行期补丁：pretrained=False / ONNX 导出 no-op / relative yaml 绝对化）。

产物（每个序列）：
  results/<seq>.txt        每帧 1 行 4 字段（x,y,w,h，tab）—— **coverage-preserving**：
                           TRACK 态 = 解码框；HOLD/REDETECT 态 = 惯性外推（coast）框
  results/<seq>_out.txt    每帧 1 行 0/1 —— 该臂**是否对外输出框**（A5 为 0）
  results/<seq>_score.txt  3 列：best_score / norm_score / window_at_peak（**判据只用 norm_score**）
  results/<seq>_time.txt   每帧耗时（秒；首行 = initialize）
  results/<seq>_diag.csv   逐帧全量诊断（状态 / factor / GMC / p1 / p2 / uniqueness / 冻结 / 触边 / 重捕 …）
  results/track_summary.json  臂、配置、权重 sha256、逐序列统计

示例（服务器）：
    python gimbal_harness_run.py --arm A3 --dataset dtb70 \
        --data-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \
        --repo /mnt/data/siping/code/ORTrack-2025SOTA --tracker ortrack \
        --param deit_tiny_patch16_224 \
        --ckpt /mnt/data/siping/code/ORTrack-2025SOTA/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar \
        --out /mnt/data/siping/gimbal_sot/out/harness/A3 --gpu-id 0

    python gimbal_harness_run.py --arm A3 --clip /mnt/data/siping/gimbal_sot/video/VIDEO00013_n0_180.mp4 \
        --init-bbox 165,590,40,90 --tag v13_rider --out /mnt/data/siping/gimbal_sot/out/harness/A3 --gpu-id 0
"""
import argparse
import csv
import hashlib
import importlib
import json
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from gimbal_harness import ARMS, GimbalTrackerWrapper, make_config  # noqa: E402


def parse_args():
    p = argparse.ArgumentParser(description="Run upstream tracker with optional gimbal harness arm.")
    p.add_argument("--arm", required=True, choices=sorted(ARMS.keys()) + ["CUSTOM"])
    p.add_argument("--override", default=None,
                   help="逗号分隔 key=value，覆盖 HarnessConfig（用于门限扫描；CUSTOM 臂必须给）")
    p.add_argument("--repo", required=True)
    p.add_argument("--tracker", required=True, help="ortrack / avtrack")
    p.add_argument("--param", required=True)
    p.add_argument("--ckpt", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--work-dir", default=None)
    p.add_argument("--gpu-id", type=int, default=0)
    p.add_argument("--threads", type=int, default=4)
    # 数据
    p.add_argument("--dataset", default=None, choices=[None, "dtb70"])
    p.add_argument("--data-root", default=None)
    p.add_argument("--sequences", default=None)
    p.add_argument("--clip", default=None, help="吊舱片段 mp4（无 GT）")
    p.add_argument("--init-bbox", default=None, help="x,y,w,h")
    p.add_argument("--tag", default=None)
    p.add_argument("--max-frames", type=int, default=0, help="0 = 全部")
    p.add_argument("--force", action="store_true")
    return p.parse_args()


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_rgb(path):
    im = cv2.imread(path)
    if im is None:
        raise FileNotFoundError(path)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


def list_dtb70(data_root):
    seqs = []
    for name in sorted(os.listdir(data_root)):
        d = os.path.join(data_root, name)
        img_dir, gt = os.path.join(d, "img"), os.path.join(d, "groundtruth_rect.txt")
        if not (os.path.isdir(img_dir) and os.path.isfile(gt)):
            continue
        frames = sorted((f for f in os.listdir(img_dir) if f.endswith(".jpg")),
                        key=lambda f: int(os.path.splitext(f)[0]))
        seqs.append((name, [os.path.join(img_dir, f) for f in frames], gt))
    return seqs


def load_gt(path):
    for d in (",", "\t", " "):
        try:
            return np.loadtxt(path, delimiter=d, dtype=np.float64, ndmin=2)
        except Exception:
            continue
    raise ValueError(f"could not parse GT: {path}")


def build_tracker(args, work_dir):
    """与 scripts/dtb70_track_repo.py 相同的上游接入与运行期补丁（不改上游文件）。"""
    repo = os.path.abspath(args.repo)
    ckpt = os.path.abspath(args.ckpt)
    sys.path.insert(0, repo)
    os.chdir(work_dir)

    import torch
    torch.set_num_threads(max(1, args.threads))
    torch.onnx.export = lambda *a, **k: None            # 上游 __init__ 里的 ONNX 导出置 no-op

    env_mod = importlib.import_module("lib.test.evaluation.environment")

    class _S:
        pass

    def _env():
        s = _S()
        s.prj_dir = repo
        s.save_dir = os.path.join(repo, "output")
        s.network_path = os.path.join(repo, "output", "test", "networks")
        s.results_path = os.path.join(work_dir, "tracking_results")
        return s

    env_mod.env_settings = _env

    param_mod = importlib.import_module(f"lib.test.parameter.{args.tracker}")
    if hasattr(param_mod, "env_settings"):
        param_mod.env_settings = _env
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

    # 强制 pretrained=False（上游写死 True；离线会 URLError；随后 ckpt strict 覆盖全部权重）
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

    params = param_mod.parameters(args.param)
    params.checkpoint = ckpt
    params.debug = 0
    params.save_all_boxes = False
    return tracker_cls, params, patched, torch


def run_sequence(name, frames, gt, tracker_cls, params, cfg, out_dir, meta_extra, force=False):
    n = len(frames)
    out_txt = os.path.join(out_dir, f"{name}.txt")
    meta_path = os.path.join(out_dir, f"{name}.meta.json")
    cfg_hash = hashlib.sha256(json.dumps(cfg.to_dict(), sort_keys=True).encode()).hexdigest()[:16]
    if os.path.isfile(out_txt) and os.path.isfile(meta_path) and not force:
        try:
            m = json.load(open(meta_path, encoding="utf-8"))
            arr = np.loadtxt(out_txt, delimiter="\t", dtype=np.float64, ndmin=2)
            if m.get("cfg_hash") == cfg_hash and arr.shape[0] == n:
                print(f"[skip] {name}: 已有 {n} 行且 cfg 一致", flush=True)
                return m.get("summary", {"frames": n, "status": "skipped_existing"})
        except Exception:
            pass

    tracker = tracker_cls(params, "dtb70")
    wrapper = GimbalTrackerWrapper(tracker, cfg)

    image = read_rgb(frames[0])
    init_bbox = [float(v) for v in (gt[0] if gt is not None else meta_extra["init_bbox"])]
    t0 = time.perf_counter()
    wrapper.initialize(image, init_bbox)
    t_init = time.perf_counter() - t0

    boxes = [list(init_bbox)]
    outs = [1]
    scores = [[float("nan"), float("nan"), float("nan")]]
    times = [t_init]
    diags = [{
        "frame": 0, "state": "TRACK", "output": 1, "factor": float(cfg.track_factor),
        "gmc_valid": 0, "gmc_inliers": 0, "gmc_dx": 0.0, "gmc_dy": 0.0, "alpha": 1.0, "zoom_event": 0,
        "norm_score": float("nan"), "best_score": float("nan"), "window_at_peak": float("nan"),
        "prob_max": float("nan"), "p1": float("nan"), "p2": float("nan"), "uniqueness": float("nan"),
        "ambiguous": 0, "size_frozen": 0, "scale_clipped_w": 0, "scale_clipped_h": 0,
        "edge": 0, "recaptured": 0, "template_rebuilt": 0,
        "kf_cx": float("nan"), "kf_cy": float("nan"),
        "crop_cx": init_bbox[0] + init_bbox[2] / 2.0, "crop_cy": init_bbox[1] + init_bbox[3] / 2.0,
        "crop_sz": float("nan"),
        "dist_to_pred": float("nan"), "dist_ok": 1,
        "scales_tried": 1,
        "global_search": 0, "grid_tiles": 0, "is_global_candidate": 0,
    }]

    for fp in frames[1:]:
        image = read_rgb(fp)
        t0 = time.perf_counter()
        res = wrapper.track(image)
        times.append(time.perf_counter() - t0)
        d = res["diag"]
        diags.append(d)
        outs.append(int(res["output"]))
        boxes.append([float(v) for v in res["coast_box"]])
        scores.append([float(d["best_score"]), float(d["norm_score"]), float(d["window_at_peak"])])

    np.savetxt(out_txt, np.asarray(boxes, dtype=np.float64), delimiter="\t", fmt="%.2f")
    np.savetxt(os.path.join(out_dir, f"{name}_out.txt"), np.asarray(outs, dtype=np.int64), fmt="%d")
    np.savetxt(os.path.join(out_dir, f"{name}_score.txt"),
               np.asarray(scores, dtype=np.float64), delimiter="\t", fmt="%.6f")
    np.savetxt(os.path.join(out_dir, f"{name}_time.txt"),
               np.asarray(times, dtype=np.float64), delimiter="\t", fmt="%.6f")

    # 🔴 diag 列必须取**全帧并集**：wrapper 后续新增的列（如 state_used / det_*）
    #    不会出现在本地构造的第 0 帧 dict 里，用 diags[0].keys() 当 fieldnames 会
    #    直接抛 "dict contains fields not in fieldnames" ⇒ 整条序列判 FAIL。
    keys = []
    for d in diags:
        for k in d.keys():
            if k not in keys:
                keys.append(k)
    # 缺失键按「首个有该键的帧」的值类型补默认，避免下游 float()/int() 解析空串
    defaults = {}
    for k in keys:
        for d in diags:
            if k in d:
                v = d[k]
                if isinstance(v, bool):
                    defaults[k] = False
                elif isinstance(v, int):
                    defaults[k] = 0
                elif isinstance(v, float):
                    defaults[k] = float("nan")
                else:
                    defaults[k] = ""
                break
        else:
            defaults[k] = ""
    for d in diags:
        for k in keys:
            if k not in d:
                d[k] = defaults[k]
    with open(os.path.join(out_dir, f"{name}_diag.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for d in diags:
            w.writerow(d)

    ms = 1000.0 * float(np.mean(times[1:])) if len(times) > 1 else float("nan")
    n_out = int(np.sum(outs))
    summary = {
        "frames": n, "status": "ok", "ms_per_frame": round(ms, 3),
        "coverage": round(n_out / max(n, 1), 4),
        "hold_frames": int(sum(1 for d in diags if d["state"] == "HOLD")),
        "redetect_frames": int(sum(1 for d in diags if d["state"] == "REDETECT")),
        "recaptures": int(sum(int(d["recaptured"]) for d in diags)),
        "template_rebuilds": int(sum(int(d["template_rebuilt"]) for d in diags)),
        "gmc_fail_frames": int(sum(1 for d in diags if int(d["gmc_valid"]) == 0 and d["frame"] > 0)),
        "size_frozen_frames": int(sum(int(d["size_frozen"]) for d in diags)),
        "ambiguous_frames": int(sum(int(d["ambiguous"]) for d in diags)),
        "zoom_events": int(sum(int(d.get("zoom_event", 0)) for d in diags)),
    }
    json.dump({"cfg_hash": cfg_hash, "summary": summary}, open(meta_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"[ok]   {name}: {n} 帧 | {ms:.2f} ms/帧 | 覆盖率 {summary['coverage']:.3f} | "
          f"HOLD {summary['hold_frames']} / REDETECT {summary['redetect_frames']} / 重捕 {summary['recaptures']}",
          flush=True)
    return summary


def main():
    args = parse_args()
    overrides = {}
    if args.override:
        for kv in args.override.split(","):
            k, v = kv.split("=", 1)
            if v.lower() in ("true", "false"):
                overrides[k] = v.lower() == "true"
            else:
                try:
                    overrides[k] = int(v)
                except ValueError:
                    try:
                        overrides[k] = float(v)
                    except ValueError:
                        overrides[k] = v
    if args.arm == "CUSTOM":
        cfg = make_config("A0h", overrides)
        arm_name = "CUSTOM"
    else:
        cfg = make_config(args.arm, overrides)
        arm_name = args.arm

    out_dir = os.path.abspath(args.out)
    res_dir = os.path.join(out_dir, "results")
    work_dir = os.path.abspath(args.work_dir) if args.work_dir else os.path.join(out_dir, "work")
    os.makedirs(res_dir, exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu_id)
    tracker_cls, params, patched, torch = build_tracker(args, work_dir)

    meta = {
        "arm": arm_name, "config": cfg.to_dict(), "repo": os.path.abspath(args.repo),
        "tracker": args.tracker, "param": args.param, "ckpt": os.path.abspath(args.ckpt),
        "ckpt_sha256": sha256_of(os.path.abspath(args.ckpt)),
        "gpu_id": args.gpu_id, "threads": args.threads,
        "search_factor_upstream": float(getattr(params, "search_factor", float("nan"))),
        "search_size": int(getattr(params, "search_size", -1)),
        "template_size": int(getattr(params, "template_size", -1)),
        "torch": torch.__version__, "cuda": torch.version.cuda,
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "pretrained_patch_modules": patched,
        "sequences": {}, "failed": {},
    }
    print("[meta] " + json.dumps({k: v for k, v in meta.items() if k != "config"}, ensure_ascii=False), flush=True)

    if args.dataset == "dtb70":
        if not args.data_root:
            raise SystemExit("--dataset dtb70 需要 --data-root")
        wanted = set(args.sequences.split(",")) if args.sequences else None
        for name, frames, gt_path in list_dtb70(args.data_root):
            if wanted is not None and name not in wanted:
                continue
            if args.max_frames and len(frames) > args.max_frames:
                frames = frames[:args.max_frames]
            gt = load_gt(gt_path)[:len(frames)]
            try:
                meta["sequences"][name] = run_sequence(name, frames, gt, tracker_cls, params, cfg,
                                                       res_dir, {}, args.force)
            except Exception as exc:  # noqa: BLE001
                import traceback
                print(f"[FAIL] {name}: {exc!r}", flush=True)
                print(traceback.format_exc(), flush=True)
                meta["failed"][name] = repr(exc)
    else:
        if not (args.clip and args.init_bbox and args.tag):
            raise SystemExit("片段模式需要 --clip / --init-bbox / --tag")
        cap = cv2.VideoCapture(args.clip)
        frames = []
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            frames.append(fr)
        cap.release()
        if args.max_frames:
            frames = frames[:args.max_frames]
        tmp_dir = os.path.join(work_dir, f"frames_{args.tag}")
        os.makedirs(tmp_dir, exist_ok=True)
        paths = []
        for i, fr in enumerate(frames):
            p = os.path.join(tmp_dir, f"{i:05d}.jpg")
            if not os.path.isfile(p):
                cv2.imwrite(p, fr, [cv2.IMWRITE_JPEG_QUALITY, 95])
            paths.append(p)
        bbox = [float(v) for v in args.init_bbox.split(",")]
        meta["clip"] = {"path": os.path.abspath(args.clip), "frames": len(paths), "init_bbox": bbox}
        try:
            meta["sequences"][args.tag] = run_sequence(args.tag, paths, None, tracker_cls, params, cfg,
                                                        res_dir, {"init_bbox": bbox}, args.force)
        except Exception as exc:  # noqa: BLE001
            import traceback
            print(f"[FAIL] {args.tag}: {exc!r}", flush=True)
            print(traceback.format_exc(), flush=True)
            meta["failed"][args.tag] = repr(exc)

    with open(os.path.join(res_dir, "track_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    print(f"== 完成：{len(meta['sequences'])} 条（失败 {len(meta['failed'])}）", flush=True)


if __name__ == "__main__":
    main()
