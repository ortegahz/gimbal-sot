#!/usr/bin/env bash
# 第六波（服务器）：Z1..Z4 四卡并行 → judge_wave6 → wave6 报告
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT=$W/out/harness
BL=$W/out/harness_blind
BASE=A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6,V7,V8,X1,X2,X3,W1,W4,W5,W6,W7,Y1,Y2,Y3,Y4
ARMS=$BASE,Z1,Z2,Z3,Z4
W7O="hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05"

cd "$CODE" || exit 2
log () { echo "[chain6 $(date +%H:%M:%S)] $*"; }

run () {
  log "start $1 (base=$2 gpu=$3 override=$4)"
  bash harness_run_scan_arm.sh "$1" "$2" "$3" "$4" > "$OUT/$1.run.log" 2>&1
  log "$1 rc=$? done=$([ -f "$OUT/$1/done.flag" ] && echo Y || echo N)"
}

( run Z1 A3 0 "scale_freeze_max_frames=8" ) &
P1=$!
( run Z2 A12 1 "$W7O,scale_freeze_max_frames=8" ) &
P2=$!
( run Z3 A12 2 "$W7O,nontrack_size_relax=0.30" ) &
P3=$!
( run Z4 A12 3 "$W7O,scale_freeze_max_frames=8,nontrack_size_relax=0.30" ) &
P4=$!
wait $P1; wait $P2; wait $P3; wait $P4
log "Z 系列结束"

log "judge_wave6"
"$PY" harness_judge.py --root "$OUT" --arms "$ARMS" --gt-root "$DATA" --out "$OUT/judge_wave6" > "$OUT/judge_wave6.log" 2>&1
log "judge_wave6 rc=$?"

log "第六波报告"
"$PY" harness_wave5_report.py --dev-root "$OUT" --dev-arms "$ARMS" \
  --dev-judge "$OUT/judge_wave6/judge_report.json" \
  --blind-root "$BL" --blind-arms A0,A0h,A3,A9 \
  --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib_wave5.md" --out "$W/out/wave6_report.md" > "$W/out/wave6_report.log" 2>&1
log "wave6_report rc=$?"

date +%s > "$W/out/wave6_chain.done"
log "ALL DONE"
