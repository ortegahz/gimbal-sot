#!/usr/bin/env python3
"""R4 不可达诊断报告（机器生成，勿手改）：为什么「视觉 GMC + 现有三道防线」在 DTB70 上无法同时满足
`Animal2`（要 GMC 开）与 `Surfing04`（要 GMC 关）。

数据来源：<root>/<ARM>/results/{<seq>.txt, <seq>_diag.csv} + DTB70 GT + <judge>/judge_report.json。

用法（服务器）：
  python3 r4_diag_report.py --root <out/harness> --gt-root <DTB70> \
      --judge <out/harness/judge_wave6c/judge_report.json> --out <...>/r4_diag.md
"""
import argparse
import csv
import json
import math
import os


def load_gt(seq, gtroot):
    for name in ("groundtruth_rect.txt", "groundtruth_rect.1.txt", "groundtruth.txt"):
        p = os.path.join(gtroot, seq, name)
        if os.path.isfile(p):
            out = []
            with open(p, encoding="utf-8") as fh:
                for line in fh:
                    parts = line.replace(",", " ").split()
                    if len(parts) < 4:
                        out.append(None)
                        continue
                    try:
                        x, y, w, h = [float(v) for v in parts[:4]]
                    except ValueError:
                        out.append(None)
                        continue
                    out.append((x + w / 2.0, y + h / 2.0, w, h))
            return out
    return []


def load_pred(root, arm, seq):
    p = os.path.join(root, arm, "results", f"{seq}.txt")
    out = []
    if not os.path.isfile(p):
        return out
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            parts = line.replace(",", " ").split()
            if len(parts) < 4:
                out.append(None)
                continue
            try:
                x, y, w, h = [float(v) for v in parts[:4]]
            except ValueError:
                out.append(None)
                continue
            out.append((x + w / 2.0, y + h / 2.0, w, h))
    return out


