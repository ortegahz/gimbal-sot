#!/usr/bin/env bash
# Blind（UAV123 子集，71 条 / 58 262 帧）臂：与 harness_run_arm.sh 同口径，差别只有两处——
#   1) data-root = Blind 根（DTB70 布局，符号链接帧 + 拷贝 GT）；
#   2) 指标用 --gt-nan-policy exclude（GT 为 NaN 的帧从精度分母剔除）。
# 🔴 Blind 集**只用于报告泛化**，不得用来选臂 / 调门限（否则就是泄漏）。
# 用法（服务器）：bash harness_run_arm_blind.sh <ARM> <GPU_ID>
set -uo pipefail

ARM=${1:?ARM}
GPU=${2:-0}

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
REPO=/mnt/data/siping/code/ORTrack-2025SOTA
CKPT=$REPO/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar
DATA=$W/data/uav123_blind
TACO=$W/code/TaCo-Tracker
OUT=$W/out/harness_blind/$ARM

mkdir -p "$OUT"
rm -f "$OUT/done.flag"
cd "$CODE" || exit 2

echo "=== 资源（跑前）==="; uptime; free -m | head -2
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader || true
echo "=== [A] 跟踪 arm=$ARM gpu=$GPU data=$DATA ==="
"$PY" gimbal_harness_run.py --arm "$ARM" --dataset dtb70 --data-root "$DATA" \
  --repo "$REPO" --tracker ortrack --param deit_tiny_patch16_224 --ckpt "$CKPT" \
  --out "$OUT" --gpu-id "$GPU" 2>&1 | tee "$OUT/track.log" | grep -E "^\[ok\]|^\[skip\]|^\[FAIL\]|^== 完成"

echo "=== [B] 指标（harness 口径，GT NaN 剔除）==="
"$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$DATA" --taco-root "$TACO" \
  --gt-nan-policy exclude 2>&1 | tee "$OUT/metrics.log" | tail -12

echo "=== [C] 业务门（可测项）==="
"$PY" harness_business_gate.py --arm-dir "$OUT" --gt-root "$DATA" --gt-nan-policy exclude \
  --out "$OUT/business_gate.json" --md "$OUT/business_gate.md" 2>&1 | tail -3

echo "=== [D] 核对 ==="
bad=0; nseq=0
for s in $(ls "$DATA"); do
  [ -d "$DATA/$s/img" ] || continue
  nseq=$((nseq+1))
  f=$(ls "$DATA/$s/img" | wc -l)
  p="$OUT/results/$s.txt"
  [ -f "$p" ] || { echo "MISSING pred: $s"; bad=$((bad+1)); continue; }
  r=$(wc -l < "$p")
  [ "$r" = "$f" ] || { echo "MISMATCH $s frames=$f pred=$r"; bad=$((bad+1)); }
done
echo "核对：序列 $nseq 条，异常 $bad 条"
du -sh "$OUT"
echo "=== 资源（跑后）==="; uptime; free -m | head -2
date +%s > "$OUT/done.flag"
echo "DONE $ARM (blind)"
