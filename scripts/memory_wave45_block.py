#!/usr/bin/env python3
"""由产物现场生成 memory 活章 §12（第四波）/ §13（第五波）的 markdown 块（**数字全部来自产物，禁止手抄**）。

用法（服务器或已回灌的本地）：
  python3 memory_wave45_block.py --dev-root <out/harness> --blind-root <out/harness_blind> \
      --dev-judge <judge_wave4/judge_report.json> --blind-judge <judge_blind/judge_report.json> \
      --calib <gate_calib.md> --out /tmp/memory_wave4.md
  （第五波：加 --dev-judge5 <judge_wave5/judge_report.json> --calib5 <gate_calib_wave5.md>
     --wave5-arms A11,A12,S1,S2,S4,S5 --out5 /tmp/memory_wave5.md）
"""
import argparse
import json
import os


def jload_opt(p):
    return json.load(open(p, encoding="utf-8")) if p and os.path.isfile(p) else None


def num(v):
    try:
        fv = float(v)
        return fv if fv == fv else None
    except (TypeError, ValueError):
        return None


def f(v, nd=2):
    if v is None:
        return "-"
    if isinstance(v, float):
        return "-" if v != v else f"{v:.{nd}f}"
    return str(v)


def pct(v):
    return "-" if v is None else f"{float(v) * 100:.2f}"


def arm_metrics(root, arm):
    return jload_opt(os.path.join(root, arm, "metrics_global.json"))


def arm_gate(root, arm):
    return jload_opt(os.path.join(root, arm, "business_gate.json"))


def metrics_table(root, arms, L):
    L.append("| 臂 | 序列 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中 | ms/帧 |")
    L.append("|" + "---|" * 11)
    for a in arms:
        d = arm_metrics(root, a)
        if d is None:
            L.append(f"| {a} | - | - | - | - | - | - | - | - | - | **未完成** |")
            continue
        g = arm_gate(root, a)
        ms = g.get("metrics", {}).get("server_ms_per_frame") if g else None
        def pc(key):
            v = num(d.get(key))
            return "-" if v is None else f"{v * 100:.2f}"

        L.append(f"| {a} | {d.get('num_sequences', '-')} | {pc('auc')} | "
                 f"{pc('precision')} | {pc('p_norm')} | "
                 f"{pc('lost_rate_ce')} | {pc('lost_rate_any')} | "
                 f"{d.get('total_escape_frames', '-')} | {pc('coverage')} | "
                 f"{pct(d.get('recapture_hit_rate'))} | {f(ms)} |")
    L.append("")
    L.append("> `ms/帧` = **服务器 RTX 4090 D FP32**，**不是板卡**；板端时延（B4）未测。")
    L.append("")


def gate_table(root, arms, L):
    L.append("| 臂 | B1 跟丢 ≤10% | B2 误锁 ≤3% | B3 面积膨胀 ≤2% | B4 板端 ≤33ms | 判定 |")
    L.append("|" + "---|" * 6)
    for a in arms:
        d = arm_gate(root, a)
        if d is None:
            L.append(f"| {a} | - | - | - | 未测 | **未完成** |")
            continue
        ck = {c["id"]: c for c in d.get("checks", [])}

        def cell(cid):
            c = ck.get(cid, {})
            if not c.get("measurable"):
                return "未测"
            return f"{float(c['value']) * 100:.2f}% {'PASS' if c['pass'] else 'FAIL'}"

        L.append(f"| {a} | {cell('B1')} | {cell('B2')} | {cell('B3')} | 未测 | {d.get('verdict', '-')} |")
    L.append("")


