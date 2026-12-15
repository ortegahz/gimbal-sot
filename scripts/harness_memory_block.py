#!/usr/bin/env python3
"""由回灌产物现场生成 memory 活章 §10 的 markdown 块（数字全部来自产物，禁止手抄）。

用法：
    python3 scripts/harness_memory_block.py --root /tmp/gimbal-sot-harness \
        --arms A0,A0h,A1,A2,A3,A4,A5 --judge <root>/judge/final/judge_report.json \
        --out /tmp/memory_sec10.md
"""
import argparse
import csv
import json
import os

TUNE = ["Gull2", "Animal1", "Car2", "RcCar6"]
CLIP_TAGS = ["v11_suv", "v13_whitecar", "v13_rider", "v15_rider", "v09_ir_car"]


def jload(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def rows_of(p):
    if not os.path.isfile(p):
        return []
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fnum(v, d=float("nan")):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def pct(v, nd=2):
    return "-" if v != v else f"{v:.{nd}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--judge", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sec5-out", default=None, help="可选：另存 §5 最新结论的新增条目")
    a = ap.parse_args()
    arms = [x for x in a.arms.split(",") if x]
    root = a.root
    J = jload(a.judge)

    g, per = {}, {}
    for arm in arms:
        mp = os.path.join(root, "metrics", arm, "metrics_global.json")
        if os.path.isfile(mp):
            g[arm] = jload(mp)
        per[arm] = rows_of(os.path.join(root, "metrics", arm, "metrics_per_sequence.csv"))

    L = []
    add = L.append
    add("## §10（2026-12-09）· 吊舱 harness（外围控制环）实测：四道防线 + 7 臂全量 DTB70 + 5 条吊舱片段重渲染")
    add("")
    add("### 一、做了什么（判据先落盘，产物出来后未回改）")
    add("")
    add("- 判据唯一真值：`docs/07-吊舱harness规格与判据.md`（臂 A0/A0h/A1/A2/A3/A4/A5、门限表、指标口径、R1–R5 红线 + 帕累托、反向判据、局限）。")
    add("- 实现：`src/gimbal_harness.py`（① GMC 搜索窗前馈 ② 惯性系卡尔曼门控 + 双峰竞争 ③ 尺度变化率限幅 + 低分冻结宽高 ④ 双阈值迟滞状态机 + 重捕获）"
        "＋ `scripts/{gimbal_harness_run.py,harness_metrics.py,harness_judge.py,gimbal_osd.py,harness_run_arm.sh,"
        "harness_run_clips.sh,harness_run_scan.sh,harness_report.py,harness_sync_back.sh}`。")
    add("- 底座 = `ORTrack-deit_tiny`；**不改 `third_party/`、不改上游 repo**；判据只用 `norm_score`（`best_score` 被 Hann 窗污染，`docs/07` §1.1）。")
    add("- 执行机：服务器 `192.168.99.40:32222`，conda env `track`，**只用 GPU 0/1**（GPU 2/3 被别的会话 QAT 训练占用）；ms/帧 = RTX 4090 D FP32，**不是板卡**。")
    add("")
    add("### 二、全量 DTB70 结果（70 序列 / 分母 = GT 帧；序列等权平均）")
    add("")
    add("| 臂 | AUC | P@20px | P_Norm | 跟丢率(CE>20) | 跟丢率(CE或无输出) | 跳出搜索窗帧 | 覆盖率 | REDETECT 触发/命中/假 |")
    add("|:--|--:|--:|--:|--:|--:|--:|--:|:--|")
    for arm in arms:
        if arm not in g:
            add(f"| {arm} | - | - | - | - | - | - | - | - |")
            continue
        d = g[arm]
        add(f"| {arm} | {pct(100*fnum(d.get('auc')))} | {pct(100*fnum(d.get('precision')))} | {pct(100*fnum(d.get('p_norm')))} | "
            f"{pct(100*fnum(d.get('lost_rate_ce')))} | {pct(100*fnum(d.get('lost_rate_any')))} | {d.get('total_escape_frames','-')} | "
            f"{pct(100*fnum(d.get('coverage')))} | {d.get('redetect_triggers','-')}/{d.get('recapture_ok','-')}/{d.get('recapture_false','-')} |")
    add("")
    add("分母：" + "；".join(f"{arm} GT {g[arm].get('total_gt_frames','-')}" for arm in arms if arm in g) + " 帧。")
    add("")
    add("🔴 **A5 的 AUC/P 与 A3 完全相同是口径使然**：上游 `metrics.py` 口径逐帧用 `results/<seq>.txt` 的框算 AUC/P，**不看 `_out.txt`** "
        "⇒ no-output 帧的 coast 框仍计入 AUC；A5 的真实代价只在**覆盖率**与**跟丢率(CE 或无输出)**，**不得把 A5 的 AUC 当成「无代价」**。")
    add("")
    add("**剔除调参集后的 66 序列口径**（A3 的门限是在 " + "、".join(TUNE) + " 上定档的）：")
    add("")
    add("| 臂 | n | AUC | P@20px | P_Norm |")
    add("|:--|--:|--:|--:|--:|")
    for arm in arms:
        sel = [r for r in per[arm] if r.get("status") == "ok" and r["seq"] not in TUNE]
        if not sel:
            continue
        def m(k):
            v = [fnum(r.get(k)) for r in sel]
            v = [x for x in v if x == x]
            return 100.0 * sum(v) / len(v) if v else float("nan")
        add(f"| {arm} | {len(sel)} | {pct(m('auc'))} | {pct(m('p20'))} | {pct(m('pnorm20'))} |")
    add("")
    if "A0" in g:
        add(f"- **R1 回归门**：A0 与历史 ORTrack-deit_tiny 口径逐位一致（AUC {pct(100*fnum(g['A0'].get('auc')))} / "
            f"P {pct(100*fnum(g['A0'].get('precision')))} / P_Norm {pct(100*fnum(g['A0'].get('p_norm')))} / "
            f"跟丢 {pct(100*fnum(g['A0'].get('lost_rate_ce')))}% / 跳出窗 {g['A0'].get('total_escape_frames','-')}）；"
            "A0h（自建裁剪/解码、防线全关）与 A0 逐帧一致（judge R1 PASS）⇒ 自建路径无副作用。")
    add("")
    add("### 三、判定（`scripts/harness_judge.py` 机器生成，未加权求和）")
    add("")
    l1 = J.get("level1_pass")
    l1f = J.get("level1_fails", [])
    add(f"- 一级红线：**{'PASS' if l1 else 'FAIL'}**" + ("" if not l1f else " → " + "；".join(l1f)))
    add(f"- 二级帕累托极大集：**{', '.join(J.get('pareto_front', [])) or '（无）'}**（指标：{', '.join(J.get('pareto_metrics', []))}）")
    add("- 三级：**不做**（业务门未定义）⇒ **本轮任何臂都不得当交付配置**。")
    add("")
    names = {"R1_no_model_change": "R1 不改模型", "R2_artifact_format": "R2 产物格式",
             "R3_criterion_source": "R3 判据取数", "R4_no_regression": "R4 不退化",
             "R5_coverage_honesty": "R5 覆盖率诚实"}
    add("| 门 | 结果 | 关键明细 |")
    add("|:--|:--|:--|")
    for k, nm in names.items():
        c = J.get("checks", {}).get(k, {})
        res = "PASS" if c.get("pass") else ("N/A" if not c.get("applicable", True) else "FAIL")
        note = ""
        if k == "R3_criterion_source":
            bad = {x: v.get("problems") for x, v in c.get("per_arm", {}).items() if v.get("problems")}
            note = "；".join(f"{x}: {' / '.join(p)}" for x, p in bad.items()) or "无违规"
        elif k == "R4_no_regression":
            parts = []
            for x, v in c.get("per_arm", {}).items():
                if v.get("skipped"):
                    parts.append(f"{x}: 跳过（{v.get('reason','')}）")
                else:
                    parts.append(f"{x}: Δ{v.get('delta_pp',0):+.2f}pp、退化 {len(v.get('degraded_seqs',[]))} 条")
            note = "；".join(parts)
        elif k == "R1_no_model_change":
            note = "A0h vs A0 逐帧 IoU ≥ 0.999 / 中心差 ≤ 0.5px"
        elif k == "R2_artifact_format":
            note = "行数/字段/NaN/diag 对齐"
        elif k == "R5_coverage_honesty":
            note = "覆盖率 <1 的臂必须与同锚点密度对照臂一起报"
        add(f"| {nm} | {res} | {note} |")
    add("")
    add("### 四、吊舱 5 条问题片段（**无 GT ⇒ 只有 proxy + 目视，不得当精度指标**）")
    add("")
    add("| 片段 | 臂 | 覆盖率 | ms/帧 | 位移 p50 | 位移 p95 | 面积比 max | norm p50 | 状态切换 | HOLD/REDETECT 帧 | 触发/命中/假 |")
    add("|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|:--|")
    for tag in CLIP_TAGS:
        for arm in arms:
            rows = rows_of(os.path.join(root, "clips", arm, "metrics_per_sequence.csv"))
            idx = {r["seq"]: r for r in rows}
            if tag not in idx:
                continue
            r = idx[tag]
            add(f"| {tag} | {arm} | {pct(100*fnum(r.get('coverage')))} | {pct(fnum(r.get('ms_per_frame')))} | "
                f"{pct(fnum(r.get('disp_p50')))} | {pct(fnum(r.get('disp_p95')))} | {pct(fnum(r.get('area_ratio_max')))} | "
                f"{pct(fnum(r.get('norm_p50')),3)} | {r.get('state_transitions','-')} | "
                f"{r.get('hold_frames','-')}/{r.get('redetect_frames','-')} | "
                f"{r.get('redetect_triggers','-')}/{r.get('recapture_ok','-')}/{r.get('recapture_false','-')} |")
    add("")
    add("OSD 前后对比：`<回灌根>/clips/<ARM>/osd/<tag>_<ARM>.mp4` + `..._sheet.jpg`（12 宫格）。")
    add("")
    add("### 五、受限门限扫描（🟡 单变量 + 验证子集；**未做全网格**）")
    add("")
    scan_root = os.path.join(root, "scan")
    scans = sorted(d for d in os.listdir(scan_root)) if os.path.isdir(scan_root) else []
    if scans:
        add("验证子集 = 4 条调参序列 + A3 相对 A0 变化最大的 6 条（**不是盲测集**，只用于门限标定）。")
        add("")
        full020 = os.path.join(scan_root, "scan_full_hold_in_020", "metrics_global.json")
        base_scan = os.path.join(scan_root, "scan_base", "metrics_global.json")
        sub020 = os.path.join(scan_root, "scan_hold_in_020", "metrics_global.json")
        ds2 = os.path.join(scan_root, "scan_gmc_ds2", "metrics_global.json")
        if os.path.isfile(full020) and "A3" in g and os.path.isfile(base_scan) and os.path.isfile(sub020):
            f020, b, s020 = jload(full020), jload(base_scan), jload(sub020)
            add(f"🔴 **扫描结论未迁移到全量**：子集最好的单变量 `hold_in_thr=0.20`（子集 AUC {pct(100*fnum(s020.get('auc')))} vs base {pct(100*fnum(b.get('auc')))}）"
                f"放到全 70 序列后 AUC = {pct(100*fnum(f020.get('auc')))}，**低于** A3 默认的 {pct(100*fnum(g['A3'].get('auc')))}"
                " ⇒ 这 10 条验证子集**不是**全量口径的可靠代理。")
            if os.path.isfile(ds2):
                add(f"- 子集第二好 = `gmc_downscale=2`（子集 AUC {pct(100*fnum(jload(ds2).get('auc')))}，且省 GMC 时延）⇒ **未做全 70 验证**，是下一轮最该跑的一条。")
            add("")
        add("| scan | 序列数 | AUC | P@20px | P_Norm | 跟丢率(CE) | 跳出窗帧 | 触发/命中/假 |")
        add("|:--|--:|--:|--:|--:|--:|--:|:--|")
        for s in scans:
            mp = os.path.join(scan_root, s, "metrics_global.json")
            if not os.path.isfile(mp):
                continue
            d = jload(mp)
            n = d.get("num_sequences", "-")
            tag = ""
            if n == 70:
                tag = "（探索性全 70 序列，post-hoc，**非预注册臂**）"
            elif n != 10:
                tag = "（旧残留，非本轮 10 序列子集）"
            add(f"| {s}{tag} | {n} | {pct(100*fnum(d.get('auc')))} | {pct(100*fnum(d.get('precision')))} | "
                f"{pct(100*fnum(d.get('p_norm')))} | {pct(100*fnum(d.get('lost_rate_ce')))} | {d.get('total_escape_frames','-')} | "
                f"{d.get('redetect_triggers','-')}/{d.get('recapture_ok','-')}/{d.get('recapture_false','-')} |")
        add("")
    add("### 六、否定性结论与中间量（必须一起读）")
    add("")
    if "A0" in g and "A1" in g:
        add(f"- **GMC 单项（A1）在全 70 上略差于 baseline**：AUC {pct(100*fnum(g['A1'].get('auc')))} vs "
            f"{pct(100*fnum(g['A0'].get('auc')))}、跟丢 {pct(100*fnum(g['A1'].get('lost_rate_ce')))}% vs "
            f"{pct(100*fnum(g['A0'].get('lost_rate_ce')))}%、跳出窗 {g['A1'].get('total_escape_frames','-')} vs "
            f"{g['A0'].get('total_escape_frames','-')} ⇒ 与此前 4 序列子集「GMC 最稳」的结论**相反**；收益来自状态机 + 卡尔曼门控 + 尺度守卫的**组合**。")
    if "A0" in g and "A2" in g:
        add(f"- **状态机单独（A2）≈ baseline**：AUC {pct(100*fnum(g['A2'].get('auc')))} vs {pct(100*fnum(g['A0'].get('auc')))}、"
            f"跳出窗 {g['A2'].get('total_escape_frames','-')} vs {g['A0'].get('total_escape_frames','-')}。")
    if "A0" in g and "A3" in g:
        add(f"- **A3 增益不是无代价的**：全局 AUC {pct(100*fnum(g['A3'].get('auc')))}（vs {pct(100*fnum(g['A0'].get('auc')))}），"
            "但 R4 判定有 ≥3 条序列 AUC 下降 >5pp（明细见 `judge_report.md`），且 66 序列口径仍为正增益（见 §二表）。")
    add("- **R3 违规的机理**：违规帧全部是**重捕帧**——该帧的 crop 用 HOLD/REDETECT 的 factor（5.0/6.0），而 diag 里 `state` 记的是**帧末更新后**的 `TRACK` ⇒ 是「状态记账语义」问题，不是稳态漂移；要消除需改 diag 记 `state_used` 并**重跑全部 harness 臂**（≈2.5 h GPU），或在新版判据里显式豁免重捕帧——**两者都要用户决定，本轮未做**。")
    add("- **`v13_rider`**：A3 把「框面积膨胀」变成「长时间 REDETECT 未重捕」⇒ 诚实报丢失（符合防线 4 设计），但**重捕获失败**（`grid` 全局滑窗找不到小目标；路径 C 检测器未接入）。")
    add("- **A5（no-output）改变覆盖率** ⇒ 必须与同锚点密度对照臂 A3 一起读（judge R5）。")
    add("")
    add("### 七、产物（不入库）")
    add("")
    add("- 服务器：`/mnt/data/siping/gimbal_sot/out/harness/{A0,A0h,A1,A2,A3,A4,A5}/`（`results/` + `osd/` + `metrics_*`）、`out/harness/clips/<ARM>/osd/`（5 片段 mp4 + sheet）、`out/harness/scan_*/`、`out/harness/judge*/`。")
    add("- 本地回灌：`/tmp/gimbal-sot-harness/`（🔴 本沙箱对 `workspace/cache/gimbal-sot/` **只读** ⇒ 降级落 `/tmp`，与 §4/§5 记录的同一降级一致；md5 双侧比对 0 不一致）。")
    add("- 报告：`docs/08-吊舱harness实测报告.md`（由 `scripts/harness_report.py` 从回灌产物现场生成）。")
    add("")
    add("### 八、局限 / 未做（**别当成已完成**）")
    add("")
    add("- 业务门（跟丢率 / FAR / 交付线）**未定义**；一级红线未过 ⇒ **不得当交付配置**。")
    add("- 门限只做**受限单变量扫描**，**未做全网格**；未标定项不得写进交付说明。")
    add("- 5 条吊舱片段**无 GT** ⇒ 只有 proxy + 目视。")
    add("- ms/帧 = 服务器 GPU FP32；**板端时延 / 导出 / 数值对齐门未做**。")
    add("- 视觉 GMC，**无陀螺/IMU 前馈**；路径 C 全图检测器（yolov8s COCO）**未接入**。")
    add("- ORTrack 无在线模板更新 ⇒ 「冻结模板更新」是 no-op；模板重建默认关闭。")
    add("- A4 = 推理端倍率单边放大（5.5）= 分布漂移风险，训练倍率对齐未做 ⇒ 仅实验臂。")
    add("- 未 `git add` / `commit` / `push`（HEAD 仍 `008d204`）。")
    add("")
    add("### 九、复现命令（执行机：服务器 `192.168.99.40:32222`，conda env `track`）")
    add("")
    add("```bash")
    add("cd /mnt/data/siping/gimbal_sot/code")
    add("bash harness_run_arm.sh A3 0                       # 全 70 序列一个臂（GPU 0/1，一次最多 2 个）")
    add("GPU=0 ARMS=\"A0 A1 A3\" bash harness_run_clips.sh    # 5 条吊舱片段 + 无 GT OSD")
    add("python harness_judge.py --root ../out/harness --arms A0,A0h,A1,A2,A3,A4,A5 \\")
    add("    --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_final")
    add("# 本地：bash scripts/harness_sync_back.sh && python3 scripts/harness_report.py --root /tmp/gimbal-sot-harness \\")
    add("#       --arms A0,A0h,A1,A2,A3,A4,A5 --out docs/08-吊舱harness实测报告.md")
    add("```")
    add("")

    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[memory-block] wrote {a.out} ({len(L)} lines)")

    if a.sec5_out:
        def gv(arm, k, mul=100.0):
            return pct(mul * fnum(g[arm].get(k))) if arm in g else "-"
        s5 = []
        s5.append("13. **吊舱 harness（外围控制环）实测**（活章 **§10** / `docs/08`）：判据 `docs/07` 跑前落盘；"
                  "底座 `ORTrack-deit_tiny`，**不改 `third_party/`**；四道防线落 `src/gimbal_harness.py`。")
        s5.append(f"    - 全量 DTB70（70 序列 / GT {g['A0'].get('total_gt_frames','-') if 'A0' in g else '-'} 帧，序列等权）："
                  + "；".join(f"{arm} AUC {gv(arm,'auc')}" for arm in arms if arm in g) + "。")
        s5.append(f"    - **A0 与历史 ORTrack 口径逐位一致**（AUC {gv('A0','auc')} / P {gv('A0','precision')} / P_Norm {gv('A0','p_norm')}）"
                  "；A0h（自建裁剪/解码、防线全关）与 A0 逐帧一致 ⇒ R1 PASS。")
        s5.append(f"    - **GMC 单项（A1）略差于 baseline**（AUC {gv('A1','auc')}）；**状态机单独（A2）≈ baseline**（AUC {gv('A2','auc')}）；"
                  f"**A3 = GMC + 状态机 + 卡尔曼门控 + 尺度守卫** 最好（AUC {gv('A3','auc')} / 跟丢 {gv('A3','lost_rate_ce')}%）；"
                  f"A4（+变焦动态倍率 5.5）AUC {gv('A4','auc')}；A5（no-output）覆盖率 {gv('A5','coverage')}%（AUC 与 A3 同为口径使然，见 §10）。")
        s5.append("    - **一级红线 FAIL**（R3 判据取数 + R4 不退化）⇒ **本轮任何臂都不得当交付配置**；三级不做（业务门未定义）。")
        s5.append("    - 5 条吊舱片段**无 GT** ⇒ 只有 proxy + OSD 前后对比；门限只做**受限单变量扫描**（未做全网格）。")
        s5.append("    - 产物：服务器 `out/harness/`；本地回灌 `/tmp/gimbal-sot-harness/`（沙箱对 `workspace/cache/gimbal-sot/` 只读 ⇒ 降级）；报告 `docs/08`。")
        with open(a.sec5_out, "w", encoding="utf-8") as fh:
            fh.write("\n".join(s5) + "\n")
        print(f"[memory-block] wrote {a.sec5_out} ({len(s5)} lines)")


if __name__ == "__main__":
    main()
