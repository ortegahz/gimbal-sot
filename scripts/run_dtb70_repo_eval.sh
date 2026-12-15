#!/usr/bin/env bash
# DTB70 精度验证 + OSD 渲染（AVTrack / ORTrack 系 repo 通用）：
# 本地同步 → 服务器串行实跑（跟踪 → 指标+OSD → 产物核对 → md5 清单）→ 回灌 → md5 双侧比对。
#
# 用法（本地仓库根）：
#   MODEL_NAME=AVTrack-deit_tiny TRACKER=avtrack PARAM=deit_tiny_patch16_224 \
#   REPO_LOCAL=../AVTrack \
#   CKPT=/mnt/data/siping/datasets/manu/AVTrack/Model/deit_tiny_patch16_224/AVTrack_ep0300.pth.tar \
#   GPU_ID=0 bash scripts/run_dtb70_repo_eval.sh
#
# 可选：SEQ="Animal1,Car2"（只跑指定序列）｜SKIP_SYNC=1｜SKIP_RENDER=1｜BACK=0（不回灌）
#       SEARCH_FACTOR（默认 4.0，用于「跳出搜索窗帧」统计）｜PY（服务器 python 解释器）
#
# 铁律：上游 repo 只读（本脚本只 rsync 过去 + import，不改）；权重与产物不入库；重活在服务器；
#      串行、一次一条；判据见 scripts/dtb70_eval_spec.md（跑前已落盘）。
set -euo pipefail

