#!/usr/bin/env bash
# 第五波补充链 2（服务器）：等 5c 链完成 → V7（排除 margin 0.05）/ V8（A11 + 打开 Z0 门 @0.80）
# → judge_wave5d（含 V7/V8）→ 第五波报告（最终）→ memory §12 / §13 块（最终）
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT=$W/out/harness
BL=$W/out/harness_blind
ARMS=A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6,V7,V8
W5ARMS=A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6,V7,V8

cd "$CODE" || exit 2
log () { echo "[chain5d $(date +%H:%M:%S)] $*"; }
wait_flag () { while [ ! -f "$1" ]; do sleep 60; done; }

run () {
  log "start $1 (base=$2 gpu=$3 override=$4)"
  bash harness_run_scan_arm.sh "$1" "$2" "$3" "$4" > "$OUT/$1.run.log" 2>&1
  log "$1 rc=$? done=$([ -f "$OUT/$1/done.flag" ] && echo Y || echo N)"
}

log "等待 5c 链完成"
wait_flag "$W/out/wave5c_chain.done"
log "5c 完成，开始 V7 / V8"
( run V7 A12 0 "gmc_exclude_margin=0.05" ) &
P1=$!
( run V8 A11 3 "recapture_z0_gate=true,recapture_z0_sim_thr=0.80" ) &
P2=$!
wait $P1; wait $P2
log "V7 / V8 结束"

log "judge_wave5d"
"$PY" harness_judge.py --root "$OUT" --arms "$ARMS" --gt-root "$DATA" --out "$OUT/judge_wave5d" > "$OUT/judge_wave5d.log" 2>&1
log "judge_wave5d rc=$?"

log "第五波报告（最终）"
"$PY" harness_wave5_report.py --dev-root "$OUT" --dev-arms "$ARMS" \
  --dev-judge "$OUT/judge_wave5d/judge_report.json" \
  --blind-root "$BL" --blind-arms A0,A0h,A3,A9 \
  --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib_wave5.md" --out "$W/out/wave5_report.md" > "$W/out/wave5_report.log" 2>&1
log "wave5_report rc=$?"

log "memory §12 / §13 块（最终）"
"$PY" memory_wave45_block.py --dev-root "$OUT" --blind-root "$BL" \
  --dev-judge "$OUT/judge_wave4/judge_report.json" --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib.md" --out "$W/out/memory_wave4.md" \
  --dev-judge5 "$OUT/judge_wave5d/judge_report.json" --calib5 "$W/out/gate_calib_wave5.md" \
  --wave5-arms "$W5ARMS" --out5 "$W/out/memory_wave5.md" > "$W/out/memory_wave5.log" 2>&1
log "memory_wave5 rc=$?"

date +%s > "$W/out/wave5d_chain.done"
log "ALL DONE"
