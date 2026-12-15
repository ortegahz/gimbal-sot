#!/usr/bin/env bash
# DTB70 精度验证 + OSD 渲染：本地同步 → 服务器串行实跑 → 上游复算 → 核对 → 回灌 → md5 双侧比对。
#
# 用法（本地仓库根）：
#   bash scripts/run_dtb70_eval.sh                 # 全流程
#   SKIP_SYNC=1 bash scripts/run_dtb70_eval.sh     # 跳过同步
#   SEQ="Animal1,Car2" bash scripts/run_dtb70_eval.sh   # 只跑指定序列（调试）
#   SKIP_RENDER=1 bash scripts/run_dtb70_eval.sh   # 只算指标不渲染
#
# 铁律：third_party 只读（只 rsync 过去，不改）；权重与产物不入库；重活在服务器；串行、一次一条；
#      判据见 scripts/dtb70_eval_spec.md（跑前已落盘）。
set -euo pipefail

SSH_HOST="huangzhe@192.168.99.40"
SSH_PORT=32222
SSH_OPTS=(-F /dev/null -p "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20)
SCP_OPTS=(-F /dev/null -P "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null)

REMOTE_ROOT=/mnt/data/siping/gimbal_sot
DATA_ROOT=/mnt/data/siping/datasets/manu/DTB70/DTB70
OUT="${OUT:-$REMOTE_ROOT/out/dtb70}"
MODEL="${MODEL:-TaCo-T}"
WEIGHTS="${WEIGHTS:-$REMOTE_ROOT/weights/$MODEL.pth}"
WEIGHTS_SHA256="${WEIGHTS_SHA256:-dfd15e668d6f9ae453f37bbe467b9bac81f3b6ceefbcdb3bba91da11e6883bc6}"
DEVICE="${DEVICE:-cuda}"
GPU_ID="${GPU_ID:-0}"
THREADS="${THREADS:-4}"
FPS="${FPS:-30}"
SEQ="${SEQ:-}"
SKIP_SYNC="${SKIP_SYNC:-0}"
SKIP_RENDER="${SKIP_RENDER:-0}"

LOCAL_OUT="${GIMBAL_SOT_DTB70_DIR:-/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/dtb70}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "[0] 本机资源："; free -m | head -2; uptime

# ---------- 1) 本地 → 服务器：同步上游代码 + 本工程脚本（本地优先，third_party 不改） ----------
if [ "$SKIP_SYNC" != 1 ]; then
  echo "[1] rsync third_party/TaCo-Tracker 与 scripts/ → 服务器 $REMOTE_ROOT/code/"
  ssh "${SSH_OPTS[@]}" "$SSH_HOST" "mkdir -p $REMOTE_ROOT/{video,frames,weights,code,out} $OUT/{results,osd}"
  rsync -a --exclude '.git/' -e "ssh ${SSH_OPTS[*]}" \
    third_party/TaCo-Tracker/ "$SSH_HOST:$REMOTE_ROOT/code/TaCo-Tracker/"
  rsync -a -e "ssh ${SSH_OPTS[*]}" \
    scripts/dtb70_track_taco.py scripts/dtb70_metrics_osd.py scripts/dtb70_eval_spec.md \
    "$SSH_HOST:$REMOTE_ROOT/code/"
  echo "[1b] 同步后 md5（本地 vs 服务器）"
  for f in scripts/dtb70_track_taco.py scripts/dtb70_metrics_osd.py scripts/dtb70_eval_spec.md; do
    b=$(basename "$f")
    l=$(md5sum "$f" | cut -d' ' -f1)
    r=$(ssh "${SSH_OPTS[@]}" "$SSH_HOST" "md5sum $REMOTE_ROOT/code/$b" | cut -d' ' -f1)
    echo "  $b local=$l remote=$r $([ "$l" = "$r" ] && echo OK || echo MISMATCH)"
  done
fi

# ---------- 2) 服务器：资源体检 + 串行跟踪 + 指标/OSD + 上游复算 + 核对 ----------
echo "[2] 服务器实跑（device=$DEVICE gpu=$GPU_ID threads=$THREADS model=$MODEL）"
ssh "${SSH_OPTS[@]}" "$SSH_HOST" bash -s <<REMOTE_EOF
set -euo pipefail
source /home/huangzhe/anaconda3/etc/profile.d/conda.sh
conda activate uav

echo "=== 资源（跑前）==="
free -m | head -3; uptime; nproc
nvidia-smi --query-gpu=index,name,memory.used,memory.total,utilization.gpu --format=csv,noheader || true
echo "=== 权重校验（应为 $WEIGHTS_SHA256）==="
sha256sum '$WEIGHTS'
echo "=== 数据集 ==="
ls '$DATA_ROOT' | wc -l
find '$DATA_ROOT' -path '*/img/*.jpg' | wc -l

mkdir -p '$OUT'/results '$OUT'/osd
cd '$REMOTE_ROOT/code'

echo "=== [A] 跟踪 ==="
python dtb70_track_taco.py \
  --taco-root '$REMOTE_ROOT/code/TaCo-Tracker' \
  --data-root '$DATA_ROOT' \
  --weights '$WEIGHTS' \
  --model '$MODEL' \
  --out '$OUT/results' \
  --device '$DEVICE' --gpu-id $GPU_ID --threads $THREADS \
  $( [ -n "$SEQ" ] && echo "--sequences $SEQ" ) 2>&1 | tee '$OUT/track.log'

echo "=== [B] 指标 + OSD 渲染 ==="
python dtb70_metrics_osd.py \
  --taco-root '$REMOTE_ROOT/code/TaCo-Tracker' \
  --data-root '$DATA_ROOT' \
  --results '$OUT/results' \
  --out '$OUT' \
  --model-name '$MODEL' --fps $FPS \
  $( [ -n "$SEQ" ] && echo "--sequences $SEQ" ) \
  $( [ "$SKIP_RENDER" = 1 ] && echo '--skip-render' ) 2>&1 | tee '$OUT/metrics_osd.log'

echo "=== [C] 上游 metrics.py 独立复算 ==="
cd '$REMOTE_ROOT/code/TaCo-Tracker'
python metrics.py '$MODEL' --dataset dtb70 --data-root '$DATA_ROOT' --results-dir '$OUT/results' 2>&1 | tee '$OUT/upstream_metrics.log' || true

echo "=== [D] 产物核对（帧数 / txt 行数 / mp4 可解码）==="
cd '$OUT'
bad=0; nseq=0
for s in \$(ls '$DATA_ROOT'); do
  nseq=\$((nseq+1))
  f=\$(ls '$DATA_ROOT'/\$s/img | wc -l)
  g=\$(wc -l < '$DATA_ROOT'/\$s/groundtruth_rect.txt)
  p='$OUT'/results/\$s.txt
  [ -f "\$p" ] || { echo "MISSING pred: \$s"; bad=\$((bad+1)); continue; }
  r=\$(wc -l < "\$p")
  if [ "\$f" != "\$g" ] || [ "\$r" != "\$f" ]; then echo "MISMATCH \$s frames=\$f gt=\$g pred=\$r"; bad=\$((bad+1)); fi
  if [ '$SKIP_RENDER' != 1 ] && [ -f '$OUT'/osd/\$s.mp4 ]; then
    v=\$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 '$OUT'/osd/\$s.mp4 || echo NA)
    [ "\$v" = "\$f" ] || { echo "MP4_FRAMES \$s mp4=\$v frames=\$f"; bad=\$((bad+1)); }
  fi
done
echo "核对：序列 \$nseq 条，异常 \$bad 条"

echo "=== [E] 服务器侧 md5 清单 ==="
cd '$OUT'
find . -type f \( -name '*.mp4' -o -name '*.jpg' -o -name '*.csv' -o -name '*.json' -o -name '*.txt' -o -name '*.log' \) ! -name 'md5_*.txt' -print0 | sort -z | xargs -0 md5sum > md5_remote.txt
wc -l md5_remote.txt
du -sh '$OUT'

echo "=== 资源（跑后）==="
free -m | head -3; uptime
REMOTE_EOF

# ---------- 3) 回灌到本机（仓库外） ----------
echo "[3] 回灌产物 → $LOCAL_OUT"
mkdir -p "$LOCAL_OUT"
rsync -a -e "ssh ${SSH_OPTS[*]}" "$SSH_HOST:$OUT/" "$LOCAL_OUT/"

# ---------- 4) 本机校验：md5 双侧比对 ----------
echo "[4] md5 双侧比对"
cd "$LOCAL_OUT"
find . -type f \( -name '*.mp4' -o -name '*.jpg' -o -name '*.csv' -o -name '*.json' -o -name '*.txt' -o -name '*.log' \) ! -name 'md5_*.txt' -print0 | sort -z | xargs -0 md5sum > md5_local.txt
if diff <(sort md5_remote.txt) <(sort md5_local.txt) > /tmp/dtb70_md5_diff.txt; then
  echo "md5 双侧一致（$(wc -l < md5_local.txt) 个文件）"
else
  echo "md5 差异（见 /tmp/dtb70_md5_diff.txt）："; head -20 /tmp/dtb70_md5_diff.txt
fi

echo
echo "== 指标摘要 =="
cat "$LOCAL_OUT/metrics_summary.txt" 2>/dev/null || true
echo
echo "== 上游复算 =="
cat "$LOCAL_OUT/upstream_metrics.log" 2>/dev/null || true
echo
echo "产物：$LOCAL_OUT（osd/ 下为逐序列 OSD mp4 + 12 宫格 jpg）"
