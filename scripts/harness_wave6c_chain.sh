#!/usr/bin/env bash
# 第六波补充链 2（服务器）：Z9..Z12（GMC 净收益复核）→ judge_wave6c → wave6 报告（最终）
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT=$W/out/harness
BL=$W/out/harness_blind
BASE=A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6,V7,V8,X1,X2,X3,W1,W4,W5,W6,W7,Y1,Y2,Y3,Y4,Z1,Z2,Z3,Z4,Z5,Z6,Z7,Z8
ARMS=$BASE,Z9,Z10,Z11,Z12
W7O="hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05"

cd "$CODE" || exit 2
log () { echo "[chain6c $(date +%H:%M:%S)] $*"; }
wait_flag () { while [ ! -f "$1" ]; do sleep 45; done; }

run () {
  log "start $1 (base=$2 gpu=$3 override=$4)"
  bash harness_run_scan_arm.sh "$1" "$2" "$3" "$4" > "$OUT/$1.run.log" 2>&1
  log "$1 rc=$? done=$([ -f "$OUT/$1/done.flag" ] && echo Y || echo N)"
}

( run Z9 A3 0 "gmc=false" ) &
P1=$!
( run Z10 A12 1 "$W7O,gmc=false" ) &
P2=$!
( run Z11 A3 3 "gmc=false,hold_in_thr=0.20,low_score_freeze_thr=0.30" ) &
P3=$!
( wait_flag "$OUT/Z7/done.flag"; run Z12 A2 2 "gmc=false" ) &
P4=$!
wait $P1; wait $P2; wait $P3; wait $P4
log "Z9..Z12 结束"

log "等 6b 链完成（避免覆盖它的报告）"
wait_flag "$W/out/wave6b_chain.done"

log "judge_wave6c"
"$PY" harness_judge.py --root "$OUT" --arms "$ARMS" --gt-root "$DATA" --out "$OUT/judge_wave6c" > "$OUT/judge_wave6c.log" 2>&1
log "judge_wave6c rc=$?"

log "第六波报告（最终）"
"$PY" harness_wave5_report.py --dev-root "$OUT" --dev-arms "$ARMS" \
  --dev-judge "$OUT/judge_wave6c/judge_report.json" \
  --blind-root "$BL" --blind-arms A0,A0h,A3,A9 \
  --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib_wave5.md" --out "$W/out/wave6_report.md" > "$W/out/wave6_report.log" 2>&1
log "wave6_report rc=$?"

date +%s > "$W/out/wave6c_chain.done"
log "ALL DONE"
