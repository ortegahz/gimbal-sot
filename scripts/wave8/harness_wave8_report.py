#!/usr/bin/env python3
"""第八波报告（机器生成，勿手改）：DS2（`gmc_downscale=2`）全 70 序列验证 + GMC 门限收紧方向扫描。

判据 = `docs/16-第八波-DS2全量验证与GMC门限扫描.md` §3（跑前落盘，与 `docs/07` §12.4 一字不差）：
R1–R5 + R4 容差 `< 3 条`（退化 > 5 pp）不放宽 + 业务门 B1–B4（B4 板端未测）。
**Dev = DTB70**（选臂只看 Dev）；Blind = UAV123 71 条，**只报泛化**。
所有数字**由产物现场计算**（metrics_global.json / business_gate.json / judge_report.json），不手抄。

用法（服务器）：
  python3 harness_wave8_report.py --dev-root <.../out/harness> \
      --dev-arms A0,A3,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8 \
      --dev-judge <.../out/harness/judge_wave8/judge_report.json> \
      --blind-root <.../out/harness_blind> --blind-arms A0,A0h,A3,A9,<选中臂> \
      --blind-judge <.../out/harness_blind/judge_blind_wave8/judge_report.json> \
      --out <...>/wave8_report.md
"""
import argparse
import json
import os

