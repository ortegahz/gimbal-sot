#!/usr/bin/env python3
"""第十一波报告生成（**机器生成，勿手改**）：docs/27-第十一波-TTA结果.md。

只吃产物：judge_report.json + 各臂 metrics_global.json / metrics_per_sequence.csv /
business_gate.json / results/*_diag.csv + wave11_regress.json（A3 回归对账）。
**不重跑、不改判据、不改臂。**

用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：
  python3 wave11/harness_wave11_report.py --dev-root ../out/harness \
      --judge ../out/harness/judge_wave11/judge_report.json \
      --regress ../out/harness/wave11_regress.json \
      --arms T3,T1,T2,T4,A0t --ref A3 --a0 A0 --out ../out/harness/wave11_report.md
（主会话把该 md 拷回本地 docs/27。）
"""
import argparse
import csv
import json
import os
from collections import Counter

import numpy as np

CRIT_AUC = 70.10          # A3 69.80 + 0.30（docs/26 §5，**不改**）
CRIT_MAX_DEGRADED = 5     # R4 退化条数 ≤ 5（不比 A3 差）
SEQ_DELTA_PP = 5.0        # 「救回 / 打崩」的口径：单序列 AUC 相对 A3 ±5 pp


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--dev-root", required=True)
    p.add_argument("--judge", required=True)
    p.add_argument("--regress", default=None)
    p.add_argument("--arms", required=True)
    p.add_argument("--ref", default="A3")
    p.add_argument("--a0", default="A0")
    p.add_argument("--blind-root", default=None, help="可选：out/harness_blind（只报泛化）")
    p.add_argument("--blind-arms", default="")
    p.add_argument("--out", required=True)
    return p.parse_args()


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def fmt(v, nd=2):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "—"
    return f"{v:.{nd}f}"


def glob_metrics(root, arm):
    p = os.path.join(root, arm, "metrics_global.json")
    return load(p) if os.path.isfile(p) else {}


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


def gate(root, arm):
    p = os.path.join(root, arm, "business_gate.json")
    if not os.path.isfile(p):
        return {}, "—"
    g = load(p)
    marks = []
    for c in g.get("checks", []):
        if str(c.get("id")) in ("B1", "B2", "B3"):
            marks.append("✅" if c.get("pass") else "❌")
    return g, "".join(marks) or "—"


