#!/usr/bin/env bash
# 服务器端：跑一个 harness 臂（跟踪 → 指标 → OSD），写 done.flag。
# 用法（服务器）：bash harness_run_arm.sh <ARM> <GPU_ID> [override k=v,...] [SEQ]
set -uo pipefail

ARM=${1:?ARM}
GPU=${2:-0}
OVERRIDE=${3:-}
SEQ=${4:-}

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
REPO=/mnt/data/siping/code/ORTrack-2025SOTA
CKPT=$REPO/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
TACO=$W/code/TaCo-Tracker
OUT=$W/out/harness/$ARM

mkdir -p "$OUT"
rm -f "$OUT/done.flag"
cd "$CODE" || exit 2

echo "=== 资源（跑前）==="; uptime; free -m | head -2
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader || true

echo "=== [A] 跟踪 arm=$ARM gpu=$GPU override=${OVERRIDE:-none} ==="
OVR=()
[ -n "$OVERRIDE" ] && OVR=(--override "$OVERRIDE")
SEQV=()
[ -n "$SEQ" ] && SEQV=(--sequences "$SEQ")

"$PY" gimbal_harness_run.py --arm "$ARM" "${OVR[@]}" "${SEQV[@]}" \
  --dataset dtb70 --data-root "$DATA" \
  --repo "$REPO" --tracker ortrack --param deit_tiny_patch16_224 --ckpt "$CKPT" \
  --out "$OUT" --gpu-id "$GPU" 2>&1 | tee "$OUT/track.log" | grep -E "^\[ok\]|^\[skip\]|^\[FAIL\]|^== 完成"

echo "=== [C] OSD 渲染（复用 dtb70_metrics_osd.py，tracker 无关）==="
"$PY" dtb70_metrics_osd.py --taco-root "$TACO" --data-root "$DATA" \
  --results "$OUT/results" --out "$OUT" --model-name "harness-$ARM" --fps 30 \
  2>&1 | tee "$OUT/osd.log" | grep -E "^\[metric\]|渲染 OSD|AUC|P  \(|P_Norm|跟丢|跳出" | tail -8

# 🔴 dtb70_metrics_osd.py 会写 metrics_global.json / metrics_per_sequence.csv / metrics_summary.txt，
#    与 harness_metrics.py 的同名产物冲突 ⇒ 先把它的口径另存，再跑 harness 口径作为**权威**指标
#    （harness_metrics 才算覆盖率 / lost_any / 重捕统计 / 按 diag 实际 crop 的跳出窗）。
for f in metrics_global.json metrics_per_sequence.csv metrics_summary.txt; do
  [ -f "$OUT/$f" ] && mv -f "$OUT/$f" "$OUT/dtb70_$f"
done

echo "=== [B] 指标（harness 口径，权威）==="
"$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$DATA" --taco-root "$TACO" 2>&1 | tee "$OUT/metrics.log" | tail -20

echo "=== [D] 核对 ==="
bad=0; nseq=0
for s in $(ls "$DATA"); do
  nseq=$((nseq+1))
  f=$(ls "$DATA/$s/img" | wc -l)
  p="$OUT/results/$s.txt"
  [ -f "$p" ] || { echo "MISSING pred: $s"; bad=$((bad+1)); continue; }
  r=$(wc -l < "$p")
  [ "$r" = "$f" ] || { echo "MISMATCH $s frames=$f pred=$r"; bad=$((bad+1)); }
  if [ -f "$OUT/osd/$s.mp4" ]; then
    v=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$OUT/osd/$s.mp4" || echo NA)
    [ "$v" = "$f" ] || { echo "MP4_FRAMES $s mp4=$v frames=$f"; bad=$((bad+1)); }
  fi
done
echo "核对：序列 $nseq 条，异常 $bad 条"
echo "mp4=$(ls $OUT/osd/*.mp4 2>/dev/null | wc -l) sheet=$(ls $OUT/osd/*.jpg 2>/dev/null | wc -l)"
du -sh "$OUT"
echo "=== 资源（跑后）==="; uptime; free -m | head -2
date +%s > "$OUT/done.flag"
echo "DONE $ARM"