# 臂定义（照抄 docs/16 §2 / §5.3；只用于报告里的「底座 / 变量」两列，不参与任何计算）
ARM_META = {
    "A0": ("—", "ORTrack-deit_tiny 纯底座（无外挂）"),
    "A3": ("—", "GMC + 状态机 + 卡尔曼门控 + 尺度守卫（当前最好底座）"),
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


def arm_row(root, arm, judge_r4):
    d = os.path.join(root, arm)
    g = jload(os.path.join(d, "metrics_global.json"))
    bg = jload(os.path.join(d, "business_gate.json"))
    if g is None:
        return None
    r4 = (judge_r4 or {}).get(arm, {})
    deg = r4.get("degraded_seqs") or []
    b = {c["id"]: c for c in (bg or {}).get("checks", [])}

    def bcell(cid):
        c = b.get(cid)
        if not c or c.get("value") is None:
            return "未测"
        return f"{pct(c['value'])}{'✅' if c.get('pass') else '❌'}"

    return {
        "arm": arm,
        "base": ARM_META.get(arm, ("?", "?"))[0],
        "var": ARM_META.get(arm, ("?", "?"))[1],
        "auc": 100.0 * g.get("auc", float("nan")),
        "p": 100.0 * g.get("precision", float("nan")),
        "pn": 100.0 * g.get("p_norm", float("nan")),
        "lost": 100.0 * g.get("lost_rate_any", float("nan")),
        "cov": g.get("coverage"),
        "esc": g.get("total_escape_frames"),
        "ndeg": len(deg),
        "deg": ", ".join(f"{x['seq']}({x['base']:.2f}→{x['arm']:.2f})" for x in deg),
        "r4pass": r4.get("pass"),
        "delta": r4.get("delta_pp"),
        "b1": bcell("B1"), "b2": bcell("B2"), "b3": bcell("B3"),
        "ms": (bg or {}).get("metrics", {}).get("server_ms_per_frame"),
        "verdict": (bg or {}).get("verdict"),
        "done": os.path.isfile(os.path.join(d, "done.flag")),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--dev-arms", required=True)
    ap.add_argument("--dev-judge", default=None)
    ap.add_argument("--blind-root", default=None)
    ap.add_argument("--blind-arms", default="")
    ap.add_argument("--blind-judge", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    dj = jload(a.dev_judge) or {}
    r4 = dj.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
    tol = dj.get("checks", {}).get("R4_no_regression", {})
    dev_arms = [x for x in a.dev_arms.split(",") if x]
    rows = {x: arm_row(a.dev_root, x, r4) for x in dev_arms}
    rows = {k: v for k, v in rows.items() if v}

    L = ["# 第八波结果：DS2（`gmc_downscale=2`）全 70 序列验证 + GMC 门限收紧方向（**机器生成，勿手改**）", "",
         "> 判据 = `docs/16` §3（= `docs/07` §12.4）：R1–R5 + R4 `< 3 条`（退化 > 5 pp）不放宽 + 业务门 B1–B4（B4 板端未测）。",
         "> **Dev = DTB70 70 序列**（选臂只看 Dev）；Blind = UAV123 71 条，**只报泛化**。数字全部由产物现场计算。", ""]

    L += ["## 1. Dev（DTB70 全 70 序列）", "",
          "| 臂 | 底座 | 单变量 override | AUC | P | P_Norm | 跟丢% | R4 退化条数 | B1 跟丢≤10% | B2 误锁≤3% | B3 膨胀≤2% | ms/帧(服务器) | 跑完 |",
          "|:--|:--|:--|--:|--:|--:|--:|--:|:--|:--|:--|--:|:--:|"]
    for x in dev_arms:
        r = rows.get(x)
        if not r:
            L.append(f"| {x} | — | — | **未跑** | | | | | | | | | ❌ |")
            continue
        L.append(f"| {r['arm']} | {r['base']} | {r['var']} | {r['auc']:.2f} | {r['p']:.2f} | {r['pn']:.2f} | {r['lost']:.2f} | "
                 f"{r['ndeg']}{'✅' if r['r4pass'] else '❌' if r['r4pass'] is False else ''} | {r['b1']} | {r['b2']} | {r['b3']} | "
                 f"{('%.1f' % r['ms']) if r['ms'] is not None else '—'} | {'✅' if r['done'] else '⏳'} |")
    L += ["", "### 1.1 R4 退化明细（vs A0，退化 > 5 pp）", ""]
    for x in dev_arms:
        r = rows.get(x)
        if r:
            dl = r["delta"]
            dtxt = f"Δ {dl:+.2f} pp vs A0" if dl is not None else "基线（R4 以它为基准，不判自身）"
            L.append(f"- **{x}**（{dtxt}）：{r['deg'] or '无退化序列'}")
    L += ["", f"判定参数（`harness_judge.py`）：ABS_TOL {tol.get('tolerance_pp')} pp / SEQ_DROP {tol.get('seq_drop_pp')} pp / "
              f"MAX_DEGRADED {tol.get('max_degraded_seqs')}（`<` 才算过）", ""]
    L += ["### 1.2 一级红线", "", f"- level1_pass = **{dj.get('level1_pass')}**；fails = {dj.get('level1_fails')}",
          f"- R1 {dj.get('checks', {}).get('R1_no_model_change', {}).get('pass')} / "
          f"R2 {dj.get('checks', {}).get('R2_artifact_format', {}).get('pass')} / "
          f"R3 {dj.get('checks', {}).get('R3_criterion_source', {}).get('pass')} / "
          f"R4 {tol.get('pass')} / R5 {dj.get('checks', {}).get('R5_coverage_honesty', {}).get('pass')}", ""]

    # ---- 结论（现场计算） ----
    a3 = rows.get("A3")
    cands = [r for k, r in rows.items() if k.startswith("D") and r["done"]]
    L += ["## 2. 结论（**由产物现场计算**）", ""]
    if a3 and cands:
        passed = [r for r in cands if r["r4pass"] is True]
        strict = [r for r in passed if r["auc"] > a3["auc"]]
        better_r4 = [r for r in cands if r["ndeg"] < a3["ndeg"] and r["auc"] >= a3["auc"]]
        if strict:
            best = max(strict, key=lambda r: r["auc"])
            L.append(f"🔴 **达成成功判据**：**{best['arm']}** AUC **{best['auc']:.2f}** > A3 {a3['auc']:.2f}，"
                     f"且 R4 退化 **{best['ndeg']} 条 < 3**（明细：{best['deg'] or '无'}）。")
        else:
            L.append(f"🔴 **未达成成功判据**（R4 `< 3 条` 且 AUC > A3 {a3['auc']:.2f}）："
                     f"通过 R4 的臂 = {[r['arm'] for r in passed] or '无'}；其中 AUC > A3 的 = {[r['arm'] for r in strict] or '无'}。")
        if better_r4:
            b2 = sorted(better_r4, key=lambda r: (r["ndeg"], -r["auc"]))[0]
            L.append(f"- 次优结论候选（退化条数 < A3 的 {a3['ndeg']} 且 AUC ≥ A3）：{b2['arm']}（AUC {b2['auc']:.2f}，退化 {b2['ndeg']} 条）。")
        else:
            L.append(f"- 次优结论（退化条数严格少于 A3 且 AUC 不低于 A3）：**无**。")
        L.append(f"- 参照：A3 AUC {a3['auc']:.2f} / 跟丢 {a3['lost']:.2f}% / 退化 {a3['ndeg']} 条；"
                 f"R4 退化条数最少的 D 臂 = {min(cands, key=lambda r: (r['ndeg'], -r['auc']))['arm']}"
                 f"（{min(cands, key=lambda r: (r['ndeg'], -r['auc']))['ndeg']} 条）。")
    else:
        L.append("- 基线或 D 臂缺失，无法计算结论。")
    L.append("")

    # ---- Blind ----
    if a.blind_root and a.blind_arms:
        bj = jload(a.blind_judge) or {}
        br4 = bj.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {})
        L += ["## 3. Blind 泛化（UAV123 71 条；**不得用于选臂**）", "",
              "| 臂 | AUC | P | P_Norm | 跟丢% | R4 退化条数 | 退化明细 |", "|:--|--:|--:|--:|--:|--:|:--|"]
        for x in [y for y in a.blind_arms.split(",") if y]:
            g = jload(os.path.join(a.blind_root, x, "metrics_global.json"))
            if not g:
                L.append(f"| {x} | 未跑 | | | | | |")
                continue
            rr = br4.get(x, {})
            dg = rr.get("degraded_seqs") or []
            L.append(f"| {x} | {100.0 * g.get('auc', float('nan')):.2f} | {100.0 * g.get('precision', float('nan')):.2f} | "
                     f"{100.0 * g.get('p_norm', float('nan')):.2f} | {100.0 * g.get('lost_rate_any', float('nan')):.2f} | {len(dg)} | "
                     f"{', '.join(s['seq'] for s in dg) or '—'} |")
        # Δ vs A0（现场计算；只报泛化，不参与选臂）
        g0 = jload(os.path.join(a.blind_root, "A0", "metrics_global.json")) if a.blind_root else None
        if g0:
            parts = []
            for x in [y for y in a.blind_arms.split(",") if y]:
                g = jload(os.path.join(a.blind_root, x, "metrics_global.json"))
                if g:
                    parts.append(f"{x} {100.0 * (g['auc'] - g0['auc']):+.2f}")
            L += ["", f"Δ AUC vs A0（pp）：{' / '.join(parts)}"]
        L.append("")

    L += ["## 4. 复现", "",
          "```bash",
          "# 服务器 /mnt/data/siping/gimbal_sot/code",
          "bash wave8/launch_arm.sh D1 A3 0 \"gmc_downscale=2\"          # 其余臂见 docs/16 §5.3（NAME BASE GPU OVERRIDE）",
          "bash wave8/launch_arm_blind.sh D1 A3 3 \"gmc_downscale=2\"    # Blind 泛化（只报，不选臂）",
          "python3 harness_judge.py --root /mnt/data/siping/gimbal_sot/out/harness \\",
          "  --arms A0,A3,A7,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8 \\",
          "  --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \\",
          "  --out /mnt/data/siping/gimbal_sot/out/harness/judge_wave8",
          "python3 harness_judge.py --root /mnt/data/siping/gimbal_sot/out/harness_blind \\",
          "  --arms A0,A0h,A3,A9,D1 --gt-root /mnt/data/siping/gimbal_sot/data/uav123_blind \\",
          "  --out /mnt/data/siping/gimbal_sot/out/harness_blind/judge_blind_wave8",
          "python3 wave8/harness_wave8_report.py --dev-root /mnt/data/siping/gimbal_sot/out/harness \\",
          "  --dev-arms A0,A3,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8 \\",
          "  --dev-judge /mnt/data/siping/gimbal_sot/out/harness/judge_wave8/judge_report.json \\",
          "  --blind-root /mnt/data/siping/gimbal_sot/out/harness_blind --blind-arms A0,A0h,A3,A9,D1 \\",
          "  --blind-judge /mnt/data/siping/gimbal_sot/out/harness_blind/judge_blind_wave8/judge_report.json \\",
          "  --out /mnt/data/siping/gimbal_sot/out/harness/wave8_report.md",
          "```", ""]
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print(f"[ok] wrote {a.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
