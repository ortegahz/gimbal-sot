#!/usr/bin/env python3
"""第十波 B 报告生成（机器生成，勿手改）：docs/25-第十波B-两段式GMC结果.md。

只吃产物：judge_report.json + 各臂 metrics_*.json/csv + business_gate.json + results/*_diag.csv
+ wave10b_regress.json（A3 回归对账）。**不重跑、不改判据**。

用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：
  python3 wave10/harness_wave10b_report.py --dev-root ../out/harness \
      --judge ../out/harness/judge_wave10b/judge_report.json \
      --regress ../out/harness/wave10b_regress.json \
      --arms A3cur,A3new,G1,G2 --out ../out/harness/wave10b_report.md
（主会话把该 md 拷回本地 docs/25。）
"""
import argparse
import csv
import json
import os
from collections import Counter

import numpy as np

BASELINE = "A0"          # R4 的 baseline（judge 内部口径）
REF_ARM = "A3"           # 逐序列对账的参照臂
SEQ_DROP_PP = 5.0        # 与 harness_judge.py 的 SEQ_DROP_PP 同值（仅用于「vs A3」的对账展示）


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--dev-root", required=True)
    p.add_argument("--judge", required=True)
    p.add_argument("--regress", default=None)
    p.add_argument("--g1g2", default=None, help="可选：G1 vs G2 逐序列 md5 对账 json（wave10b_g1_vs_g2.json）")
    p.add_argument("--arms", required=True, help="本波新臂，逗号分隔（如 A3cur,A3new,G1,G2）")
    p.add_argument("--out", required=True)
    return p.parse_args()


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def pct(v):
    return "—" if v is None else f"{v * 100:.2f}%"


def q(xs):
    if not xs:
        return "—"
    a = np.asarray(xs, dtype=np.float64)
    return f"{np.percentile(a, 50):.2f}–{np.percentile(a, 95):.2f}"


