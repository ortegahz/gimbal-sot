#!/usr/bin/env bash
# DTB70 多算法批量评测调度：按 scripts/dtb70_models.tsv 逐个模型跑
#   scripts/run_dtb70_repo_eval.sh（跟踪 → 指标 + OSD → 核对 → md5 → 回灌），
# 支持多 GPU 并行（每个模型独占一块卡、模型内部串行）。
#
# 用法（本地仓库根）：
#   bash scripts/run_dtb70_multi.sh                       # 默认 PARALLEL=3，GPUS=0,1,2
#   PARALLEL=1 bash scripts/run_dtb70_multi.sh            # 全串行
#   ONLY="AVTrack-deit_tiny,ORTrack-deit_tiny" bash scripts/run_dtb70_multi.sh
#   BACK=0 bash scripts/run_dtb70_multi.sh                # 不回灌（产物只在服务器）
#
# 铁律：上游 repo 只读；重活在服务器；判据见 scripts/dtb70_eval_spec.md；
#      **每块卡同一时刻只跑一个模型**（评估不得与训练同卡；本工程当前无训练在跑）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

MODELS_FILE="${MODELS_FILE:-$ROOT/scripts/dtb70_models.tsv}"
PARALLEL="${PARALLEL:-3}"
GPUS="${GPUS:-0,1,2}"
ONLY="${ONLY:-}"
BACK="${BACK:-1}"
LOGDIR="${LOGDIR:-/tmp/dtb70_multi_logs}"
SKIP_RENDER="${SKIP_RENDER:-0}"
SEQ="${SEQ:-}"
THREADS="${THREADS:-4}"

mkdir -p "$LOGDIR"
IFS=',' read -r -a GPU_ARR <<< "$GPUS"
if [ "$PARALLEL" -gt "${#GPU_ARR[@]}" ]; then
  echo "[warn] PARALLEL=$PARALLEL > GPU 数 ${#GPU_ARR[@]}，按 GPU 数并行"
  PARALLEL="${#GPU_ARR[@]}"
fi

echo "[0] 本机资源："; free -m | head -2; uptime
echo "[0b] 清单：$MODELS_FILE ｜ 并行=$PARALLEL ｜ GPU=$GPUS ｜ 回灌=$BACK ｜ 日志=$LOGDIR"

# ---------- 1) 一次性同步（scripts + 需要同步的 repo），避免并行时互相 rsync ----------
SSH_HOST="huangzhe@192.168.99.40"
SSH_PORT=32222
SSH_OPTS=(-F /dev/null -p "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20)
REMOTE_ROOT=/mnt/data/siping/gimbal_sot

echo "[1] 同步 scripts/ → 服务器 $REMOTE_ROOT/code/"
ssh "${SSH_OPTS[@]}" "$SSH_HOST" "mkdir -p $REMOTE_ROOT/{video,frames,weights,code,out}"
rsync -a -e "ssh ${SSH_OPTS[*]}" \
  scripts/dtb70_track_repo.py scripts/dtb70_metrics_osd.py scripts/dtb70_eval_spec.md \
  "$SSH_HOST:$REMOTE_ROOT/code/"
for f in scripts/dtb70_track_repo.py scripts/dtb70_metrics_osd.py scripts/dtb70_eval_spec.md; do
  b=$(basename "$f"); l=$(md5sum "$f" | cut -d' ' -f1)
  r=$(ssh "${SSH_OPTS[@]}" "$SSH_HOST" "md5sum $REMOTE_ROOT/code/$b" | cut -d' ' -f1)
  echo "  $b local=$l remote=$r $([ "$l" = "$r" ] && echo OK || echo MISMATCH)"
done

declare -A SYNCED_REPO
while IFS=$'\t' read -r name tracker param repo_name repo_remote skip_repo ckpt; do
  case "$name" in ''|\#*) continue;; esac
  [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]] && continue
  [ "$skip_repo" = 1 ] && continue
  [ -n "${SYNCED_REPO[$repo_name]:-}" ] && continue
  local_repo="$ROOT/../$repo_name"
  if [ ! -d "$local_repo" ]; then
    echo "[warn] 本地缺 $local_repo，跳过同步（该模型若失败请检查 REPO_LOCAL）"
    SYNCED_REPO[$repo_name]=1
    continue
  fi
  echo "[1b] rsync $local_repo → $REMOTE_ROOT/code/$repo_name/（--exclude .git/.idea/output）"
  rsync -a --delete --exclude '.git/' --exclude '.idea/' --exclude 'output/' --exclude '__pycache__/' \
    -e "ssh ${SSH_OPTS[*]}" "$local_repo/" "$SSH_HOST:$REMOTE_ROOT/code/$repo_name/"
  SYNCED_REPO[$repo_name]=1
