#!/usr/bin/env python3
"""门限标定诊断（机器生成，勿手改）：从 diag 产物反推 GMC 置信门控 / 重捕 Z0 门的**取值分布**。

只读产物，不改任何门限；用于在 Dev（DTB70）上挑选扫描候选值，避免盲扫。

用法（服务器）：
  python3 harness_gate_calib.py --root <.../out/harness> --arms A7,A8,A9 \
      --judge <.../judge_wave4/judge_report.json> --out <...>/gate_calib.md
"""
import argparse
import csv
import glob
import json
import os
from collections import Counter


def num(v):
    try:
        fv = float(v)
        return fv if fv == fv else None
    except (TypeError, ValueError):
        return None


def fmt1(v):
    """一位小数格式化；None / nan → '-'。"""
    if v is None:
        return "-"
    try:
        fv = float(v)
    except (TypeError, ValueError):
        return "-"
    return "-" if fv != fv else f"{fv:.1f}"


def pcts(vals, qs=(1, 5, 10, 25, 50, 75, 90, 95, 99)):
    if not vals:
        return {}
    s = sorted(vals)
    out = {}
    for q in qs:
        i = min(len(s) - 1, max(0, int(round((q / 100.0) * (len(s) - 1)))))
        out[q] = s[i]
    return out


