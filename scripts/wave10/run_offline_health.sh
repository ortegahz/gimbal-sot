#!/usr/bin/env bash
# 第十波 A（服务器侧）：合成 K1..K5 → harness_metrics → harness_business_gate → harness_judge。**纯 CPU，不跑推理**。
# 用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：bash wave10/run_offline_health.sh [dev|blind]
# 规则与阈值 = docs/22 §3（跑前落盘）；线程钉死 ≤ 4；日志落 out/harness*/（⛔ 不落 /tmp）；⛔ 不改已有脚本、不改判据。
set -uo pipefail

SPLIT=${1:-dev}
W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
TACO=$CODE/TaCo-Tracker
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4

if [ "$SPLIT" = dev ]; then
  ROOT=$W/out/harness
  GT=/mnt/data/siping/datasets/manu/DTB70/DTB70
  NANPOL=keep
  BASE=A0,A0h,A3,A7,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8,C4a,C5a,F3,M4
  JOUT=$ROOT/judge_wave10a
else
  ROOT=$W/out/harness_blind
  GT=$W/data/uav123_blind
  NANPOL=exclude
  BASE=A0,A0h,A3,A9,D1,C4a,C5a,F3,M4b
  JOUT=$ROOT/judge_blind_wave10a
fi
LOG=$ROOT/wave10a_offline_$SPLIT.log
cd "$CODE" || exit 2
echo "=== $(date '+%F %T') split=$SPLIT root=$ROOT gt=$GT nan_policy=$NANPOL ===" | tee "$LOG"
uptime | tee -a "$LOG"; free -m | head -2 | tee -a "$LOG"

# NAME RULE N THR
RULES=(
  "K1 once 100 0.05,0.30,0.30"
  "K2 once 100 0.10,0.50,0.50"
  "K3 once 200 0.05,0.30,0.30"
  "K4 once 200 0.10,0.50,0.50"
  "K5 rolling 100 0.05,0.30,0.30"
)
SYN=""
for spec in "${RULES[@]}"; do
  set -- $spec
  NAME=$1; RULE=$2; N=$3; THR=$4
  OUT=$ROOT/$NAME
  if [ -d "$OUT" ]; then
    mv "$OUT" "$OUT.prev_$(date +%s)" || exit 2      # 不删旧产物，只让位
  fi
  echo "--- [$NAME] rule=$RULE n=$N thr=$THR" | tee -a "$LOG"
  "$PY" wave10/offline_health_switch.py --root "$ROOT" --name "$NAME" --rule "$RULE" \
    --primary A3 --fallback A0h --n "$N" --thr "$THR" --out "$OUT" 2>&1 | tee -a "$LOG" | tail -2
  "$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$GT" --taco-root "$TACO" --model-name "$NAME" --gt-nan-policy "$NANPOL" 2>&1 | tee "$OUT/metrics.log" | tail -9 | tee -a "$LOG"
  "$PY" harness_business_gate.py --arm-dir "$OUT" --gt-root "$GT" --gt-nan-policy "$NANPOL" --out "$OUT/business_gate.json" --md "$OUT/business_gate.md" 2>&1 | tee -a "$LOG" | tail -1
  SYN="$SYN,$NAME"
done

"$PY" harness_judge.py --root "$ROOT" --arms "$BASE$SYN" --gt-root "$GT" --out "$JOUT" 2>&1 | tee -a "$LOG" | tail -3
echo "=== $(date '+%F %T') done split=$SPLIT ===" | tee -a "$LOG"
