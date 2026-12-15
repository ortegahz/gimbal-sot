#!/usr/bin/env bash
# 用 TaCo-T 在一条视频上跑跟踪并渲染 OSD（框 + #帧号 + score + FPS）。
#
# 这是 2026-12-08 那次实跑（见 memory/memory.md 活章 §4）用到的命令的**逐行转写**，
# 只做了变量化；本轮未再端到端重跑，只做了 `bash -n` 语法检查。
#
# 用法（在**本地仓库根**执行）：
#   bash scripts/render_demo_video.sh            # 全流程：同步 → 切片段 → 跟踪 → 转码 → 回灌
#   bash scripts/render_demo_video.sh --no-sync  # 跳过 rsync（服务器上已有代码）
#
# 铁律提醒：
#   - third_party/ 一行不改（只读调用上游 demo_video.py）；
#   - 权重与产物不入库（产物落仓库外 cache/）；
#   - 算力归属：推理一律在服务器上跑，host 只做同步与回灌；
#   - 资源不许超 90%，进程钉 4 线程，单任务串行。
set -euo pipefail

# ---------- 可调参数 ----------
SSH_HOST="huangzhe@192.168.99.40"
SSH_PORT=32222
SSH_OPTS=(-F /dev/null -p "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null)
# 注意：scp 的端口参数是大写 -P，不能复用 SSH_OPTS
SCP_OPTS=(-F /dev/null -P "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null)

REMOTE_ROOT=/mnt/data/siping/gimbal_sot
# yolo IQA 判定为「好」的可见光片（源目录：/mnt/data/xxxu/朗基天香20260903）
SRC_H264="/mnt/data/xxxu/朗基天香20260903/VIDEO00022_19700101_011719VIS.h264"
CLIP_FIRST=880               # 子片段起始帧号（此帧起目标完整可见）
CLIP_LAST=1164               # 子片段结束帧号（含）
CLIP_NAME="VIDEO00022_VIS_n880_1164"
INIT_BBOX="670,45,738,860"   # 子片段第 0 帧上目标（白红大巴）的 x,y,w,h

MODEL=TaCo-T
WEIGHTS="$REMOTE_ROOT/weights/TaCo-T.pth"
WEIGHTS_SHA256="dfd15e668d6f9ae453f37bbe467b9bac81f3b6ceefbcdb3bba91da11e6883bc6"

# 本机产物区（**仓库外**；沙箱只读时请用 GIMBAL_SOT_RENDER_DIR 覆盖）
LOCAL_OUT="${GIMBAL_SOT_RENDER_DIR:-/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/render}"

DO_SYNC=1
[ "${1:-}" = "--no-sync" ] && DO_SYNC=0

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# ---------- 0) 本地 → 服务器：同步上游代码（本地优先，third_party 只读不改） ----------
if [ "$DO_SYNC" = 1 ]; then
  echo "[0/5] rsync third_party/TaCo-Tracker → 服务器 $REMOTE_ROOT/code/TaCo-Tracker"
  ssh "${SSH_OPTS[@]}" "$SSH_HOST" "mkdir -p $REMOTE_ROOT/{video,frames,weights,code,out}"
  rsync -a --exclude '.git/' -e "ssh ${SSH_OPTS[*]}" \
    third_party/TaCo-Tracker/ "$SSH_HOST:$REMOTE_ROOT/code/TaCo-Tracker/"
fi

# ---------- 1) 服务器：资源体检 + 切子片段 ----------
echo "[1/5] 服务器资源体检 + 切子片段 $CLIP_FIRST..$CLIP_LAST"
ssh "${SSH_OPTS[@]}" "$SSH_HOST" bash -s <<REMOTE_EOF
set -euo pipefail
uptime; free -m | head -2; nproc
nvidia-smi --query-gpu=index,memory.used,memory.total,utilization.gpu --format=csv,noheader || true

SRC='$SRC_H264'
cd '$REMOTE_ROOT'
ffmpeg -nostdin -y -loglevel error -framerate 30 -f h264 -i "\$SRC" \
  -vf "select='between(n\\,$CLIP_FIRST\\,$CLIP_LAST)',setpts=N/30/TB" -r 30 \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -threads 4 -an "video/$CLIP_NAME.mp4"
ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=width,height,r_frame_rate,nb_read_frames -of default=nw=1 "video/$CLIP_NAME.mp4"
md5sum "video/$CLIP_NAME.mp4" '$WEIGHTS'
echo "--- 权重 SHA-256（应为 $WEIGHTS_SHA256）---"
sha256sum '$WEIGHTS'
REMOTE_EOF

# ---------- 2) 服务器：跟踪 + 渲染（CPU / FP32 / 4 线程 / 单任务） ----------
echo "[2/5] TaCo-$MODEL 跟踪 + 渲染"
ssh "${SSH_OPTS[@]}" "$SSH_HOST" bash -s <<REMOTE_EOF
set -euo pipefail
source /home/huangzhe/anaconda3/etc/profile.d/conda.sh
conda activate uav
cd '$REMOTE_ROOT/code/TaCo-Tracker'
OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
  python demo_video.py '$MODEL' \
    --input '$REMOTE_ROOT/video/$CLIP_NAME.mp4' \
    --init-bbox '$INIT_BBOX' \
    --backend pytorch --provider cpu \
    --weights '$WEIGHTS' --cpu-threads 4 \
    --output '$REMOTE_ROOT/out/VIDEO00022_VIS_n880_1164_TaCoT_bus.mp4' \
    --save-bbox '$REMOTE_ROOT/out/VIDEO00022_VIS_n880_1164_TaCoT_bus.txt'
REMOTE_EOF

# ---------- 3) 服务器：mp4v → H.264 ----------
echo "[3/5] mp4v → H.264（便于播放器 / 浏览器直接看）"
ssh "${SSH_OPTS[@]}" "$SSH_HOST" bash -s <<REMOTE_EOF
set -euo pipefail
cd '$REMOTE_ROOT'
ffmpeg -nostdin -y -loglevel error \
  -i 'out/VIDEO00022_VIS_n880_1164_TaCoT_bus.mp4' \
  -c:v libx264 -pix_fmt yuv420p -crf 20 -threads 4 -movflags +faststart -an \
  'out/VIDEO00022_VIS_n880_1164_TaCoT_bus_h264.mp4'
md5sum out/VIDEO00022_VIS_n880_1164_TaCoT_bus.mp4 out/VIDEO00022_VIS_n880_1164_TaCoT_bus_h264.mp4 out/VIDEO00022_VIS_n880_1164_TaCoT_bus.txt
REMOTE_EOF

# ---------- 4) 回灌到本机仓库外 ----------
echo "[4/5] 回灌产物到 $LOCAL_OUT"
mkdir -p "$LOCAL_OUT"
scp "${SCP_OPTS[@]}" \
  "$SSH_HOST:$REMOTE_ROOT/out/VIDEO00022_VIS_n880_1164_TaCoT_bus_h264.mp4" \
  "$SSH_HOST:$REMOTE_ROOT/out/VIDEO00022_VIS_n880_1164_TaCoT_bus.txt" \
  "$LOCAL_OUT/"

# ---------- 5) 本机校验 ----------
echo "[5/5] 本机 md5"
md5sum "$LOCAL_OUT/VIDEO00022_VIS_n880_1164_TaCoT_bus_h264.mp4" "$LOCAL_OUT/VIDEO00022_VIS_n880_1164_TaCoT_bus.txt"
echo
echo "渲染视频：$LOCAL_OUT/VIDEO00022_VIS_n880_1164_TaCoT_bus_h264.mp4"