def fmt_pcts(p):
    if not p:
        return "-"
    return " / ".join(f"p{q}={v:.3f}" for q, v in sorted(p.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--judge", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]

    degraded = {}
    if args.judge and os.path.isfile(args.judge):
        d = json.load(open(args.judge, encoding="utf-8"))
        for a, v in d.get("checks", {}).get("R4_no_regression", {}).get("per_arm", {}).items():
            degraded[a] = {x.get("seq") for x in v.get("degraded_seqs", [])}

    L = ["# 门限标定诊断（机器生成，勿手改）", "",
         "> 数据来源 = `<root>/<ARM>/results/*_diag.csv`（全量帧，不抽样）。**只诊断，不改门限**。", ""]

    for arm in arms:
        files = sorted(glob.glob(os.path.join(args.root, arm, "results", "*_diag.csv")))
        if not files:
            L += [f"## {arm}", "", "（无产物）", ""]
            continue
        g_inl, g_res, g_cov, g_z0, g_excl = [], [], [], [], []
        g_rej = Counter()
        per_seq = []
        for p in files:
            seq = os.path.basename(p).replace("_diag.csv", "")
            frames = 0
            rej = Counter()
            inl, res, cov, z0, excl = [], [], [], [], []
            veto = 0
            rec = 0
            with open(p, newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    frames += 1
                    code = (r.get("gmc_reject") or "-").strip() or "-"
                    rej[code] += 1
                    g_rej[code] += 1
                    v = num(r.get("gmc_inlier_ratio"))
                    if v is not None:
                        inl.append(v)
                        g_inl.append(v)
                    v = num(r.get("gmc_residual"))
                    if v is not None:
                        res.append(v)
                        g_res.append(v)
                    v = num(r.get("gmc_cover_cells"))
                    if v is not None:
                        cov.append(v)
                        g_cov.append(v)
                    v = num(r.get("z0_sim"))
                    if v is not None:
                        z0.append(v)
                        g_z0.append(v)
                    ev = num(r.get("gmc_excl"))
                    if ev is not None:
                        excl.append(ev)
                        g_excl.append(ev)
                    if str(r.get("z0_veto", "0")).strip() == "1":
                        veto += 1
                    rec += int(num(r.get("recaptured")) or 0)
            bad = sum(n for k, n in rej.items() if k not in ("0", "-", ""))
            per_seq.append(dict(seq=seq, frames=frames, rej_share=(bad / frames) if frames else 0.0,
                                top_rej=rej.most_common(1)[0][0] if rej else "-",
                                inl_p50=pcts(inl, (50,)).get(50), res_p50=pcts(res, (50,)).get(50),
                                cov_p50=pcts(cov, (50,)).get(50), z0_n=len(z0),
                                z0_min=min(z0) if z0 else None, veto=veto, rec=rec,
                                excl_sum=int(sum(excl)), excl_p50=pcts(excl, (50,)).get(50)))

        total = sum(x["frames"] for x in per_seq)
        bad_total = sum(n for k, n in g_rej.items() if k not in ("0", "-", ""))
        L += [f"## {arm}", "",
              f"- 序列 {len(per_seq)} 条 / 帧 {total}；GMC 被拒帧 {bad_total}（{bad_total / total * 100:.2f}%）"
              f"；reject 码分布 `{dict(g_rej)}`；z0_veto 帧 {sum(x['veto'] for x in per_seq)}"
              f"；recaptured 帧 {sum(x['rec'] for x in per_seq)}"
              f"；被剔除角点合计 {sum(g_excl)}（帧均 {fmt1(sum(g_excl) / max(len(g_excl), 1))}，p50 {fmt1(pcts(g_excl, (50,)).get(50))}）",
              f"- `gmc_inlier_ratio`：{fmt_pcts(pcts(g_inl))}",
              f"- `gmc_residual`：{fmt_pcts(pcts(g_res))}",
              f"- `gmc_cover_cells`：{fmt_pcts(pcts(g_cov))}",
              f"- `z0_sim`（n={len(g_z0)}）：{fmt_pcts(pcts(g_z0))}", ""]

        # 候选门限命中率（帮助挑扫描值）
        if g_inl:
            L.append("| 候选 `gmc_min_inlier_ratio` | 低于该值的帧占比 |")
            L.append("|---|---|")
            for t in (0.20, 0.30, 0.35, 0.45, 0.55, 0.65, 0.75):
                n = sum(1 for v in g_inl if v < t)
                L.append(f"| {t:.2f} | {n / len(g_inl) * 100:.2f}% |")
            L.append("")
        if g_res:
            L.append("| 候选 `gmc_max_residual_px` | 高于该值的帧占比 |")
            L.append("|---|---|")
            for t in (1.0, 1.5, 2.0, 3.0, 4.0, 6.0):
                n = sum(1 for v in g_res if v > t)
                L.append(f"| {t:.1f} | {n / len(g_res) * 100:.2f}% |")
            L.append("")
        if g_cov:
            L.append("| 候选 `gmc_min_cover_cells` | 低于该值的帧占比 |")
            L.append("|---|---|")
            for t in (2, 4, 6, 8, 10, 12):
                n = sum(1 for v in g_cov if v < t)
                L.append(f"| {t} | {n / len(g_cov) * 100:.2f}% |")
            L.append("")
        if g_z0:
            L.append("| 候选 `recapture_z0_sim_thr` | 低于该值（会被否决）的重捕帧占比 |")
            L.append("|---|---|")
            for t in (0.50, 0.60, 0.70, 0.75, 0.80, 0.85, 0.90):
                n = sum(1 for v in g_z0 if v < t)
                L.append(f"| {t:.2f} | {n / len(g_z0) * 100:.2f}% |")
            L.append("")

        deg = degraded.get(arm, set())
        L.append(f"- judge R4 退化名单（{len(deg)} 条）：{', '.join(sorted(deg)) or '无'}")
        L.append("")
        L.append("### 逐序列（按 GMC 被拒占比降序；`退化` = judge R4 名单）")
        L.append("")
        L.append("| 序列 | 退化 | 帧 | GMC 被拒占比 | 主 reject 码 | 内点率 p50 | 残差 p50 | 覆盖格 p50 | z0_sim n/min | z0_veto | recaptured | 剔除角点 合计/p50 |")
        L.append("|" + "---|" * 12)
        def cell(v, nd=3):
            return "-" if v is None else f"{v:.{nd}f}"

        for x in sorted(per_seq, key=lambda y: -y["rej_share"]):
            z0c = f"{x['z0_n']}/{cell(x['z0_min'])}" if x["z0_n"] else "0/-"
            L.append(f"| {x['seq']} | {'是' if x['seq'] in deg else ''} | {x['frames']} | "
                     f"{x['rej_share'] * 100:.2f}% | {x['top_rej']} | {cell(x['inl_p50'])} | "
                     f"{cell(x['res_p50'])} | {'-' if x['cov_p50'] is None else int(x['cov_p50'])} | "
                     f"{z0c} | {x['veto']} | {x['rec']} | {x['excl_sum']}/{'-' if x['excl_p50'] is None else int(x['excl_p50'])} |")
        L.append("")

    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {args.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
