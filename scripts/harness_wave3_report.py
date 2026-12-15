#!/usr/bin/env python3
"""第三波报告（机器生成，勿手改）：R3 记账修正 + 路径 C 检测器重捕获（A6）+ 片段重渲染。

所有数字都从产物现场读取：
  <root>/<ARM>/metrics_global.json / metrics_per_sequence.csv
  <root>/judge_wave3/judge_report.json
  <root>/clips_wave3/summary.md          （由 harness_clip_summary.py 生成）
  <root>/A3_degraded_mechanism.md       （由 harness_degraded_mechanism.py 生成）

用法（服务器）：
  python3 harness_wave3_report.py --root /mnt/data/siping/gimbal_sot/out/harness \
      --arms A0,A0h,A1,A2,A3,A4,A5,A6 --judge <root>/judge_wave3/judge_report.json \
      --out <root>/wave3_report.md
"""
import argparse
import csv
import json
import os

TUNING = {"Gull2", "Animal1", "Car2", "RcCar6"}


def fnum(v, d=float("nan")):
    try:
        return float(v)
    except Exception:
        return d


def load_json(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def per_seq(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["seq"]: r for r in csv.DictReader(fh)}


def f(v, nd=2):
    if isinstance(v, float):
        return "-" if v != v else f"{v:.{nd}f}"
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--judge", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    root = args.root
    judge = load_json(args.judge)

    g, ps = {}, {}
    for a in arms:
        gp = os.path.join(root, a, "metrics_global.json")
        if os.path.exists(gp):
            g[a] = load_json(gp)
        ps[a] = per_seq(os.path.join(root, a, "metrics_per_sequence.csv"))

    def ms_weighted(a):
        tot_f, tot_ms = 0.0, 0.0
        for r in ps.get(a, {}).values():
            fr, ms = fnum(r.get("frames"), 0), fnum(r.get("ms_per_frame"))
            if ms == ms and fr > 0:
                tot_f += fr
                tot_ms += fr * ms
        return tot_ms / tot_f if tot_f > 0 else float("nan")

    def auc_mean(a, exclude_tuning=False):
        vals = [fnum(r["auc"]) for s, r in ps.get(a, {}).items()
                if not (exclude_tuning and s in TUNING)]
        return sum(vals) / len(vals) * 100 if vals else float("nan")

    L = []
    L.append("# 第三波实测报告：R3 记账修正 + 路径 C 检测器重捕获（A6）")
    L.append("")
    L.append("> 本文件由 `scripts/harness_wave3_report.py` 从产物**现场生成**，勿手改；"
             "判据唯一真值仍是 `docs/07-吊舱harness规格与判据.md`。")
    L.append("")
    L.append(f"- 产物根：`{root}`")
    L.append("- 口径：DTB70 **70 序列 / GT 15 777 帧**，序列等权平均；`ms/帧` = 服务器 RTX 4090 D FP32，**不是板卡**")
    L.append("- 5 条吊舱片段**无 GT** ⇒ 只有 proxy，不参与任何精度结论")
    L.append("")
    L.append("## 1. 全量指标（70 序列）")
    L.append("")
    L.append("| 臂 | 序列数 | AUC | P@20px | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗帧 | 覆盖率 | 重捕命中率 | 假重检率 | 重捕延迟 | ms/帧 |")
    L.append("|" + "---|" * 13)
    for a in arms:
        d = g.get(a)
        if not d:
            continue
        L.append(
            f"| {a} | {d.get('num_sequences', '-')} | {f(fnum(d.get('auc')) * 100)} | "
            f"{f(fnum(d.get('precision')) * 100)} | {f(fnum(d.get('p_norm')) * 100)} | "
            f"{f(fnum(d.get('lost_rate_ce')) * 100)} | {f(fnum(d.get('lost_rate_any')) * 100)} | "
            f"{d.get('total_escape_frames', '-')} | {f(fnum(d.get('coverage')) * 100)} | "
            f"{f(fnum(d.get('recapture_hit_rate')) * 100) if d.get('recapture_hit_rate') is not None else '-'} | "
            f"{f(fnum(d.get('false_redetect_rate')) * 100) if d.get('false_redetect_rate') is not None else '-'} | "
            f"{f(fnum(d.get('recapture_latency_mean')))} | {f(ms_weighted(a))} |")
    L.append("")
    L.append("## 2. 剔除调参集的 66 序列口径（调参集 = Gull2 / Animal1 / Car2 / RcCar6）")
    L.append("")
    L.append("| 臂 | AUC(70) | AUC(66) | Δ vs A0(66) |")
    L.append("|---|---|---|---|")
    base66 = auc_mean("A0", True)
    for a in arms:
        if a not in ps or not ps[a]:
            continue
        a66 = auc_mean(a, True)
        L.append(f"| {a} | {f(auc_mean(a))} | {f(a66)} | {f(a66 - base66)} |")
    L.append("")
    L.append("## 3. 机器判定（`harness_judge.py`）")
    L.append("")
    L.append(f"- 一级红线：**{'PASS' if judge.get('level1_pass') else 'FAIL'}**"
             + (f" → {'; '.join(judge.get('level1_fails', []))}" if judge.get('level1_fails') else ""))
    L.append(f"- 二级帕累托极大集：{', '.join(judge.get('pareto_front', []))}")
    L.append("- 三级：**不做**（业务门未定义）")
    L.append("")
    L.append("| 门 | 结果 | 备注 |")
    L.append("|---|---|---|")
    chk = judge.get("checks", {})
    names = {
        "R1_no_model_change": "R1 不改模型",
        "R2_artifact_format": "R2 产物格式",
        "R3_criterion_source": "R3 判据取数",
        "R4_no_regression": "R4 不退化",
        "R5_coverage_honesty": "R5 覆盖率诚实",
    }
    for k, label in names.items():
        v = chk.get(k, {})
        L.append(f"| {label} | {'PASS' if v.get('pass') else 'FAIL'} | "
                 f"{'; '.join(v.get('problems', [])) if isinstance(v.get('problems'), list) else ''} |")
    L.append("")
    r4 = chk.get("R4_no_regression", {})
    L.append("### R4 逐臂明细")
    L.append("")
    for a, v in r4.get("per_arm", {}).items():
        deg = v.get("degraded_seqs", [])
        if v.get("skipped"):
            L.append(f"- **{a}**：跳过（{v.get('skip_reason', 'coverage<1')})")
            continue
        L.append(f"- **{a}**：AUC {f(v.get('auc'))} vs baseline {f(v.get('base_auc'))}"
                 f"（Δ {f(v.get('delta_pp'))} pp），退化序列 {len(deg)} 条 → {'PASS' if v.get('pass') else 'FAIL'}")
        for d in deg:
            L.append(f"  - {d.get('seq')}: {f(d.get('base'))} → {f(d.get('arm'))}")
    L.append("")
    if judge.get("notes"):
        L.append("### 判定备注")
        L.append("")
        for n in judge["notes"]:
            L.append(f"- {n}")
        L.append("")
    L.append("## 4. 路径 C 检测器 vs 网格滑窗（A6 vs A3）")
    L.append("")
    a3, a6 = g.get("A3", {}), g.get("A6", {})
    if a3 and a6:
        L.append("| 量 | A3（grid） | A6（detector） |")
        L.append("|---|---|---|")
        for label, key, pct in [
            ("AUC", "auc", True), ("P@20px", "precision", True), ("P_Norm", "p_norm", True),
            ("跟丢率(CE)", "lost_rate_ce", True), ("跳出窗帧", "total_escape_frames", False),
            ("重捕触发", "redetect_triggers", False), ("重捕命中", "recapture_ok", False),
            ("假重检", "recapture_false", False),
        ]:
            def val(d):
                v = d.get(key)
                if v is None:
                    return "-"
                return f(fnum(v) * 100) if pct else str(v)
            L.append(f"| {label} | {val(a3)} | {val(a6)} |")
        L.append(f"| 重捕命中率 | {f(fnum(a3.get('recapture_hit_rate')) * 100)} | {f(fnum(a6.get('recapture_hit_rate')) * 100)} |")
        L.append(f"| 假重检率 | {f(fnum(a3.get('false_redetect_rate')) * 100)} | {f(fnum(a6.get('false_redetect_rate')) * 100)} |")
        L.append(f"| 平均重捕延迟(帧) | {f(fnum(a3.get('recapture_latency_mean')))} | {f(fnum(a6.get('recapture_latency_mean')))} |")
        L.append(f"| ms/帧（帧加权） | {f(ms_weighted('A3'))} | {f(ms_weighted('A6'))} |")
        L.append("")
        # Gull2 单序列对照（检测器唯一显著救回的序列）
        for seq in ["Gull2"]:
            r3, r6 = ps.get("A3", {}).get(seq), ps.get("A6", {}).get(seq)
            if r3 and r6:
                L.append(f"- `{seq}` 单序列：A3 AUC {f(fnum(r3['auc']) * 100)} → A6 AUC {f(fnum(r6['auc']) * 100)}"
                         f"（A0 {f(fnum(ps['A0'][seq]['auc']) * 100) if ps.get('A0', {}).get(seq) else '-'}）")
        L.append("")
    L.append("### 4.1 A6 vs A3 逐序列差异（检测器到底改了哪几条）")
    L.append("")
    if ps.get("A3") and ps.get("A6"):
        diffs = []
        for s, r3 in ps["A3"].items():
            r6 = ps["A6"].get(s)
            if not r6:
                continue
            d = (fnum(r6["auc"]) - fnum(r3["auc"])) * 100
            if abs(d) > 1e-9:
                diffs.append((s, fnum(r3["auc"]) * 100, fnum(r6["auc"]) * 100, d,
                              fnum(ps["A0"][s]["auc"]) * 100 if ps.get("A0", {}).get(s) else float("nan")))
        diffs.sort(key=lambda x: -abs(x[3]))
        L.append(f"- 70 条序列里 **A6 与 A3 有差异的只有 {len(diffs)} 条**（其余逐位相同）")
        L.append("")
        L.append("| 序列 | A0 | A3 | A6 | Δ(A6−A3) |")
        L.append("|---|---:|---:|---:|---:|")
        for s, a3, a6, d, a0 in diffs:
            L.append(f"| {s} | {f(a0)} | {f(a3)} | {f(a6)} | {f(d)} |")
        L.append("")
        gain = [x for x in diffs if x[3] > 0]
        loss = [x for x in diffs if x[3] < 0]
        L.append(f"- 变好 {len(gain)} 条 / 变差 {len(loss)} 条 ⇒ **检测器是混合结果**，不是单调改进")
        L.append("")
    L.append("## 5. 5 条吊舱片段（A0 / A3 / A6，无 GT ⇒ 只有 proxy）")
    L.append("")
    clip_md = os.path.join(root, "clips_wave3", "summary.md")
    if os.path.exists(clip_md):
        L.append(f"完整表见 `{clip_md}`（由 `scripts/harness_clip_summary.py` 生成）；要点：")
        L.append("")
        with open(clip_md, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        keep = False
        for ln in lines:
            if ln.startswith("## 2."):
                keep = True
            elif ln.startswith("## 3."):
                keep = False
            if keep:
                L.append(ln)
    else:
        L.append(f"（缺 `{clip_md}`，未生成片段对照）")
    L.append("")
    L.append("## 6. A3 退化序列机理")
    L.append("")
    mech = os.path.join(root, "A3_degraded_mechanism.md")
    if os.path.exists(mech):
        L.append(f"完整表见 `{mech}`（已同步为 `docs/09-A3退化序列机理表.md`）。")
    else:
        L.append(f"（缺 `{mech}`）")
    L.append("")
    L.append("## 7. 局限与未完成（**不得当交付说明**）")
    L.append("")
    L.append("- **未做全网格门限扫描**：只做了受限单变量扫描 + 1 次探索性全 70；🟡 门限未标定")
    L.append("- **R4 容差（退化序列 < 3 条）与业务门（跟丢率 / FAR / 交付线）未定义** ⇒ 判定只能停在二级帕累托")
    L.append("- **DTB70 本轮被当开发集用**（4 序列调参 + 子集扫描）⇒ 表中 AUC **不是无偏泛化估计**")
    L.append("- 板端导出 / 数值对齐 / 板端时延**未做**；`ms/帧` 是服务器 GPU FP32")
    L.append("- 动态模板 / 推理端倍率放大 / 双光混训**需重训**，未做")
    L.append("- 检测器是 COCO `yolov8s`，**域匹配未验证**（吊舱场景类别可能不在 COCO）")
    L.append("")
    L.append("## 8. 复现命令")
    L.append("")
    L.append("```bash")
    L.append("# 服务器（conda env track）")
    L.append("cd /mnt/data/siping/gimbal_sot/code")
    L.append("bash harness_run_arm.sh A3 0     # 臂：跟踪 → OSD → 指标 → 核对 → done.flag")
    L.append("bash harness_run_arm.sh A6 1")
    L.append("GPU=2 ARMS=\"A0 A3 A6\" bash harness_run_clips_wave3.sh")
    L.append("python harness_judge.py --root /mnt/data/siping/gimbal_sot/out/harness \\")
    L.append("    --arms A0,A0h,A1,A2,A3,A4,A5,A6 \\")
    L.append("    --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \\")
    L.append("    --out /mnt/data/siping/gimbal_sot/out/harness/judge_wave3")
    L.append("python harness_clip_summary.py --clips-root /mnt/data/siping/gimbal_sot/out/harness/clips_wave3 \\")
    L.append("    --arms A0,A3,A6 --out /mnt/data/siping/gimbal_sot/out/harness/clips_wave3/summary.md")
    L.append("python harness_degraded_mechanism.py --root /mnt/data/siping/gimbal_sot/out/harness \\")
    L.append("    --arms A0,A1,A2,A3,A6 --base A0 --cand A3 \\")
    L.append("    --out /mnt/data/siping/gimbal_sot/out/harness/A3_degraded_mechanism.md")
    L.append("python harness_wave3_report.py --root /mnt/data/siping/gimbal_sot/out/harness \\")
    L.append("    --arms A0,A0h,A1,A2,A3,A4,A5,A6 \\")
    L.append("    --judge /mnt/data/siping/gimbal_sot/out/harness/judge_wave3/judge_report.json \\")
    L.append("    --out /mnt/data/siping/gimbal_sot/out/harness/wave3_report.md")
    L.append("```")
    L.append("")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {args.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
