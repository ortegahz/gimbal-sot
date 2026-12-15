#!/usr/bin/env bash
# 门限扫描臂（**单变量**）：以某个已登记臂为底，只覆盖一个配置键，跑全量 DTB70。
# 用法（服务器）：bash harness_run_scan_arm.sh <NAME> <BASE_ARM> <GPU_ID> "<key=value>"
#   例：bash harness_run_scan_arm.sh S1 A9 0 "gmc_min_inlier_ratio=0.20"
# 产物：$W/out/harness/<NAME>/（与正式臂同布局：results/ + metrics_* + business_gate.* + done.flag）
set -uo pipefail

NAME=${1:?NAME}
BASE=${2:?BASE_ARM}
GPU=${3:-0}
OVR=${4:?override key=value}

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
REPO=/mnt/data/siping/code/ORTrack-2025SOTA
CKPT=$REPO/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
TACO=$W/code/TaCo-Tracker
OUT=$W/out/harness/$NAME

mkdir -p "$OUT"
rm -f "$OUT/done.flag"
cd "$CODE" || exit 2

echo "=== 资源（跑前）==="; uptime; free -m | head -2
echo "=== [A] 跟踪 name=$NAME base=$BASE override=$OVR gpu=$GPU ==="
"$PY" gimbal_harness_run.py --arm "$BASE" --override "$OVR" \
  --dataset dtb70 --data-root "$DATA" \
  --repo "$REPO" --tracker ortrack --param deit_tiny_patch16_224 --ckpt "$CKPT" \
  --out "$OUT" --gpu-id "$GPU" 2>&1 | tee "$OUT/track.log" | grep -E "^\[ok\]|^\[skip\]|^\[FAIL\]|^== 完成"

echo "=== [B] 指标 ==="
"$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$DATA" --taco-root "$TACO" 2>&1 | tee "$OUT/metrics.log" | tail -8

echo "=== [C] 业务门 ==="
"$PY" harness_business_gate.py --arm-dir "$OUT" --gt-root "$DATA" --gt-nan-policy keep \
  --out "$OUT/business_gate.json" --md "$OUT/business_gate.md" 2>&1 | tail -2

echo "=== [D] 核对 ==="
bad=0; nseq=0
for s in $(ls "$DATA"); do
  nseq=$((nseq+1))
  f=$(ls "$DATA/$s/img" | wc -l)
  p="$OUT/results/$s.txt"
  [ -f "$p" ] || { echo "MISSING pred: $s"; bad=$((bad+1)); continue; }
  r=$(wc -l < "$p")
  [ "$r" = "$f" ] || { echo "MISMATCH $s frames=$f pred=$r"; bad=$((bad+1)); }
done
echo "核对：序列 $nseq 条，异常 $bad 条"
echo "=== 资源（跑后）==="; uptime; free -m | head -2
date +%s > "$OUT/done.flag"
echo "DONE $NAME"
