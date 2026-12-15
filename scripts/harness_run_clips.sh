#!/usr/bin/env bash
# 服务器端：5 条吊舱片段（**无 GT**）× 臂 跟踪 + 无 GT OSD 渲染（mp4 + 12 宫格 sheet）。
# 用法（服务器）：GPU=0 ARMS="A0 A1 A3" bash harness_run_clips.sh
# 产物：$W/out/harness/clips/<ARM>/results/<tag>*.{txt,csv} + $W/out/harness/clips/<ARM>/osd/<tag>_<ARM>.mp4|_sheet.jpg
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
REPO=/mnt/data/siping/code/ORTrack-2025SOTA
CKPT=$REPO/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar
GPU=${GPU:-0}
ARMS=${ARMS:-"A0 A1 A3"}
OUTROOT=$W/out/harness/clips

mkdir -p "$OUTROOT"
rm -f "$OUTROOT/done.flag"
cd "$CODE" || exit 2

echo "=== 资源（跑前）==="; uptime; free -m | head -2
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader || true

CLIPS=(
  "VIDEO00011_n0_180.mp4 v11_suv 442,695,168,82"
  "VIDEO00013_n0_180.mp4 v13_whitecar 505,420,190,85"
  "VIDEO00013_n0_180.mp4 v13_rider 165,590,40,90"
  "VIDEO00015_n0_180.mp4 v15_rider 1318,435,55,105"
  "VIDEO00009_n0_180.mp4 v09_ir_car 238,203,30,27"
)

for arm in $ARMS; do
  OUT=$OUTROOT/$arm
  mkdir -p "$OUT/osd"
  for row in "${CLIPS[@]}"; do
    set -- $row
    clip=$1; tag=$2; bbox=$3
    echo "=== [$arm] $tag ($clip) init=$bbox ==="
    "$PY" gimbal_harness_run.py --arm "$arm" --clip "$W/video/$clip" --init-bbox "$bbox" --tag "$tag" \
      --repo "$REPO" --tracker ortrack --param deit_tiny_patch16_224 --ckpt "$CKPT" \
      --out "$OUT" --gpu-id "$GPU" --force 2>&1 | tee "$OUT/track_$tag.log" \
      | grep -E "^\[ok\]|^\[FAIL\]|^== 完成" | cut -c1-220
    "$PY" gimbal_osd.py --clip "$W/video/$clip" --results "$OUT/results" --tag "$tag" \
      --out "$OUT/osd/${tag}_${arm}.mp4" --sheet "$OUT/osd/${tag}_${arm}_sheet.jpg" --arm "$arm" --fps 30 2>&1 | tail -2
  done
done

echo "=== 产物清点 ==="
for arm in $ARMS; do
  echo -n "$arm: mp4=$(ls $OUTROOT/$arm/osd/*.mp4 2>/dev/null | wc -l) sheet=$(ls $OUTROOT/$arm/osd/*.jpg 2>/dev/null | wc -l) "
  echo "diag=$(ls $OUTROOT/$arm/results/*_diag.csv 2>/dev/null | wc -l)"
done
echo "=== 资源（跑后）==="; uptime; free -m | head -2
date +%s > "$OUTROOT/done.flag"
echo "DONE clips"
