#!/usr/bin/env python3
"""第十波 A 报告生成（机器生成，勿手改）：docs/24-第十波A-健康度回退结果.md。

用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：
  python3 wave10/harness_wave10a_report.py --dev-root ../out/harness --dev-judge ../out/harness/judge_wave10a/judge_report.json \
      --blind-root ../out/harness_blind --blind-judge ../out/harness_blind/judge_blind_wave10a/judge_report.json \
      --separability ../out/harness/wave10a_separability.md --out ../out/harness/wave10a_report.md
（主会话把该 md 拷回本地 docs/24。）
"""
import argparse
import json
import os

RULES = [
    ("K1", "once", "100", "0.05 / 0.30 / 0.30", "第 100 帧单向回退"),
    ("K2", "once", "100", "0.10 / 0.50 / 0.50", "第 100 帧单向回退"),
    ("K3", "once", "200", "0.05 / 0.30 / 0.30", "第 200 帧单向回退"),
    ("K4", "once", "200", "0.10 / 0.50 / 0.50", "第 200 帧单向回退"),
    ("K5", "rolling", "100", "0.05 / 0.30 / 0.30", "每 50 帧滚动重判，可切回"),
]
REF = ["A0", "A0h", "A3", "C4a", "C5a", "F3", "M4", "M4b"]


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def gate(root, arm):
    p = os.path.join(root, arm, "business_gate.json")
    if not os.path.isfile(p):
        return None
    g = load(p)
    out = []
    for c in g.get("checks", []):
        cid = str(c.get("id", ""))
        if cid in ("B1", "B2", "B3"):
            out.append("✅" if c.get("pass") else "❌")
    return "".join(out) if out else None


def arm_rows(root, judge, arms):
    r4 = judge["checks"]["R4_no_regression"]["per_arm"]
    rows = []
    for a in arms:
        if a not in r4:
            continue
        d = r4[a]
        st = os.path.join(root, a, "selection_stats.json")
        stj = load(st) if os.path.isfile(st) else {}
        sw = stj.get("n_switched", "-")
        share = stj.get("source_share")
        mg = os.path.join(root, a, "metrics_global.json")
        lost = load(mg).get("lost_rate_ce") if os.path.isfile(mg) else None
        rows.append({"arm": a, "auc": d["auc"], "delta": d["delta_pp"], "deg": len(d["degraded_seqs"]),
                     "pass": d["pass"], "sw": sw, "share": share, "lost": lost, "gate": gate(root, a),
                     "deg_list": [x["seq"] if isinstance(x, dict) else x for x in d["degraded_seqs"]]})
    return rows


