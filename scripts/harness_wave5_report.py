#!/usr/bin/env python3
"""第五波报告（机器生成，勿手改）：GMC 目标框排除（A11/A12）+ 单变量门限扫描（S1/S2/S4/S5）。

判据 = `docs/07` §10（跑前落盘，**与第四波一字不差**：R1–R5 + R4 容差 < 3 条 + 业务门 B1–B4）。
**Dev = DTB70**（本轮所有选臂 / 调门限只在这里做）；Blind 数字沿用第四波，**不得用于选臂**。
结论段由产物现场计算（不写死）。

用法（服务器）：
  python3 harness_wave5_report.py --dev-root <.../out/harness> \
      --dev-arms A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5 \
      --dev-judge <.../judge_wave5/judge_report.json> \
      --blind-root <.../out/harness_blind> --blind-arms A0,A0h,A3,A9 \
      --blind-judge <.../judge_blind/judge_report.json> \
      --calib <.../out/gate_calib_wave5.md> --out <...>/wave5_report.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_wave4_report as w4  # noqa: E402

PAIRS = [("A11", "A3"), ("A12", "A9"), ("S1", "A9"), ("S2", "A9"), ("S4", "A8"), ("S5", "A12"),
         ("S6", "A11"), ("S7", "A11"),
         ("V1", "A12"), ("V2", "A12"), ("V3", "A12"), ("V4", "A12"), ("V5", "A12"), ("V6", "A12"),
         ("V7", "A12"), ("V8", "A11"),
         ("X1", "A3"), ("X2", "A3"), ("X3", "A3"),
         ("W1", "A12"), ("W2", "A12"), ("W3", "A12"), ("W4", "A12"),
         ("W5", "A12"), ("W6", "A12"), ("W7", "A12"),
         ("Y1", "W7"), ("Y2", "W7"), ("Y3", "W7"), ("Y4", "W7"),
         ("Z1", "A3"), ("Z2", "W7"), ("Z3", "W7"), ("Z4", "W7"),
         ("Z5", "W7"), ("Z6", "W7"), ("Z7", "A3"), ("Z8", "W7"),
         ("Z9", "A3"), ("Z10", "W7"), ("Z11", "A3"), ("Z12", "A2")]


def calib_summaries(path):
    """从 gate_calib*.md 里抽每个臂的摘要 bullet（`- ...` 行），不抽逐序列表。"""
    out = {}
    if not path or not os.path.isfile(path):
        return out
    cur = None
    for line in open(path, encoding="utf-8"):
        if line.startswith("## "):
            cur = line[3:].strip()
            out[cur] = []
        elif cur and line.startswith("- "):
            out[cur].append(line.rstrip())
        elif cur and (line.startswith("### ") or line.startswith("|")):
            cur = None
    return out


def conclusions(dev_root, arms, dev_judge, L):
    L += ["## 3. 结论（**由产物现场计算**）", ""]
    dj = w4.jload_opt(dev_judge)

    def deg(arm):
        if not dj:
            return None
        v = dj.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {}).get(arm, {})
        if not v or v.get("skipped"):
            return None
        return len(v.get("degraded_seqs", []))

    def auc(arm):
        d = w4.arm_metrics(dev_root, arm)
        return w4.num(d.get("auc")) if d else None

    def ms(arm):
        g = w4.arm_gate(dev_root, arm)
        return w4.num(g.get("metrics", {}).get("server_ms_per_frame")) if g else None

    def gate_pass(arm, cid):
        g = w4.arm_gate(dev_root, arm)
        if not g:
            return False
        c = {x["id"]: x for x in g.get("checks", [])}.get(cid, {})
        return bool(c.get("measurable")) and bool(c.get("pass"))

    if dj:
        r4 = dj.get("checks", {}).get("R4_no_regression", {})
        rows = []
        for a, v in r4.get("per_arm", {}).items():
            if v.get("skipped"):
                continue
            rows.append((a, v.get("auc"), v.get("delta_pp"), len(v.get("degraded_seqs", [])), bool(v.get("pass"))))
        rows.sort(key=lambda x: (x[3], -(x[1] or 0)))
        L.append(f"- **R4（退化 >5 pp 序列 < 3 条，容差未放宽）**：**{'PASS' if r4.get('pass') else 'FAIL'}**；"
                 + "各臂退化条数：" + "；".join(f"{a} {n}（Δ{(dl or 0):+.2f} pp）" for a, _, dl, n, _ in rows) + "。")
        ok = [r for r in rows if r[4] and r[0] not in ("A0", "A0h")]
        L.append("  - **R4 达标的非基线臂**：" + ("、".join(f"{r[0]}（{r[3]} 条 / AUC {w4.f(r[1])}）" for r in ok) if ok else "**无**") + "。")
    else:
        L.append(f"- **R4**：缺 `{dev_judge}`，无法判定。")

    L.append("")
    L.append("### 3.1 单变量对照（每行只差一个变量）")
    L.append("")
    L.append("| 臂 | 对照 | AUC | Δ AUC (pp) | 退化序列 | Δ 退化 | ms/帧 |")
    L.append("|" + "---|" * 7)
    for arm, base in PAIRS:
        a, b = auc(arm), auc(base)
        if a is None or b is None:
            L.append(f"| {arm} | {base} | - | - | - | - | - |")
            continue
        da, db = deg(arm), deg(base)
        L.append(f"| {arm} | {base} | {w4.f(a * 100)} | {(a - b) * 100:+.2f} | {da} | "
                 f"{'-' if da is None or db is None else f'{da - db:+d}'} | {w4.f(ms(arm))} |")
    L.append("")

    have = [a for a in arms if w4.arm_gate(dev_root, a)]
    p1 = [a for a in have if gate_pass(a, "B1")]
    p2 = [a for a in have if gate_pass(a, "B2")]
    p3 = [a for a in have if gate_pass(a, "B3")]
    allp = [a for a in have if all(gate_pass(a, c) for c in ("B1", "B2", "B3"))]
    L.append(f"- **业务门（Dev）**：B1 通过 = {', '.join(p1) or '无'}；B2 = {', '.join(p2) or '无'}；"
             f"B3 = {', '.join(p3) or '无'}；B1–B3 全过 = {', '.join(allp) or '无'}；"
             f"**B4 板端未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置**。")

    L += ["", "### 3.2 下一步（建议，非判据）", "",
          "- ① 若 R4 仍未达标：按 `docs/12` / `gate_calib_wave5.md` 的分布继续单变量扫描（`gmc_exclude_margin`、`recapture_z0_sim_thr`、卡尔曼 / 尺度守卫门限）；",
          "- ② B2 多目标碰撞口径需多目标标注（当前为代理口径）；",
          "- ③ 板端导出 + 时延实测（B4）；未测前不得当交付配置。", "",
          "🔴 **Blind 只用于报泛化**：第五波新臂**未在 Blind 上跑**，且**不得**用 Blind 数字选臂（`docs/07` §9.2）。", ""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--dev-arms", required=True)
    ap.add_argument("--dev-judge", required=True)
    ap.add_argument("--blind-root", required=True)
    ap.add_argument("--blind-arms", required=True)
    ap.add_argument("--blind-judge", required=True)
    ap.add_argument("--calib", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    dev = [a.strip() for a in args.dev_arms.split(",") if a.strip()]
    blind = [a.strip() for a in args.blind_arms.split(",") if a.strip()]

    L = ["# 第五波报告：GMC 目标框排除 + 单变量门限扫描（机器生成，勿手改）", "",
         "> 判据唯一真值 = `docs/07-吊舱harness规格与判据.md` §10（跑前落盘；R1–R5 / R4 容差 < 3 条 / 业务门 B1–B4 与第四波一字不差）。",
         "", "| 口径 | 序列 | 帧 | 说明 |", "|---|---|---|---|",
         "| **Dev = DTB70** | 70 | GT 15 777 | 第五波所有选臂 / 调门限**只在这里做** |",
         "| **Blind = UAV123 子集** | 71 | 58 262（GT NaN 692 帧已剔除） | 沿用第四波结果；**第五波新臂未跑 Blind，且不得用 Blind 选臂** |",
         "", "## 1. Dev（DTB70）全量指标", ""]
    w4.arm_table(args.dev_root, dev, L, "1.1 指标")
    w4.judge_block(args.dev_judge, L, "1.2 机器判定（judge_wave5）")
    w4.gate_table(args.dev_root, dev, L, "1.3 三级业务门（可测项 B1–B3；B4 板端未测）")
    mech = w4.mech_agg(args.dev_root, ["A3", "A7", "A8", "A9", "A10", "A11", "A12"])
    w4.mech_table(mech, L)

    cs = calib_summaries(args.calib)
    if cs:
        L += ["### 门限标定诊断摘要（完整版见 `gate_calib_wave5.md` / `docs/12`）", ""]
        for arm in ("A7", "A8", "A9", "A11", "A12"):
            for line in cs.get(arm, []):
                L.append(f"- **{arm}** {line[2:]}")
        L.append("")

    L += ["## 2. Blind（UAV123 子集，沿用第四波）", ""]
    w4.arm_table(args.blind_root, blind, L, "2.1 指标（GT NaN 剔除口径）")
    w4.judge_block(args.blind_judge, L, "2.2 机器判定（judge_blind）")
    w4.gate_table(args.blind_root, blind, L, "2.3 三级业务门")

    conclusions(args.dev_root, dev, args.dev_judge, L)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {args.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
