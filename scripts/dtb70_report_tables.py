#!/usr/bin/env python3
"""汇总 DTB70 多算法评测产物 → Markdown 表（总表 / 逐序列 AUC / 最好最差 5 / 复算对账）。

只读本机回灌目录（默认 workspace/cache/gimbal-sot/dtb70*/），不联网、不改产物。

用法：
    python3 scripts/dtb70_report_tables.py > /tmp/dtb70_tables.md
    python3 scripts/dtb70_report_tables.py --cache-dir /path/to/cache/gimbal-sot --out /tmp/tables.md
"""
import argparse
import csv
import json
import os
import sys


CANONICAL_ORDER = [
    "TaCo-T", "TaCo-S", "TaCo-B",
    "AVTrack-deit_tiny", "AVTrack-deit_tiny_distilled",
    "AVTrack-vit_tiny", "AVTrack-vit_tiny_distilled",
    "AVTrack-eva02_tiny", "AVTrack-eva02_tiny_distilled",
    "ORTrack-deit_tiny", "ORTrack-deit_tiny_distilled",
    "AbaViTrack-aba",
]


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--cache-dir", default="/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot")
    p.add_argument("--out", default=None, help="写文件（默认 stdout）")
    return p.parse_args()


def dir_to_model(name):
    if name == "dtb70":
        return "TaCo-T"
    if name.startswith("dtb70_"):
        return name[len("dtb70_"):]
    return None


