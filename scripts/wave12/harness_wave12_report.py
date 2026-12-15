#!/usr/bin/env python3
"""第十二波报告生成（**机器生成，勿手改**）：docs/29-第十二波-结果.md。

只吃产物：judge_report.json（Dev）+ 各臂 metrics_global.json / metrics_per_sequence.csv /
business_gate.json / results/*_diag.csv + wave12_regress.json（A3 回归对账）+ Blind judge（可选）。
**不重跑、不改判据、不改臂。** 判据常量与第十一波一致（docs/28 §5）。

用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：
  python3 wave12/harness_wave12_report.py --dev-root ../out/harness \
      --judge ../out/harness/judge_wave12/judge_report.json \
      --regress ../out/harness/wave12_regress.json \
      --arms T5,T3f,T4f --ref A3 --ref2 T1 --a0 A0 \
      --blind-root ../out/harness_blind --blind-judge ../out/harness_blind/judge_wave12/judge_report.json \
      --blind-arms T1,A0t --flip-selfcheck ../out/harness/wave12_flip_aligned.txt \
      --out ../out/harness/wave12_report.md
（主会话把该 md 拷回本地 docs/29。）
"""
import argparse
import csv
import json
import os
from collections import Counter

import numpy as np

CRIT_AUC = 70.10          # A3 69.80 + 0.30（docs/26 §5 / docs/28 §5，**不改**）
CRIT_MAX_DEGRADED = 5     # R4 退化条数 ≤ 5（不比 A3 差）
SEQ_DELTA_PP = 5.0        # 「救回 / 打崩」口径：单序列 AUC 相对参照臂 ±5 pp
DISAGREE_THR = 0.2        # 两路分歧帧：|tta_s0 − tta_s1| > 0.2（第十一波口径）
BLIND_REF = {"A0": (66.36, None), "A3": (65.58, 7), "A9": (66.40, 7), "D1": (64.84, 8)}  # 既有 Blind 数字


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--dev-root", required=True)
    p.add_argument("--judge", required=True)
    p.add_argument("--regress", default=None)
    p.add_argument("--arms", required=True)
    p.add_argument("--ref", default="A3")
    p.add_argument("--ref2", default="T1")
    p.add_argument("--a0", default="A0")
    p.add_argument("--blind-root", default=None)
    p.add_argument("--blind-judge", default=None)
    p.add_argument("--blind-arms", default="")
    p.add_argument("--flip-selfcheck", default=None)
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


def _f(r, key):
    try:
        return float(r.get(key, "nan"))
    except (TypeError, ValueError):
        return float("nan")


def tta_stats(root, arm):
    """扫 results/*_diag.csv：两路分数相关性 / 分歧帧 / 门控触发率 / 翻转对齐自检值。"""
    res = os.path.join(root, arm, "results")
    st = {"n": 0, "n_csv": 0, "s0": [], "s1": [], "sf": [], "pk0": [], "pkf": [],
          "p01": [], "p0f": [], "paths": Counter(), "state": Counter(),
          "z2_frames": {}, "z2_scores": {}, "z2_sets": 0, "z2_seqs": 0, "n_seq": 0,
          "iou": [], "n_gate": 0, "n_fused": 0, "corr0": [], "mode": "?",
          "dis": {"n": 0, "nontrack": 0, "ns": []}, "agr": {"n": 0, "nontrack": 0, "ns": []},
          "dis_fused": 0, "agr_fused": 0}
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
                if r.get("tta_mode") and st["mode"] == "?":
                    st["mode"] = r["tta_mode"]
                try:
                    fr = int(r["frame"])
                except (KeyError, ValueError):
                    continue
                if fr == 0:
                    continue
                st["n"] += 1
                state = r.get("state", "?")
                st["state"][state] += 1
                st["paths"][r.get("tta_paths", "?")] += 1
                vals = {}
                for key, dst in (("tta_s0", "s0"), ("tta_s1", "s1"), ("tta_sf", "sf"),
                                 ("tta_peak_s0", "pk0"), ("tta_peak_fused", "pkf")):
                    v = _f(r, key)
                    if np.isfinite(v):
                        st[dst].append(v)
                        vals[dst] = v
                iou = _f(r, "tta_iou01")
                fv = _f(r, "tta_fused")
                fused = int(fv) if np.isfinite(fv) else 0
                if np.isfinite(iou):
                    st["iou"].append(iou)
                    st["n_gate"] += 1
                    st["n_fused"] += fused
                c0 = _f(r, "tta_flip_corr0")
                if np.isfinite(c0):
                    st["corr0"].append(c0)
                if "s0" in vals and "s1" in vals:
                    st["p01"].append((vals["s0"], vals["s1"]))
                    d = st["dis"] if abs(vals["s0"] - vals["s1"]) > DISAGREE_THR else st["agr"]
                    d["n"] += 1
                    d["nontrack"] += int(state != "TRACK")
                    ns = _f(r, "norm_score")
                    if np.isfinite(ns):
                        d["ns"].append(ns)
                    if np.isfinite(iou):
                        if d is st["dis"]:
                            st["dis_fused"] += fused
                        else:
                            st["agr_fused"] += fused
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


