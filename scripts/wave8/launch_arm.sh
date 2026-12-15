#!/usr/bin/env bash
# 第八波新增（2026-12-14）：以 `setsid nohup` 起一个门限扫描臂 + 60 s 采样看门狗（服务器侧）。
# 用法（服务器）：bash launch_arm.sh <NAME> <BASE_ARM> <GPU_ID> "<key=value>"
#   例：bash launch_arm.sh D1 A3 0 "gmc_downscale=2"
# 线程钉死：OMP / MKL / OPENBLAS / NUMEXPR ≤ 4 + `cv2.setNumThreads(4)`（py_shim）+ ffmpeg -threads 4（py_shim 不管 ffmpeg，本波不渲染 OSD）。
# 看门狗：每 60 s 采样 GPU / MemAvailable 落 `<OUT>.watchdog.log`；MemAvailable < 20% RAM（128545 MB 的 20% = 25709 MB）⇒ 杀掉本臂。
# 日志落 `out/harness/`（不落 /tmp）。
set -uo pipefail

NAME=${1:?NAME}
BASE=${2:?BASE_ARM}
GPU=${3:-0}
OVR=${4:?override key=value}

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
OUT=$W/out/harness/$NAME
mkdir -p "$OUT"
cd "$CODE" || exit 2

if [ -f "$OUT/done.flag" ]; then
  echo "SKIP $NAME: done.flag 已存在（不重跑；如需重跑请先删 done.flag）"
  exit 0
fi
# 用 `--out <本臂产物目录>` 做唯一匹配（不同臂的 --arm/--override 可能互相包含，不能当唯一键）
PAT="--out $OUT --gpu-id"
if pgrep -f "$PAT" >/dev/null 2>&1; then
  echo "SKIP $NAME: 同名臂已在跑"
  exit 0
fi

export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
export PYTHONPATH=$CODE/public_clips/py_shim

setsid nohup bash harness_run_scan_arm.sh "$NAME" "$BASE" "$GPU" "$OVR" > "$OUT.run.log" 2>&1 < /dev/null &
echo "started $NAME base=$BASE gpu=$GPU override=$OVR pid=$!"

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
echo "watchdog $NAME pid=$!"
