#!/usr/bin/env python3
"""路径 C 检测器 worker：**只做推理**的持久化子进程（JSON lines over stdin/stdout）。

为什么是子进程：ultralytics 不在 ``track`` env 里（只在 ``uav`` env），harness 主进程不能 import 它。
协议（每行一个 JSON）：
  启动后先输出  {"ready": true, ...}
  请求  {"image": "/tmp/xxx.jpg", "conf": 0.25, "max": 8, "classes": ["car", ...]}
  响应  {"ok": true, "boxes": [[x1, y1, x2, y2, conf, cls_name], ...]}   # 按 conf 降序、已截断
  退出  {"cmd": "quit"} 或 stdin EOF

🔴 stdout **只**给 JSON：第三方库的任何 print 都被重定向到 stderr，否则会污染协议。
"""
import argparse
import json
import os
import sys

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--imgsz", type=int, default=640)
    args = ap.parse_args()

    json_out = os.fdopen(os.dup(1), "w", buffering=1)   # 真正的 stdout 只写 JSON
    sys.stdout = sys.stderr                            # 其余一切输出走 stderr

    import cv2
    from ultralytics import YOLO

    model = YOLO(args.weights)
    names = model.names if isinstance(model.names, dict) else {i: n for i, n in enumerate(model.names)}
    warm = np.zeros((args.imgsz, args.imgsz, 3), dtype=np.uint8)
    model.predict(warm, conf=0.25, imgsz=args.imgsz, verbose=False, device=args.device)
    json_out.write(json.dumps({"ready": True, "device": args.device,
                              "n_classes": len(names)}) + "\n")
    json_out.flush()

    while True:
        line = sys.stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception as exc:                                    # noqa: BLE001
            json_out.write(json.dumps({"ok": False, "error": f"bad json: {exc}"}) + "\n")
            json_out.flush()
            continue
        if req.get("cmd") == "quit":
            break
        try:
            img = cv2.imread(req["image"])
            if img is None:
                raise RuntimeError(f"读不到图: {req['image']}")
            res = model.predict(img, conf=float(req.get("conf", 0.25)), imgsz=args.imgsz,
                                verbose=False, device=args.device)[0]
            boxes = []
            if res.boxes is not None and len(res.boxes):
                xyxy = res.boxes.xyxy.cpu().numpy()
                conf = res.boxes.conf.cpu().numpy()
                cls = res.boxes.cls.cpu().numpy().astype(int)
                keep = list(range(len(xyxy)))
                classes = req.get("classes") or []
                if classes:
                    keep = [i for i in keep if str(names.get(int(cls[i]), "")) in classes]
                keep.sort(key=lambda i: -float(conf[i]))
                keep = keep[: int(req.get("max", 8))]
                for i in keep:
                    boxes.append([float(xyxy[i][0]), float(xyxy[i][1]), float(xyxy[i][2]), float(xyxy[i][3]),
                                  float(conf[i]), str(names.get(int(cls[i]), ""))])
            json_out.write(json.dumps({"ok": True, "boxes": boxes}) + "\n")
            json_out.flush()
        except Exception as exc:                                    # noqa: BLE001
            json_out.write(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}) + "\n")
            json_out.flush()
    try:
        json_out.close()
    except Exception:                                               # noqa: BLE001
        pass


if __name__ == "__main__":
    main()