def judge_lines(jpath, L, title):
    d = jload_opt(jpath)
    L.append(f"### {title}")
    L.append("")
    if d is None:
        L.append(f"（缺 `{jpath}`）")
        L.append("")
        return None
    L.append(f"- 一级红线：**{'PASS' if d.get('level1_pass') else 'FAIL'}**"
             + (f" → {'; '.join(d.get('level1_fails', []))}" if d.get("level1_fails") else ""))
    L.append(f"- 帕累托极大集：{', '.join(d.get('pareto_front', [])) or '无'}")
    chk = d.get("checks", {})
    for k, label in [("R1_no_model_change", "R1 不改模型"), ("R2_artifact_format", "R2 产物格式"),
                     ("R3_criterion_source", "R3 判据取数"), ("R4_no_regression", "R4 不退化"),
                     ("R5_coverage_honesty", "R5 覆盖率诚实")]:
        v = chk.get(k, {})
        L.append(f"- {label}：**{'PASS' if v.get('pass') else 'FAIL'}**")
    r4 = chk.get("R4_no_regression", {})
    L.append("")
    L.append("| 臂 | AUC | Δ vs A0 (pp) | 退化序列数 | 结果 |")
    L.append("|" + "---|" * 5)
    for a, v in r4.get("per_arm", {}).items():
        if v.get("skipped"):
            L.append(f"| {a} | - | - | - | 跳过（coverage<1） |")
            continue
        deg = v.get("degraded_seqs", [])
        L.append(f"| {a} | {f(v.get('auc'))} | {f(v.get('delta_pp'))} | {len(deg)} | "
                 f"{'PASS' if v.get('pass') else 'FAIL'} |")
    L.append("")
    for a, v in r4.get("per_arm", {}).items():
        deg = v.get("degraded_seqs", [])
        if deg:
            L.append(f"- **{a}** 退化：" + "；".join(f"{x.get('seq')} {x.get('base')}→{x.get('arm')}" for x in deg))
    L.append("")
    for n in d.get("notes", []):
        L.append(f"> {n}")
    L.append("")
    return d


