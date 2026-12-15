#!/usr/bin/env bash
# 第八波新增（2026-12-14）：滚动派发剩余臂（并发上限 3、每卡 1 臂、错峰 ≥ 30 s）。
# 用法（服务器）：bash rollout_remaining.sh "D6 A9 3 gmc_min_cover_cells=8" "D7 A9 0 gmc_max_residual_px=1.0" ...
# 每条参数 = NAME BASE GPU OVERRIDE；已存在 done.flag 的臂直接跳过（launch_arm.sh 也会再判一次）。
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
MAX_CONC=${MAX_CONC:-3}

for spec in "$@"; do
  set -- $spec
  NAME=${1:?} BASE=${2:?} GPU=${3:?} OVR=${4:?}
  if [ -f "$W/out/harness/$NAME/done.flag" ]; then
    echo "$(date +%T) SKIP $NAME (done.flag)"
    continue
  fi
  while true; do
    n=$(pgrep -fc "gimbal_harness_run.py --arm" || true)
    g=$(pgrep -af "gimbal_harness_run.py --arm" | grep -c -- "--gpu-id $GPU" || true)
    if [ "${n:-0}" -lt "$MAX_CONC" ] && [ "${g:-0}" -eq 0 ]; then
      echo "$(date +%T) LAUNCH $NAME base=$BASE gpu=$GPU (running=$n)"
      bash "$W/code/wave8/launch_arm.sh" "$NAME" "$BASE" "$GPU" "$OVR"
      sleep 30
      break
    fi
    sleep 20
  done
done
echo "$(date +%T) rollout_remaining: 队列派发完毕（各臂是否跑完看各自 done.flag）"
