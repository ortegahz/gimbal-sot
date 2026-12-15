#!/usr/bin/env bash
# 第九波 B（服务器侧）：合成 F*/M* → harness_metrics → harness_business_gate → harness_judge。**纯 CPU，不跑推理**。
# 用法（服务器，cwd = /mnt/data/siping/gimbal_sot/code）：bash wave9/run_offline_b.sh [dev|blind]
# 规则与阈值 = docs/20 §4（跑前落盘，跑后不改）；线程钉死 ≤ 4；日志落 out/harness*/（⛔ 不落 /tmp）；
# ⛔ 不改已有脚本、不改判据。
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
  BASE=A0,A0h,A3,A7,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8,C4a,C5a
  JOUT=$ROOT/judge_wave9b
  RULES=(
    "F1 fb_geom A3,A0h 0.35"
    "F2 fb_state A3,A0h 0.35"
    "F3 fb_hyst A3,A0h 0.35"
    "M1 geom_only A0h,A3"
    "M2 medoid A0h,A3,A7"
    "M3 medoid A0h,A3,A7,A9,W7,D1,D3"
    "M4 medoid_track A0h,A3,A7,A9,W7,D1,D3"
  )
else
  ROOT=$W/out/harness_blind
  GT=$W/data/uav123_blind
  NANPOL=exclude
  BASE=A0,A0h,A3,A9,D1,C4a,C5a
  JOUT=$ROOT/judge_blind_wave9b
  RULES=(
    "F1 fb_geom A3,A0h 0.35"
    "F2 fb_state A3,A0h 0.35"
    "F3 fb_hyst A3,A0h 0.35"
    "M1 geom_only A0h,A3"
    "M4b medoid_track A0h,A3,A9,D1"
  )
fi
LOG=$ROOT/wave9b_offline_$SPLIT.log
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
    fb_geom|fb_state) EXTRA=(--primary A3 --fallback A0h --theta "$P4");;
    fb_hyst)          EXTRA=(--primary A3 --fallback A0h --theta "$P4" --theta-out 0.45 --n-bad 2 --n-good 3);;
    geom_only)        EXTRA=(--primary A3 --fallback A0h);;
  esac
  echo "--- [$NAME] rule=$RULE arms=$ARMS ${P4:-}" | tee -a "$LOG"
  "$PY" wave9/offline_select_b.py --root "$ROOT" --name "$NAME" --rule "$RULE" --arms "$ARMS" --out "$OUT" "${EXTRA[@]}" 2>&1 | tee -a "$LOG" | tail -2
  "$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$GT" --taco-root "$TACO" --model-name "$NAME" --gt-nan-policy "$NANPOL" 2>&1 | tee "$OUT/metrics.log" | tail -9 | tee -a "$LOG"
  "$PY" harness_business_gate.py --arm-dir "$OUT" --gt-root "$GT" --gt-nan-policy "$NANPOL" --out "$OUT/business_gate.json" --md "$OUT/business_gate.md" 2>&1 | tee -a "$LOG" | tail -1
  SYN="$SYN,$NAME"
done

"$PY" harness_judge.py --root "$ROOT" --arms "$BASE$SYN" --gt-root "$GT" --out "$JOUT" 2>&1 | tee -a "$LOG" | tail -3
echo "=== $(date '+%F %T') done split=$SPLIT ===" | tee -a "$LOG"
