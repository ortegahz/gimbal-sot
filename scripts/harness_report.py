#!/usr/bin/env python3
"""由**回灌产物**现场生成 docs/08 报告（禁止手抄数字）。

用法（本地）：
    python3 scripts/harness_report.py --root /tmp/gimbal-sot-harness \
        --arms A0,A0h,A1,A2,A3,A4,A5 --out docs/08-吊舱harness实测报告.md

产物布局（由 scripts/harness_sync_back.sh 从服务器回灌）：
    <root>/metrics/<ARM>/{metrics_global.json,metrics_per_sequence.csv,metrics_summary.txt}
    <root>/judge/<tag>/judge_report.json
    <root>/clips/<ARM>/{metrics_global.json,metrics_per_sequence.csv}
    <root>/scan/<name>/{metrics_global.json,metrics_per_sequence.csv}
"""
import argparse
import csv
import json
import os
import statistics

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


def fnum(v, default=float("nan")):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def agg_seq(rows, keys, drop=()):
    out = {}
    sel = [r for r in rows if r.get("status") == "ok" and r["seq"] not in drop]
    for k in keys:
        vals = [fnum(r.get(k)) for r in sel]
        vals = [v for v in vals if v == v]
        out[k] = (100.0 * sum(vals) / len(vals)) if vals else float("nan")
    out["n"] = len(sel)
    return out