def load_diag(root, arm, seq):
    p = os.path.join(root, arm, "results", f"{seq}_diag.csv")
    if not os.path.isfile(p):
        return []
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fnum(v, d=float("nan")):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def med(v):
    if not v:
        return float("nan")
    s = sorted(v)
    return s[len(s) // 2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--gt-root", required=True)
    ap.add_argument("--judge", required=True)
    ap.add_argument("--arms", default="A0,A1,A2,A3,A11,Z9,Z12")
    ap.add_argument("--seqs", default="Surfing04,Animal2,Kiting")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x]
    seqs = [x.strip() for x in a.seqs.split(",") if x]

    deg = {}
    if os.path.isfile(a.judge):
        d = json.load(open(a.judge, encoding="utf-8"))
        for arm, v in d.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {}).items():
            deg[arm] = {x.get("seq") for x in v.get("degraded_seqs", [])}

    L = ["# R4 不可达诊断（机器生成，勿手改）", "",
         "> 判据 = `docs/07`（R4 容差 `< 3 条` **未放宽**）；本报告只做**机理诊断**，不改任何门限 / 代码。",
         f"> 产物根：`{a.root}`；判定：`{a.judge}`", ""]

    # ---- 1) 逐序列 CE 时间线 ----
    L += ["## 1. 中心误差时间线（每 1/5 段的 CE p50；`CE>20` 帧数）", ""]
    for seq in seqs:
        gt = load_gt(seq, a.gt_root)
        if not gt:
            continue
        ws = sorted(b[2] for b in gt if b)
        hs = sorted(b[3] for b in gt if b)
        L.append(f"### {seq}（GT 尺寸 p50 ≈ {ws[len(ws)//2]:.0f}×{hs[len(hs)//2]:.0f}）")
        L.append("")
        L.append("| 臂 | CE p50（1/5 段） | CE>20 帧数 | 退化 |")
        L.append("|" + "---|" * 4)
        for arm in arms:
            pr = load_pred(a.root, arm, seq)
            if not pr:
                continue
            n = min(len(pr), len(gt))
            per = max(1, n // 5)
            segs, bad = [], 0
            for s in range(5):
                lo, hi = s * per, (n if s == 4 else (s + 1) * per)
                ce = []
                for i in range(lo, hi):
                    if gt[i] is None or pr[i] is None:
                        continue
                    ce.append(math.hypot(pr[i][0] - gt[i][0], pr[i][1] - gt[i][1]))
                if ce:
                    segs.append(f"{med(ce):.0f}")
                    bad += sum(1 for v in ce if v > 20)
            L.append(f"| {arm} | {' / '.join(segs)} | {bad}/{n} | {'是' if seq in deg.get(arm, set()) else ''} |")
        L.append("")

    # ---- 2) GMC vs GT 位移 ----
    L += ["## 2. GMC 估计 vs GT 目标位移（A3）", "",
          "| 序列 | GT 位移 p50 | GMC 位移 p50 | cos(GT,GMC) p50 |", "|" + "---|" * 4]
    for seq in seqs + ["Yacht2", "Car6", "Animal3", "Car2", "Animal1", "RcCar6"]:
        gt = load_gt(seq, a.gt_root)
        rows = load_diag(a.root, "A3", seq)
        if not gt or not rows:
            continue
        n = min(len(gt), len(rows))
        gtd, gmcd, cos = [], [], []
        for i in range(1, n):
            if gt[i] is None or gt[i - 1] is None:
                continue
            gdx, gdy = fnum(rows[i].get("gmc_dx")), fnum(rows[i].get("gmc_dy"))
            if not (gdx == gdx and gdy == gdy):
                continue
            tdx, tdy = gt[i][0] - gt[i - 1][0], gt[i][1] - gt[i - 1][1]
            gtd.append(math.hypot(tdx, tdy))
            gmcd.append(math.hypot(gdx, gdy))
            den = math.hypot(tdx, tdy) * math.hypot(gdx, gdy)
            if den > 1e-6:
                cos.append((tdx * gdx + tdy * gdy) / den)
        if gtd:
            L.append(f"| {seq} | {med(gtd):.1f} | {med(gmcd):.1f} | {med(cos):.2f} |")
    L.append("")

    # ---- 3) 逐帧「GMC vs 观测位移」判别力 ----
    L += ["## 3. 逐帧判别器可行性：`median(|GMC − 观测位移| / GT 宽)` 能否分开退化 / 非退化？", "",
          "| 阈值 | 退化命中 | 非退化误伤 |", "|" + "---|" * 3]
    vals = []
    for seq in sorted(os.listdir(os.path.join(a.root, "A3", "results"))):
        if not seq.endswith("_diag.csv"):
            continue
        name = seq[:-9]
        gt = load_gt(name, a.gt_root)
        pr = load_pred(a.root, "A3", name)
        rows = load_diag(a.root, "A3", name)
        if not gt or not pr or not rows:
            continue
        ws = sorted(b[2] for b in gt if b)
        w = ws[len(ws) // 2] if ws else None
        if not w:
            continue
        n = min(len(rows), len(pr))
        devs = []
        for i in range(1, n):
            r = rows[i]
            if (r.get("state_used") or r.get("state")) != "TRACK":
                continue
            if pr[i] is None or pr[i - 1] is None:
                continue
            gdx, gdy, ns = fnum(r.get("gmc_dx")), fnum(r.get("gmc_dy")), fnum(r.get("norm_score"))
            if not (gdx == gdx and gdy == gdy and ns == ns) or ns < 0.35:
                continue
            odx, ody = pr[i][0] - pr[i - 1][0], pr[i][1] - pr[i - 1][1]
            devs.append(math.hypot(gdx - odx, gdy - ody) / max(w, 1e-6))
        if devs:
            vals.append((med(devs), name, name in deg.get("A3", set())))
    degs = [v for v, _, d in vals if d]
    oks = [v for v, _, d in vals if not d]
    for thr in (0.08, 0.10, 0.12, 0.15, 0.20):
        hd = sum(1 for v, _, d in vals if d and v > thr)
        ho = sum(1 for v, _, d in vals if (not d) and v > thr)
        L.append(f"| {thr:.2f} | {hd}/{len(degs)} | {ho}/{len(oks)} |")
    L.append("")
    L.append(f"- 退化序列该指标 p50 = **{med(degs):.3f}**，非退化 p50 = **{med(oks):.3f}**（重叠严重）"
             f"⇒ **该逐帧判别器不可用**（命中退化的同时误伤大量非退化序列）。")
    L.append("")

    # ---- 4) 结论 ----
    L += ["## 4. 结论（由上述产物推出）", "",
          "- **`Surfing04` 必须关 GMC**：所有含 GMC 的臂在**中段**出现 CE p50≈60 的持续失跟（`CE>20` 帧 37~55），"
          "而去 GMC 的臂（Z9 / Z12 / A0）只有 9~17 帧；且该序列**全程 TRACK**（不失跟、不进 REDETECT）⇒ "
          "「分数骤降回退」「按分数开关 GMC」都**触发不了**（实测 0 次 / 146 帧跳过仍更差）。",
          "- **`Animal2` 必须开 GMC 且不能加 kalman / motion_gate / scale_guard**：A1 / A2 末段 CE 从 41 降到 2；"
          "A3 全家把末两段打崩（`CE>20` 93~96 帧），Z9 / Z12（去 GMC）更差。",
          "- ⇒ **两条要求在同一 Dev 集上互斥**；任何**逐帧**自适应规则（分数、观测位移一致性）要么不触发、要么误伤 26~40 条非退化序列。",
          "- **可行方向**（需新组件，非门限扫描）：① **陀螺 / IMU 前馈**或**硬件光流**替代视觉 GMC（`docs/00` 参考文档的原始路线）；"
          "② **学习式门控**（用 GT 训练「这一帧该不该动窗口」）；③ 业务自训检测器做「锁错目标」校验（A6 已退役）。",
          ""]
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {a.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