done < "$MODELS_FILE"

if ! ssh "${SSH_OPTS[@]}" "$SSH_HOST" "test -f $REMOTE_ROOT/code/TaCo-Tracker/metrics.py"; then
  echo "[1c] 服务器缺 TaCo-Tracker（指标脚本要用其 datasets/ 与 metrics.py），补同步"
  rsync -a --exclude '.git/' -e "ssh ${SSH_OPTS[*]}" third_party/TaCo-Tracker/ "$SSH_HOST:$REMOTE_ROOT/code/TaCo-Tracker/"
fi

# ---------- 2) 调度：每块 GPU 一个槽位，槽位空了就放下一个模型 ----------
declare -A SLOT_PID
declare -A SLOT_NAME
for g in "${GPU_ARR[@]}"; do SLOT_PID[$g]=""; SLOT_NAME[$g]=""; done

launch() {
  local gpu=$1 name=$2 tracker=$3 param=$4 repo_name=$5 repo_remote=$6 skip_repo=$7 ckpt=$8
  local log="$LOGDIR/$name.log"
  local repo_local="$ROOT/../$repo_name"
  [ "$repo_remote" = "-" ] && repo_remote="$REMOTE_ROOT/code/$repo_name"
  echo "[launch] $name → GPU$gpu（log=$log）"
  (
    MODEL_NAME="$name" TRACKER="$tracker" PARAM="$param" \
    REPO_LOCAL="$repo_local" REPO_NAME="$repo_name" REPO_REMOTE="$repo_remote" \
    SKIP_REPO_SYNC="$skip_repo" CKPT="$ckpt" \
    GPU_ID="$gpu" THREADS="$THREADS" SEQ="$SEQ" \
    SKIP_SYNC=1 SKIP_RENDER="$SKIP_RENDER" BACK="$BACK" \
    bash scripts/run_dtb70_repo_eval.sh
  ) > "$log" 2>&1 &
  SLOT_PID[$gpu]=$!
  SLOT_NAME[$gpu]=$name
}

while IFS=$'\t' read -r name tracker param repo_name repo_remote skip_repo ckpt; do
  case "$name" in ''|\#*) continue;; esac
  [ -n "$ONLY" ] && [[ ",$ONLY," != *",$name,"* ]] && continue

  free_gpu=""
  while [ -z "$free_gpu" ]; do
    for g in "${GPU_ARR[@]}"; do
      pid="${SLOT_PID[$g]}"
      if [ -z "$pid" ] || ! kill -0 "$pid" 2>/dev/null; then
        if [ -n "$pid" ]; then
          echo "[done] ${SLOT_NAME[$g]}（GPU$g）结束，rc 见 $LOGDIR/${SLOT_NAME[$g]}.log"
          SLOT_PID[$g]=""; SLOT_NAME[$g]=""
        fi
        free_gpu=$g; break
      fi
    done
    [ -z "$free_gpu" ] && sleep 20
  done

  launch "$free_gpu" "$name" "$tracker" "$param" "$repo_name" "$repo_remote" "$skip_repo" "$ckpt"
  sleep 8  # 错峰，避免同时建目录/抢 IO
done < "$MODELS_FILE"

echo "[wait] 等待全部模型结束…"
while true; do
  running=0
  for g in "${GPU_ARR[@]}"; do
    pid="${SLOT_PID[$g]}"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then running=$((running+1)); fi
  done
  [ "$running" = 0 ] && break
  sleep 30
done

# ---------- 3) 汇总 ----------
echo
echo "== 各模型指标摘要 =="
for f in "$LOGDIR"/*.log; do
  n=$(basename "$f" .log)
  echo "--- $n"
  grep -E "^AUC|^P  |^P_Norm|^跟丢帧|^跳出搜索窗帧|^序列数" "$f" | tail -6 || true
  grep -E "md5 双侧一致|md5 差异|核对：序列" "$f" | tail -3 || true
done
echo
echo "日志：$LOGDIR/*.log"