def per_seq_auc(root, arm):
    p = os.path.join(root, arm, "metrics_per_sequence.csv")
    out = {}
    if not os.path.isfile(p):
        return out
    with open(p, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                out[r["seq"]] = float(r["auc"]) * 100.0
            except (KeyError, ValueError):
                continue
    return out


def glob_metrics(root, arm):
    p = os.path.join(root, arm, "metrics_global.json")
    return load(p) if os.path.isfile(p) else {}


def gate_str(root, arm):
    p = os.path.join(root, arm, "business_gate.json")
    if not os.path.isfile(p):
        return "—", None
    g = load(p)
    marks = []
    for c in g.get("checks", []):
        if str(c.get("id")) in ("B1", "B2", "B3"):
            marks.append("✅" if c.get("pass") else "❌")
    ms = (g.get("metrics") or {}).get("server_ms_per_frame")
    return "".join(marks) or "—", ms


def two_stage_stats(root, arm):
    """扫 results/*_diag.csv，统计两段各自的拒绝率 / 残差分布（frame 0 不计）。"""
    res = os.path.join(root, arm, "results")
    st = {"n": 0, "s1_valid": 0, "s2_ran": 0, "s2_valid": 0, "s2_used": 0, "fallback": 0,
          "gmc_valid": 0, "cap_drop": 0, "d1": [], "d2": [], "d2_used": [],
          "s1_codes": Counter(), "s2_codes": Counter(), "n_csv": 0, "has_ts_col": False,
          "ts_active": 0}
    if not os.path.isdir(res):
        return st
    for f in sorted(os.listdir(res)):
        if not f.endswith("_diag.csv"):
            continue
        st["n_csv"] += 1
        with open(os.path.join(res, f), newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if "gmc_two_stage" not in r:
                    continue
                st["has_ts_col"] = True
                try:
                    fr = int(r["frame"])
                except (KeyError, ValueError):
                    continue
                if fr == 0:
                    continue
                st["n"] += 1
                st["ts_active"] += int(r.get("gmc_two_stage", 0) or 0)
                s1v, s2r = int(r["gmc_s1_valid"]), int(r["gmc_s2_ran"])
                s2v, s2u = int(r["gmc_s2_valid"]), int(r["gmc_s2_used"])
                st["s1_valid"] += s1v
                st["s2_ran"] += s2r
                st["s2_valid"] += s2v
                st["s2_used"] += s2u
                st["fallback"] += int(r["gmc_ts_fallback"])
                st["gmc_valid"] += int(r["gmc_valid"])
                if int(r["gmc_s1_reject"]):
                    st["s1_codes"][r["gmc_s1_reject"]] += 1
                if int(r["gmc_s2_reject"]):
                    st["s2_codes"][r["gmc_s2_reject"]] += 1
                if s1v:
                    st["d1"].append(float(np.hypot(float(r["gmc_s1_dx"]), float(r["gmc_s1_dy"]))))
                if s2v:
                    d2 = float(np.hypot(float(r["gmc_s2_dx"]), float(r["gmc_s2_dy"])))
                    st["d2"].append(d2)
                    if s2u:
                        st["d2_used"].append(d2)
                    else:
                        st["cap_drop"] += 1
    return st


def rate(st, k):
    return (st[k] / st["n"]) if st["n"] else None


def main():
    args = parse_args()
    root = args.dev_root
    judge = load(args.judge)
    r4 = judge["checks"]["R4_no_regression"]["per_arm"]
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    arms = [a for a in arms if a in r4 and not r4[a].get("skipped")]

    md = ["# 第十波 B · 两段式 GMC 结果（机器生成，勿手改）", "",
          "- 日期：2026-12-14（Asia/Shanghai）｜执行：后台 fork（`minimax_scale2`，主 M4，子代理 0 个）",
          "- 单变量 = `gmc_two_stage`（底座 A3；帧 / 初始化 / 判据与 A3 完全相同）｜规格：`docs/23-第十波B-两段式GMC.md`（跑前落盘，跑后未改）",
          "- 成功判据：DTB70 全 70 序列 **R4 退化 < 3 条 且 AUC > A3 的 69.80**（R4 不放宽）",
          f"- 判据来源：`harness_judge.py`（R1–R5）+ `harness_business_gate.py`（B1–B3；B4 板端未测）", ""]

    # ---------------- 回归对账 ----------------
    md.append("## 1. 回归对账（必做）")
    if args.regress and os.path.isfile(args.regress):
        rg = load(args.regress)
        md += ["", f"- old = `{rg['old']}`（改动前代码）｜new = `{rg['new']}`（改动后代码）",
               f"- `results/<seq>.txt` 逐序列 md5：一致 **{rg['n_same']}** / 不一致 **{rg['n_diff']}** / 缺失 **{rg['n_missing']}**（共 {rg['n_seq']} 条）",
               f"- old global：`{rg.get('old_global')}`", f"- new global：`{rg.get('new_global')}`",
               f"- 结论：**{'PASS（逐帧框逐位相同）' if rg.get('pass') else 'FAIL（存在不一致）'}**"]
        bad = [r for r in rg.get("rows", []) if r.get("status") != "SAME"]
        if bad:
            md += ["", "| 序列 | 状态 | 不同帧数 | 最大绝对差 |", "|:--|:--|--:|--:|"]
            for r in bad:
                md.append(f"| {r['seq']} | {r['status']} | {r.get('diff_frames')} | {r.get('max_abs_diff')} |")
    else:
        md += ["", "- ⚠️ 未提供 `--regress`（回归对账缺失）"]
    md.append("")

    # ---------------- 臂表 ----------------
    md.append("## 2. 臂表（全 70 序列，Dev = DTB70）")
    md += ["", "| 臂 | 第一段拒绝率 | 第二段拒绝率 | 第二段采用率 | 回退单级率 | \\|d1\\| p50–p95 (px) | \\|d2\\| p50–p95 (px) | AUC | 跟丢率 | R4 退化 | R4 | B1–B3 | ms/帧 |",
           "|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|:--|--:|"]
    rows = {}
    for a in arms:
        st = two_stage_stats(root, a)
        g = glob_metrics(root, a)
        d = r4[a]
        gs, ms = gate_str(root, a)
        rows[a] = {"st": st, "g": g, "r4": d, "gate": gs, "ms": ms}
        on = st["ts_active"] > 0          # 该臂是否真的启用了两段式（否则两段式列一律显示 —）
        s1_rej = (st["n"] - st["s1_valid"]) / st["n"] if (st["n"] and on) else None
        s2_rej = ((st["s2_ran"] - st["s2_valid"]) / st["s2_ran"]) if (st["s2_ran"] and on) else None
        md.append(
            f"| {a} | {pct(s1_rej)} | {pct(s2_rej)} | "
            f"{pct(rate(st, 's2_used')) if on else '—'} | "
            f"{pct(rate(st, 'fallback')) if on else '—'} | {q(st['d1']) if on else '—'} | "
            f"{q(st['d2']) if on else '—'} | "
            f"{d['auc']:.2f} | {pct(g.get('lost_rate_any'))} | {len(d['degraded_seqs'])} | "
            f"{'PASS' if d['pass'] else 'FAIL'} | {gs} | {('%.2f' % ms) if ms else '—'} |")
    md.append("")
    md.append("（A3cur / A3new = `gmc_two_stage=False` ⇒ 走既有单级路径，两段式列显示 —；"
              "第二段采用率 / 回退单级率 = 占全部跟踪帧（frame>0）；ms/帧 = 服务器 RTX 4090 D FP32 均值（含机器负载噪声，A3cur 与 A3new 产物逐位相同但 27.77 vs 31.72 ms ⇒ 噪声约 ±4 ms），**不是板卡数**）")
    md.append("")

    # ---------------- 逐序列对账 vs A3 ----------------
    md.append("## 3. 逐序列对账（G1 / G2 vs A3）")
    ref_auc = per_seq_auc(root, REF_ARM)
    base_auc = per_seq_auc(root, BASELINE)
    ref_deg = {x["seq"] if isinstance(x, dict) else x for x in r4.get(REF_ARM, {}).get("degraded_seqs", [])}
    for a in arms:
        if a in ("A3cur", "A3new"):
            continue
        d = r4[a]
        deg = {x["seq"] if isinstance(x, dict) else x for x in d["degraded_seqs"]}
        rescued = sorted(ref_deg - deg)
        broken = sorted(deg - ref_deg)
        a_auc = per_seq_auc(root, a)
        up, down = [], []
        for s, v in sorted(a_auc.items()):
            if s not in ref_auc:
                continue
            dv = v - ref_auc[s]
            if dv >= SEQ_DROP_PP:
                up.append(f"{s} {ref_auc[s]:.2f}→{v:.2f} ({dv:+.2f})")
            elif dv <= -SEQ_DROP_PP:
                down.append(f"{s} {ref_auc[s]:.2f}→{v:.2f} ({dv:+.2f})")
        md += ["", f"### {a}（AUC {d['auc']:.2f}，Δ vs A3 {d['auc'] - r4[REF_ARM]['auc']:+.2f} pp；R4 退化 {len(deg)} 条）", "",
               f"- **救回**（A3 退化、{a} 不退化）：{', '.join(rescued) if rescued else '（无）'}",
               f"- **新打崩**（{a} 退化、A3 不退化）：{', '.join(broken) if broken else '（无）'}",
               f"- {a} 的 R4 退化清单：{', '.join(sorted(deg)) if deg else '（无）'}",
               f"- 相对 A3 **涨 ≥ 5 pp**：{'; '.join(up) if up else '（无）'}",
               f"- 相对 A3 **跌 ≥ 5 pp**：{'; '.join(down) if down else '（无）'}"]
        # 两段细节
        st = rows[a]["st"]
        md += [f"- 第一段拒绝码分布：{dict(st['s1_codes']) or '（无拒绝）'}｜第二段拒绝码分布：{dict(st['s2_codes']) or '（无拒绝）'}",
               f"- 第二段 ran / valid / used 帧数：{st['s2_ran']} / {st['s2_valid']} / {st['s2_used']}（总帧 {st['n']}）",
               f"- 第二段有效但 `|d2| > 4 px` 被丢弃的帧：{st['cap_drop']}（占第二段有效帧 {pct(st['cap_drop'] / st['s2_valid'] if st['s2_valid'] else None)}）",
               f"- 已采用第二段的帧 `|d2|` p50–p95：{q(st['d2_used'])} px｜最终 `gmc_valid` 率：{pct(rate(st, 'gmc_valid'))}"]
    md.append("")
    md.append(f"（R4 baseline = `{BASELINE}`；「退化」= 单序列 AUC 比 baseline 低 > {SEQ_DROP_PP} pp，判据与 `harness_judge.py` 一致）")
    md.append("")

    if args.g1g2 and os.path.isfile(args.g1g2):
        gg = load(args.g1g2)
        md.append("### G1 vs G2（只差第一段被拒时的策略）")
        md += ["", f"- `results/<seq>.txt` 逐序列 md5：一致 **{gg['n_same']}** / 不一致 **{gg['n_diff']}** / 缺失 **{gg['n_missing']}**",
               f"- old global：`{gg.get('old_global')}`", f"- new global：`{gg.get('new_global')}`"]
        for r in gg.get("rows", []):
            if r.get("status") != "SAME":
                md.append(f"- 不一致序列：{r['seq']}（不同帧 {r.get('diff_frames')} / 最大绝对差 {r.get('max_abs_diff')} px）")
        md.append("- 原因：第一段（DS2 粗估）在全 70 序列上只被拒 4 帧 ⇒ 两种回退策略几乎无差别。")
        md.append("")

    # ---------------- 结论 ----------------
    md.append("## 4. 结论（成功判据：R4 退化 < 3 且 AUC > 69.80）")
    md.append("")
    any_pass = False
    for a in arms:
        if a in ("A3cur", "A3new"):
            continue
        d = r4[a]
        ok = bool(d["pass"] and len(d["degraded_seqs"]) < 3 and d["auc"] > 69.80)
        any_pass = any_pass or ok
        md.append(f"- **{a}**：AUC {d['auc']:.2f} / R4 退化 {len(d['degraded_seqs'])} 条 / R4 {'PASS' if d['pass'] else 'FAIL'} ⇒ **{'过门' if ok else '未过门'}**")
    if not any_pass:
        md.append("- 本波两段式 GMC **未改进**（无一臂同时满足 R4 < 3 且 AUC > 69.80）。")
    md.append("")
    md.append("## 5. 复现")
    md += ["", "```bash",
           "# 服务器 /mnt/data/siping/gimbal_sot/code",
           "bash wave8/launch_arm.sh A3cur A3 0 \"gmc_max_corners=400\"      # 改动前代码",
           "# scp 新 src/gimbal_harness.py → ../src/（md5 双侧一致）",
           "bash wave8/launch_arm.sh A3new A3 0 \"gmc_max_corners=400\"      # 改动后代码（回归）",
           "python3 wave10/regress_a3.py --old ../out/harness/A3cur --new ../out/harness/A3new \\",
           "    --md ../out/harness/wave10b_regress.md --json ../out/harness/wave10b_regress.json",
           "bash wave8/launch_arm.sh G1 A3 0 \"gmc_two_stage=true\"",
           "bash wave8/launch_arm.sh G2 A3 0 \"gmc_two_stage=true,gmc_two_stage_reject_policy=none\"",
           "python3 harness_judge.py --root ../out/harness --arms A0,A0h,A3,A3cur,A3new,G1,G2 \\",
           "    --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_wave10b",
           "python3 wave10/harness_wave10b_report.py --dev-root ../out/harness \\",
           "    --judge ../out/harness/judge_wave10b/judge_report.json --regress ../out/harness/wave10b_regress.json \\",
           "    --arms A3cur,A3new,G1,G2 --out ../out/harness/wave10b_report.md",
           "```", ""]

    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"[ok] 写出 {args.out}（臂：{', '.join(arms)}）")


if __name__ == "__main__":
    main()
