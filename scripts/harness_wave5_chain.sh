#!/usr/bin/env bash
# 第五波链（服务器）：等 Blind 两臂跑完 → Blind 判定 → 第四波报告 → A11/A12 → 门限扫描 S1/S2/S4/S5 → judge_wave5
# 用法（服务器）：cd /mnt/data/siping/gimbal_sot/code && nohup bash harness_wave5_chain.sh > ../out/wave5_chain.log 2>&1 &
# 判据 = docs/07 §10（跑前落盘）；Dev = DTB70；Blind 只用于报泛化。
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
BL=$W/out/harness_blind
OUT=$W/out/harness

cd "$CODE" || exit 2
log () { echo "[chain $(date +%H:%M:%S)] $*"; }
wait_flag () { while [ ! -f "$1" ]; do sleep 60; done; }

gate () {
  "$PY" harness_business_gate.py --arm-dir "$OUT/$1" --gt-root "$DATA" --gt-nan-policy keep \
    --out "$OUT/$1/business_gate.json" --md "$OUT/$1/business_gate.md" 2>&1 | tail -2
}

log "等待 Blind A3 / A9 完成"
wait_flag "$BL/A3/done.flag"
wait_flag "$BL/A9/done.flag"
log "Blind 完成"

log "Blind 判定"
"$PY" harness_judge.py --root "$BL" --arms A0,A0h,A3,A9 --gt-root "$W/data/uav123_blind" \
  --out "$BL/judge_blind" > "$BL/judge_blind.log" 2>&1
log "judge_blind rc=$?"

log "第四波报告"
"$PY" harness_wave4_report.py --dev-root "$OUT" --blind-root "$BL" \
  --dev-arms A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10 --blind-arms A0,A0h,A3,A9 \
  --dev-judge "$OUT/judge_wave4/judge_report.json" --blind-judge "$BL/judge_blind/judge_report.json" \
  --out "$W/out/wave4_report.md" > "$W/out/wave4_report.log" 2>&1
log "wave4_report rc=$?"

log "Stage A：A11(GPU1) + A12(GPU2)"
bash harness_run_arm.sh A11 1 > "$OUT/A11.run.log" 2>&1 &
P1=$!
bash harness_run_arm.sh A12 2 > "$OUT/A12.run.log" 2>&1 &
P2=$!
wait $P1; log "A11 rc=$?"
wait $P2; log "A12 rc=$?"
gate A11; gate A12

log "Stage B：S1 = A9 + gmc_min_inlier_ratio=0.20 (GPU1)；S2 = A9 + gmc_min_cover_cells=4 (GPU2)"
bash harness_run_scan_arm.sh S1 A9 1 "gmc_min_inlier_ratio=0.20" > "$OUT/S1.run.log" 2>&1 &
P1=$!
bash harness_run_scan_arm.sh S2 A9 2 "gmc_min_cover_cells=4" > "$OUT/S2.run.log" 2>&1 &
P2=$!
wait $P1; log "S1 rc=$?"
wait $P2; log "S2 rc=$?"

log "Stage C：S4 = A8 + recapture_z0_sim_thr=0.80 (GPU1)；S5 = A12 + recapture_z0_sim_thr=0.80 (GPU2)"
bash harness_run_scan_arm.sh S4 A8 1 "recapture_z0_sim_thr=0.80" > "$OUT/S4.run.log" 2>&1 &
P1=$!
bash harness_run_scan_arm.sh S5 A12 2 "recapture_z0_sim_thr=0.80" > "$OUT/S5.run.log" 2>&1 &
P2=$!
wait $P1; log "S4 rc=$?"
wait $P2; log "S5 rc=$?"

log "门限标定诊断（含 A11/A12 的 gmc_excl）"
"$PY" harness_gate_calib.py --root "$OUT" --arms A7,A8,A9,A11,A12 \
  --judge "$OUT/judge_wave4/judge_report.json" --out "$W/out/gate_calib_wave5.md" > "$W/out/gate_calib_wave5.log" 2>&1
log "gate_calib rc=$?"

log "judge_wave5"
"$PY" harness_judge.py --root "$OUT" \
  --arms A0,A0h,A1,A2,A3,A4,A5,A6,A7,A8,A9,A10,A11,A12,S1,S2,S4,S5 \
  --gt-root "$DATA" --out "$OUT/judge_wave5" > "$OUT/judge_wave5.log" 2>&1
log "judge_wave5 rc=$?"

date +%s > "$W/out/wave5_chain.done"
log "ALL DONE"
