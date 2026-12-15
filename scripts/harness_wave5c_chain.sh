#!/usr/bin/env bash
# 第五波补充链（服务器）：V1..V6 单变量扫描（底座 A12；GPU0/GPU3 各串行 3 个）→ 等主链与 5b 链完成
# → judge_wave5c（含 V*）→ 第五波报告（最终）→ memory §12 / §13 块（重新生成）
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT=$W/out/harness
BL=$W/out/harness_blind
ARMS=A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6

cd "$CODE" || exit 2
log () { echo "[chain5c $(date +%H:%M:%S)] $*"; }
wait_flag () { while [ ! -f "$1" ]; do sleep 60; done; }

run () {  # $1=NAME $2=BASE $3=GPU $4=override
  log "start $1 (base=$2 gpu=$3 override=$4)"
  bash harness_run_scan_arm.sh "$1" "$2" "$3" "$4" > "$OUT/$1.run.log" 2>&1
  log "$1 rc=$? done=$([ -f "$OUT/$1/done.flag" ] && echo Y || echo N)"
}

( run V1 A12 0 "gmc_min_inlier_ratio=0.20"; run V3 A12 0 "gate_sigma_cells=6.0"; run V5 A12 0 "hold_in_thr=0.20" ) &
P1=$!
( run V6 A12 3 "low_score_freeze_thr=0.30"; run V2 A12 3 "gmc_min_cover_cells=4"; run V4 A12 3 "scale_rate=0.20" ) &
P2=$!
wait $P1; wait $P2
log "V 系列全部结束"

log "等待主链 / 5b 链完成"
wait_flag "$W/out/wave5_chain.done"
wait_flag "$W/out/wave5b_chain.done"

log "judge_wave5c"
"$PY" harness_judge.py --root "$OUT" --arms "$ARMS" --gt-root "$DATA" --out "$OUT/judge_wave5c" > "$OUT/judge_wave5c.log" 2>&1
log "judge_wave5c rc=$?"

log "第五波报告（最终）"
"$PY" harness_wave5_report.py --dev-root "$OUT" --dev-arms "$ARMS" \
  --dev-judge "$OUT/judge_wave5c/judge_report.json" \
  --blind-root "$BL" --blind-arms A0,A0h,A3,A9 \
  --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib_wave5.md" --out "$W/out/wave5_report.md" > "$W/out/wave5_report.log" 2>&1
log "wave5_report rc=$?"

log "memory §12 / §13 块（最终）"
"$PY" memory_wave45_block.py --dev-root "$OUT" --blind-root "$BL" \
  --dev-judge "$OUT/judge_wave4/judge_report.json" --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib.md" --out "$W/out/memory_wave4.md" \
  --dev-judge5 "$OUT/judge_wave5c/judge_report.json" --calib5 "$W/out/gate_calib_wave5.md" \
  --wave5-arms A11,A12,S1,S2,S4,S5,S6,S7,V1,V2,V3,V4,V5,V6 --out5 "$W/out/memory_wave5.md" > "$W/out/memory_wave5.log" 2>&1
log "memory_wave5 rc=$?"

date +%s > "$W/out/wave5c_chain.done"
log "ALL DONE"