def table(rows, with_sw):
    head = "| 臂 | AUC | Δ vs A0 (pp) | 跟丢% | R4 退化 | R4 | B1–B3 |" + (" 切换序列数 | A0h 帧占比 |" if with_sw else "")
    sep = "|:--|--:|--:|--:|--:|:--|:--:|" + ("--:|--:|" if with_sw else "")
    out = [head, sep]
    for r in rows:
        line = (f"| {r['arm']} | {r['auc']:.2f} | {r['delta']:+.2f} | "
                f"{('%.2f' % (r['lost'] * 100)) if r['lost'] is not None else '-'} | {r['deg']} | "
                f"{'PASS' if r['pass'] else 'FAIL'} | {r['gate'] or '-'} |")
        if with_sw:
            sh = r["share"]["A0h"] * 100 if r["share"] and "A0h" in r["share"] else 0.0
            line += f" {r['sw']} | {sh:.1f}% |"
        out.append(line)
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dev-root", required=True)
    p.add_argument("--dev-judge", required=True)
    p.add_argument("--blind-root", required=True)
    p.add_argument("--blind-judge", required=True)
    p.add_argument("--separability", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    dj, bj = load(a.dev_judge), load(a.blind_judge)
    k = [r[0] for r in RULES]
    dev = arm_rows(a.dev_root, dj, [x for x in REF + k if x != "M4b"])
    blind = arm_rows(a.blind_root, bj, [x for x in REF + k if x != "M4"])
    dev_k = [r for r in dev if r["arm"] in k]
    best = min(dev_k, key=lambda r: (r["deg"], -r["auc"]))
    passed = [r for r in dev_k if r["pass"] and r["auc"] > 69.80]
    L = []
    L.append("# 第十波 A · 序列级「健康度回退」离线结果（机器生成）\n")
    L.append("跑前规格：`docs/22-第十波A-序列级健康度回退.md`（跑后未改）。判据 = `docs/07` §12.4 / `harness_judge.py`，R4 `< 3 条` 不放宽。")
    L.append("🔴 本波规则是在看过第八 / 九波 Dev 结果后设计的（Dev 自适应搜索），Dev 数字偏乐观；Blind 只报泛化。\n")
    L.append("## 0. 结论\n")
    if passed:
        L.append(f"**过门**：{', '.join(r['arm'] for r in passed)}（R4 < 3 且 AUC > 69.80）。")
    else:
        L.append(f"**未改进**：K1–K5 无一同时满足「R4 退化 < 3 且 AUC > A3 的 69.80」。按（R4 → 退化条数 → AUC）最好的是 "
                 f"**{best['arm']}**（AUC {best['auc']:.2f} / 退化 {best['deg']} / {'PASS' if best['pass'] else 'FAIL'}）；A3 = 69.80 / 退化 5。")
    L.append(f"一级红线：{'PASS' if dj['level1_pass'] else 'FAIL'}；帕累托极大集（Dev）：{dj.get('pareto_front')}。\n")
    L.append("## 1. 预注册规则\n")
    L.append("| 臂 | 规则 | N | 阈值 amb / frozen / gmc_rej | 时机 |\n|:--|:--|:--|:--|:--|")
    for r in RULES:
        L.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")
    L.append("\n## 2. Dev（DTB70 全 70 序列 / 15777 帧）\n")
    L.append(table(dev, True))
    L.append("\n### R4 退化序列明细（K 臂）\n")
    for r in dev_k:
        L.append(f"- **{r['arm']}**：{r['deg']} 条 {r['deg_list']}")
    L.append("\n## 3. Blind（UAV123 71 条 / 57570 帧；只报泛化，未用于选规则）\n")
    L.append(table(blind, True))
    L.append("\n## 4. 中间量：诊断量区分度 + 漏切 / 误切\n")
    with open(a.separability, encoding="utf-8") as fh:
        sep_txt = fh.read()
    sep_txt = sep_txt.split("## 3. 逐序列明细")[0].replace("# 第十波 A 中间量：诊断量区分度 + 漏切 / 误切（机器生成）", "").strip()
    sep_txt = sep_txt.replace("## 1. 诊断量区分度", "### 4.1 诊断量区分度").replace("## 2. 逐规则命中", "### 4.2 逐规则命中")
    L.append(sep_txt)
    L.append("\n## 5. 复现（服务器 `/mnt/data/siping/gimbal_sot/code`，纯 CPU）\n")
    L.append("```bash\nbash wave10/run_offline_health.sh dev\nbash wave10/run_offline_health.sh blind\n"
             "python3 wave10/health_separability.py --root ../out/harness --judge ../out/harness/judge_wave10a/judge_report.json --arms K1,K2,K3,K4,K5 --out ../out/harness/wave10a_separability.md\n"
             "python3 wave10/harness_wave10a_report.py --dev-root ../out/harness --dev-judge ../out/harness/judge_wave10a/judge_report.json --blind-root ../out/harness_blind --blind-judge ../out/harness_blind/judge_blind_wave10a/judge_report.json --separability ../out/harness/wave10a_separability.md --out ../out/harness/wave10a_report.md\n```")
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L[:34]))


if __name__ == "__main__":
    main()
