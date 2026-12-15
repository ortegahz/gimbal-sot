#!/usr/bin/env bash
# 第八波新增（2026-12-14）：Blind（UAV123 71 条）门限扫描臂的 `setsid nohup` 启动器 + 60 s 采样看门狗。
# 用法（服务器）：bash launch_arm_blind.sh <NAME> <BASE_ARM> <GPU_ID> "<key=value>"
# 🔴 Blind **只报泛化**，不得用于选臂 / 调门限。产物落 `out/harness_blind/<NAME>/`，日志落 `out/harness_blind/`。
set -uo pipefail

NAME=${1:?NAME}
BASE=${2:?BASE_ARM}
GPU=${3:-0}
OVR=${4:?override key=value}

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
OUT=$W/out/harness_blind/$NAME
mkdir -p "$OUT"
cd "$CODE" || exit 2

if [ -f "$OUT/done.flag" ]; then
  echo "SKIP $NAME (blind): done.flag 已存在（不重跑）"
  exit 0
fi
PAT="--out $OUT --gpu-id"
if pgrep -f "$PAT" >/dev/null 2>&1; then
  echo "SKIP $NAME (blind): 同名臂已在跑"
  exit 0
fi

export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
export PYTHONPATH=$CODE/public_clips/py_shim

setsid nohup bash wave8/harness_run_scan_arm_blind.sh "$NAME" "$BASE" "$GPU" "$OVR" > "$OUT.blind.log" 2>&1 < /dev/null &
echo "started $NAME (blind) base=$BASE gpu=$GPU override=$OVR pid=$!"

setsid nohup bash -c '
  OUT="$1"; PAT="$2"
  while [ ! -f "$OUT/done.flag" ]; do
    a=$(free -m | awk "NR==2{print \$7}")
    echo "$(date +%T) $(nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader | tr "\n" ";") avail=${a}MB"
    if [ "$a" -lt 25709 ]; then
      echo "WATCHDOG: MemAvailable ${a} MB < 20% RAM -> kill $PAT"
      pkill -f "$PAT" || true
    fi
    sleep 60
  done
  echo "$(date +%T) done.flag seen"
' _ "$OUT" "$PAT" > "$OUT.watchdog.log" 2>&1 < /dev/null &
echo "watchdog $NAME (blind) pid=$!"
