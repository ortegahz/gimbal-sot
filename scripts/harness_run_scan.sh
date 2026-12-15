#!/usr/bin/env bash
# 服务器端：**受限单变量**门限扫描（验证子集，🟡 未做全网格）。
# 用法（服务器）：GPU=0 CONFIGS="base= hold_in_020=hold_in_thr=0.20 ..." bash harness_run_scan.sh
# 每项格式：<name>=<override 或空>；override 为逗号分隔 key=value（见 src/gimbal_harness.py::HarnessConfig）。
# 产物：$W/out/harness/scan_<name>/{results,metrics_global.json,metrics_per_sequence.csv,metrics_summary.txt,done.flag}
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
REPO=/mnt/data/siping/code/ORTrack-2025SOTA
CKPT=$REPO/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar
DATA=/mnt/data/siping/datasets/manu/DTB70/DTB70
TACO=$W/code/TaCo-Tracker
GPU=${GPU:-0}
ARM=${ARM:-A3}
# 验证子集 = 4 条调参序列 + A3 相对 A0 变化最大的 6 条（**不是盲测集**，只用于门限标定）
# 注意用 ${VAR-default}（不是 :-）：SUBSET="" 表示「全 70 序列」，不能回落到默认子集
SUBSET=${SUBSET-"Gull2,Animal1,Car2,RcCar6,Yacht2,Animal2,Surfing04,Kiting,Animal3,Sheep2"}
CONFIGS=${CONFIGS:?需要 CONFIGS="name=override ..."}
OUTROOT=$W/out/harness

cd "$CODE" || exit 2
echo "=== 资源（跑前）==="; uptime; free -m | head -2
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader || true

for item in $CONFIGS; do
  name=${item%%=*}
  ovr=${item#*=}
  OUT=$OUTROOT/scan_$name
  mkdir -p "$OUT"
  if [ -f "$OUT/done.flag" ]; then echo "[skip] scan_$name"; continue; fi
  echo "=== scan_$name arm=$ARM override=${ovr:-<none>} gpu=$GPU subset=$SUBSET ==="
  OVR=()
  [ -n "$ovr" ] && OVR=(--override "$ovr")
  "$PY" gimbal_harness_run.py --arm "$ARM" "${OVR[@]}" --sequences "$SUBSET" \
    --dataset dtb70 --data-root "$DATA" \
    --repo "$REPO" --tracker ortrack --param deit_tiny_patch16_224 --ckpt "$CKPT" \
    --out "$OUT" --gpu-id "$GPU" 2>&1 | tee "$OUT/track.log" | grep -E "^\[ok\]|^\[FAIL\]|^== 完成" | tail -12
  "$PY" harness_metrics.py --arm-dir "$OUT" --gt-root "$DATA" --taco-root "$TACO" \
    --model-name "scan_$name" 2>&1 | tee "$OUT/metrics.log" | tail -14
  date +%s > "$OUT/done.flag"
  echo "[done] scan_$name"
done

echo "=== 资源（跑后）==="; uptime; free -m | head -2
echo "DONE scan batch gpu=$GPU"
