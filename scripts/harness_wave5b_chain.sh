#!/usr/bin/env bash
# 第五波补充链（服务器）：等 S6 / S7 与主链完成 → judge_wave5b（含 S6/S7）→ 第五波报告 → memory §13 块
# 用法：setsid nohup bash /mnt/data/siping/gimbal_sot/code/harness_wave5b_chain.sh > /mnt/data/siping/gimbal_sot/out/wave5b_chain.log 2>&1 < /dev/null &
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT=$W/out/harness
BL=$W/out/harness_blind
ARMS=A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5,S6,S7

cd "$CODE" || exit 2
log () { echo "[chain5b $(date +%H:%M:%S)] $*"; }
wait_flag () { while [ ! -f "$1" ]; do sleep 60; done; }

log "等待 S6 / S7 / 主链完成"
wait_flag "$OUT/S6/done.flag"
wait_flag "$OUT/S7/done.flag"
wait_flag "$W/out/wave5_chain.done"
log "开始 judge_wave5b"
"$PY" harness_judge.py --root "$OUT" --arms "$ARMS" --gt-root "$DATA" --out "$OUT/judge_wave5b" > "$OUT/judge_wave5b.log" 2>&1
log "judge_wave5b rc=$?"

log "第五波报告"
"$PY" harness_wave5_report.py --dev-root "$OUT" --dev-arms "$ARMS" \
  --dev-judge "$OUT/judge_wave5b/judge_report.json" \
  --blind-root "$BL" --blind-arms A0,A0h,A3,A9 \
  --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib_wave5.md" --out "$W/out/wave5_report.md" > "$W/out/wave5_report.log" 2>&1
log "wave5_report rc=$?"

log "memory §12 / §13 块（重新生成，数字全部来自产物）"
"$PY" memory_wave45_block.py --dev-root "$OUT" --blind-root "$BL" \
  --dev-judge "$OUT/judge_wave4/judge_report.json" --blind-judge "$BL/judge_blind/judge_report.json" \
  --calib "$W/out/gate_calib.md" --out "$W/out/memory_wave4.md" \
  --dev-judge5 "$OUT/judge_wave5b/judge_report.json" --calib5 "$W/out/gate_calib_wave5.md" \
  --wave5-arms A11,A12,S1,S2,S4,S5,S6,S7 --out5 "$W/out/memory_wave5.md" > "$W/out/memory_wave5.log" 2>&1
log "memory_wave5 rc=$?"

date +%s > "$W/out/wave5b_chain.done"
log "ALL DONE"