SSH_HOST="huangzhe@192.168.99.40"
SSH_PORT=32222
SSH_OPTS=(-F /dev/null -p "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20)

REMOTE_ROOT=/mnt/data/siping/gimbal_sot
DATA_ROOT=/mnt/data/siping/datasets/manu/DTB70/DTB70
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

MODEL_NAME="${MODEL_NAME:?需要 MODEL_NAME（报告/OSD 标注用，如 AVTrack-deit_tiny）}"
TRACKER="${TRACKER:?需要 TRACKER（lib/test/tracker/<name>.py，如 avtrack）}"
PARAM="${PARAM:?需要 PARAM（experiments/<tracker>/<param>.yaml 的名字）}"
REPO_LOCAL="${REPO_LOCAL:?需要 REPO_LOCAL（本地 repo 路径，如 ../AVTrack）}"
CKPT="${CKPT:?需要 CKPT（服务器上的权重绝对路径）}"
CKPT_SHA256="${CKPT_SHA256:-}"
REPO_NAME="${REPO_NAME:-$(basename "$REPO_LOCAL")}"
REPO_REMOTE="${REPO_REMOTE:-$REMOTE_ROOT/code/$REPO_NAME}"
OUT="${OUT:-$REMOTE_ROOT/out/dtb70_$MODEL_NAME}"
GPU_ID="${GPU_ID:-0}"
THREADS="${THREADS:-4}"
FPS="${FPS:-30}"
PY="${PY:-/mnt/data/siping/miniconda3/envs/track/bin/python}"
SEQ="${SEQ:-}"
SKIP_SYNC="${SKIP_SYNC:-0}"
SKIP_REPO_SYNC="${SKIP_REPO_SYNC:-0}"
SKIP_RENDER="${SKIP_RENDER:-0}"
BACK="${BACK:-1}"
SEARCH_FACTOR="${SEARCH_FACTOR:-4.0}"
LOCAL_OUT="${LOCAL_OUT:-/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/dtb70_$MODEL_NAME}"

echo "[0] 本机资源："; free -m | head -2; uptime
echo "[0b] 任务：model=$MODEL_NAME tracker=$TRACKER param=$PARAM repo=$REPO_NAME gpu=$GPU_ID out=$OUT"

# ---------- 1) 本地 → 服务器：同步上游 repo + 本工程脚本（本地优先，上游不改） ----------
if [ "$SKIP_SYNC" != 1 ]; then
  echo "[1] rsync scripts → $REMOTE_ROOT/code/ ；repo($REPO_NAME) 同步=$([ "$SKIP_REPO_SYNC" = 1 ] && echo 跳过 || echo 开)"
  ssh "${SSH_OPTS[@]}" "$SSH_HOST" "mkdir -p $REMOTE_ROOT/{video,frames,weights,code,out} '$OUT'/{results,osd} '$OUT'/work"
  if [ "$SKIP_REPO_SYNC" != 1 ]; then
    rsync -a --delete --exclude '.git/' --exclude '.idea/' --exclude 'output/' --exclude '__pycache__/' \
      -e "ssh ${SSH_OPTS[*]}" "$REPO_LOCAL/" "$SSH_HOST:$REMOTE_ROOT/code/$REPO_NAME/"
  else
    echo "[1a] SKIP_REPO_SYNC=1：直接 import 服务器上已有的 $REPO_REMOTE（只读，不改）"
  fi
  rsync -a -e "ssh ${SSH_OPTS[*]}" \
    scripts/dtb70_track_repo.py scripts/dtb70_metrics_osd.py scripts/dtb70_eval_spec.md \
    "$SSH_HOST:$REMOTE_ROOT/code/"
  # 指标脚本要用 TaCo-Tracker 的 datasets/ 与 metrics.py（tracker 无关）；缺失才补同步
  if ! ssh "${SSH_OPTS[@]}" "$SSH_HOST" "test -f $REMOTE_ROOT/code/TaCo-Tracker/metrics.py"; then
    echo "[1a] 服务器缺 TaCo-Tracker，补同步（只读用）"
    rsync -a --exclude '.git/' -e "ssh ${SSH_OPTS[*]}" third_party/TaCo-Tracker/ "$SSH_HOST:$REMOTE_ROOT/code/TaCo-Tracker/"
  fi
  echo "[1b] 同步后 md5（本地 vs 服务器）"
  for f in scripts/dtb70_track_repo.py scripts/dtb70_metrics_osd.py scripts/dtb70_eval_spec.md; do
    b=$(basename "$f")
    l=$(md5sum "$f" | cut -d' ' -f1)
    r=$(ssh "${SSH_OPTS[@]}" "$SSH_HOST" "md5sum $REMOTE_ROOT/code/$b" | cut -d' ' -f1)
    echo "  $b local=$l remote=$r $([ "$l" = "$r" ] && echo OK || echo MISMATCH)"
  done
fi

# ---------- 2) 服务器：资源体检 + 串行跟踪 + 指标/OSD + 产物核对 + md5 清单 ----------
echo "[2] 服务器实跑（gpu=$GPU_ID threads=$THREADS py=$PY）"
ssh "${SSH_OPTS[@]}" "$SSH_HOST" bash -s <<REMOTE_EOF
set -euo pipefail
echo "=== 资源（跑前）==="
free -m | head -3; uptime; nproc
nvidia-smi --query-gpu=index,name,memory.used,memory.total,utilization.gpu --format=csv,noheader || true
echo "=== 权重校验 ==="
sha256sum '$CKPT'
if [ -n '$CKPT_SHA256' ]; then
  got=\$(sha256sum '$CKPT' | cut -d' ' -f1)
  [ "\$got" = '$CKPT_SHA256' ] || { echo "SHA256 MISMATCH: got=\$got want=$CKPT_SHA256"; exit 3; }
fi
echo "=== 数据集 ==="
ls '$DATA_ROOT' | wc -l
find '$DATA_ROOT' -path '*/img/*.jpg' | wc -l

mkdir -p '$OUT'/results '$OUT'/osd '$OUT'/work
cd '$REMOTE_ROOT/code'

echo "=== [A] 跟踪 ==="
'$PY' dtb70_track_repo.py \
  --repo '$REPO_REMOTE' \
  --tracker '$TRACKER' --param '$PARAM' \
  --ckpt '$CKPT' \
  --data-root '$DATA_ROOT' \
  --out '$OUT/results' \
  --gpu-id $GPU_ID --threads $THREADS \
  --work-dir '$OUT/work' \
  $( [ -n "$SEQ" ] && echo "--sequences $SEQ" ) 2>&1 | tee '$OUT/track.log'

echo "=== [B] 指标 + OSD 渲染 ==="
'$PY' dtb70_metrics_osd.py \
  --taco-root '$REMOTE_ROOT/code/TaCo-Tracker' \
  --data-root '$DATA_ROOT' \
  --results '$OUT/results' \
  --out '$OUT' \
  --model-name '$MODEL_NAME' --fps $FPS \
  --search-factor $SEARCH_FACTOR \
  $( [ -n "$SEQ" ] && echo "--sequences $SEQ" ) \
  $( [ "$SKIP_RENDER" = 1 ] && echo '--skip-render' ) 2>&1 | tee '$OUT/metrics_osd.log'

echo "=== [C] 产物核对（帧数 / GT 行 / 预测行 / mp4 帧数）==="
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

echo "=== [D] 服务器侧 md5 清单 ==="
cd '$OUT'
find . -type f \( -name '*.mp4' -o -name '*.jpg' -o -name '*.csv' -o -name '*.json' -o -name '*.txt' -o -name '*.log' \) ! -name 'md5_*.txt' ! -path './work/*' -print0 | sort -z | xargs -0 md5sum > md5_remote.txt
wc -l md5_remote.txt
du -sh '$OUT'

echo "=== 资源（跑后）==="
free -m | head -3; uptime
REMOTE_EOF

# ---------- 3) 回灌到本机（仓库外） ----------
if [ "$BACK" = 1 ]; then
  echo "[3] 回灌产物 → $LOCAL_OUT"
  mkdir -p "$LOCAL_OUT"
  rsync -a --exclude 'work/' -e "ssh ${SSH_OPTS[*]}" "$SSH_HOST:$OUT/" "$LOCAL_OUT/"

  # ---------- 4) 本机校验：md5 双侧比对 ----------
  echo "[4] md5 双侧比对"
  cd "$LOCAL_OUT"
  find . -type f \( -name '*.mp4' -o -name '*.jpg' -o -name '*.csv' -o -name '*.json' -o -name '*.txt' -o -name '*.log' \) ! -name 'md5_*.txt' -print0 | sort -z | xargs -0 md5sum > md5_local.txt
  if diff <(sort md5_remote.txt) <(sort md5_local.txt) > /tmp/dtb70_md5_diff_$MODEL_NAME.txt; then
    echo "md5 双侧一致（$(wc -l < md5_local.txt) 个文件）"
  else
    echo "md5 差异（见 /tmp/dtb70_md5_diff_$MODEL_NAME.txt）："; head -20 /tmp/dtb70_md5_diff_$MODEL_NAME.txt
  fi
else
  echo "[3] BACK=0，跳过回灌（产物只在服务器 $OUT）"
fi

echo
echo "== 指标摘要 =="
cat "$LOCAL_OUT/metrics_summary.txt" 2>/dev/null || ssh "${SSH_OPTS[@]}" "$SSH_HOST" "cat '$OUT/metrics_summary.txt'" || true
echo
echo "产物：服务器 $OUT（osd/ 下为逐序列 OSD mp4 + 12 宫格 jpg）$( [ "$BACK" = 1 ] && echo "；本机 $LOCAL_OUT" )"
