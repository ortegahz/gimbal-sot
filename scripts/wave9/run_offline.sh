#!/usr/bin/env bash
# 第九波 A（服务器侧）：合成 C* → harness_metrics → harness_business_gate → harness_judge。**纯 CPU，不跑推理**。
# 用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：bash wave9/run_offline.sh [dev|blind]
# 规则与阈值 = docs/18 §4（跑前落盘）；线程钉死 ≤ 4；日志落 out/harness*/（⛔ 不落 /tmp）；⛔ 不改已有脚本、不改判据。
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
  BASE=A0,A0h,A3,A7,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8
  JOUT=$ROOT/judge_wave9
  RULES=(
    "C1 argmax A0h,A3"
    "C2 argmax A0h,A3,A7"
    "C2b argmax A0h,A3,A9"
    "C3 argmax A0h,A3,A7,A9,W7"
    "C4a fallback_thr A3,A0h 0.35"
    "C4b fallback_thr A3,A0h 0.45"
    "C4c fallback_thr A3,A0h 0.55"
    "C5a argmax_geom A0h,A3 0.1"
    "C5b argmax_geom A0h,A3,A7 0.1"
    "C6 state_fallback A3,A0h 3"
  )
else
  ROOT=$W/out/harness_blind
  GT=$W/data/uav123_blind
  NANPOL=exclude
  BASE=A0,A0h,A3,A9,D1
  JOUT=$ROOT/judge_blind_wave9
  RULES=(
    "C1 argmax A0h,A3"
    "C2b argmax A0h,A3,A9"
    "C4a fallback_thr A3,A0h 0.35"
    "C4b fallback_thr A3,A0h 0.45"
    "C4c fallback_thr A3,A0h 0.55"
    "C5a argmax_geom A0h,A3 0.1"
    "C6 state_fallback A3,A0h 3"
  )
fi
LOG=$ROOT/wave9_offline_$SPLIT.log
cd "$CODE" || exit 2
echo "=== $(date '+%F %T') split=$SPLIT root=$ROOT gt=$GT nan_policy=$NANPOL ===" | tee "$LOG"
uptime | tee -a "$LOG"; free -m | head -2 | tee -a "$LOG"

SYN=""
for spec in "${RULES[@]}"; do
  set -- $spec
  NAME=$1; RULE=$2; ARMS=$3; P4=${4:-}
  OUT=$ROOT/$NAME
  if [ -d "$OUT" ]; then
    mv "$OUT" "$OUT.prev_$(date +%s)" || exit 2      # 不删旧产物，只让位
  fi
  EXTRA=()
  case "$RULE" in
    fallback_thr)   EXTRA=(--primary A3 --fallback A0h --theta "$P4");;
    argmax_geom)    EXTRA=(--min-iou "$P4");;
    state_fallback) EXTRA=(--primary A3 --fallback A0h --n-frozen "$P4");;
  esac
  echo "--- [$NAME] rule=$RULE arms=$ARMS ${P4:-}" | tee -a "$LOG"
  "$PY" wave9/offline_select.py --root "$ROOT" --name "$NAME" --rule "$RULE" --arms "$ARMS" --out "$OUT" "${EXTRA[@]}" 2>&1 | tee -a "$LOG" | tail -2
  "$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$GT" --taco-root "$TACO" --model-name "$NAME" --gt-nan-policy "$NANPOL" 2>&1 | tee "$OUT/metrics.log" | tail -9 | tee -a "$LOG"
  "$PY" harness_business_gate.py --arm-dir "$OUT" --gt-root "$GT" --gt-nan-policy "$NANPOL" --out "$OUT/business_gate.json" --md "$OUT/business_gate.md" 2>&1 | tee -a "$LOG" | tail -1
  SYN="$SYN,$NAME"
done

"$PY" harness_judge.py --root "$ROOT" --arms "$BASE$SYN" --gt-root "$GT" --out "$JOUT" 2>&1 | tee -a "$LOG" | tail -3
echo "=== $(date '+%F %T') done split=$SPLIT ===" | tee -a "$LOG"
