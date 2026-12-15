#!/usr/bin/env bash
# 第五波组合链（服务器）：W1（GPU2，X2 结束即开始）→ 等 5d/5e 完成 → W2/W3/W4 并行
# → judge_wave5f（含 W1..W4）→ 最终第五波报告 + memory §12 / §13 块
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT=$W/out/harness
BL=$W/out/harness_blind
ARMS=A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6,V7,V8,X1,X2,X3,W1,W2,W3,W4
W5ARMS=A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6,V7,V8,X1,X2,X3,W1,W2,W3,W4

cd "$CODE" || exit 2
log () { echo "[chain5f $(date +%H:%M:%S)] $*"; }
wait_flag () { while [ ! -f "$1" ]; do sleep 45; done; }

run () {
  log "start $1 (base=$2 gpu=$3 override=$4)"
  bash harness_run_scan_arm.sh "$1" "$2" "$3" "$4" > "$OUT/$1.run.log" 2>&1
  log "$1 rc=$? done=$([ -f "$OUT/$1/done.flag" ] && echo Y || echo N)"
}

log "等 X2 结束（GPU2 空闲）→ 跑 W1"
wait_flag "$OUT/X2/done.flag"
run W1 A12 2 "low_score_freeze_thr=0.30,gmc_min_inlier_ratio=0.20"

log "等 5d / 5e 链完成"
wait_flag "$W/out/wave5d_chain.done"
wait_flag "$W/out/wave5e_chain.done"
log "跑 W2 / W3 / W4"
( run W2 A12 0 "low_score_freeze_thr=0.30,scale_rate=0.20" ) &
P1=$!
( run W3 A12 1 "low_score_freeze_thr=0.30,gate_sigma_cells=6.0" ) &
P2=$!
( run W4 A12 3 "low_score_freeze_thr=0.30,hold_in_thr=0.20" ) &
P3=$!
wait $P1; wait $P2; wait $P3
log "W 系列结束"

log "judge_wave5f"
"$PY" harness_judge.py --root "$OUT" --arms "$ARMS" --gt-root "$DATA" --out "$OUT/judge_wave5f" > "$OUT/judge_wave5f.log" 2>&1
log "judge_wave5f rc=$?"

log "第五波报告（最终）"
"$PY" harness_wave5_report.py --dev-root "$OUT" --dev-arms "$ARMS" \
  --dev-judge "$OUT/judge_wave5f/judge_report.json" \
  --blind-root "$BL" --blind-arms A0,A0h,A3,A9 \
  --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib_wave5.md" --out "$W/out/wave5_report.md" > "$W/out/wave5_report.log" 2>&1
log "wave5_report rc=$?"

log "memory §12 / §13 块（最终）"
"$PY" memory_wave45_block.py --dev-root "$OUT" --blind-root "$BL" \
  --dev-judge "$OUT/judge_wave4/judge_report.json" --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib.md" --out "$W/out/memory_wave4.md" \
  --dev-judge5 "$OUT/judge_wave5f/judge_report.json" --calib5 "$W/out/gate_calib_wave5.md" \
  --wave5-arms "$W5ARMS" --out5 "$W/out/memory_wave5.md" > "$W/out/memory_wave5.log" 2>&1
log "memory_wave5 rc=$?"

date +%s > "$W/out/wave5f_chain.done"
log "ALL DONE"