def ms_from_time_files(d, per_seq):
    """用 <seq>_time.txt（首行=初始化耗时，其余=逐帧跟踪耗时，秒）算全局 ms/帧。"""
    tot_t, tot_f = 0.0, 0
    for s in per_seq:
        p = os.path.join(d, "results", f"{s}_time.txt")
        if not os.path.isfile(p):
            continue
        vals = []
        try:
            with open(p, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    for tok in line.replace(",", " ").split():
                        try:
                            vals.append(float(tok))
                        except ValueError:
                            pass
        except OSError:
            continue
        if len(vals) <= 1:
            continue
        tot_t += sum(vals[1:])
        tot_f += len(vals) - 1
    return (1000.0 * tot_t / tot_f) if tot_f else None


def load_model(d):
    gj = os.path.join(d, "metrics_global.json")
    if not os.path.isfile(gj):
        return None
    g = json.load(open(gj, encoding="utf-8"))
    per_seq = {}
    csv_path = os.path.join(d, "metrics_per_sequence.csv")
    if os.path.isfile(csv_path):
        with open(csv_path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                per_seq[row["seq"]] = row
    # 全局 ms/帧：用 track_summary.json 的逐序列 ms 与跟踪帧数（n-1）加权
    ms_global = ms_from_time_files(d, per_seq)
    ts_path = os.path.join(d, "results", "track_summary.json")
    meta = {}
    if os.path.isfile(ts_path):
        ts = json.load(open(ts_path, encoding="utf-8"))
        meta = {k: v for k, v in ts.items() if k not in ("sequences", "failed")}
        tot_t = 0.0
        tot_f = 0
        for _, s in (ts.get("sequences") or {}).items():
            if s.get("status") != "ok":
                continue
            n = int(s.get("frames", 0))
            ms = s.get("ms_per_frame")
            if n > 1 and ms is not None:
                tot_t += float(ms) * (n - 1) / 1000.0
                tot_f += n - 1
        if ms_global is None and tot_f:
            ms_global = 1000.0 * tot_t / tot_f
    return {"global": g, "per_seq": per_seq, "ms_global": ms_global, "meta": meta, "dir": d}


def fmt_pct(v):
    return f"{v * 100:.2f}%" if v is not None else "-"


def main():
    args = parse_args()
    models = {}
    for name in sorted(os.listdir(args.cache_dir)):
        m = dir_to_model(name)
        if not m:
            continue
        d = os.path.join(args.cache_dir, name)
        if not os.path.isdir(d):
            continue
        data = load_model(d)
        if data:
            models[m] = data

    order = [m for m in CANONICAL_ORDER if m in models] + [m for m in sorted(models) if m not in CANONICAL_ORDER]
    out = []
    out.append("<!-- 由 scripts/dtb70_report_tables.py 生成；数字全部来自本机回灌产物 -->")
    out.append("")
    out.append("## 总表（70 序列 / 15 777 GT 帧；序列等权平均）")
    out.append("")
    out.append("| 模型 | AUC | P@20px | P_Norm | 跟丢帧 / 率 | 跳出搜索窗帧 | ms/帧（GPU FP32） | 序列数 |")
    out.append("|:--|--:|--:|--:|--:|--:|--:|--:|")
    for m in order:
        g = models[m]["global"]
        ms = models[m]["ms_global"]
        out.append(
            f"| {m} | {fmt_pct(g.get('auc'))} | {fmt_pct(g.get('precision'))} | {fmt_pct(g.get('p_norm'))} "
            f"| {g.get('total_lost_frames')} / {fmt_pct(g.get('lost_rate_frame_weighted'))} "
            f"| {g.get('total_escape_frames')} | {ms:.2f} |" if ms is not None else
            f"| {m} | {fmt_pct(g.get('auc'))} | {fmt_pct(g.get('precision'))} | {fmt_pct(g.get('p_norm'))} "
            f"| {g.get('total_lost_frames')} / {fmt_pct(g.get('lost_rate_frame_weighted'))} "
            f"| {g.get('total_escape_frames')} | - |"
        )
        # 补上序列数（上面的 f-string 条件写法不直观，单独追加）
        out[-1] = out[-1] + f" {g.get('num_sequences')} |"
    out.append("")

    # 逐序列 AUC 表
    seqs = sorted({s for m in order for s in models[m]["per_seq"]})
    out.append(f"## 逐序列 AUC（{len(seqs)} 序列 × {len(order)} 模型，单位 %）")
    out.append("")
    out.append("| 序列 | " + " | ".join(order) + " |")
    out.append("|:--|" + "--:|" * len(order))
    for s in seqs:
        cells = []
        for m in order:
            row = models[m]["per_seq"].get(s)
            cells.append(f"{float(row['auc']) * 100:.2f}" if row and row.get("auc") else "-")
        out.append(f"| {s} | " + " | ".join(cells) + " |")
    out.append("")

    # 每个模型最好 / 最差 5
    out.append("## 各模型最好 5 / 最差 5 序列（AUC）")
    out.append("")
    for m in order:
        rows = [(s, float(r["auc"])) for s, r in models[m]["per_seq"].items() if r.get("auc")]
        rows.sort(key=lambda x: x[1])
        worst = rows[:5]
        best = rows[-5:][::-1]
        out.append(f"**{m}**")
        out.append("")
        out.append("- 最差 5：" + "，".join(f"{s} {a * 100:.2f}" for s, a in worst))
        out.append("- 最好 5：" + "，".join(f"{s} {a * 100:.2f}" for s, a in best))
        out.append("")

    # 跨模型：每个序列谁最好
    out.append("## 逐序列最优模型统计（按 AUC）")
    out.append("")
    win = {m: 0 for m in order}
    for s in seqs:
        best_m, best_v = None, -1.0
        for m in order:
            row = models[m]["per_seq"].get(s)
            if row and row.get("auc"):
                v = float(row["auc"])
                if v > best_v:
                    best_m, best_v = m, v
        if best_m:
            win[best_m] += 1
    out.append("| 模型 | 拿到最优的序列数 |")
    out.append("|:--|--:|")
    for m in order:
        out.append(f"| {m} | {win[m]} |")
    out.append("")

    # 复算对账（若 crosscheck 日志存在）
    cc_dir = os.path.join(args.cache_dir, "crosscheck")
    if os.path.isdir(cc_dir):
        out.append("## 上游 metrics.py 独立复算对账")
        out.append("")
        out.append("| 产物目录 | 上游复算 AUC / P / P_Norm | 本工程 AUC / P / P_Norm | 结论 |")
        out.append("|:--|:--|:--|:--|")
        import re
        for fn in sorted(os.listdir(cc_dir)):
            if not fn.endswith("_upstream_metrics.log"):
                continue
            dname = fn[: -len("_upstream_metrics.log")]
            m = dir_to_model(dname)
            txt = open(os.path.join(cc_dir, fn), encoding="utf-8", errors="ignore").read()

            def grab(pat):
                mm = re.findall(pat, txt)
                return float(mm[-1]) if mm else None

            up = [grab(r"AUC\s*:\s*([0-9.]+)%"), grab(r"P\s*:\s*([0-9.]+)%"), grab(r"P_Norm\s*:\s*([0-9.]+)%")]
            ours = "-"
            verdict = "上游日志缺失"
            if m in models:
                g = models[m]["global"]
                ours = f"{g['auc'] * 100:.2f} / {g['precision'] * 100:.2f} / {g['p_norm'] * 100:.2f}"
                if all(v is not None for v in up):
                    ok = (abs(up[0] / 100 - g["auc"]) < 5e-4 and abs(up[1] / 100 - g["precision"]) < 5e-4
                          and abs(up[2] / 100 - g["p_norm"]) < 5e-4)
                    verdict = "一致" if ok else "不一致"
            up_s = " / ".join(f"{v:.2f}" for v in up) if all(v is not None for v in up) else "解析失败"
            out.append(f"| {dname} | {up_s} | {ours} | {verdict} |")
        out.append("")

    # 权重与配置元信息
    out.append("## 权重与配置元信息（来自各模型 results/track_summary.json）")
    out.append("")
    out.append("| 模型 | ckpt | sha256 | search_factor / size | template_factor / size | torch / cuda / GPU |")
    out.append("|:--|:--|:--|:--|:--|:--|")
    for m in order:
        meta = models[m]["meta"]
        ckpt = meta.get("ckpt") or meta.get("weights") or "-"
        sha = meta.get("ckpt_sha256") or "-"
        sf = meta.get("search_factor")
        ss = meta.get("search_size")
        tf = meta.get("template_factor")
        ts = meta.get("template_size")
        env = f"{meta.get('torch', '-')} / {meta.get('cuda', '-')} / {meta.get('gpu_name', '-')}"
        out.append(
            f"| {m} | `{ckpt}` | `{sha}` | {sf} / {ss} | {tf} / {ts} | {env} |"
        )
    out.append("")

    text = "\n".join(out) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"[ok] wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