def tta_stats(root, arm):
    """扫 results/*_diag.csv：两路分数相关性 / 分布 / T1 来源帧 / 融合前后峰值。"""
    res = os.path.join(root, arm, "results")
    st = {"n": 0, "n_csv": 0, "s0": [], "s1": [], "sf": [], "pk0": [], "pkf": [],
          "p01": [], "p0f": [],          # 成对样本（两路都有限）⇒ 相关性
          "paths": Counter(), "z2_frames": {}, "z2_scores": {}, "z2_sets": 0,
          "z2_seqs": 0, "n_seq": 0, "has_cols": False, "state": Counter()}
    if not os.path.isdir(res):
        return st
    for f in sorted(os.listdir(res)):
        if not f.endswith("_diag.csv"):
            continue
        st["n_csv"] += 1
        seq = f[: -len("_diag.csv")]
        st["n_seq"] += 1
        last_z2f, last_z2s = -1, float("nan")
        with open(os.path.join(res, f), newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if "tta_s0" not in r:
                    continue
                st["has_cols"] = True
                try:
                    fr = int(r["frame"])
                except (KeyError, ValueError):
                    continue
                if fr == 0:
                    continue
                st["n"] += 1
                st["state"][r.get("state", "?")] += 1
                st["paths"][r.get("tta_paths", "?")] += 1
                vals = {}
                for key, dst in (("tta_s0", "s0"), ("tta_s1", "s1"), ("tta_sf", "sf"),
                                 ("tta_peak_s0", "pk0"), ("tta_peak_fused", "pkf")):
                    try:
                        v = float(r.get(key, "nan"))
                    except (TypeError, ValueError):
                        v = float("nan")
                    if np.isfinite(v):
                        st[dst].append(v)
                        vals[dst] = v
                if "s0" in vals and "s1" in vals:
                    st["p01"].append((vals["s0"], vals["s1"]))
                if "s0" in vals and "sf" in vals:
                    st["p0f"].append((vals["s0"], vals["sf"]))
                try:
                    st["z2_sets"] += int(float(r.get("tta_z2_set", 0) or 0))
                    zf = int(float(r.get("tta_z2_frame", -1) or -1))
                    if zf >= 0:
                        last_z2f = zf
                        last_z2s = float(r.get("tta_z2_score", "nan"))
                except (TypeError, ValueError):
                    pass
        if last_z2f >= 0:
            st["z2_seqs"] += 1
            st["z2_frames"][seq] = last_z2f
            st["z2_scores"][seq] = last_z2s
    return st


def corr(a, b):
    if len(a) < 3 or len(a) != len(b):
        return None
    x, y = np.asarray(a, float), np.asarray(b, float)
    if np.std(x) < 1e-12 or np.std(y) < 1e-12:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def q50(xs):
    return float(np.median(np.asarray(xs, float))) if xs else None


def main():
    args = parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    root = args.dev_root
    judge = load(args.judge)
    r4 = judge.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
    ref_auc = per_seq_auc(root, args.ref)
    ref_g = glob_metrics(root, args.ref)
    a0_g = glob_metrics(root, args.a0)

    md = ["# 第十一波 · 跟踪器级 TTA（多模板 / 翻转响应融合）结果（**机器生成，勿手改**）", "",
          "- 日期：2026-12-15（Asia/Shanghai）｜规格：`docs/26-第十一波-跟踪器级TTA.md`（跑前落盘，跑后未改）",
          f"- 改进判据（预先固定）：DTB70 全 70 序列 **AUC ≥ {CRIT_AUC:.2f}**（A3 69.80 + 0.30）"
          f" **且 R4 退化条数 ≤ {CRIT_MAX_DEGRADED}**（不比 A3 差）。",
          "- 🔴 臂的选择与常量都是在 **Dev（DTB70）** 上做的 ⇒ Dev 数字偏乐观；Blind 只报泛化，不用于选臂 / 调阈值。",
          f"- 参照臂 `{args.ref}`：AUC {fmt(ref_g.get('auc', float('nan')) * 100)} / 跟丢 "
          f"{fmt(ref_g.get('lost_rate_any', float('nan')) * 100)}% / 退化 "
          f"{len(r4.get(args.ref, {}).get('degraded_seqs', []))} 条；"
          f"baseline `{args.a0}`：AUC {fmt(a0_g.get('auc', float('nan')) * 100)}。", ""]

    # ---------------- 回归 ----------------
    md.append("## 1. A3 回归对账（新代码 vs 改动前 A3）")
    md.append("")
    if args.regress and os.path.isfile(args.regress):
        rg = load(args.regress)
        md.append(f"- old = `{rg.get('old')}`｜new = `{rg.get('new')}`")
        md.append(f"- 序列 {rg.get('n_seq')} 条：md5 一致 **{rg.get('n_same')}** / "
                  f"不一致 {rg.get('n_diff')} / 缺失 {rg.get('n_missing')} ⇒ "
                  f"**{'PASS' if rg.get('pass') else 'FAIL'}**")
        md.append("- 口径：`results/<seq>.txt` 逐序列 md5（逐帧框逐位相同）；diag 新增列不参与对账。")
    else:
        md.append("- ⚠️ 未提供回归 json。")
    md.append("")

    # ---------------- 臂表 ----------------
    md.append("## 2. 臂表（单变量 = TTA 方式；底座 / 四道防线 / 帧 / 初始化 / 判据全同）")
    md.append("")
    md.append("| 臂 | tta_mode | AUC | ΔAUC vs A3 | 跟丢 | R4 退化 | B1–B3 | ms/帧 | 两路分数相关性 | 判据 |")
    md.append("|:--|:--|--:|--:|--:|--:|:--|--:|--:|:--|")
    rows = {}
    for arm in arms:
        g = glob_metrics(root, arm)
        if not g:
            md.append(f"| {arm} | — | 未跑 | — | — | — | — | — | — | 未跑 |")
            continue
        st = tta_stats(root, arm)
        gt, marks = gate(root, arm)
        auc = g.get("auc", float("nan")) * 100
        deg = r4.get(arm, {}).get("degraded_seqs", [])
        c01 = corr([a for a, _ in st["p01"]], [b for _, b in st["p01"]]) if st["p01"] else None
        c0f = corr([a for a, _ in st["p0f"]], [b for _, b in st["p0f"]]) if st["p0f"] else None
        cc = " / ".join(x for x in (f"r(s0,s1)={fmt(c01, 3)}" if c01 is not None else "",
                                     f"r(s0,sf)={fmt(c0f, 3)}" if c0f is not None else "") if x) or "—"
        ms = (gt.get("metrics") or {}).get("server_ms_per_frame")
        mode = "?"
        cfgp = os.path.join(root, arm, "results")
        if os.path.isdir(cfgp):
            one = sorted(f for f in os.listdir(cfgp) if f.endswith("_diag.csv"))
            if one:
                with open(os.path.join(cfgp, one[0]), newline="", encoding="utf-8") as fh:
                    # 第 0 帧的 diag 由 runner 本地构造（无 tta_mode 列）⇒ 取第一条非空值
                    for row in csv.DictReader(fh):
                        if row.get("tta_mode"):
                            mode = row["tta_mode"]
                            break
        ok = bool(auc >= CRIT_AUC and len(deg) <= CRIT_MAX_DEGRADED)
        rows[arm] = {"g": g, "st": st, "auc": auc, "deg": deg, "ms": ms, "mode": mode, "ok": ok}
        md.append(f"| {arm} | `{mode}` | {fmt(auc)} | {fmt(auc - ref_g.get('auc', float('nan')) * 100, 2)} | "
                  f"{fmt(g.get('lost_rate_any', float('nan')) * 100)}% | {len(deg)} | {marks} | {fmt(ms, 1)} | {cc} | "
                  f"{'✅ 达标' if ok else '❌ 未达标'} |")
    md.append("")
    md.append("- ΔAUC / 判据均以本波预先固定的常量计算；R4 退化 = 相对 **A0** 单序列 AUC 掉 > 5 pp 的条数"
              "（`harness_judge.py` 口径，未改）。")
    md.append("")

    # ---------------- A0t vs A0 ----------------
    if "A0t" in rows:
        g = rows["A0t"]["g"]
        a0t_auc = g.get("auc", float("nan")) * 100
        md.append("## 3. A0t（纯底座 + dual_static）vs A0（passthrough 基线）")
        md.append("")
        md.append(f"- A0 AUC {fmt(a0_g.get('auc', float('nan')) * 100)} → A0t AUC {fmt(a0t_auc)}，"
                  f"**ΔAUC = {fmt(a0t_auc - a0_g.get('auc', float('nan')) * 100, 2)} pp**；"
                  f"A0t 跟丢 {fmt(g.get('lost_rate_any', float('nan')) * 100)}%（A0 "
                  f"{fmt(a0_g.get('lost_rate_any', float('nan')) * 100)}%）；"
                  f"A0t R4 退化 {len(rows['A0t']['deg'])} 条。")
        md.append("")

    # ---------------- 逐臂中间量 ----------------
    md.append("## 4. 逐臂中间量（救回 / 打崩、TTA 分数、模板来源帧）")
    md.append("")
    for arm in arms:
        if arm not in rows:
            continue
        r = rows[arm]
        st, g = r["st"], r["g"]
        seq_auc = per_seq_auc(root, arm)
        rescued = sorted(((seq_auc[s] - ref_auc[s], s) for s in seq_auc if s in ref_auc
                          and seq_auc[s] - ref_auc[s] >= SEQ_DELTA_PP), reverse=True)
        broken = sorted(((seq_auc[s] - ref_auc[s], s) for s in seq_auc if s in ref_auc
                         and seq_auc[s] - ref_auc[s] <= -SEQ_DELTA_PP))
        md.append(f"### {arm}（`tta_mode={r['mode']}`）")
        md.append("")
        md.append(f"- 救回（vs {args.ref}，≥ +{SEQ_DELTA_PP:.0f} pp）{len(rescued)} 条："
                  + ("；".join(f"{s} {d:+.1f}" for d, s in rescued[:10]) or "无"))
        md.append(f"- 打崩（vs {args.ref}，≤ −{SEQ_DELTA_PP:.0f} pp）{len(broken)} 条："
                  + ("；".join(f"{s} {d:+.1f}" for d, s in broken[:10]) or "无"))
        md.append(f"- R4 退化明细（vs A0）："
                  + ("；".join(f"{d['seq']} {d['base']}→{d['arm']}" for d in r["deg"][:12]) or "无"))
        md.append(f"- 融合路数分布（帧数）：{dict(st['paths'])}；状态分布：{dict(st['state'])}")
        md.append(f"- 峰值处分数中位数：s0={fmt(q50(st['s0']), 4)}｜s1={fmt(q50(st['s1']), 4)}｜sf={fmt(q50(st['sf']), 4)}"
                  f"｜融合前峰值={fmt(q50(st['pk0']), 4)}｜融合后峰值={fmt(q50(st['pkf']), 4)}")
        if st["s0"] and st["pkf"]:
            md.append(f"- 融合后/融合前峰值比中位数：{fmt(q50(st['pkf']) / max(q50(st['pk0']), 1e-9), 3)}")
        if st["z2_frames"]:
            zf = list(st["z2_frames"].values())
            zs = [v for v in st["z2_scores"].values() if np.isfinite(v)]
            md.append(f"- 第二模板 T1：{st['z2_seqs']}/{st['n_seq']} 条序列建立；来源帧中位数 {int(np.median(zf))}"
                      f"（min {min(zf)} / max {max(zf)}）；来源分数中位数 {fmt(q50(zs), 4)}；"
                      f"建立 / 刷新事件总数 {st['z2_sets']}")
        else:
            md.append(f"- 第二模板 T1：无（{st['n_seq']} 条序列均未建立）")
        md.append("")

    # ---------------- Blind ----------------
    if args.blind_root and args.blind_arms:
        md.append("## 5. Blind（UAV123 71 条）泛化 —— 只报，不用于选臂 / 调阈值")
        md.append("")
        md.append("| 臂 | AUC | 跟丢 | 覆盖率 |")
        md.append("|:--|--:|--:|--:|")
        for arm in [a.strip() for a in args.blind_arms.split(",") if a.strip()]:
            g = glob_metrics(args.blind_root, arm)
            if not g:
                md.append(f"| {arm} | 未跑 | — | — |")
                continue
            md.append(f"| {arm} | {fmt(g.get('auc', float('nan')) * 100)} | "
                      f"{fmt(g.get('lost_rate_any', float('nan')) * 100)}% | {fmt(g.get('coverage'), 3)} |")
        md.append("")

    # ---------------- 结论 ----------------
    md.append("## 6. 结论（机器判定）")
    md.append("")
    good = [a for a in arms if a in rows and rows[a]["ok"]]
    if good:
        best = max(good, key=lambda a: rows[a]["auc"])
        md.append(f"- **有臂达到改进判据**：{', '.join(good)}；最好臂 {best} AUC {fmt(rows[best]['auc'])} / "
                  f"跟丢 {fmt(rows[best]['g'].get('lost_rate_any', float('nan')) * 100)}% / "
                  f"R4 退化 {len(rows[best]['deg'])} 条。")
    else:
        done = [a for a in arms if a in rows]
        best = max(done, key=lambda a: rows[a]["auc"]) if done else None
        md.append("- **未改进**：没有任何已跑臂同时满足 AUC ≥ 70.10 且 R4 退化 ≤ 5。"
                  + (f"最好臂 {best} AUC {fmt(rows[best]['auc'])} / R4 退化 {len(rows[best]['deg'])} 条。" if best else ""))
    md.append("- 判据常量、臂定义、底座均未在跑后修改；未跑臂如实标注「未跑」。")
    md.append("")

    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"[ok] wrote {args.out} ({len(md)} lines)")


if __name__ == "__main__":
    main()
