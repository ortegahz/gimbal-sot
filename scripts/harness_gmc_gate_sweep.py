#!/usr/bin/env python3
"""GMC 门限扫描汇总器（**只吃产物**，机器生成，勿手改）。

回答三个问题：

1. **门限扫描**：inlier 率门 / 背景覆盖度门 / 残差门 / 「更新率」门（GMC 只在低分时启用）
   各自对**逐序列**的影响（不是只报全局 AUC）。
2. **最佳设定**：按 `docs/07` §10 / §12.4 的 R4 判据（全局 AUC ≥ baseline − 0.30 pp
   且退化序列 < 3 条）逐臂判定，给出**当前最优**与「还差几条」。
3. **A/B 输入**：把「已扫过的门限值」「没扫过的门限值」列成清单，供下一轮**单变量**扫描设计。

两种口径（互不混算）：

- `--arms-root`：**全量 DTB70（70 序列）**臂级扫描 —— 数据源 `<root>/<ARM>/metrics_per_sequence.csv`
  + `metrics_global.json`；R4 判据与 `scripts/harness_judge.py` **一字不差**
  （ABS_TOL_AUC_PP=0.30 / SEQ_DROP_PP=5.0 / MAX_DEGRADED_SEQS=3，coverage<0.999 的臂跳过）。
- `--diag-root`：**逐帧 GMC 特征缓存**门限扫描 —— 数据源 `<root>/<ARM>/results/*_diag.csv`
  （列：gmc_inlier_ratio / gmc_cover_cells / gmc_residual / gmc_reject / gmc_valid / gmc_skip /
  norm_score …）。给定候选门限，**离线**算出每条序列 GMC 的「采纳率（更新率）」与拒绝码归因；
  **不重跑跟踪**，因此可以在服务器上对已跑过的臂反复扫门限。

用法（本地回灌产物）：

    python3 scripts/harness_gmc_gate_sweep.py \
        --arms-root /run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/harness/arms \
        --out /tmp/gmc_gate_sweep.md --json /tmp/gmc_gate_sweep.json

用法（服务器，逐帧特征缓存扫门限）：

    python3 harness_gmc_gate_sweep.py --diag-root /mnt/data/siping/gimbal_sot/out/harness \
        --diag-arms A7,A9,A12 --inlier-grid 0.20,0.35,0.50,0.65 --cover-grid 4,6,8 \
        --residual-grid 1.0,2.0,3.0 --out /mnt/data/siping/gimbal_sot/out/gmc_gate_sweep.md
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
from typing import Dict, List, Optional, Tuple

# ---- 判据常量：与 scripts/harness_judge.py 一字不差（docs/07 §5 / §12.4）----
ABS_TOL_AUC_PP = 0.30      # R4：全局 AUC 不得低于 baseline − 0.30 pp
SEQ_DROP_PP = 5.0          # R4：单序列 AUC 下降 > 5 pp 记为「退化序列」
MAX_DEGRADED_SEQS = 3      # R4：退化序列数必须 < 3
MIN_COVERAGE = 0.999       # R4：coverage < 0.999 的臂跳过（须用同锚点密度对照臂判）

# ---- 臂 →（底座, 单变量 override, 门限族）----
# 来源：docs/07 §11 / §12 跑前落盘 + scripts/harness_wave5*_chain.sh、harness_wave6*_chain.sh。
# 「族」用于分组做逐序列对照：inlier=内点率门 / cover=背景覆盖度门 / residual=残差门 /
# updategate=更新率门（GMC 只在低分时启用）/ excl=目标框排除 / gmc-on|off=GMC 总开关 /
# other=与 GMC 门限无关的对照臂（状态机 / 冻结 / 尺度）。
GATE_ARMS: Dict[str, Tuple[str, str, str]] = {
    "A1": ("A0", "gmc=True", "gmc-on"),
    "A2": ("A1", "state_machine+output_policy=coast", "other"),
    "A3": ("A2", "kalman+motion_gate+scale_guard", "other"),
    "A7": ("A3", "gmc_conf_gate=True", "inlier"),
    "A8": ("A3", "recapture_z0_gate=True", "other"),
    "A9": ("A3", "gmc_conf_gate=True+recapture_z0_gate=True", "inlier"),
    "A11": ("A3", "gmc_exclude_target=True", "excl"),
    "A12": ("A3", "gmc_exclude_target+gmc_conf_gate+recapture_z0_gate", "inlier"),
    "S1": ("A9", "gmc_min_inlier_ratio=0.20", "inlier"),
    "S2": ("A9", "gmc_min_cover_cells=4", "cover"),
    "V1": ("A12", "gmc_min_inlier_ratio=0.20", "inlier"),
    "V2": ("A12", "gmc_min_cover_cells=4", "cover"),
    "V6": ("A12", "low_score_freeze_thr=0.30", "other"),
    "V7": ("A12", "gmc_exclude_margin=0.05", "excl"),
    "W1": ("A12", "low_score_freeze_thr=0.30+gmc_min_inlier_ratio=0.20", "inlier"),
    "W4": ("A12", "hold_in_thr=0.20+low_score_freeze_thr=0.30", "other"),
    "W5": ("A12", "W4+gmc_min_inlier_ratio=0.20", "inlier"),
    "W6": ("A12", "W4+gmc_min_cover_cells=4", "cover"),
    "W7": ("A12", "W4+gmc_exclude_margin=0.05", "excl"),
    "Y1": ("A12", "W7+gmc_min_inlier_ratio=0.20", "inlier"),
    "Y2": ("A12", "W7+gmc_min_cover_cells=4", "cover"),
    "Z5": ("A12", "W7+gmc_only_when_low_score=true,gmc_low_score_thr=0.45", "updategate"),
    "Z6": ("A12", "W7+gmc_only_when_low_score=true,gmc_low_score_thr=0.35", "updategate"),
    "Z7": ("A3", "gmc_only_when_low_score=true,gmc_low_score_thr=0.45", "updategate"),
    "Z9": ("A3", "gmc=false", "gmc-off"),
    "Z10": ("A12", "W7+gmc=false", "gmc-off"),
    "Z11": ("A3", "gmc=false+hold_in_thr=0.20+low_score_freeze_thr=0.30", "gmc-off"),
    "Z12": ("A2", "gmc=false", "gmc-off"),
}

# 受限扫描子集臂（10 条验证子集；docs/08 §7）。base = scan_base。
SCAN_ARMS: Dict[str, str] = {
    "scan_gmc_ds2": "gmc_downscale=2（DS2）",
    "scan_hold_in_020": "hold_in_thr=0.20",
    "scan_hold_in_025": "hold_in_thr=0.25",
    "scan_hold_in_035": "hold_in_thr=0.35",
    "scan_af_000": "anchor_follow_thr=0.00",
    "scan_af_030": "anchor_follow_thr=0.30",
    "scan_gout_050": "global_out_thr=0.50",
    "scan_gout_060": "global_out_thr=0.60",
    "scan_rout_060": "recapture_out_thr=0.60",
    "scan_rout_075": "recapture_out_thr=0.75",
    "scan_tmpl_T": "template 相关实验臂",
    "scan_edge_T": "edge_trigger=True",
    "scan_coast_kalman": "coast_mode=kalman",
    "scan_full_hold_in_020": "hold_in_thr=0.20（探索性全 70 序列）",
}

# 已扫过的 GMC 门限取值（从 GATE_ARMS + SCAN_ARMS 的 override 里抽出来的真值）
SCANNED_GATES = {
    "gmc_min_inlier_ratio": [0.20, 0.35],
    "gmc_min_cover_cells": [4, 6],
    "gmc_max_residual_px": [2.0],
    "gmc_low_score_thr": [0.35, 0.45],
    "gmc_downscale": [1, 2],
    "gmc_exclude_margin": [0.03, 0.05, 0.10, 0.15, 0.30],
}

FAMILY_LABEL = {
    "inlier": "内点率门 gmc_min_inlier_ratio",
    "cover": "背景覆盖度门 gmc_min_cover_cells",
    "residual": "内点残差门 gmc_max_residual_px",
    "updategate": "更新率门 gmc_only_when_low_score / gmc_low_score_thr",
    "excl": "目标框排除 gmc_exclude_target / margin",
    "gmc-on": "GMC 总开关（开）",
    "gmc-off": "GMC 总开关（关）",
    "other": "非 GMC 门限对照臂",
}


def fnum(value: object) -> Optional[float]:
    """把 CSV 字段转 float；空串 / nan / 异常一律返回 None。"""
    try:
        fv = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return fv if fv == fv else None


def load_arm(arms_root: str, arm: str) -> Tuple[Optional[Dict[str, dict]], Optional[dict]]:
    """读一个臂的逐序列指标与全局指标；缺产物返回 (None, None)。"""
    csv_path = os.path.join(arms_root, arm, "metrics_per_sequence.csv")
    json_path = os.path.join(arms_root, arm, "metrics_global.json")
    if not (os.path.isfile(csv_path) and os.path.isfile(json_path)):
        return None, None
    rows: Dict[str, dict] = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows[row["seq"]] = row
    with open(json_path, encoding="utf-8") as fh:
        glob = json.load(fh)
    return rows, glob


def judge_r4(base_rows: Dict[str, dict], base_global: dict, rows: Dict[str, dict], glob: dict
             ) -> Tuple[bool, List[dict]]:
    """复刻 harness_judge.py 的 R4 判据：全局 AUC 容差 + 逐序列退化条数。"""
    cov = glob.get("coverage")
    if cov is not None and cov < MIN_COVERAGE:
        return False, []
    base_auc = base_global.get("auc", 0.0) * 100
    auc = glob.get("auc", 0.0) * 100
    degraded: List[dict] = []
    for seq, row in rows.items():
        a = fnum(row.get("auc"))
        b = fnum(base_rows.get(seq, {}).get("auc"))
        if a is None or b is None:
            continue
        if (b * 100 - a * 100) > SEQ_DROP_PP:
            degraded.append({"seq": seq, "base": round(b * 100, 2), "arm": round(a * 100, 2)})
    ok = bool(auc >= base_auc - ABS_TOL_AUC_PP and len(degraded) < MAX_DEGRADED_SEQS)
    return ok, degraded


def arm_summary(arms_root: str, base_rows: Dict[str, dict], base_global: dict,
                 arm: str) -> Optional[dict]:
    """把一个臂压成一行摘要（全局 + R4 + GMC 中间量）。"""
    rows, glob = load_arm(arms_root, arm)
    if rows is None or glob is None:
        return None
    ok, degraded = judge_r4(base_rows, base_global, rows, glob)
    fail_rates = [fnum(r.get("gmc_fail_rate")) for r in rows.values()]
    fail_rates = [v for v in fail_rates if v is not None]
    alpha_dev = [fnum(r.get("alpha_absdev_mean")) for r in rows.values()]
    alpha_dev = [v for v in alpha_dev if v is not None]
    ms = [fnum(r.get("ms_per_frame")) for r in rows.values()]
    ms = [v for v in ms if v is not None]
    return {
        "arm": arm,
        "num_sequences": glob.get("num_sequences"),
        "auc": glob.get("auc", 0.0) * 100,
        "precision": glob.get("precision", 0.0) * 100,
        "p_norm": glob.get("p_norm", 0.0) * 100,
        "lost_rate_ce": glob.get("lost_rate_ce", 0.0) * 100,
        "coverage": glob.get("coverage", 1.0) * 100,
        "escape_frames": glob.get("total_escape_frames"),
        "gmc_fail_rate_mean": (sum(fail_rates) / len(fail_rates) * 100) if fail_rates else None,
        "alpha_absdev_mean": (sum(alpha_dev) / len(alpha_dev)) if alpha_dev else None,
        "ms_per_frame_mean": (sum(ms) / len(ms)) if ms else None,
        "r4_pass": ok,
        "degraded_seqs": degraded,
        "n_degraded": len(degraded),
    }


def seq_impact(arms_root: str, arm: str, base: str) -> List[dict]:
    """逐序列对照：臂 vs 底座（ΔAUC / Δ跟丢 / Δms / GMC 拒绝率）。"""
    rows, _ = load_arm(arms_root, arm)
    brows, _ = load_arm(arms_root, base)
    if rows is None or brows is None:
        return []
    out: List[dict] = []
    for seq, row in sorted(rows.items()):
        brow = brows.get(seq, {})
        a = fnum(row.get("auc"))
        b = fnum(brow.get("auc"))
        out.append({
            "seq": seq,
            "auc": a * 100 if a is not None else None,
            "base_auc": b * 100 if b is not None else None,
            "delta_auc_pp": (a - b) * 100 if (a is not None and b is not None) else None,
            "lost_rate_ce": (fnum(row.get("lost_rate_ce")) or 0) * 100,
            "base_lost_rate_ce": (fnum(brow.get("lost_rate_ce")) or 0) * 100,
            "gmc_fail_rate": (fnum(row.get("gmc_fail_rate")) or 0) * 100,
            "base_gmc_fail_rate": (fnum(brow.get("gmc_fail_rate")) or 0) * 100,
            "ms_per_frame": fnum(row.get("ms_per_frame")),
            "base_ms_per_frame": fnum(brow.get("ms_per_frame")),
            "escape_frames": fnum(row.get("escape_frames")),
            "base_escape_frames": fnum(brow.get("escape_frames")),
        })
    return out


def sweep_diag(diag_root: str, arm: str, inlier_grid: List[float], cover_grid: List[int],
                residual_grid: List[float]) -> dict:
    """逐帧 GMC 特征缓存上扫门限：每条序列 GMC 采纳率（更新率）与拒绝归因。"""
    results_dir = os.path.join(diag_root, arm, "results")
    per_seq: Dict[str, dict] = {}
    if not os.path.isdir(results_dir):
        return {"arm": arm, "missing": True, "per_seq": {}}
    for name in sorted(os.listdir(results_dir)):
        if not name.endswith("_diag.csv"):
            continue
        seq = name[: -len("_diag.csv")]
        rows = list(csv.DictReader(open(os.path.join(results_dir, name), newline="", encoding="utf-8")))
        usable = [r for r in rows if int(fnum(r.get("frame")) or 0) > 0]
        if not usable:
            continue
        n = len(usable)
        entry = {"frames": n}
        entry["gmc_skipped"] = sum(1 for r in usable if int(fnum(r.get("gmc_skip")) or 0) == 1)
        entry["gmc_valid"] = sum(1 for r in usable if int(fnum(r.get("gmc_valid")) or 0) == 1)
        reject_codes: Dict[str, int] = {}
        for r in usable:
            code = (r.get("gmc_reject") or "-").strip() or "-"
            reject_codes[code] = reject_codes.get(code, 0) + 1
        entry["reject_codes"] = reject_codes
        for key, grid in (("gmc_min_inlier_ratio", inlier_grid),
                          ("gmc_min_cover_cells", cover_grid),
                          ("gmc_max_residual_px", residual_grid)):
            for thr in grid:
                accept = 0
                for r in usable:
                    ratio = fnum(r.get("gmc_inlier_ratio"))
                    cover = fnum(r.get("gmc_cover_cells"))
                    resid = fnum(r.get("gmc_residual"))
                    if ratio is None or cover is None or resid is None:
                        continue
                    ok = (ratio >= thr) if key == "gmc_min_inlier_ratio" else \
                         (cover >= thr) if key == "gmc_min_cover_cells" else (resid <= thr)
                    if ok:
                        accept += 1
                entry[f"accept@{key}={thr}"] = accept / n * 100
        per_seq[seq] = entry
    return {"arm": arm, "missing": False, "per_seq": per_seq}


def fmt(value: Optional[float], digits: int = 2, dash: str = "-") -> str:
    """格式化浮点；None → dash。"""
    if value is None:
        return dash
    if isinstance(value, float) and math.isnan(value):
        return dash
    return f"{value:.{digits}f}"


def build_report(arms_root: str, scan_root: Optional[str], out_path: str,
                 json_path: Optional[str]) -> dict:
    """生成门限扫描报告（markdown）+ 机读 JSON。"""
    base_rows, base_global = load_arm(arms_root, "A0")
    if base_rows is None or base_global is None:
        raise SystemExit(f"[FATAL] 缺 baseline 产物：{arms_root}/A0/metrics_per_sequence.csv|metrics_global.json")
    payload: dict = {"arms_root": arms_root, "baseline": "A0", "arms": {}, "families": {}}
    lines: List[str] = []
    lines += [
        "# GMC 门限扫描汇总（机器生成，勿手改）",
        "",
        f"> 产物根：`{arms_root}`；baseline = **A0**；R4 判据与 `scripts/harness_judge.py` 一字不差",
        f"> （全局 AUC ≥ baseline − {ABS_TOL_AUC_PP} pp 且退化序列 < {MAX_DEGRADED_SEQS} 条，"
        f"单序列退化线 {SEQ_DROP_PP} pp，coverage < {MIN_COVERAGE} 的臂跳过）。",
        "",
        "## 1. 全量臂表（70 序列口径）",
        "",
        "| 臂 | 门限族 | 底座 | 单变量 override | AUC | Δ vs A0 | 跟丢(CE)% | 跳出窗 | 覆盖% | ms/帧 | GMC 拒绝率% | 退化序列 | R4 |",
        "|:--|:--|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|:--|",
    ]
    order = ["A0", "A0h"] + list(GATE_ARMS.keys())
    base_auc = base_global.get("auc", 0.0) * 100
    for arm in order:
        summ = arm_summary(arms_root, base_rows, base_global, arm)
        if summ is None:
            continue
        payload["arms"][arm] = summ
        if arm in ("A0", "A0h"):
            base_txt, over_txt, fam_txt = "—", "（baseline / harness 自建路径）", "—"
        else:
            b, over, fam = GATE_ARMS[arm]
            base_txt, over_txt, fam_txt = b, f"`{over}`", FAMILY_LABEL.get(fam, fam)
        deg_txt = ", ".join(d["seq"] for d in summ["degraded_seqs"]) or "—"
        lines.append(
            f"| {arm} | {fam_txt} | {base_txt} | {over_txt} | {fmt(summ['auc'])} | "
            f"{summ['auc'] - base_auc:+.2f} | {fmt(summ['lost_rate_ce'])} | {summ['escape_frames']} | "
            f"{fmt(summ['coverage'], 1)} | {fmt(summ['ms_per_frame_mean'], 1)} | "
            f"{fmt(summ['gmc_fail_rate_mean'])} | {summ['n_degraded']} | "
            f"{'PASS' if summ['r4_pass'] else 'FAIL'} |"
        )
    lines.append("")
    lines += ["退化序列（逐条明细见 JSON `arms.<ARM>.degraded_seqs`）："]
    lines.append("")
    for arm, summ in payload["arms"].items():
        if summ["n_degraded"]:
            detail = "；".join(f"{d['seq']} {d['base']:.2f}→{d['arm']:.2f}" for d in summ["degraded_seqs"])
            lines.append(f"- **{arm}**（{summ['n_degraded']} 条）：{detail}")
    lines.append("")

    # ---- 逐族逐序列对照 ----
    lines += ["## 2. 门限族 × 逐序列影响（ΔAUC，pp）", ""]
    for fam in ("inlier", "cover", "updategate", "excl", "gmc-on", "gmc-off", "other"):
        members = [a for a, (_, _, f) in GATE_ARMS.items() if f == fam]
        if not members:
            continue
        payload["families"][fam] = {}
        lines += [f"### 2.{list(('inlier', 'cover', 'updategate', 'excl', 'gmc-on', 'gmc-off', 'other')).index(fam) + 1} "
                  f"{FAMILY_LABEL.get(fam, fam)}", "",
                  "| 臂 | 底座 | override | AUC | Δ vs 底座 | 退化序列数(vs A0) | ms/帧 | GMC 拒绝率% |",
                  "|:--|:--|:--|--:|--:|--:|--:|--:|"]
        for arm in members:
            b, over, _ = GATE_ARMS[arm]
            summ = payload["arms"].get(arm)
            brows, bglob = load_arm(arms_root, b)
            if summ is None or brows is None or bglob is None:
                continue
            lines.append(
                f"| {arm} | {b} | `{over}` | {fmt(summ['auc'])} | "
                f"{summ['auc'] - bglob.get('auc', 0.0) * 100:+.2f} | {summ['n_degraded']} | "
                f"{fmt(summ['ms_per_frame_mean'], 1)} | {fmt(summ['gmc_fail_rate_mean'])} |"
            )
            payload["families"][fam][arm] = {
                "base": b, "override": over, "summary": summ,
                "per_seq": seq_impact(arms_root, arm, b),
            }
        lines.append("")

    # ---- 受限扫描子集（含 DS2）----
    if scan_root and os.path.isdir(scan_root):
        srows, sglob = load_arm(scan_root, "scan_base")
        if srows is not None and sglob is not None:
            lines += ["## 3. 受限扫描子集（10 条验证子集；**不是全量口径**）", "",
                      "| 臂 | override | 序列数 | AUC | Δ vs scan_base | 跟丢(CE)% | 跳出窗 | ms/帧 |",
                      "|:--|:--|--:|--:|--:|--:|--:|--:|"]
            for arm, over in SCAN_ARMS.items():
                summ = arm_summary(scan_root, srows, sglob, arm)
                if summ is None:
                    continue
                lines.append(
                    f"| {arm} | `{over}` | {summ['num_sequences']} | {fmt(summ['auc'])} | "
                    f"{summ['auc'] - sglob.get('auc', 0.0) * 100:+.2f} | {fmt(summ['lost_rate_ce'])} | "
                    f"{summ['escape_frames']} | {fmt(summ['ms_per_frame_mean'], 1)} |"
                )
                payload.setdefault("scan", {})[arm] = summ
            lines.append("")
            ds_rows, _ = load_arm(scan_root, "scan_gmc_ds2")
            if ds_rows is not None:
                lines += ["### 3.1 DS2（gmc_downscale=2）逐序列对照 scan_base", "",
                          "| 序列 | base AUC | DS2 AUC | Δ pp | base ms | DS2 ms | base 跳出窗 | DS2 跳出窗 |",
                          "|:--|--:|--:|--:|--:|--:|--:|--:|"]
                for seq in sorted(srows):
                    b = fnum(srows[seq].get("auc")) or 0.0
                    d = fnum(ds_rows.get(seq, {}).get("auc")) or 0.0
                    lines.append(
                        f"| {seq} | {b * 100:.2f} | {d * 100:.2f} | {(d - b) * 100:+.2f} | "
                        f"{fmt(fnum(srows[seq].get('ms_per_frame')), 1)} | "
                        f"{fmt(fnum(ds_rows.get(seq, {}).get('ms_per_frame')), 1)} | "
                        f"{srows[seq].get('escape_frames')} | {ds_rows.get(seq, {}).get('escape_frames')} |"
                    )
                lines.append("")

    # ---- 门限取值盘点（下一轮扫描输入）----
    lines += ["## 4. 门限取值盘点（已扫 / 未扫）", "",
              "| 门限键 | 已扫取值 | 未扫（建议下一轮单变量） |", "|:--|:--|:--|"]
    todo = {
        "gmc_min_inlier_ratio": "0.15 / 0.50 / 0.65（收紧方向**从未扫过**）",
        "gmc_min_cover_cells": "5 / 8（收紧方向从未扫过）",
        "gmc_max_residual_px": "1.0 / 3.0（**从未扫过**）",
        "gmc_low_score_thr": "0.55 / 0.65（更保守；0.35/0.45 已证更差）",
        "gmc_downscale": "2 的**全 70 序列验证**；3（更粗）",
        "gmc_exclude_margin": "（0.03~0.30 已扫 5 档，够了）",
    }
    for key, scanned in SCANNED_GATES.items():
        lines.append(f"| `{key}` | {', '.join(str(v) for v in scanned)} | {todo.get(key, '—')} |")
    lines.append("")

    text = "\n".join(lines) + "\n"
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text)
    if json_path:
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
    return payload


def parse_args() -> argparse.Namespace:
    """命令行参数。"""
    p = argparse.ArgumentParser(description="GMC 门限扫描汇总器（只吃产物）")
    p.add_argument("--arms-root", default=None,
                   help="全量臂产物根（含 <ARM>/metrics_per_sequence.csv）")
    p.add_argument("--scan-root", default=None,
                   help="受限扫描子集产物根（含 scan_* 臂），可与 --arms-root 同根")
    p.add_argument("--diag-root", default=None,
                   help="逐帧 GMC 特征缓存根（含 <ARM>/results/*_diag.csv）")
    p.add_argument("--diag-arms", default="", help="逐帧扫描的臂（逗号分隔）")
    p.add_argument("--inlier-grid", default="0.20,0.35,0.50,0.65")
    p.add_argument("--cover-grid", default="4,6,8")
    p.add_argument("--residual-grid", default="1.0,2.0,3.0")
    p.add_argument("--out", default="gmc_gate_sweep.md")
    p.add_argument("--json", dest="json_out", default=None)
    return p.parse_args()


def main() -> int:
    """入口。"""
    args = parse_args()
    if args.arms_root:
        build_report(args.arms_root, args.scan_root or args.arms_root, args.out, args.json_out)
        print(f"[ok] 报告已写：{args.out}")
    if args.diag_root:
        arms = [a.strip() for a in args.diag_arms.split(",") if a.strip()]
        inlier_grid = [float(v) for v in args.inlier_grid.split(",") if v.strip()]
        cover_grid = [int(float(v)) for v in args.cover_grid.split(",") if v.strip()]
        residual_grid = [float(v) for v in args.residual_grid.split(",") if v.strip()]
        payload = {}
        for arm in arms:
            payload[arm] = sweep_diag(args.diag_root, arm, inlier_grid, cover_grid, residual_grid)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        print(f"[ok] 逐帧门限扫描已写：{args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
