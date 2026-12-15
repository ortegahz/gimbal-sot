#!/usr/bin/env bash
# 第八波新增（2026-12-14）：**Blind（UAV123 子集 71 条）上的门限扫描臂**。
# 与 `harness_run_scan_arm.sh` 只差三处：① data-root = Blind 根；② 指标 / 业务门用 `--gt-nan-policy exclude`；
# ③ 产物落 `out/harness_blind/<NAME>/`。
# 🔴 Blind **只用于报告泛化**，不得用来选臂 / 调门限（`docs/07` §9.2）。
# 用法（服务器）：bash harness_run_scan_arm_blind.sh <NAME> <BASE_ARM> <GPU_ID> "<key=value>"
#   例：bash harness_run_scan_arm_blind.sh D1 A3 0 "gmc_downscale=2"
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
DATA=$W/data/uav123_blind
TACO=$W/code/TaCo-Tracker
OUT=$W/out/harness_blind/$NAME

mkdir -p "$OUT"
rm -f "$OUT/done.flag"
cd "$CODE" || exit 2

echo "=== 资源（跑前）==="; uptime; free -m | head -2
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader || true
echo "=== [A] 跟踪 name=$NAME base=$BASE override=$OVR gpu=$GPU data=$DATA ==="
"$PY" gimbal_harness_run.py --arm "$BASE" --override "$OVR" \
  --dataset dtb70 --data-root "$DATA" \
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
echo "DONE $NAME (blind)"
