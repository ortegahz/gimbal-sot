#!/usr/bin/env python3
"""把服务器上**已有**的 UAV123（AVTrack 副本）整理成 DTB70 布局的 **Blind 集**。

- 只建**符号链接**（帧）+ **拷贝 GT**（标注），不复制像素、不下载任何数据；
- sub-sequence 清单与帧范围取自上游 `ORTrack-2025SOTA/lib/test/evaluation/uav123dataset.py`
  的 `sequence_info_list`（123 条），帧范围 `[startFrame+initOmit, endFrame]`、GT 切片 `[initOmit:]`
  与上游完全一致；
- **缺帧 / 缺标注 / 帧与 GT 行数不一致 / 首帧 GT 为 NaN** 的 sub-sequence 一律**跳过并记录**，
  绝不含糊凑数；
- 产物：`<OUT>/<name>/img/%06d.jpg`（symlink）+ `<OUT>/<name>/groundtruth_rect.txt`
  + `<OUT>/manifest.json` + `<OUT>/README.md`（含分母对账）。

用法（服务器）：
  python3 prepare_uav123_blind.py /mnt/data/siping/gimbal_sot/data/uav123_blind
"""
import ast
import json
import os
import re
import sys

ORTRACK = "/mnt/data/siping/code/ORTrack-2025SOTA/lib/test/evaluation/uav123dataset.py"
SRC = "/mnt/data/siping/code/AVTrack-2024SOTA/data/VIS/UAV123"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/mnt/data/siping/gimbal_sot/data/uav123_blind"


def parse_entries(path):
    src = open(path, encoding="utf-8").read()
    ents = []
    for m in re.finditer(r"\{[^{}]*\}", src):
        t = m.group(0)
        if '"name"' in t and '"path"' in t:
            try:
                ents.append(ast.literal_eval(t))
            except Exception:
                pass
    return ents


def main():
    entries = parse_entries(ORTRACK)
    os.makedirs(OUT, exist_ok=True)
    manifest, skipped = [], []
    tot_frames = tot_gt = tot_nan = 0
    for e in entries:
        name = e["name"]
        path_seq = os.path.basename(e["path"])
        anno_name = os.path.basename(e["anno_path"])
        start, end = int(e["startFrame"]), int(e["endFrame"])
        init_omit = int(e.get("initOmit", 0))
        fdir = os.path.join(SRC, "images", path_seq, "img")
        anno = os.path.join(SRC, "other", "anno", "UAV123", anno_name)
        if not os.path.isdir(fdir):
            skipped.append({"name": name, "reason": "missing_frames_dir", "path_seq": path_seq})
            continue
        if not os.path.isfile(anno):
            skipped.append({"name": name, "reason": "missing_anno", "anno": anno_name})
            continue
        frame_ids = list(range(start + init_omit, end + 1))
        src_files = [os.path.join(fdir, f"{i:06d}.jpg") for i in frame_ids]
        miss = [p for p in src_files if not os.path.isfile(p)]
        if miss:
            skipped.append({"name": name, "reason": "missing_frame_files", "n_missing": len(miss),
                            "first_missing": miss[0]})
            continue
        gt_lines = [ln for ln in open(anno, encoding="utf-8", errors="ignore") if ln.strip()]
        gt_sel = gt_lines[init_omit:]
        if len(gt_sel) != len(frame_ids):
            skipped.append({"name": name, "reason": "gt_len_mismatch",
                            "frames": len(frame_ids), "gt_rows": len(gt_sel)})
            continue
        first = [float(x) for x in gt_sel[0].strip().split(",")[:4]]
        if any(v != v for v in first):
            skipped.append({"name": name, "reason": "first_gt_nan"})
            continue
        n_nan = 0
        for ln in gt_sel:
            vals = [float(x) for x in ln.strip().split(",")[:4]]
            if any(v != v for v in vals):
                n_nan += 1
        d = os.path.join(OUT, name, "img")
        os.makedirs(d, exist_ok=True)
        for i, p in zip(frame_ids, src_files):
            dst = os.path.join(d, f"{i:06d}.jpg")
            if not os.path.lexists(dst):
                os.symlink(p, dst)
        with open(os.path.join(OUT, name, "groundtruth_rect.txt"), "w", encoding="utf-8") as fh:
            fh.writelines(gt_sel)
        manifest.append({
            "name": name, "path_seq": path_seq, "start": start, "end": end, "init_omit": init_omit,
            "n_frames": len(frame_ids), "gt_rows": len(gt_sel), "gt_nan_frames": n_nan,
            "object_class": e.get("object_class", ""), "anno_src": anno, "frames_src": fdir,
        })
        tot_frames += len(frame_ids)
        tot_gt += len(gt_sel)
        tot_nan += n_nan

    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"source": SRC, "ortrack_list": ORTRACK, "n_total_in_list": len(entries),
                   "n_prepared": len(manifest), "n_skipped": len(skipped),
                   "total_frames": tot_frames, "total_gt_rows": tot_gt,
                   "total_gt_nan_frames": tot_nan,
                   "sequences": manifest, "skipped": skipped}, fh, ensure_ascii=False, indent=1)

    lines = [
        "# UAV123 Blind 集（机器生成，勿手改）",
        "",
        f"- 来源帧：`{SRC}/images/<path_seq>/img/%06d.jpg`（**符号链接**，未复制像素）",
        f"- 来源标注：`{SRC}/other/anno/UAV123/<name>.txt`（**拷贝**；含 NaN 行 = 目标不在画内）",
        f"- sub-sequence 清单与帧范围：上游 `{ORTRACK}` 的 `sequence_info_list`（共 {len(entries)} 条）",
        "",
        "## 分母对账",
        "",
        f"- 上游清单条数：**{len(entries)}**",
        f"- 实际准备：**{len(manifest)}** 条（帧 + 标注齐全、帧数与 GT 行数一致、首帧 GT 有效）",
        f"- 跳过：**{len(skipped)}** 条（原因见 `manifest.json` 的 `skipped`）",
        f"- 帧数合计：**{tot_frames}**；GT 行数合计：**{tot_gt}**；GT 为 NaN（目标不在画内）的帧：**{tot_nan}**",
        "",
        "🔴 **评测口径**：GT 为 NaN 的帧**必须从精度分母里剔除**（`harness_metrics.py --gt-nan-policy exclude`），",
        "否则 NaN 帧会被算成「跟丢」或「成功」，指标不可信。",
        "",
        "## 与 DTB70 布局的对应",
        "",
        "`<OUT>/<name>/img/%06d.jpg` + `<OUT>/<name>/groundtruth_rect.txt` ⇒ 可直接用",
        "`gimbal_harness_run.py --dataset dtb70 --data-root <OUT>` 与",
        "`harness_metrics.py --gt-root <OUT>`（同一套 runner / 指标 / 判定，不改口径）。",
        "",
    ]
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    print(f"[ok] prepared={len(manifest)} skipped={len(skipped)} frames={tot_frames} gt_rows={tot_gt} nan_frames={tot_nan}")
    reasons = {}
    for s in skipped:
        reasons[s["reason"]] = reasons.get(s["reason"], 0) + 1
    print(f"[skip reasons] {reasons}")
    print(f"[out] {OUT}")


if __name__ == "__main__":
    main()
