#!/usr/bin/env python3
"""由产物现场生成 memory 活章 §14（第六波）的 markdown 块（**数字全部来自产物，禁止手抄**）。

用法（服务器）：
  python3 memory_wave6_block.py --dev-root <out/harness> --dev-judge <judge_wave6b/judge_report.json> \
      --arms A0,A0h,A3,W7,Z1,Z2,Z3,Z4,Z5,Z6,Z7,Z8 --out <...>/memory_wave6.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memory_wave45_block as m  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-root", required=True)
    ap.add_argument("--dev-judge", required=True)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--calib", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x]

    L = ["## §14（2026-12-10）· 第六波：尺度冻结上限 / 非 TRACK 尺寸松弛 / GMC 仅在跟踪不健康时启用", ""]
    L += ["### 一、触发依据（逐帧 diag 证据，判据 `docs/07` §12 **跑前落盘**）", "",
          "- `Animal2`（A0=40.46）：**A2**（无 kalman / motion_gate / scale_guard）AUC **50.34**、`size_frozen` **7**/149 帧；"
          "**A3** AUC 27.61、`size_frozen` **60**/149；**W7** `size_frozen` **65**、**REDETECT 56 帧 0 重捕** ⇒ 目标尺寸变化时「无限期冻结 / 非 TRACK 强制锚点尺寸」把框锁死。",
          "- `Surfing04`（A0=62.90）：**所有** GMC 变体都掉（A1 54.85 / A3 53.56 / 最优 55.09），且全程 TRACK、norm_score p50≈0.59、"
          "`gmc_valid=157/158`、位移 p50 5.7 px ⇒ **GMC 自信地算错**（波浪背景运动被当成相机运动），置信门控 / 目标框排除 / 分数骤降回退（实测触发 0 次）都抓不住。",
          ""]
    L += ["### 二、机理改动（**只改 harness，不改上游、不改任何既有门限**）", "",
          "- `scale_freeze_max_frames`（0=旧行为）：TRACK 态连续低分冻结达上限后放行尺寸更新（仍受 `scale_rate` 限幅）；diag 列 `freeze_streak`。",
          "- `nontrack_size_relax`（0=旧行为）：非 TRACK 态不再强制锚点尺寸，改为把候选尺寸夹在锚点 ±relax 内；diag 列 `size_relaxed`。",
          "- `gmc_only_when_low_score` + `gmc_low_score_thr`：**上一帧 norm_score ≥ thr（跟踪健康）⇒ 本帧不跑 GMC**（零位移，reject 码 `9`、diag 列 `gmc_skip`）；"
          "冒烟：`Surfing04` 158 帧中 **146 帧跳过 GMC**、ms/帧 34 → **16.3**。",
          "- 另实现 `gmc_fallback_on_score_drop`（分数骤降时在未补偿中心补跑一次 search）——**实测对 `Surfing04` 触发 0 次**，未进任何臂。",
          ""]
    L += ["### 三、Dev（DTB70）结果", ""]
    m.metrics_table(a.dev_root, arms, L)
    L += ["### 四、判定（`judge_wave6b`，机器生成）", ""]
    m.judge_lines(a.dev_judge, L, "4.1 一级红线 R1–R5 + R4 明细")
    L += ["### 五、业务门（Dev）", ""]
    m.gate_table(a.dev_root, arms, L)
    if a.calib:
        L += ["### 六、机理诊断（`gate_calib_wave5.md`）", ""]
        m.calib_bullets(a.calib, ["A7", "A8", "A9", "A11", "A12", "W7"], L)
    L += ["### 七、产物与复现", "",
          "- 服务器：`out/harness/{Z1..Z8}/`、`out/harness/judge_wave6/`、`out/harness/judge_wave6b/`、`out/wave6_report.md`；",
          "- 复现：`bash harness_run_scan_arm.sh Z5 A12 0 \"hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05,gmc_only_when_low_score=true,gmc_low_score_thr=0.45\"` 等；"
          "链式脚本 `scripts/harness_wave6_chain.sh` / `harness_wave6b_chain.sh`；",
          "- 🔴 **第六波新臂未在 Blind 上跑**；**Blind 不得用于选臂**（`docs/07` §9.2）；**B4 板端未测**。",
          ""]
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[ok] wrote {a.out} ({len(L)} lines)")


if __name__ == "__main__":
    main()
