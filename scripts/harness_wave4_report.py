#!/usr/bin/env python3
"""第四波报告（机器生成，勿手改）：机理修复（GMC 置信门控 / 重捕 Z0 校验）+ 业务门 + Dev/Blind 双分数。

数据来源（全部现场读取；**§3 结论亦由产物现场计算，不写死**）：
  <dev_root>/<ARM>/metrics_global.json、business_gate.json、results/*_diag.csv
  <dev_root>/judge_wave4/judge_report.json
  <blind_root>/<ARM>/metrics_global.json、business_gate.json
  <blind_root>/judge_blind/judge_report.json

用法（服务器）：
  python3 harness_wave4_report.py --dev-root <.../out/harness> --blind-root <.../out/harness_blind> \
      --dev-arms A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10 --blind-arms A0,A0h,A3,A9 \
      --dev-judge <.../judge_wave4/judge_report.json> --blind-judge <.../judge_blind/judge_report.json \
      --out <...>/wave4_report.md
"""
import argparse
import csv
import glob
import json
import os
from collections import Counter


def jload(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def jload_opt(p):
    return jload(p) if os.path.isfile(p) else None


def f(v, nd=2):
    if isinstance(v, float):
        return "-" if v != v else f"{v:.{nd}f}"
    if v is None:
        return "-"
    return str(v)


def num(v):
    try:
        fv = float(v)
        return fv if fv == fv else None
    except (TypeError, ValueError):
        return None


def arm_metrics(root, arm):
    return jload_opt(os.path.join(root, arm, "metrics_global.json"))


def arm_gate(root, arm):
    return jload_opt(os.path.join(root, arm, "business_gate.json"))


def pct(v):
    return "-" if v is None else f"{float(v) * 100:.2f}"


def arm_table(root, arms, L, title):
    L.append(f"### {title}")
    L.append("")
    L.append("| 臂 | 序列数 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中率 | ms/帧 |")
    L.append("|" + "---|" * 11)
    for a in arms:
        d = arm_metrics(root, a)
        if d is None:
            L.append(f"| {a} | - | - | - | - | - | - | - | - | - | **未完成** |")
            continue
        g = arm_gate(root, a)
        ms = g.get("metrics", {}).get("server_ms_per_frame") if g else None
        L.append(f"| {a} | {d.get('num_sequences', '-')} | {f(float(d.get('auc', 'nan')) * 100)} | "
                 f"{f(float(d.get('precision', 'nan')) * 100)} | {f(float(d.get('p_norm', 'nan')) * 100)} | "
                 f"{f(float(d.get('lost_rate_ce', 'nan')) * 100)} | {f(float(d.get('lost_rate_any', 'nan')) * 100)} | "
                 f"{d.get('total_escape_frames', '-')} | {f(float(d.get('coverage', 'nan')) * 100)} | "
                 f"{pct(d.get('recapture_hit_rate'))} | {f(ms) if ms is not None else '-'} |")
    L.append("")
    L.append("> `ms/帧` = **服务器 RTX 4090 D FP32**，**不是板卡**；板端时延（B4）未测。")
    L.append("")


def gate_table(root, arms, L, title):
    L.append(f"### {title}")
    L.append("")
    L.append("| 臂 | B1 跟丢 ≤10% | B2 误锁 ≤3% | B3 面积膨胀 ≤2% | B3 诊断(预测/GT>3) | B4 板端 ≤33ms | 判定 |")
    L.append("|" + "---|" * 7)
    for a in arms:
        d = arm_gate(root, a)
        if d is None:
            L.append(f"| {a} | - | - | - | - | 未测 | **未完成** |")
            continue
        m = d.get("metrics", {})
        ck = {c["id"]: c for c in d.get("checks", [])}
        def cell(cid):
            c = ck.get(cid, {})
            if not c.get("measurable"):
                return "未测"
            return f"{float(c['value']) * 100:.2f}% {'PASS' if c['pass'] else 'FAIL'}"
        L.append(f"| {a} | {cell('B1')} | {cell('B2')} | {cell('B3')} | "
                 f"{f(float(m.get('area_blowup_gtnorm_rate_diagnostic', float('nan'))) * 100)}% | 未测 | {d.get('verdict', '-')} |")
    L.append("")


def judge_block(jpath, L, title):
    if not os.path.isfile(jpath):
        L.append(f"（缺 {jpath}）")
        L.append("")
        return
    d = jload(jpath)
    L.append(f"### {title}")
    L.append("")
    L.append(f"- 一级红线：**{'PASS' if d.get('level1_pass') else 'FAIL'}**"
             + (f" → {'; '.join(d.get('level1_fails', []))}" if d.get("level1_fails") else ""))
    L.append(f"- 帕累托极大集：{', '.join(d.get('pareto_front', []))}")
    chk = d.get("checks", {})
    for k, label in [("R1_no_model_change", "R1 不改模型"), ("R2_artifact_format", "R2 产物格式"),
                     ("R3_criterion_source", "R3 判据取数"), ("R4_no_regression", "R4 不退化"),
                     ("R5_coverage_honesty", "R5 覆盖率诚实")]:
        v = chk.get(k, {})
        L.append(f"- {label}：**{'PASS' if v.get('pass') else 'FAIL'}**")
    r4 = chk.get("R4_no_regression", {})
    L.append("")
    L.append("| 臂 | AUC | Δ vs A0 (pp) | 退化序列数 | 结果 |")
    L.append("|---|---|---|---|---|")
    for a, v in r4.get("per_arm", {}).items():
        if v.get("skipped"):
            L.append(f"| {a} | - | - | - | 跳过（coverage<1） |")
            continue
        deg = v.get("degraded_seqs", [])
        L.append(f"| {a} | {f(v.get('auc'))} | {f(v.get('delta_pp'))} | {len(deg)} | "
                 f"{'PASS' if v.get('pass') else 'FAIL'} |")
    L.append("")
    L.append("退化序列明细：")
    L.append("")
    for a, v in r4.get("per_arm", {}).items():
        deg = v.get("degraded_seqs", [])
        if deg:
            L.append(f"- **{a}**：" + "；".join(f"{x.get('seq')} {x.get('base')}→{x.get('arm')}" for x in deg))
    L.append("")
    for n in d.get("notes", []):
        L.append(f"> {n}")
    L.append("")


def mech_agg(root, arms):
    # 全量聚合每个臂的 diag（不是抽样）：gmc_reject 分布 / z0_sim / z0_veto / recaptured
    out = {}
    for a in arms:
        files = sorted(glob.glob(os.path.join(root, a, "results", "*_diag.csv")))
        frames = 0
        rej = Counter()
        z, inl, res = [], [], []
        veto = 0
        rec = 0
        for p in files:
            with open(p, newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    frames += 1
                    rej[(r.get("gmc_reject") or "-").strip() or "-"] += 1
                    v = num(r.get("z0_sim"))
                    if v is not None:
                        z.append(v)
                    if str(r.get("z0_veto", "0")).strip() == "1":
                        veto += 1
                    rec += int(num(r.get("recaptured")) or 0)
                    iv = num(r.get("gmc_inlier_ratio"))
                    if iv is not None:
                        inl.append(iv)
                    rv = num(r.get("gmc_residual"))
                    if rv is not None:
                        res.append(rv)
        out[a] = dict(seqs=len(files), frames=frames, reject=dict(rej), z0_n=len(z),
                      z0=(min(z), sorted(z)[len(z) // 2], max(z)) if z else None,
                      z0_veto=veto, recaptured=rec,
                      inlier_p50=sorted(inl)[len(inl) // 2] if inl else None,
                      residual_p50=sorted(res)[len(res) // 2] if res else None)
    return out


def mech_table(agg, L):
    L.append("### 新机理诊断（全量 diag 聚合：gmc_reject / z0_sim）")
    L.append("")
    L.append("| 臂 | 序列 | 帧 | gmc_reject 分布 | 内点率 p50 | 残差 p50 | z0_sim 帧 | z0_sim min/p50/max | z0_veto 帧 | recaptured |")
    L.append("|" + "---|" * 10)
    for a, d in agg.items():
        if not d["seqs"]:
            L.append(f"| {a} | 0 | 0 | - | - | - | - | - | - | - |")
            continue
        zs = f"{d['z0'][0]:.3f}/{d['z0'][1]:.3f}/{d['z0'][2]:.3f}" if d["z0"] else "-"
        L.append(f"| {a} | {d['seqs']} | {d['frames']} | {d['reject']} | {f(d['inlier_p50'], 3)} | "
                 f"{f(d['residual_p50'], 3)} | {d['z0_n']} | {zs} | {d['z0_veto']} | {d['recaptured']} |")
    L.append("")


def rejected_share(d):
    if not d or not d["frames"]:
        return None
    bad = sum(n for k, n in d["reject"].items() if k not in ("0", "-", ""))
    return bad / d["frames"]


def conclusions(dev_root, dev_arms, blind_root, blind_arms, dev_judge, blind_judge, mech, L):
    L += ["## 3. 结论与下一步（**由产物现场计算**）", ""]
    dj = jload_opt(dev_judge)
    bj = jload_opt(blind_judge)

    def deg(arm):
        if not dj:
            return None
        v = dj.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {}).get(arm, {})
        if v.get("skipped"):
            return None
        return len(v.get("degraded_seqs", []))

    def auc(root, arm):
        d = arm_metrics(root, arm)
        return num(d.get("auc")) if d else None

    def ms(root, arm):
        g = arm_gate(root, arm)
        return num(g.get("metrics", {}).get("server_ms_per_frame")) if g else None

    if dj:
        r4 = dj.get("checks", {}).get("R4_no_regression", {})
        rows = []
        for a, v in r4.get("per_arm", {}).items():
            if v.get("skipped"):
                continue
            rows.append((a, v.get("auc"), v.get("delta_pp"), len(v.get("degraded_seqs", [])), bool(v.get("pass"))))
        rows.sort(key=lambda x: (x[3], -(x[1] or 0)))
        L.append(f"- **R4（退化 >5 pp 序列 < 3 条，容差未放宽）**：**{'PASS' if r4.get('pass') else 'FAIL'}**；"
                 + "各臂退化条数：" + "；".join(f"{a} {n} 条（Δ{(dl or 0):+.2f} pp）" for a, _, dl, n, _ in rows) + "。")
        cand = [r for r in rows if r[0] not in ("A0", "A0h")]
        if cand:
            b = cand[0]
            L.append(f"  - 退化最少臂 = **{b[0]}**（{b[3]} 条 / AUC {f(b[1])}）⇒ "
                     + ("已满足 R4。" if b[3] < 3 else "**仍须靠修机理压进 3 条，不许改尺子**。"))
    else:
        L.append(f"- **R4**：缺 `{dev_judge}`，无法判定。")

    m3, m7, m8, m9, m10 = (mech.get(k) for k in ("A3", "A7", "A8", "A9", "A10"))
    a3, a7, a8, a9, a10 = (auc(dev_root, k) for k in ("A3", "A7", "A8", "A9", "A10"))
    if a3 is not None and a7 is not None:
        rs = rejected_share(m7)
        L.append(f"- **GMC 置信门控（A7 vs A3）**：AUC {f(a3 * 100)} → {f(a7 * 100)}（{(a7 - a3) * 100:+.2f} pp）；"
                 f"退化 {deg('A3')} → {deg('A7')} 条；GMC 被拒帧占比 {pct(rs)}%"
                 f"（内点率 p50 {f(m7['inlier_p50'], 3) if m7 else '-'} / 残差 p50 {f(m7['residual_p50'], 3) if m7 else '-'}）。")
    if a3 is not None and a8 is not None:
        same = abs(a8 - a3) < 1e-12
        veto = m8["z0_veto"] if m8 else None
        zr = m8["z0"] if m8 else None
        L.append(f"- **重捕 Z0 校验（A8 vs A3）**：AUC {f(a3 * 100)} → {f(a8 * 100)}（{(a8 - a3) * 100:+.2f} pp）；"
                 f"z0_veto 帧 = {veto}；z0_sim 区间 = "
                 + (f"{zr[0]:.3f}~{zr[2]:.3f}（p50 {zr[1]:.3f}）" if zr else "无")
                 + ("；**A8 与 A3 逐位相同 ⇒ 当前门限下 Z0 门是 no-op，必须先标定门限**。"
                    if same and not veto else "。"))
    if a9 is not None and a10 is not None:
        ms9, ms10 = ms(dev_root, "A9"), ms(dev_root, "A10")
        L.append(f"- **160×90 光流（A10 vs A9）**：AUC {f(a9 * 100)} → {f(a10 * 100)}（{(a10 - a9) * 100:+.2f} pp）；"
                 f"退化 {deg('A9')} → {deg('A10')} 条；服务器 ms/帧 {f(ms9)} → {f(ms10)}"
                 + ("（更省时但更差）" if ms10 is not None and ms9 is not None and ms10 < ms9 else "") + "。")

    def gate_pass(arm, cid):
        g = arm_gate(dev_root, arm)
        if not g:
            return False
        c = {x["id"]: x for x in g.get("checks", [])}.get(cid, {})
        return bool(c.get("measurable")) and bool(c.get("pass"))

    have = [a for a in dev_arms if arm_gate(dev_root, a)]
    p1 = [a for a in have if gate_pass(a, "B1")]
    p2 = [a for a in have if gate_pass(a, "B2")]
    p3 = [a for a in have if gate_pass(a, "B3")]
    allp = [a for a in have if all(gate_pass(a, c) for c in ("B1", "B2", "B3"))]
    L.append(f"- **业务门（Dev）**：B1 跟丢 ≤10% 通过 = {', '.join(p1) or '无'}；B2 误锁 ≤3% = {', '.join(p2) or '无'}；"
             f"B3 面积膨胀 ≤2% = {', '.join(p3) or '无'}；B1–B3 全过 = {', '.join(allp) or '无'}；"
             f"**B4 板端未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置**。")

    miss = [a for a in blind_arms if arm_metrics(blind_root, a) is None]
    if bj:
        L.append(f"- **Blind（UAV123 子集）**：一级红线 **{'PASS' if bj.get('level1_pass') else 'FAIL'}**"
                 + (f" → {'; '.join(bj.get('level1_fails', []))}" if bj.get("level1_fails") else "")
                 + f"；帕累托 {', '.join(bj.get('pareto_front', [])) or '无'}。")
        for a in blind_arms:
            bd, dd = arm_metrics(blind_root, a), arm_metrics(dev_root, a)
            if bd and dd:
                L.append(f"  - {a}：Dev AUC {f(num(dd.get('auc')) * 100)} → Blind AUC {f(num(bd.get('auc')) * 100)}"
                         f"（{(num(bd.get('auc')) - num(dd.get('auc'))) * 100:+.2f} pp）；"
                         f"跟丢(含无输出) {pct(dd.get('lost_rate_any'))}% → {pct(bd.get('lost_rate_any'))}%。")
    else:
        L.append(f"- **Blind（UAV123 子集）**：**判定未生成**（缺 `{blind_judge}`）"
                 + (f"；未完成臂 = {', '.join(miss)}" if miss else "；各臂产物齐备，待跑 judge") + "。")
    if miss:
        L.append(f"  - 🔴 未完成臂：{', '.join(miss)}（**不得用残缺产物下结论**）。")

    L += ["", "### 3.5 下一步（建议，非判据）", "",
          "- ① 在 **Dev（DTB70）** 上扫描 `gmc_min_inlier_ratio` / `gmc_min_cover_cells` / `gmc_max_residual_px` 与 `recapture_z0_sim_thr`，目标 **R4 退化序列 < 3**（容差不放宽）；",
          "- ② 补 B2 的多目标碰撞口径（需多目标标注；当前为代理口径）；",
          "- ③ 板端导出 + 时延实测（B4）；未测前不得当交付配置。",
          "",
          "🔴 **Blind 数字只用于报告泛化**；候选交付臂必须在看 Blind 之前定死（见 `docs/07` §9.2）。", ""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--blind-root", required=True)
    ap.add_argument("--dev-arms", required=True)
    ap.add_argument("--blind-arms", required=True)
    ap.add_argument("--dev-judge", required=True)
    ap.add_argument("--blind-judge", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    dev = [a.strip() for a in args.dev_arms.split(",") if a.strip()]
    blind = [a.strip() for a in args.blind_arms.split(",") if a.strip()]

    L = ["# 第四波报告：机理修复 + 业务门 + Dev/Blind 双分数（机器生成，勿手改）", "",
         "> 判据唯一真值 = `docs/07-吊舱harness规格与判据.md`（§9 业务门 + Dev/Blind 协议为 2026-12-10 用户拍板）。",
         "", "| 口径 | 序列 | 帧 | 说明 |", "|---|---|---|---|",
         "| **Dev = DTB70** | 70 | GT 15 777 | 本轮所有门限/组件调参**只在 Dev 上做** |",
         "| **Blind = UAV123 子集** | 71（上游清单 123，52 条缺帧目录） | 58 262（GT NaN 692 帧已剔除） | **完全未接触**；只用于报告泛化，**不得用来选臂/调门限** |",
         "", "## 1. Dev（DTB70）全量指标", ""]
    arm_table(args.dev_root, dev, L, "1.1 指标")
    judge_block(args.dev_judge, L, "1.2 机器判定（judge_wave4）")
    gate_table(args.dev_root, dev, L, "1.3 三级业务门（可测项 B1–B3；B4 板端未测）")
    mech = mech_agg(args.dev_root, ["A3", "A7", "A8", "A9", "A10"])
    mech_table(mech, L)

    L += ["## 2. Blind（UAV123 子集）", ""]
    arm_table(args.blind_root, blind, L, "2.1 指标（GT NaN 剔除口径）")
    judge_block(args.blind_judge, L, "2.2 机器判定（judge_blind）")
    gate_table(args.blind_root, blind, L, "2.3 三级业务门")

    conclusions(args.dev_root, dev, args.blind_root, blind, args.dev_judge, args.blind_judge, mech, L)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {args.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
