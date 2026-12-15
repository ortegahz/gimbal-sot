#!/usr/bin/env python3
"""第九波 B 报告（机器生成，勿手改）：回退 + 几何一致 / 共识 组合规则（**离线组合研究**）。

判据 = `docs/07` §12.4（= `docs/20` §3）：R1–R5 + R4 `< 3 条`（退化 > 5 pp）不放宽 + 业务门 B1–B3（B4 板端未测）。
Dev = DTB70 全 70 序列（选规则只看 Dev）；Blind = UAV123 71 条（**只报泛化**）。
所有数字**由产物现场计算**（metrics_global.json / business_gate.json / judge_report.json / selection_stats.json /
metrics_per_sequence.csv）。🔴 本轮规则是在看过第九波 A 的 Dev 结果之后设计的（Dev 自适应搜索）⇒ Dev 数字偏乐观。

用法（服务器）：
  python3 wave9/harness_wave9b_report.py --dev-root <out/harness> --dev-judge <out/harness/judge_wave9b/judge_report.json> \
      --blind-root <out/harness_blind> --blind-judge <out/harness_blind/judge_blind_wave9b/judge_report.json> \
      --out <out/harness/wave9b_report.md>
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_wave9_report as base  # noqa: E402  （只复用函数，不改其行为）

RULE_META_B = {
    "F1": ("fb_geom", "主 A3 / 回退 {A0h, A3}", "θ=0.35"),
    "F2": ("fb_state", "主 A3 / 回退 A0h", "θ=0.35 + ambiguous/gmc 触发"),
    "F3": ("fb_hyst", "A3 ⇄ A0h", "θ_in=0.35 θ_out=0.45 连续 2/3 帧"),
    "M1": ("geom_only", "{A0h, A3}", "—（不用分数）"),
    "M2": ("medoid", "{A0h, A3, A7}", "—"),
    "M3": ("medoid", "{A0h, A3, A7, A9, W7, D1, D3}", "—（离线上界）"),
    "M4": ("medoid_track", "{A0h, A3, A7, A9, W7, D1, D3}", "仅 TRACK + 保持"),
    "M4b": ("medoid_track", "{A0h, A3, A9, D1}", "仅 TRACK + 保持（Blind 池）"),
}
COST = {"F1": 2, "F2": 2, "F3": 2, "M1": 2, "M2": 3, "M3": 7, "M4": 7, "M4b": 4}
base.RULE_META.update(RULE_META_B)


def r4map(judge_path):
    j = base.jload(judge_path)
    if not j:
        return {}
    return j["checks"]["R4_no_regression"]["per_arm"]


def diff_block(L, root, arm, ref, rows, limit=6):
    a, b = base.per_seq_auc(root, arm), base.per_seq_auc(root, ref)
    if not a or not b:
        L.append(f"- {arm} vs {ref}：缺逐序列指标")
        return
    d = sorted(((a[s] - b[s], s) for s in a if s in b), reverse=True)
    up = [x for x in d if x[0] > 2.0]
    dn = [x for x in d if x[0] < -2.0]
    med = sorted(x[0] for x in d)[len(d) // 2] if d else 0.0
    L.append(f"- **{arm} vs {ref}**：涨 > 2 pp {len(up)} 条 / 掉 > 2 pp {len(dn)} 条 / 中位数 {med:+.2f} pp；"
             f"涨最多 {', '.join(f'{s} {v:+.2f}' for v, s in d[:limit]) or '—'}；"
             f"掉最多 {', '.join(f'{s} {v:+.2f}' for v, s in d[-limit:][::-1]) or '—'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--dev-judge", default=None)
    ap.add_argument("--blind-root", default=None)
    ap.add_argument("--blind-judge", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    dev_r4 = r4map(a.dev_judge)
    rows = {}
    for x in ["A0", "A0h", "A3", "A7", "A9", "W7", "D1", "D3", "C4a", "C5a", "F1", "F2", "F3", "M1", "M2", "M3", "M4"]:
        r = base.arm_row(a.dev_root, x, dev_r4)
        if r:
            rows[x] = r
    new = [x for x in ("F1", "F2", "F3", "M1", "M2", "M3", "M4") if x in rows]
    a3 = rows.get("A3")
    a3_auc = a3["auc"] if a3 else float("nan")
    passed = [x for x in new if rows[x]["r4pass"] is True and rows[x]["auc"] > a3_auc]
    best = sorted((rows[x] for x in new), key=lambda r: (r["r4pass"] is not True, r["ndeg"], -r["auc"]))[0] if new else None
    best_auc = sorted((rows[x] for x in new), key=lambda r: -r["auc"])[0] if new else None

    L = ["# 第九波 B 报告（机器生成，勿手改）：回退 + 几何一致 / 共识 组合规则", "",
         "判据 = `docs/07` §12.4（= `docs/20` §3）：R1–R5 + **R4 `< 3 条` 不放宽** + B1–B3（B4 板端未测）。",
         "Dev = DTB70 全 70 序列（选规则只看 Dev）；Blind = UAV123 71 条（**只报泛化**）。",
         "🔴 本轮规则是在看过第九波 A 的 Dev 结果之后设计的（**Dev 自适应搜索**）⇒ Dev 数字偏乐观；跑前规格 `docs/20` 跑后未改。", "",
         "## 0. 结论", ""]
    if passed:
        L.append(f"**过门规则：{', '.join(passed)}**（R4 退化 < 3 且 AUC > A3 的 {a3_auc:.2f}）。")
    else:
        L.append(f"**本轮未改进**：7 条规则无一同时满足「R4 退化 < 3 且 AUC > A3 的 {a3_auc:.2f}」。")
    if best:
        L.append(f"- 按（R4 过门 → 退化条数 → AUC）排序最好：**{best['arm']}** = AUC {best['auc']:.2f} / 跟丢 {best['lost']:.2f}% / "
                 f"R4 退化 {best['ndeg']} 条{'（PASS）' if best['r4pass'] else '（FAIL）'}"
                 + (f"；对照 A3 {a3_auc:.2f} / {a3['lost']:.2f}% / {a3['ndeg']} 条，"
                    f"C4a {rows['C4a']['auc']:.2f} / {rows['C4a']['ndeg']} 条，C5a {rows['C5a']['auc']:.2f} / {rows['C5a']['ndeg']} 条"
                    if all(k in rows for k in ("C4a", "C5a")) and a3 else ""))
    if best_auc and best_auc["arm"] != (best["arm"] if best else None):
        L.append(f"- AUC 最高：**{best_auc['arm']}** = {best_auc['auc']:.2f}（退化 {best_auc['ndeg']} 条，"
                 f"{'R4 PASS' if best_auc['r4pass'] else 'R4 FAIL'}）")
    L += ["", "## 1. Dev 全表（DTB70 全 70 序列 / 15777 帧）", ""]
    base.table(L, rows, ["A0", "A0h", "A3", "C4a", "C5a", "F1", "F2", "F3", "M1", "M2", "M3", "M4"])
    L += ["", "R4 退化明细（基线 A0 → 该臂）："]
    for x in ["A3", "C4a", "C5a"] + new:
        if x in rows:
            L.append(f"- **{x}**（{rows[x]['ndeg']} 条）：{rows[x]['deg'] or '无'}")

    L += ["", "## 2. 中间量（来源占比 / 回退片段 / 切换）", "",
          "| 臂 | A3 健康帧占比 | 回退片段数 | 片段长度 p50 / p90 / max | 臂切换次数 | 选中来源占比 |",
          "|:--|--:|--:|:--|--:|:--|"]
    for x in new:
        st = rows[x]["stats"] or {}
        ep = st.get("episodes") or {}
        L.append(f"| {x} | {100.0 * st.get('healthy_frac', float('nan')):.1f}% | {ep.get('n', '—')} | "
                 f"{ep.get('p50', '—')} / {ep.get('p90', '—')} / {ep.get('max', '—')} | {st.get('switches', '—')} | {rows[x]['share'] or '—'} |")
    L.append("")
    L.append("说明：「A3 健康帧占比」= 主臂 `state=TRACK` 且 `norm_score ≥ 0.35`（F3 为 ≥ 0.45）的帧占比；"
             "「回退片段」= 输出来源 ≠ A3 的连续帧。")

    L += ["", "## 3. 逐序列对账", ""]
    for x in new:
        if x not in rows or not a3:
            continue
        r, ref = rows[x], a3
        rescued = [s for s in ref["deg_seqs"] if s not in r["deg_seqs"]]
        broken = [s for s in r["deg_seqs"] if s not in ref["deg_seqs"]]
        still = [s for s in r["deg_seqs"] if s in ref["deg_seqs"]]
        L.append(f"- **{x} vs A3**：救回 {', '.join(rescued) or '无'}；新打崩 {', '.join(broken) or '无'}；仍退化 {', '.join(still) or '无'}")
    L.append("")
    for x in new:
        diff_block(L, a.dev_root, x, "A3", rows)
        if "C4a" in rows:
            diff_block(L, a.dev_root, x, "C4a", rows, limit=4)
        if "C5a" in rows:
            diff_block(L, a.dev_root, x, "C5a", rows, limit=4)

    if a.blind_root:
        bl_r4 = r4map(a.blind_judge)
        brows = {}
        for x in ["A0", "A0h", "A3", "A9", "D1", "C4a", "C5a", "F1", "F2", "F3", "M1", "M4b"]:
            r = base.arm_row(a.blind_root, x, bl_r4)
            if r:
                brows[x] = r
        L += ["", "## 4. Blind 离线泛化（UAV123 71 条；只报、**未用于选规则 / 调阈值**）", ""]
        base.table(L, brows, ["A0", "A0h", "A3", "A9", "D1", "C4a", "C5a", "F1", "F2", "F3", "M1", "M4b"])
        L += ["", "M2 / M3 / M4 需要 A7 / W7 的 Blind 结果（本轮不跑推理）⇒ 不可算。"]

    L += ["", "## 5. 在线成本（必须与结论一起读）", "",
          "离线模拟等价于**每帧同时跑多条独立跟踪路径**（模板固定、裁剪历史各自独立）⇒ 在线实现要 k 条跟踪器实例、推理成本 k×；"
          "F 类也是 **2×**（不是「按需 1.05×」——按需会让回退臂的裁剪历史断档，结果与离线不同）。", "",
          "| 臂 | 在线跟踪器实例数 | 成本 |", "|:--|--:|:--|"]
    for x in new:
        L.append(f"| {x} | {COST.get(x, '?')} | {COST.get(x, '?')}× |")

    L += ["", "## 6. 复现（服务器 `/mnt/data/siping/gimbal_sot/code`，纯 CPU）", "",
          "```bash",
          "bash wave9/run_offline_b.sh dev",
          "bash wave9/run_offline_b.sh blind",
          "python3 wave9/harness_wave9b_report.py --dev-root ../out/harness --dev-judge ../out/harness/judge_wave9b/judge_report.json \\",
          "    --blind-root ../out/harness_blind --blind-judge ../out/harness_blind/judge_blind_wave9b/judge_report.json \\",
          "    --out ../out/harness/wave9b_report.md",
          "```", ""]
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[wave9b_report] wrote {a.out} passed={passed or 'none'} best={best['arm'] if best else None}", flush=True)


if __name__ == "__main__":
    main()
