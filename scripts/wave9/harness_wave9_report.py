#!/usr/bin/env python3
"""第九波 A 报告（机器生成，勿手改）：GT-free 多臂逐帧择优（**离线组合研究**）。

判据 = `docs/07` §12.4（= `docs/18` §5）：R1–R5 + R4 `< 3 条`（退化 > 5 pp）不放宽 + 业务门 B1–B3（B4 板端未测）。
Dev = DTB70 全 70 序列（选规则只看 Dev）；Blind = UAV123 71 条（**只报泛化**）。
所有数字**由产物现场计算**（metrics_global.json / business_gate.json / judge_report.json / selection_stats.json）。

用法（服务器）：
  python3 wave9/harness_wave9_report.py --dev-root <out/harness> --dev-judge <out/harness/judge_wave9/judge_report.json> \
      --blind-root <out/harness_blind> --blind-judge <out/harness_blind/judge_blind_wave9/judge_report.json> \
      --out <out/harness/wave9_report.md>
"""
import argparse
import csv
import json
import os
import statistics

RULE_META = {
    "C1": ("argmax", "A0h, A3", "—"),
    "C2": ("argmax", "A0h, A3, A7", "—"),
    "C2b": ("argmax", "A0h, A3, A9", "—"),
    "C3": ("argmax", "A0h, A3, A7, A9, W7", "—"),
    "C4a": ("fallback_thr", "主 A3 / 回退 A0h", "θ=0.35"),
    "C4b": ("fallback_thr", "主 A3 / 回退 A0h", "θ=0.45"),
    "C4c": ("fallback_thr", "主 A3 / 回退 A0h", "θ=0.55"),
    "C5a": ("argmax_geom", "A0h, A3", "min_iou=0.1"),
    "C5b": ("argmax_geom", "A0h, A3, A7", "min_iou=0.1"),
    "C6": ("state_fallback", "主 A3 / 回退 A0h", "N=3"),
}
REAL_META = {
    "A0": ("—", "ORTrack-deit_tiny 纯底座（passthrough，无外挂）"),
    "A0h": ("—", "同一底座走 harness、四道防线全关（有 norm_score；R1 证与 A0 逐帧 IoU≥0.999）"),
    "A3": ("—", "GMC + 状态机 + 卡尔曼门控 + 尺度守卫（当前最好底座）"),
    "A7": ("A3", "+ GMC 置信门控"),
    "A9": ("A3", "+ GMC 置信门控 + 重捕 Z0 门"),
    "A12": ("A3", "+ GMC 目标框排除 + 置信门控 + 重捕 Z0 门"),
    "W7": ("A12", "hold_in_thr=0.20, low_score_freeze_thr=0.30, gmc_exclude_margin=0.05"),
    "D1": ("A3", "gmc_downscale=2"),
    "D2": ("A12+W7三项", "W7 三项 + gmc_downscale=2"),
    "D3": ("A3", "gmc_downscale=2, gmc_conf_gate=true"),
    "D4": ("A3", "gmc_downscale=2, gmc_conf_gate=true, gmc_max_residual_px=4.0"),
    "D5": ("A9", "gmc_min_inlier_ratio=0.50（收紧）"),
    "D6": ("A9", "gmc_min_cover_cells=8（收紧）"),
    "D7": ("A9", "gmc_max_residual_px=1.0（收紧）"),
    "D8": ("A12+W7三项", "W7 三项 + gmc_only_when_low_score=true, gmc_low_score_thr=0.60"),
}


def jload(path):
    if not path or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def pct(x, nd=2):
    return "—" if x is None else f"{100.0 * x:.{nd}f}"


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