def pct(a, b):
    return (100.0 * a / b) if b else None


def main():
    args = parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    root = args.dev_root
    judge = load(args.judge)
    r4 = judge.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
    ref_auc = per_seq_auc(root, args.ref)
    ref_g = glob_metrics(root, args.ref)
    ref2_auc = per_seq_auc(root, args.ref2)
    ref2_g = glob_metrics(root, args.ref2)
    a0_g = glob_metrics(root, args.a0)

    md = ["# 第十二波 · 翻转对齐修复 + 一致性门控融合 + T1/A0t 泛化（**机器生成，勿手改**）", "",
          "- 日期：2026-12-15（Asia/Shanghai）｜规格：`docs/28-第十二波-翻转对齐与门控融合.md`（跑前落盘，跑后未改）",
          f"- 改进判据（预先固定，与第十一波一致）：DTB70 全 70 序列 **AUC ≥ {CRIT_AUC:.2f}**（A3 69.80 + 0.30）"
          f" **且 R4 退化条数 ≤ {CRIT_MAX_DEGRADED}**（不比 A3 差）。",
          "- 🔴 臂与常量都是在 **Dev（DTB70）** 上选的 ⇒ **Dev 数字偏乐观**；Blind 只报泛化，不用于选臂 / 调阈值 / 改判据。",
          f"- 参照臂 `{args.ref}`：AUC {fmt(ref_g.get('auc', float('nan')) * 100)} / 跟丢 "
          f"{fmt(ref_g.get('lost_rate_any', float('nan')) * 100)}% / 退化 "
          f"{len(r4.get(args.ref, {}).get('degraded_seqs', []))} 条；`{args.ref2}`：AUC "
          f"{fmt(ref2_g.get('auc', float('nan')) * 100)} / 跟丢 "
          f"{fmt(ref2_g.get('lost_rate_any', float('nan')) * 100)}% / 退化 "
          f"{len(r4.get(args.ref2, {}).get('degraded_seqs', []))} 条；baseline `{args.a0}`：AUC "
          f"{fmt(a0_g.get('auc', float('nan')) * 100)}。", ""]

    # ---------------- 回归 ----------------
    md += ["## 1. A3 回归对账（新代码 vs 改动前 A3）", ""]
    if args.regress and os.path.isfile(args.regress):
        rg = load(args.regress)
        md += [f"- old = `{rg.get('old')}`｜new = `{rg.get('new')}`",
               f"- 序列 {rg.get('n_seq')} 条：md5 一致 **{rg.get('n_same')}** / 不一致 {rg.get('n_diff')} / "
               f"缺失 {rg.get('n_missing')} ⇒ **{'PASS' if rg.get('pass') else 'FAIL'}**",
               "- 口径：`results/<seq>.txt` 逐序列 md5（逐帧框逐位相同）；diag 新增列不参与对账。"]
    else:
        md.append("- ⚠️ 未提供回归 json。")
    md.append("")

    # ---------------- 翻转对齐自检 ----------------
    md += ["## 2. 翻转对齐自检（`scripts/wave12/diag_flip_aligned.py`；与 harness 同一 `flip_back_aligned()`）", ""]
    if args.flip_selfcheck and os.path.isfile(args.flip_selfcheck):
        with open(args.flip_selfcheck, encoding="utf-8") as fh:
            lines = [ln.rstrip("\n") for ln in fh]
        pre = [float(ln.split("修复前 corr=")[1].split("|")[0]) for ln in lines if "修复前 corr=" in ln]
        post = [float(ln.split("修复后 corr=")[1].split("|")[0]) for ln in lines if "修复后 corr=" in ln]
        tail = [ln for ln in lines if ln.startswith("# 汇总") or ln.startswith("# 结论")]
        if post:
            md += [f"- {len(post)} 组（6 组裁剪平移 × 帧）：修复前 corr(s0, flip(sf)) = "
                   f"{fmt(min(pre), 4)}~{fmt(max(pre), 4)}（中位数 {fmt(q50(pre), 4)}）；"
                   f"**修复后 corr(s0, roll(flip(sf), +1)) = {fmt(min(post), 4)}~{fmt(max(post), 4)}**"
                   f"（中位数 {fmt(q50(post), 4)}）"]
        else:
            md.append("- ⚠️ 自检输出未能解析（无「修复前 corr=」行）。")
        md += [f"- `{ln}`" for ln in tail]
    else:
        md.append("- ⚠️ 未提供自检输出。")
    md.append("")

    # ---------------- 臂表 ----------------
    md += ["## 3. 臂表（单变量 = TTA 方式；底座 A3 / 四道防线 / 帧 / 初始化 / 判据全同）", "",
           "| 臂 | tta_mode | AUC | ΔAUC vs A3 | 跟丢 | R4 退化 | B1–B3 | ms/帧 | 两路分数相关 | 分歧帧占比 | 门控触发率 / 对齐 corr | 判据 |",
           "|:--|:--|--:|--:|--:|--:|:--|--:|--:|--:|:--|:--|"]
    rows = {}
    for arm in arms:
        g = glob_metrics(root, arm)
        if not g:
            md.append(f"| {arm} | — | 未跑 | — | — | — | — | — | — | — | — | 未跑 |")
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
        n_dis = st["dis"]["n"] + st["agr"]["n"]
        dis_pct = pct(st["dis"]["n"], n_dis)
        extra = []
        if st["n_gate"]:
            extra.append(f"门控触发 {fmt(pct(st['n_fused'], st['n_gate']), 1)}%（IoU p50 {fmt(q50(st['iou']), 3)}）")
        if st["corr0"]:
            extra.append(f"corr p50 {fmt(q50(st['corr0']), 3)} / min {fmt(min(st['corr0']), 3)}")
        ok = bool(auc >= CRIT_AUC and len(deg) <= CRIT_MAX_DEGRADED)
        rows[arm] = {"g": g, "st": st, "auc": auc, "deg": deg, "ms": ms, "mode": st["mode"], "ok": ok}
        md.append(f"| {arm} | `{st['mode']}` | {fmt(auc)} | {fmt(auc - ref_g.get('auc', float('nan')) * 100, 2)} | "
                  f"{fmt(g.get('lost_rate_any', float('nan')) * 100)}% | {len(deg)} | {marks} | {fmt(ms, 1)} | {cc} | "
                  f"{fmt(dis_pct, 1)}% | {'；'.join(extra) or '—'} | {'✅ 达标' if ok else '❌ 未达标'} |")
    md += ["", "- ΔAUC / 判据均以本波预先固定的常量计算；R4 退化 = 相对 **A0** 单序列 AUC 掉 > 5 pp 的条数"
           "（`harness_judge.py` 口径，未改）；分歧帧 = `|tta_s0 − tta_s1| > 0.2`（第十一波口径）。", ""]

    # ---------------- 逐臂中间量 ----------------
    md += ["## 4. 逐臂中间量（救回 / 打崩、TTA 分数、分歧帧、门控 / 对齐）", ""]
    for arm in arms:
        if arm not in rows:
            continue
        r = rows[arm]
        st, g = r["st"], r["g"]
        seq_auc = per_seq_auc(root, arm)

        def delta_lists(ref, ref_name):
            rescued = sorted(((seq_auc[s] - ref[s], s) for s in seq_auc if s in ref
                              and seq_auc[s] - ref[s] >= SEQ_DELTA_PP), reverse=True)
            broken = sorted(((seq_auc[s] - ref[s], s) for s in seq_auc if s in ref
                             and seq_auc[s] - ref[s] <= -SEQ_DELTA_PP))
            return (f"- vs {ref_name}：救回（≥ +{SEQ_DELTA_PP:.0f} pp）{len(rescued)} 条："
                    + ("；".join(f"{s} {d:+.1f}" for d, s in rescued[:10]) or "无")
                    + f"｜打崩（≤ −{SEQ_DELTA_PP:.0f} pp）{len(broken)} 条："
                    + ("；".join(f"{s} {d:+.1f}" for d, s in broken[:10]) or "无"))

        md += [f"### {arm}（`tta_mode={r['mode']}`）", "", delta_lists(ref_auc, args.ref), delta_lists(ref2_auc, args.ref2),
               f"- R4 退化明细（vs A0）：" + ("；".join(f"{d['seq']} {d['base']}→{d['arm']}" for d in r["deg"][:12]) or "无"),
               f"- 融合路数分布（帧数）：{dict(st['paths'])}；状态分布：{dict(st['state'])}",
               f"- 峰值处分数中位数：s0={fmt(q50(st['s0']), 4)}｜s1={fmt(q50(st['s1']), 4)}｜sf={fmt(q50(st['sf']), 4)}"
               f"｜融合前峰值={fmt(q50(st['pk0']), 4)}｜融合后峰值={fmt(q50(st['pkf']), 4)}"]
        if st["s0"] and st["pkf"]:
            md.append(f"- 融合后/融合前峰值比中位数：{fmt(q50(st['pkf']) / max(q50(st['pk0']), 1e-9), 3)}")
        d, a = st["dis"], st["agr"]
        if d["n"] or a["n"]:
            md.append(f"- 分歧帧（|Δscore| > {DISAGREE_THR}）{d['n']} 帧（{fmt(pct(d['n'], d['n'] + a['n']), 1)}%）："
                      f"非 TRACK {fmt(pct(d['nontrack'], d['n']), 1)}% / norm_score p50 {fmt(q50(d['ns']), 3)}；"
                      f"一致帧 {a['n']} 帧：非 TRACK {fmt(pct(a['nontrack'], a['n']), 1)}% / "
                      f"norm_score p50 {fmt(q50(a['ns']), 3)}")
        if st["n_gate"]:
            md.append(f"- 门控：T1 路存在的帧 {st['n_gate']} 帧，融合 {st['n_fused']} 帧"
                      f"（触发率 {fmt(pct(st['n_fused'], st['n_gate']), 1)}%）；IoU p50 {fmt(q50(st['iou']), 3)} / "
                      f"p10 {fmt(float(np.percentile(st['iou'], 10)), 3)}；分歧帧中融合 {st['dis_fused']} 帧、"
                      f"一致帧中融合 {st['agr_fused']} 帧")
        if st["corr0"]:
            md.append(f"- 翻转对齐自检（逐帧，harness 内）：corr p50 {fmt(q50(st['corr0']), 3)} / "
                      f"p10 {fmt(float(np.percentile(st['corr0'], 10)), 3)} / min {fmt(min(st['corr0']), 3)}"
                      f"（{len(st['corr0'])} 帧）")
        if st["z2_frames"]:
            zf = list(st["z2_frames"].values())
            zs = [v for v in st["z2_scores"].values() if np.isfinite(v)]
            md.append(f"- 第二模板 T1：{st['z2_seqs']}/{st['n_seq']} 条序列建立；来源帧中位数 {int(np.median(zf))}"
                      f"（min {min(zf)} / max {max(zf)}）；来源分数中位数 {fmt(q50(zs), 4)}；建立事件总数 {st['z2_sets']}")
        else:
            md.append(f"- 第二模板 T1：无（{st['n_seq']} 条序列均未建立）")
        md.append("")

    # ---------------- Blind ----------------
    if args.blind_root and args.blind_arms:
        md += ["## 5. Blind（UAV123 71 条）泛化 —— **只报**，不用于选臂 / 调阈值 / 改判据", "",
               "| 臂 | AUC | 跟丢 | 覆盖率 | R4 退化条数 |", "|:--|--:|--:|--:|--:|"]
        bj = {}
        if args.blind_judge and os.path.isfile(args.blind_judge):
            bj = load(args.blind_judge).get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
        for arm in [a.strip() for a in args.blind_arms.split(",") if a.strip()]:
            g = glob_metrics(args.blind_root, arm)
            if not g:
                md.append(f"| {arm} | 未跑 | — | — | — |")
                continue
            deg = bj.get(arm, {}).get("degraded_seqs")
            md.append(f"| {arm} | {fmt(g.get('auc', float('nan')) * 100)} | "
                      f"{fmt(g.get('lost_rate_any', float('nan')) * 100)}% | {fmt(g.get('coverage'), 3)} | "
                      f"{len(deg) if deg is not None else '—'} |")
        md += ["", "- 既有 Blind 参照（第十波及更早，本波未重跑）："
               + "；".join(f"{k} {v[0]:.2f}" + (f"({v[1]})" if v[1] is not None else "") for k, v in BLIND_REF.items())
               + "（括号内 = R4 退化条数）。", ""]

    # ---------------- 结论 ----------------
    md += ["## 6. 结论（机器判定）", ""]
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
    md += ["- 判据常量、臂定义、底座均未在跑后修改；未跑臂如实标注「未跑」。", ""]

    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"[ok] wrote {args.out} ({len(md)} lines)")


if __name__ == "__main__":
    main()