def pct(v, nd=2):
    return "-" if v != v else f"{v:.{nd}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--judge", default=None, help="judge_report.json 路径（默认 <root>/judge/final/judge_report.json）")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    arms = [a for a in args.arms.split(",") if a]
    root = args.root
    judge_path = args.judge or os.path.join(root, "judge", "final", "judge_report.json")

    L = []
    add = L.append
    add("# 08 · 吊舱 harness 实测报告（机器生成，勿手改）")
    add("")
    add("> 本文件由 `scripts/harness_report.py` 从回灌产物**现场生成**；任何数字改动都必须改产物或重跑脚本。")
    add("> 判据唯一真值 = `docs/07-吊舱harness规格与判据.md`（跑前落盘，产物出来后不回改）。")
    add("> 执行机 = 服务器 `192.168.99.40:32222`（conda env `track`，RTX 4090 D FP32）；**ms/帧 不是板卡时延**。")
    add("")

    # ---------- 1. 全量指标 ----------
    g = {}
    per = {}
    for a in arms:
        mp = os.path.join(root, "metrics", a, "metrics_global.json")
        cp = os.path.join(root, "metrics", a, "metrics_per_sequence.csv")
        if os.path.isfile(mp):
            g[a] = jload(mp)
        per[a] = rows_of(cp)
    add("## 1. 全量指标（DTB70，70 序列 / 分母 = GT 帧）")
    add("")
    add("| 臂 | 序列数 | AUC | P@20px | P_Norm | 跟丢率(CE>20) | 跟丢率(CE或无输出) | 跳出搜索窗帧 | 覆盖率 | REDETECT 触发/命中/假 | ms/帧(均值) |")
    add("|:--|--:|--:|--:|--:|--:|--:|--:|--:|:--|--:|")
    for a in arms:
        if a not in g:
            add(f"| {a} | - | - | - | - | - | - | - | - | - | - |")
            continue
        d = g[a]
        ms = [fnum(r.get("ms_per_frame")) for r in per[a]]
        ms = [v for v in ms if v == v]
        ms_mean = (sum(ms) / len(ms)) if ms else float("nan")
        add(f"| {a} | {d.get('num_sequences','-')} | {pct(100*fnum(d.get('auc')))} | {pct(100*fnum(d.get('precision')))} | "
            f"{pct(100*fnum(d.get('p_norm')))} | {pct(100*fnum(d.get('lost_rate_ce')))} | {pct(100*fnum(d.get('lost_rate_any')))} | "
            f"{d.get('total_escape_frames','-')} | {pct(100*fnum(d.get('coverage')))} | "
            f"{d.get('redetect_triggers','-')}/{d.get('recapture_ok','-')}/{d.get('recapture_false','-')} | {pct(ms_mean)} |")
    add("")
    add("分母核对：" + "；".join(f"{a}: GT {g[a].get('total_gt_frames','-')} 帧" for a in arms if a in g) + "。")
    add("")
    add("🔴 **A5 的 AUC/P 与 A3 完全相同是口径使然**：上游 `metrics.py` 口径的 AUC/P 逐帧用 `results/<seq>.txt` 的框计算，"
        "**不看 `_out.txt`** ⇒ no-output 帧的 coast 框仍计入 AUC。A5 的真实代价只体现在**覆盖率**与**跟丢率(CE 或无输出)**两列，"
        "**不得把 A5 的 AUC 当成「无代价」**。")
    add("")

    # ---------- 2. 66 序列口径（剔除调参集） ----------
    add("## 2. 剔除调参集后的口径（66 序列）")
    add("")
    add(f"A3 的门限是在 **{', '.join(TUNE)}** 这 4 条上调出来的 ⇒ 下面同时给 70 序列与剔除这 4 条的 66 序列口径。")
    add("")
    add("| 臂 | n | AUC | P@20px | P_Norm |")
    add("|:--|--:|--:|--:|--:|")
    for a in arms:
        if not per[a]:
            continue
        m = agg_seq(per[a], ["auc", "p20", "pnorm20"], drop=set(TUNE))
        add(f"| {a} | {m['n']} | {pct(m['auc'])} | {pct(m['p20'])} | {pct(m['pnorm20'])} |")
    add("")
    add("调参集 4 条单列（AUC）：")
    add("")
    add("| 臂 | " + " | ".join(TUNE) + " |")
    add("|:--|" + "--:|" * len(TUNE))
    for a in arms:
        idx = {r["seq"]: r for r in per[a]}
        cells = [pct(100 * fnum(idx[s].get("auc"))) if s in idx else "-" for s in TUNE]
        add(f"| {a} | " + " | ".join(cells) + " |")
    add("")

    # ---------- 3. 判定 ----------
    if os.path.isfile(judge_path):
        J = jload(judge_path)
        add("## 3. 判定漏斗（`scripts/harness_judge.py` 机器生成）")
        add("")
        l1 = J.get("level1_pass")
        l1f = J.get("level1_fails", [])
        add(f"- 一级红线：**{'PASS' if l1 else 'FAIL'}**" + ("" if not l1f else " → " + "；".join(l1f)))
        add(f"- 二级帕累托极大集：**{', '.join(J.get('pareto_front', [])) or '（无）'}**"
            f"（指标：{', '.join(J.get('pareto_metrics', []))}）")
        add("- 三级：**不做**（业务门未定义）")
        add("")
        add("| 门 | 结果 | 说明 |")
        add("|:--|:--|:--|")
        names = {"R1_no_model_change": "R1 不改模型", "R2_artifact_format": "R2 产物格式",
                 "R3_criterion_source": "R3 判据取数", "R4_no_regression": "R4 不退化",
                 "R5_coverage_honesty": "R5 覆盖率诚实"}
        for k, nm in names.items():
            c = J.get("checks", {}).get(k, {})
            res = "PASS" if c.get("pass") else ("N/A" if not c.get("applicable", True) else "FAIL")
            note = ""
            if k == "R3_criterion_source":
                bad = {a: v.get("problems") for a, v in c.get("per_arm", {}).items() if v.get("problems")}
                note = "；".join(f"{a}: {' / '.join(p)}" for a, p in bad.items()) or "无违规"
            if k == "R4_no_regression":
                parts = []
                for a, v in c.get("per_arm", {}).items():
                    if v.get("skipped"):
                        parts.append(f"{a}: 跳过（{v.get('reason','')}）")
                        continue
                    ds = v.get("degraded_seqs", [])
                    parts.append(f"{a}: Δ{v.get('delta_pp', 0):+.2f}pp, 退化 {len(ds)} 条"
                                 + ("（" + ", ".join(f"{d['seq']} {d['base']}→{d['arm']}" for d in ds) + "）" if ds else ""))
                note = "；".join(parts)
            if k == "R1_no_model_change":
                note = "A0h vs A0 逐帧 IoU ≥ 0.999、中心差 ≤ 0.5px"
            if k == "R2_artifact_format":
                note = "行数/字段/NaN/diag 对齐"
            if k == "R5_coverage_honesty":
                note = "覆盖率 <1 的臂必须与同锚点密度对照臂一起报"
            add(f"| {nm} | {res} | {note} |")
        add("")
    else:
        add("## 3. 判定漏斗")
        add("")
        add(f"（未找到 {judge_path}，本节留空）")
        add("")

    # ---------- 4. 逐序列 ΔAUC ----------
    sec_no = 0
    if "A0" in per and per["A0"]:
        base = {r["seq"]: r for r in per["A0"]}
        for a in arms:
            if a in ("A0", "A0h") or not per[a]:
                continue
            sec_no += 1
            idx = {r["seq"]: r for r in per[a]}
            d = []
            for s, r0 in base.items():
                if s in idx:
                    d.append((s, 100.0 * (fnum(idx[s].get("auc")) - fnum(r0.get("auc")))))
            d.sort(key=lambda x: x[1])
            add(f"### 4.{sec_no} {a} vs A0 逐序列 ΔAUC（pp）")
            add("")
            add("| 退化 Top5 | Δ | 改善 Top5 | Δ |")
            add("|:--|--:|--:|--:|")
            worst = d[:5]
            best = d[-5:][::-1]
            for i in range(5):
                w = worst[i] if i < len(worst) else ("-", float("nan"))
                b = best[i] if i < len(best) else ("-", float("nan"))
                add(f"| {w[0]} | {w[1]:+.2f} | {b[0]} | {b[1]:+.2f} |")
            add("")

    # ---------- 5. 代价与分位数 ----------
    add("## 5. 代价与分位数（服务器 RTX 4090 D FP32，**不是板卡**）")
    add("")
    add("| 臂 | ms/帧 p50 | ms/帧 p95 | CE p50(序列中位) | CE p95(序列中位) |")
    add("|:--|--:|--:|--:|--:|")
    for a in arms:
        if not per[a]:
            continue
        ms = sorted(v for v in (fnum(r.get("ms_per_frame")) for r in per[a]) if v == v)
        ce50 = sorted(v for v in (fnum(r.get("ce_p50")) for r in per[a]) if v == v)
        ce95 = sorted(v for v in (fnum(r.get("ce_p95")) for r in per[a]) if v == v)
        def q(v, p):
            return v[int(round((len(v) - 1) * p))] if v else float("nan")
        add(f"| {a} | {pct(q(ms, 0.5))} | {pct(q(ms, 0.95))} | {pct(statistics.median(ce50) if ce50 else float('nan'))} | "
            f"{pct(statistics.median(ce95) if ce95 else float('nan'))} |")
    add("")

    # ---------- 6. 吊舱 5 片段 proxy ----------
    add("## 6. 吊舱 5 条问题片段（**无 GT ⇒ 只有 proxy，不得当精度指标**）")
    add("")
    add("| 片段 | 臂 | 覆盖率 | ms/帧 | 位移 p50 | 位移 p95 | 面积比 max | norm p50 | norm p05 | 状态切换 | HOLD 帧 | REDETECT 帧 | 触发/命中/假 | 重捕延迟 |")
    add("|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|--:|")
    for tag in CLIP_TAGS:
        for a in arms:
            cp = os.path.join(root, "clips", a, "metrics_per_sequence.csv")
            rows = rows_of(cp)
            idx = {r["seq"]: r for r in rows}
            if tag not in idx:
                continue
            r = idx[tag]
            add(f"| {tag} | {a} | {pct(100*fnum(r.get('coverage')))} | {pct(fnum(r.get('ms_per_frame')))} | "
                f"{pct(fnum(r.get('disp_p50')))} | {pct(fnum(r.get('disp_p95')))} | {pct(fnum(r.get('area_ratio_max')))} | "
                f"{pct(fnum(r.get('norm_p50')), 3)} | {pct(fnum(r.get('norm_p05')), 3)} | {r.get('state_transitions','-')} | "
                f"{r.get('hold_frames','-')} | {r.get('redetect_frames','-')} | "
                f"{r.get('redetect_triggers','-')}/{r.get('recapture_ok','-')}/{r.get('recapture_false','-')} | "
                f"{r.get('recapture_latency_mean','-')} |")
    add("")
    add("OSD 产物（前后对比）：`<回灌根>/clips/<ARM>/osd/<tag>_<ARM>.mp4` + `..._sheet.jpg`（12 宫格）。")
    add("")

    # ---------- 7. 受限扫描 ----------
    scan_root = os.path.join(root, "scan")
    scans = sorted(os.listdir(scan_root)) if os.path.isdir(scan_root) else []
    add("## 7. 受限门限扫描（🟡 **单变量、验证子集，未做全网格**）")
    add("")
    if scans:
        add("验证子集 = 4 条调参序列 + A3 相对 A0 变化最大的 6 条（**不是盲测集**，只用于门限标定）。")
        add("")
        add("| scan | 序列数 | AUC | P@20px | P_Norm | 跟丢率(CE) | 跳出窗帧 | REDETECT 触发/命中/假 |")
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
    else:
        add("（本次未回灌扫描产物）")
        add("")

    # 扫描结论是否迁移到全量（由产物现场算，不手抄）
    full020 = os.path.join(scan_root, "scan_full_hold_in_020", "metrics_global.json")
    base_scan = os.path.join(scan_root, "scan_base", "metrics_global.json")
    sub020 = os.path.join(scan_root, "scan_hold_in_020", "metrics_global.json")
    ds2 = os.path.join(scan_root, "scan_gmc_ds2", "metrics_global.json")
    if os.path.isfile(full020) and "A3" in g and os.path.isfile(base_scan) and os.path.isfile(sub020):
        f020, b, s020 = jload(full020), jload(base_scan), jload(sub020)
        add(f"🔴 **扫描结论未迁移到全量**：验证子集上最好的单变量是 `hold_in_thr=0.20`"
            f"（子集 AUC {pct(100*fnum(s020.get('auc')))} vs base {pct(100*fnum(b.get('auc')))}），"
            f"但放到**全 70 序列**后 AUC = {pct(100*fnum(f020.get('auc')))}，**低于** A3 默认配置的 {pct(100*fnum(g['A3'].get('auc')))}"
            " ⇒ 这 10 条验证子集**不是**全量口径的可靠代理；门限定档必须回到全量或真正的盲测集。")
        add("")
        if os.path.isfile(ds2):
            add(f"- 子集上第二好的单变量是 `gmc_downscale=2`（子集 AUC {pct(100*fnum(jload(ds2).get('auc')))}，且省 GMC 时延）"
                " ⇒ **尚未做全 70 验证**，是下一轮最该跑的一条。")
            add("")

    # ---------- 8. 局限 ----------
    add("## 8. 局限 / 未做（必须与结论一起读）")
    add("")
    add("- 业务门（跟丢率 / FAR / 交付线）**未定义** ⇒ 三级判决不做；一级红线未过 ⇒ **不得当交付配置**。")
    add("- 门限只做**受限单变量扫描**，**未做全网格**；未标定项不得写进交付说明。")
    add("- A3 的门限在 4 条调参序列上定档 ⇒ 70 序列头条数字含这 4 条，必须同时看 §2 的 66 序列口径。")
    add("- 5 条吊舱片段**无 GT** ⇒ §6 只有 proxy 与目视，**不得当精度指标**。")
    add("- ms/帧 = 服务器 RTX 4090 D FP32；**板端时延 / 导出 / 数值对齐门本轮未做**。")
    add("- 视觉 GMC，**无陀螺/IMU 前馈**（无吊舱 IMU 数据）。")
    add("- 路径 C 全图检测器（yolov8s COCO）**未接入**，`redetect_global_mode` 只实现 `grid`。")
    add("- ORTrack 无在线模板更新 ⇒ 「冻结模板更新」是 no-op；模板重建默认关闭（重建会把误锁固化）。")
    add("- A4 = 推理端倍率单边放大（5.5）= **分布漂移风险**，训练倍率对齐未做 ⇒ 仅实验臂。")
    add("")

    # ---------- 9. 附录：逐序列明细 ----------
    if "A0" in per and per["A0"]:
        add("## 9. 附录 · 逐序列明细（AUC，%；完整字段见回灌的 `metrics_per_sequence.csv`）")
        add("")
        seqs = [r["seq"] for r in per["A0"]]
        add("| 序列 | " + " | ".join(arms) + " |")
        add("|:--|" + "--:|" * len(arms))
        idxs = {a: {r["seq"]: r for r in per[a]} for a in arms}
        for s in seqs:
            cells = []
            for a in arms:
                r = idxs[a].get(s)
                cells.append(pct(100 * fnum(r.get("auc"))) if r else "-")
            add(f"| {s} | " + " | ".join(cells) + " |")
        add("")

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[report] wrote {args.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