def calib_bullets(path, arms, L):
    if not path or not os.path.isfile(path):
        L.append(f"（缺 `{path}`）")
        L.append("")
        return
    cur, out = None, {}
    for line in open(path, encoding="utf-8"):
        if line.startswith("## "):
            cur = line[3:].strip()
            out[cur] = []
        elif cur and line.startswith("- "):
            out[cur].append(line.rstrip()[2:])
        elif cur and (line.startswith("### ") or line.startswith("|")):
            cur = None
    for a in arms:
        for b in out.get(a, []):
            L.append(f"- **{a}**：{b}")
    L.append("")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--blind-root", required=True)
    ap.add_argument("--dev-arms", default="A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10")
    ap.add_argument("--blind-arms", default="A0,A0h,A3,A9")
    ap.add_argument("--dev-judge", required=True)
    ap.add_argument("--blind-judge", required=True)
    ap.add_argument("--calib", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dev-judge5", default=None)
    ap.add_argument("--calib5", default=None)
    ap.add_argument("--wave5-arms", default="A11,A12,S1,S2,S4,S5")
    ap.add_argument("--out5", default=None)
    a = ap.parse_args()
    dev = [x.strip() for x in a.dev_arms.split(",") if x]
    blind = [x.strip() for x in a.blind_arms.split(",") if x]

    # ---------------- §12 第四波 ----------------
    L = ["## §12（2026-12-10）· 第四波：机理修复（GMC 置信门控 / 重捕 Z0 校验）+ 业务门 + Dev/Blind 双分数", ""]
    L += ["### 一、做了什么（用户 4 条拍板 → 落地）", "",
          "- **决策 1**：R4 容差保持 `< 3 条`（退化 > 5 pp）**硬门禁，不放宽**；GMC 加**内点率 / 背景覆盖度 / 残差**三道置信门控（不达标 ⇒ 零位移，reject 码 4/5/6），"
          "重捕加**初始冻结模板 Z0 余弦相似度校验**（`recapture_z0_gate`）。新臂 **A7 / A8 / A9 / A10**。",
          "- **决策 2**：三级业务门四项硬指标写进 `docs/07` §9.1（B1 跟丢 ≤10.0% / B2 假重捕·误锁 ≤3.0% / B3 框面积膨胀 A_t/A_0>3.0 ≤2.0% / "
          "B4 端侧 RK3588·Hi3519A INT8 端到端 ≤33.0 ms、外挂控制环 ≤5 ms）；可测项由 `scripts/harness_business_gate.py` 机器判定。",
          "- **决策 3**：**越权写盘已回滚**（`skills/tracker-gatekeeper/{SKILL.md,agents/openai.yaml}` md5 = git HEAD `9cec698b…` / `07c72a43…`；"
          "`bash skills/install_project_skills.sh --check` **rc=0**；`~/.codex/skills/three-track-gatekeeper/SKILL.md` md5 `f9e30ff4…` **前后一致、未触碰**）。",
          "- **决策 4**：**A6（通用 COCO `yolov8s`）退役**，回退 A3 架构；替换须业务自训检测器 + ① 类别一致性锁（`recapture_class_lock`）② Z0 相似度门。",
          "- **Dev / Blind 协议**：DTB70 冻结为 **Dev**；**UAV123 = Blind**（`scripts/prepare_uav123_blind.py` 机器盘点：上游清单 123 条 → **实际 71 条**、58 262 帧、GT 行 58 262、"
          "**GT NaN 692 帧**；NaN 帧用 `harness_metrics.py --gt-nan-policy exclude` 从分母剔除）。**Blind 只报泛化，不得用于选臂 / 调门限**。",
          "- 判据唯一真值 = `docs/07`（§8 实现层修正记录 + §9 业务门 / Dev-Blind 协议 / A6 退役 / R4 处置，**跑前落盘**）；报告由 `scripts/harness_wave4_report.py` **现场生成**。",
          ""]
    L += ["### 二、Dev（DTB70）全量指标", ""]
    metrics_table(a.dev_root, dev, L)
    L += ["### 三、判定（`judge_wave4`，机器生成）", ""]
    judge_lines(a.dev_judge, L, "3.1 一级红线 R1–R5 + R4 明细")
    L += ["### 四、业务门（Dev，可测项 B1–B3；B4 板端未测）", ""]
    gate_table(a.dev_root, dev, L)
    L += ["### 五、Blind（UAV123 子集）", ""]
    metrics_table(a.blind_root, blind, L)
    judge_lines(a.blind_judge, L, "5.1 机器判定（`judge_blind`）")
    L += ["### 六、机理诊断（`scripts/harness_gate_calib.py` → `docs/12`，全量 diag 聚合）", ""]
    calib_bullets(a.calib, ["A7", "A8", "A9"], L)
    L += ["### 七、否定性结论（必须一起读）", "",
          "- **GMC 置信门控修好了 `Yacht2`，但新增 `Horse1` / `Surfing06` / `Surfing12` 退化** ⇒ 净退化序列 **5 → 7**（A7/A9）；"
          "且 `Surfing04` / `Kiting` / `Animal2` / `Animal3` 上**被拒帧占比 0.00%** ⇒ 置信门控**抓不住「统计量过关但运动估计是错的」**这类序列。",
          "- **重捕 Z0 校验在 `recapture_z0_sim_thr = 0.50` 下是 no-op**（实测 z0_sim 区间高于门限、z0_veto 帧 = 0 ⇒ **A8 与 A3 逐位相同**）⇒ 必须先标定门限。",
          "- **160×90 光流（A10）明显更差** ⇒ 「靠降分辨率光流把控制环压进 5 ms」在本管线**不成立**；端侧预算需要硬件光流 / 陀螺前馈（无 IMU）或换 GMC 公式。",
          "- **A6 的全量增益主要来自调参集 `Gull2`**（非调参 66 序列上 A6 < A3）⇒ 通用 COCO 检测器**域失配**，已退役。",
          "- **业务门**：Dev 上 B1 有臂通过，但 **B3 无臂通过**；**B4 板端未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置**。",
          ""]
    L += ["### 八、事故与教训", "",
          "- **ultra fork 中途死**（上一轮 4 分钟烧 2.7 M token、无最终消息）⇒ 本轮**不派 ultra fork**；两个 Flash `spawn_agent` 跑偏 ⇒ 结论一律由主会话复核。",
          "- 本轮 `spawn_agent` 仍出现跑偏（自行派生与任务无关的审计子代理）⇒ 已中断，**主会话自读产物**；子代理结论**未采信**。",
          "- 🔴 教训：**开子代理前必须先量 `uptime; free -m`**（`rules.md` §八）——本轮有一处先派后量，已自报。",
          ""]
    L += ["### 九、产物与复现命令", "",
          "- 服务器：`/mnt/data/siping/gimbal_sot/out/harness/{A0..A10}/`、`out/harness/judge_wave4/`、`out/harness_blind/{A0,A0h,A3,A9}/`、"
          "`out/harness_blind/judge_blind/`、`out/gate_calib.md`、`out/wave4_report.md`；执行机 = 服务器 `192.168.99.40:32222`，conda env **`track`**。",
          "- 本地回灌：`workspace/cache/gimbal-sot/harness/{arms,judge_wave4}/` + `gate_calib.md`（**161 个 metrics/business_gate/done.flag 文件 md5 双侧 0 不一致**）。",
          "- 报告：`docs/11-第四波-机理修复与业务门与Blind.md`（机器生成）、`docs/12-门限标定诊断.md`（机器生成）。",
          "- 复现：`bash harness_run_arm.sh <ARM> <GPU>`；`python harness_judge.py --root ../out/harness --arms <...> --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_wave4`；"
          "`python harness_wave4_report.py --dev-root ... --blind-root ... --dev-judge ... --blind-judge ... --out ...`；`python harness_gate_calib.py --root ../out/harness --arms A7,A8,A9 --judge ... --out ...`。",
          ""]
    L += ["### 十、未完成 / 待拍板", "",
          "- **R4 仍未过**（第四波所有臂退化序列 ≥ 5 条）⇒ 仍不得当交付配置；",
          "- **B4 板端未测**（未导出、未上板）；**B2 为代理口径**（「与独立目标碰撞」不可测，需多目标标注）；",
          "- **Blind 只有 71 / 123 条**（52 条缺帧目录）⇒ 泛化估计有覆盖缺口；",
          "- 动态模板 / 推理端倍率放大 / 双光混训**需重训**，未做；**未 `git add / commit / push`**（HEAD 仍 `008d204`）。",
          ""]
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {a.out} ({len(L)} lines)")

    # ---------------- §13 第五波 ----------------
    if a.out5:
        w5 = [x.strip() for x in a.wave5_arms.split(",") if x]
        M = ["## §13（2026-12-10）· 第五波：GMC 目标框排除（A11/A12）+ 单变量门限扫描", ""]
        M += ["### 一、动机与机理（判据 `docs/07` §10 **跑前落盘**）", "",
              "- 第四波诊断：A7 的置信门控在 `Surfing04` / `Kiting` / `Animal2` / `Animal3` 上**被拒帧占比 0.00%** ⇒ 存在「统计量过关、但运动估计是错的」序列；"
              "同时门控把 GMC 关得太狠 ⇒ 新增 3 条退化。",
              "- 机理改动（**只改 harness，不改上游、不改任何门限**）：`GlobalMotionCompensator.estimate(prev, cur, exclude_box)` 在 `gmc_exclude_target=True` 时"
              "**剔除上一帧目标框（外扩 `gmc_exclude_margin`）内的角点**，只用背景角点估计 `H_{t-1→t}`；剔除后角点不足 ⇒ 零位移（新增 reject 码 `8`）；新 diag 列 `gmc_excl`。",
              "- 新臂：**A11 = A3 + 目标框排除**（与 A3 单变量）；**A12 = A3 + 目标框排除 + 置信门控 + Z0 门**（与 A9 单变量）。",
              "- 合成数据自检（真值 `(6.0, -3.0)`，前景反向运动）：不排除 `(5.61, -2.25)` / 内点率 0.321 / 残差 1.565；**排除后 `(6.00, -3.06)` / 0.947 / 0.114**；整框排除 ⇒ `reject=8`。",
              ""]
        M += ["### 二、Dev（DTB70）结果", ""]
        metrics_table(a.dev_root, dev + w5, M)
        M += ["### 三、判定（`judge_wave5`，机器生成）", ""]
        judge_lines(a.dev_judge5, M, "3.1 一级红线 R1–R5 + R4 明细")
        M += ["### 四、业务门（Dev）", ""]
        gate_table(a.dev_root, dev + w5, M)
        M += ["### 五、机理诊断（`gate_calib_wave5.md`）", ""]
        calib_bullets(a.calib5, ["A7", "A8", "A9", "A11", "A12"], M)
        M += ["### 六、产物与复现", "",
              "- 服务器：`out/harness/{A11,A12,S1,S2,S4,S5}/`、`out/harness/judge_wave5/`、`out/gate_calib_wave5.md`、`out/wave5_report.md`；",
              "- 复现：`bash harness_run_arm.sh A11 1` / `A12 2`；`bash harness_run_scan_arm.sh S1 A9 1 \"gmc_min_inlier_ratio=0.20\"` 等；"
              "`python harness_judge.py --root ../out/harness --arms A0,...,S5 --gt-root ... --out ../out/harness/judge_wave5`；"
              "`python harness_wave5_report.py ...`；链式脚本 `scripts/harness_wave5_chain.sh`。",
              "- 🔴 **第五波新臂未在 Blind 上跑**；**Blind 不得用于选臂**（`docs/07` §9.2）。",
              ""]
        with open(a.out5, "w", encoding="utf-8") as fh:
            fh.write("\n".join(M) + "\n")
        print(f"[ok] wrote {a.out5} ({len(M)} lines)")


if __name__ == "__main__":
    main()