def mean_norm(root, arm):
    """逐序列 norm_score 均值（只读 diag 产物；frame 0 的 NaN 自动跳过）。"""
    out = {}
    d = os.path.join(root, arm, "results")
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if not f.endswith("_diag.csv"):
            continue
        vals = []
        with open(os.path.join(d, f), newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                try:
                    v = float(r.get("norm_score", ""))
                except (TypeError, ValueError):
                    continue
                if v == v:
                    vals.append(v)
        out[f[:-9]] = (statistics.fmean(vals) if vals else float("nan"), len(vals))
    return out


def arm_row(root, arm, judge_r4):
    d = os.path.join(root, arm)
    g = jload(os.path.join(d, "metrics_global.json"))
    if g is None:
        return None
    bg = jload(os.path.join(d, "business_gate.json"))
    st = jload(os.path.join(d, "selection_stats.json"))
    r4 = (judge_r4 or {}).get(arm, {})
    deg = r4.get("degraded_seqs") or []
    b = {c["id"]: c for c in (bg or {}).get("checks", [])}

    def bcell(cid):
        c = b.get(cid)
        if not c or c.get("value") is None:
            return "未测"
        return f"{pct(c['value'])}{'✅' if c.get('pass') else '❌'}"

    share = ""
    if st and st.get("source_share"):
        share = " / ".join(f"{k} {100.0 * v:.1f}%" for k, v in st["source_share"].items() if v > 0)
    if arm in RULE_META:
        rule, cands, thr = RULE_META[arm]
    else:
        rule, cands, thr = "真臂", REAL_META.get(arm, ("?", "?"))[0], REAL_META.get(arm, ("?", "?"))[1]
    return {
        "arm": arm, "rule": rule, "cands": cands, "thr": thr,
        "auc": 100.0 * g.get("auc", float("nan")), "p": 100.0 * g.get("precision", float("nan")),
        "pn": 100.0 * g.get("p_norm", float("nan")), "lost": 100.0 * g.get("lost_rate_any", float("nan")),
        "ndeg": len(deg), "deg": ", ".join(f"{x['seq']}({x['base']:.2f}→{x['arm']:.2f})" for x in deg),
        "deg_seqs": [x["seq"] for x in deg], "r4pass": r4.get("pass"), "delta": r4.get("delta_pp"),
        "b1": bcell("B1"), "b2": bcell("B2"), "b3": bcell("B3"), "share": share, "stats": st,
    }


def table(L, rows, order):
    L += ["| 臂 | 规则 | 候选臂 | 阈值 | AUC | P | P_Norm | 跟丢% | R4 退化 | B1 | B2 | B3 | 选中来源占比 |",
          "|:--|:--|:--|:--|--:|--:|--:|--:|--:|:--|:--|:--|:--|"]
    for x in order:
        r = rows.get(x)
        if not r:
            L.append(f"| {x} | — | — | — | **未跑** | | | | | | | | |")
            continue
        L.append(f"| {r['arm']} | {r['rule']} | {r['cands']} | {r['thr']} | {r['auc']:.2f} | {r['p']:.2f} | {r['pn']:.2f} | "
                 f"{r['lost']:.2f} | {r['ndeg']}{'✅' if r['r4pass'] else '❌' if r['r4pass'] is False else ''} | "
                 f"{r['b1']} | {r['b2']} | {r['b3']} | {r['share'] or '—'} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--dev-judge", default=None)
    ap.add_argument("--blind-root", default=None)
    ap.add_argument("--blind-judge", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    dj = jload(a.dev_judge) or {}
    r4 = dj.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
    tol = dj.get("checks", {}).get("R4_no_regression", {})
    dev_order = ["A0", "A0h", "A3", "A7", "A9", "A12", "W7", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8",
                 "C1", "C2", "C2b", "C3", "C4a", "C4b", "C4c", "C5a", "C5b", "C6"]
    rows = {x: arm_row(a.dev_root, x, r4) for x in dev_order}
    rows = {k: v for k, v in rows.items() if v}
    c_arms = [x for x in dev_order if x.startswith("C") and x in rows]

    L = ["# 第九波 A 结果：GT-free 多臂逐帧择优（离线组合研究）（**机器生成，勿手改**）", "",
         "> 跑前规格 = `docs/18-第九波-离线组合研究.md`（规则 / 阈值 / 命名全部预注册，跑后未改）。",
         "> 判据 = `docs/07` §12.4：R1–R5 + **R4 `< 3 条`（退化 > 5 pp）不放宽** + 业务门 B1–B3（B4 板端未测）。",
         "> **Dev = DTB70 全 70 序列**（选规则只看 Dev）；Blind = UAV123 71 条，**只报泛化**。数字全部由产物现场计算。",
         "> 规则里的「A0」= **A0h**（A0 是 passthrough 臂、无 `norm_score`；A0h 与 A0 逐帧 IoU ≥ 0.999，R1 已证）。R4 基线仍是 A0。", ""]

    L += ["## 1. Dev（DTB70 全 70 序列）", ""]
    table(L, rows, dev_order)
    L += ["", "### 1.1 R4 退化明细（vs A0，退化 > 5 pp）", ""]
    for x in dev_order:
        r = rows.get(x)
        if not r:
            continue
        dtxt = f"Δ {r['delta']:+.2f} pp vs A0" if r["delta"] is not None else "基线（R4 以它为基准，不判自身）"
        L.append(f"- **{x}**（{dtxt}）：{r['deg'] or '无退化序列'}")
    L += ["", f"判定参数（`harness_judge.py`）：ABS_TOL {tol.get('tolerance_pp')} pp / SEQ_DROP {tol.get('seq_drop_pp')} pp / "
              f"MAX_DEGRADED {tol.get('max_degraded_seqs')}（`<` 才算过）", "",
          "### 1.2 一级红线", "", f"- level1_pass = **{dj.get('level1_pass')}**；fails = {dj.get('level1_fails')}",
          f"- R1 {dj.get('checks', {}).get('R1_no_model_change', {}).get('pass')} / "
          f"R2 {dj.get('checks', {}).get('R2_artifact_format', {}).get('pass')} / "
          f"R3 {dj.get('checks', {}).get('R3_criterion_source', {}).get('pass')} / "
          f"R4 {tol.get('pass')} / R5 {dj.get('checks', {}).get('R5_coverage_honesty', {}).get('pass')}", ""]

    a3 = rows.get("A3")
    L += ["## 2. 结论（**由产物现场计算**）", ""]
    if a3 and c_arms:
        passed = [rows[x] for x in c_arms if rows[x]["r4pass"] is True]
        strict = [r for r in passed if r["auc"] > a3["auc"]]
        better = [rows[x] for x in c_arms if rows[x]["ndeg"] < a3["ndeg"] and rows[x]["auc"] >= a3["auc"]]
        if strict:
            best = max(strict, key=lambda r: r["auc"])
            L.append(f"🔴 **达成成功判据**：**{best['arm']}** AUC **{best['auc']:.2f}** > A3 {a3['auc']:.2f}，"
                     f"且 R4 退化 **{best['ndeg']} 条 < 3**（明细：{best['deg'] or '无'}）。")
        else:
            L.append(f"🔴 **未达成成功判据**（R4 `< 3 条` 且 AUC > A3 {a3['auc']:.2f}）："
                     f"通过 R4 的合成臂 = {[r['arm'] for r in passed] or '无'}；其中 AUC > A3 的 = {[r['arm'] for r in strict] or '无'}。")
        if better:
            bb = sorted(better, key=lambda r: (r["ndeg"], -r["auc"]))[0]
            L.append(f"- 次优结论候选（退化条数 < A3 的 {a3['ndeg']} 且 AUC ≥ A3）：{bb['arm']}（AUC {bb['auc']:.2f}，退化 {bb['ndeg']} 条）。")
        else:
            L.append(f"- 次优结论（退化条数严格少于 A3 的 {a3['ndeg']} 且 AUC 不低于 A3）：**无**。")
        bc = sorted((rows[x] for x in c_arms), key=lambda r: (r["r4pass"] is not True, r["ndeg"], -r["auc"]))[0]
        L.append(f"- 参照：A3 AUC {a3['auc']:.2f} / 跟丢 {a3['lost']:.2f}% / 退化 {a3['ndeg']} 条；"
                 f"最好的合成臂 = **{bc['arm']}**（AUC {bc['auc']:.2f} / 跟丢 {bc['lost']:.2f}% / 退化 {bc['ndeg']} 条）。")
    else:
        bc = None
        L.append("- 基线或合成臂缺失，无法计算结论。")
    L.append("")

    # ---- 逐序列对账（最好合成臂 vs 各组成臂 / A3） ----
    if bc is not None:
        cb = bc["arm"]
        srcs = []
        st = bc["stats"] or {}
        for x in (st.get("arms") or []):
            if x not in srcs:
                srcs.append(x)
        ps = {x: per_seq_auc(a.dev_root, x) for x in ["A0", "A3", cb] + srcs}
        ps = {k: v for k, v in ps.items() if v}
        a3_deg = set(rows["A3"]["deg_seqs"]) if a3 else set()
        c_deg = set(bc["deg_seqs"])
        rescued = sorted(a3_deg - c_deg)
        broken = sorted(c_deg - a3_deg)
        L += [f"## 3. 逐序列对账：**{cb}** vs 组成臂 / A3", "",
              f"- 救回（A3 退化 → {cb} 不退化）：{', '.join(rescued) or '无'}",
              f"- 新打崩（A3 不退化 → {cb} 退化）：{', '.join(broken) or '无'}", ""]
        cols = []
        for x in ["A0", "A3"] + srcs:
            if x in ps and x != cb and x not in cols:
                cols.append(x)
        L += ["| 序列 | " + " | ".join(cols) + f" | {cb} | Δ({cb}−A3) | {cb} 选中来源 |",
              "|:--|" + "--:|" * (len(cols) + 2) + ":--|"]
        seqs = sorted(ps[cb].keys())
        sel_rows = []
        for s in seqs:
            d = ps[cb][s] - ps["A3"].get(s, float("nan"))
            if s in c_deg or s in a3_deg or abs(d) >= 2.0:
                sel_rows.append((d, s))
        for d, s in sorted(sel_rows):
            share = (st.get("per_seq", {}).get(s, {}).get("source_count", {}))
            nfr = max((st.get("per_seq", {}).get(s, {}).get("frames", 1)), 1)
            sh = " / ".join(f"{k} {100.0 * v / nfr:.0f}%" for k, v in share.items() if v > 0)
            L.append(f"| {s} | " + " | ".join(f"{ps[c].get(s, float('nan')):.2f}" for c in cols)
                     + f" | {ps[cb][s]:.2f} | {d:+.2f} | {sh or '—'} |")
        up = sum(1 for s in seqs if ps[cb][s] - ps["A3"].get(s, 0) > 2.0)
        dn = sum(1 for s in seqs if ps[cb][s] - ps["A3"].get(s, 0) < -2.0)
        L += ["", f"全 70 序列：{cb} 比 A3 高 > 2 pp 的 {up} 条 / 低 > 2 pp 的 {dn} 条 / 其余持平。", ""]

    # ---- 中间量 ----
    L += ["## 4. 中间量：选中来源占比 / 切换次数 / 分数差分布", "",
          "| 合成臂 | 来源占比 | 臂切换次数（70 序列合计） | 分数差 p10 / p50 / p90 | 分数差 < 0.02 的帧占比 |",
          "|:--|:--|--:|:--|--:|"]
    for x in c_arms:
        st = rows[x]["stats"] or {}
        sw = sum(v.get("switches", 0) for v in (st.get("per_seq") or {}).values())
        m = st.get("margin")
        mtxt = f"{m['p10']:.3f} / {m['p50']:.3f} / {m['p90']:.3f}" if m else "—（非 argmax 规则）"
        ftxt = f"{100.0 * m['frac_lt_0.02']:.1f}%" if m else "—"
        L.append(f"| {x} | {rows[x]['share'] or '—'} | {sw} | {mtxt} | {ftxt} |")
    L.append("")

    # ---- 分数判别力（否定性结论的中间量） ----
    mn0, mn3 = mean_norm(a.dev_root, "A0h"), mean_norm(a.dev_root, "A3")
    pa0, pa3 = per_seq_auc(a.dev_root, "A0h"), per_seq_auc(a.dev_root, "A3")
    if mn0 and mn3 and pa0 and pa3:
        grp = {"G+（A3 比 A0h 高 > 5 pp）": [], "G-（A0h 比 A3 高 > 5 pp）": [], "G0（差 ≤ 5 pp）": []}
        for s_ in sorted(set(pa0) & set(pa3)):
            dd = pa3[s_] - pa0[s_]
            k = "G+（A3 比 A0h 高 > 5 pp）" if dd > 5 else ("G-（A0h 比 A3 高 > 5 pp）" if dd < -5 else "G0（差 ≤ 5 pp）")
            grp[k].append(s_)
        L += ["### 4.1 分数判别力（为什么 argmax 规则不灵）", "",
              "按「A3 与 A0h 的逐序列 AUC 差」分三组，看两臂的 `norm_score` 均值与 argmax 规则实际选了谁：", "",
              "| 组 | 序列数 | A0h norm 均值 | A3 norm 均值 | C1 选 A0h 的帧占比 | C5a 选 A0h 的帧占比 |",
              "|:--|--:|--:|--:|--:|--:|"]
        for k, ss in grp.items():
            fr = sum(mn0[x][1] for x in ss) or 1
            m0 = sum(mn0[x][0] * mn0[x][1] for x in ss) / fr
            m3 = sum(mn3[x][0] * mn3[x][1] for x in ss) / fr

            def share(arm_name, seqs=ss):
                st = (rows.get(arm_name) or {}).get("stats") or {}
                num = sum((st.get("per_seq", {}).get(x, {}).get("source_count", {}) or {}).get("A0h", 0) for x in seqs)
                den = sum((st.get("per_seq", {}).get(x, {}).get("frames", 0)) for x in seqs) or 1
                return f"{100.0 * num / den:.1f}%"

            L.append(f"| {k} | {len(ss)} | {m0:.3f} | {m3:.3f} | {share('C1')} | {share('C5a')} |")
        L += ["", "读法：若 **G+ 组**（A3 明显更准）里 A0h 的分数仍不低于 A3、且 argmax 规则照样大量选 A0h，"
              "说明 `norm_score` 在**不同裁剪路径**之间不可比（纯底座自信地算错），分数择优因此失效。", ""]

    # ---- Blind ----
    if a.blind_root:
        bj = jload(a.blind_judge) or {}
        br4 = bj.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
        blind_order = ["A0", "A0h", "A3", "A9", "D1", "C1", "C2b", "C4a", "C4b", "C4c", "C5a", "C6"]
        brows = {x: arm_row(a.blind_root, x, br4) for x in blind_order}
        brows = {k: v for k, v in brows.items() if v}
        L += ["## 5. Blind 离线泛化（UAV123 71 条；**不得用于选规则 / 调阈值**）", "",
              "| 臂 | 规则 | AUC | P | P_Norm | 跟丢% | R4 退化条数 | 退化明细 | Δ AUC vs A0 |",
              "|:--|:--|--:|--:|--:|--:|--:|:--|--:|"]
        g0 = brows.get("A0", {}).get("auc")
        for x in blind_order:
            r = brows.get(x)
            if not r:
                L.append(f"| {x} | — | 未跑 | | | | | | |")
                continue
            dd = f"{r['auc'] - g0:+.2f}" if (g0 is not None and x != "A0") else "—"
            L.append(f"| {x} | {r['rule']} | {r['auc']:.2f} | {r['p']:.2f} | {r['pn']:.2f} | {r['lost']:.2f} | "
                     f"{r['ndeg']} | {', '.join(r['deg_seqs']) or '—'} | {dd} |")
        L += ["", "C2 / C3 / C5b 需要 A7 / W7 的 Blind 结果（本轮不跑推理）⇒ **Blind 不可算**。", ""]

    L += ["## 6. 复现", "", "```bash",
          "# 服务器 /mnt/data/siping/gimbal_sot/code（纯 CPU，不跑推理）",
          "bash wave9/run_offline.sh dev",
          "bash wave9/run_offline.sh blind",
          "python3 wave9/harness_wave9_report.py --dev-root /mnt/data/siping/gimbal_sot/out/harness \\",
          "  --dev-judge /mnt/data/siping/gimbal_sot/out/harness/judge_wave9/judge_report.json \\",
          "  --blind-root /mnt/data/siping/gimbal_sot/out/harness_blind \\",
          "  --blind-judge /mnt/data/siping/gimbal_sot/out/harness_blind/judge_blind_wave9/judge_report.json \\",
          "  --out /mnt/data/siping/gimbal_sot/out/harness/wave9_report.md", "```", ""]
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"[ok] wrote {a.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
