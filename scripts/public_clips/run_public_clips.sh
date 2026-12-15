#!/usr/bin/env bash
# 服务器端：公开素材（无 GT）单目标跟踪演示。
# 每条 clip 串行执行：gimbal_harness_run.py（臂 × ORTrack-deit_tiny）→ gimbal_osd.py（OSD）→ annotate_demo.py（加「演示用」横幅 + 联系表）。
# 用法（服务器）：ARM=A3 GPU=0 bash run_public_clips.sh [tag ...]      # 不给 tag = 全跑
# 产物：$W/out/public_clips/<ARM>/results/<tag>*  +  $W/out/public_clips/<ARM>/osd/osd_<tag>_<ARM>.mp4|_sheet.jpg
# 🔴 线程钉死：OMP/MKL/OPENBLAS ≤ 4 + taskset 4 核 + cv2.setNumThreads(4)（py_shim）+ ffmpeg -threads 4（bin/ffmpeg 包装）。
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
CODE=$W/code
HERE=$CODE/public_clips
PY=/mnt/data/siping/miniconda3/envs/track/bin/python
REPO=/mnt/data/siping/code/ORTrack-2025SOTA
CKPT=$REPO/output/checkpoints-1/train/ortrack/deit_tiny_patch16_224/ORTrack_ep0300.pth.tar
VIDEO=$W/video/public_clips
OUTROOT=$W/out/public_clips
ARM=${ARM:-A3}
GPU=${GPU:-0}
CPUS=${CPUS:-76-79}

export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
export OPENCV_FFMPEG_THREADS=2
export PYTHONPATH=$HERE/py_shim
export PATH=$HERE/bin:$PATH

case "$ARM" in
  A3) LABEL="演示用 · A3 臂 · R4 FAIL · 非交付配置" ;;
  A0) LABEL="演示用 · A0 对照（纯 ORTrack，无外挂）· 非交付配置" ;;
  *)  LABEL="演示用 · ${ARM} 臂 · 非交付配置" ;;
esac

mkdir -p "$OUTROOT/$ARM/osd" "$OUTROOT/$ARM/results"
cd "$CODE" || exit 2

mem_ok() {
  read -r total avail <<<"$(free -m | awk '/^Mem:/ {print $2, $7}')"
  awk -v t="$total" -v a="$avail" 'BEGIN { exit (a >= 0.30 * t) ? 0 : 1 }'
}

echo "=== 资源（跑前）==="; date '+%F %T'; uptime; free -m | head -2
nvidia-smi --query-gpu=index,memory.used,memory.total,utilization.gpu --format=csv,noheader || true

rc_all=0
while IFS=$'\t' read -r tag clip bbox fps note; do
  [ -z "${tag:-}" ] && continue
  case "$tag" in \#*) continue ;; esac
  if [ "$#" -gt 0 ]; then case " $* " in *" $tag "*) ;; *) continue ;; esac; fi
  if ! mem_ok; then echo "[STOP] MemAvailable < 30% ⇒ 停止，剩余 clip 未跑"; rc_all=3; break; fi
  OUT=$OUTROOT/$ARM
  echo "=== [$ARM] $tag ($clip) init=$bbox fps=$fps | $note ==="
  taskset -c "$CPUS" "$PY" gimbal_harness_run.py --arm "$ARM" --clip "$VIDEO/$clip" --init-bbox "$bbox" --tag "$tag" \
    --repo "$REPO" --tracker ortrack --param deit_tiny_patch16_224 --ckpt "$CKPT" \
    --out "$OUT" --gpu-id "$GPU" --threads 4 --force > "$OUT/track_$tag.log" 2>&1
  rc=$?
  grep -E "^\[ok\]|^\[FAIL\]|^== 完成" "$OUT/track_$tag.log" | cut -c1-240
  if [ $rc -ne 0 ]; then
    echo "[FAIL] runner exit=$rc（本条失败 1 次；同一测试连续失败 2 次即停）"
    tail -5 "$OUT/track_$tag.log" | cut -c1-240
    rc_all=1
    continue
  fi
  taskset -c "$CPUS" "$PY" gimbal_osd.py --clip "$VIDEO/$clip" --results "$OUT/results" --tag "$tag" \
    --out "$OUT/osd/${tag}_${ARM}_osd_raw.mp4" --sheet "$OUT/osd/${tag}_${ARM}_osd_raw_sheet.jpg" --arm "$ARM" --fps "$fps" 2>&1 | tail -2
  taskset -c "$CPUS" "$PY" "$HERE/annotate_demo.py" "$OUT/osd/${tag}_${ARM}_osd_raw.mp4" "$OUT/osd/osd_${tag}_${ARM}.mp4" \
    --sheet "$OUT/osd/osd_${tag}_${ARM}_sheet.jpg" --label "$LABEL" --fps "$fps" --threads 4 2>&1 | tail -2
  echo "--- 资源（$tag 后）---"; uptime; free -m | head -2
  nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader | sed -n "$((GPU + 1))p" || true
done < "$HERE/clips.tsv"

echo "=== 产物清点 ==="
echo "mp4=$(ls "$OUTROOT/$ARM"/osd/osd_*_${ARM}.mp4 2>/dev/null | wc -l) sheet=$(ls "$OUTROOT/$ARM"/osd/osd_*_${ARM}_sheet.jpg 2>/dev/null | wc -l)"
echo "=== 资源（跑后）==="; date '+%F %T'; uptime; free -m | head -2
exit $rc_all
