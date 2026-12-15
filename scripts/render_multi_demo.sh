#!/usr/bin/env bash
# 多视频 × 多目标 SOT 批量跑 + 渲染（**每条 run 只跟一个目标**，不是 MOT）。
#
# 执行机：服务器 huangzhe@192.168.99.40:32222，conda env uav
#   bash -lc 'source /home/huangzhe/anaconda3/etc/profile.d/conda.sh && conda activate uav && \
#              bash /mnt/data/siping/gimbal_sot/code/render_multi_demo.sh'
#
# 纪律（memory/rules.md）：
#   * 启动前读资源；进程钉 OMP/MKL/OPENBLAS=4；**单任务串行**；不许 nohup 常驻。
#   * third_party（TaCo-Tracker）**只读调用**，一行不改。
#   * 产物落 /mnt/data/siping/gimbal_sot/out（服务器）与 workspace/cache/gimbal-sot/render（本机），**不入库**。
#
# 每条 run 的判据：mp4 帧数 == 窗口帧数；txt 行数 == 帧数；txt 每行恰好 4 个字段（x,y,w,h）⇒ **单目标 SOT**。
set -uo pipefail

SRC=/mnt/data/xxxu/朗基天香20260903
W=/mnt/data/siping/gimbal_sot
CODE=$W/code/TaCo-Tracker
VID=$W/video
OUT=$W/out
WEIGHTS=$W/weights/TaCo-T.pth
N=${N:-180}          # 每条窗口帧数（30 fps ⇒ 6 s）
THREADS=${THREADS:-4}

mkdir -p "$VID" "$OUT"
cd "$CODE" || exit 2

echo "== 资源 =="
uptime; free -m | head -2; nproc
echo "== 权重 md5 =="; md5sum "$WEIGHTS"

# subclip <src_h264> <start_frame> <n>  ⇒ $VID/<clip>_n<start>_<n>.mp4（幂等：已存在且帧数对就跳过）
subclip() {
  local src=$1 start=$2 n=$3
  local clip=${src%%_*}
  local out="$VID/${clip}_n${start}_${n}.mp4"
  if [ -f "$out" ]; then
    local got
    got=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$out")
    [ "$got" = "$n" ] && { echo "   [skip] $out ($got 帧)"; return 0; }
  fi
  # 服务器 ffmpeg 4.2.7 ⇒ 先用 -vsync 0（-fps_mode 是 5.1+ 才有的）
  ffmpeg -hide_banner -loglevel error -y -framerate 30 -f h264 -i "$SRC/$src" \
    -vf "select='between(n\,${start}\,$((start + n - 1)))'" -vsync 0 -frames:v "$n" \
    -c:v libx264 -pix_fmt yuv420p -crf 18 -threads "$THREADS" -an "$out" \
    || ffmpeg -hide_banner -loglevel error -y -framerate 30 -f h264 -i "$SRC/$src" \
         -vf "select='between(n\,${start}\,$((start + n - 1)))'" -fps_mode passthrough -frames:v "$n" \
         -c:v libx264 -pix_fmt yuv420p -crf 18 -threads "$THREADS" -an "$out"
  local got
  got=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$out")
  echo "   [subclip] $out 帧数=$got（期望 $n）"
  [ "$got" = "$n" ] || { echo "   [FAIL] 子片段帧数不符"; return 1; }
}

# track <clip_src> <start> <tag> <bbox>
track() {
  local src=$1 start=$2 tag=$3 bbox=$4
  local clip=${src%%_*}
  local sub="$VID/${clip}_n${start}_${N}.mp4"
  subclip "$src" "$start" "$N" || return 1
  echo "== RUN $tag  clip=$clip start=$start bbox=$bbox =="
  OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS \
    python demo_video.py TaCo-T --input "$sub" --init-bbox "$bbox" \
      --backend pytorch --provider cpu --weights "$WEIGHTS" --cpu-threads "$THREADS" \
      --output "$OUT/${tag}_TaCoT.mp4" --save-bbox "$OUT/${tag}_TaCoT.txt" 2>&1 | tail -4
  ffmpeg -hide_banner -loglevel error -y -i "$OUT/${tag}_TaCoT.mp4" \
    -c:v libx264 -pix_fmt yuv420p -crf 18 -threads "$THREADS" -an "$OUT/${tag}_TaCoT_h264.mp4"
  local step=$(( (N - 1) / 4 ))
  ffmpeg -hide_banner -loglevel error -y -i "$OUT/${tag}_TaCoT_h264.mp4" \
    -vf "select='not(mod(n\,${step}))',scale=640:-1,tile=3x2" -frames:v 1 "$OUT/${tag}_sheet.jpg"
  local frames lines fields
  frames=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$OUT/${tag}_TaCoT_h264.mp4")
  lines=$(wc -l < "$OUT/${tag}_TaCoT.txt")
  fields=$(head -1 "$OUT/${tag}_TaCoT.txt" | awk -F, '{print NF}')
  echo "-- RESULT $tag frames=$frames txt_lines=$lines fields_per_line=$fields（frames==lines==$N 且 fields==4 ⇒ 单目标 SOT）"
}

# ---- 8 条 SOT run（4 条可见光好片 + 1 条红外好片；目标覆盖 大 / 中 / 小）
track VIDEO00011_19700101_010155VIS.h264 0 v11_suv      442,695,168,82
track VIDEO00011_19700101_010155VIS.h264 0 v11_hatch    865,495,155,78
track VIDEO00013_19700101_010416VIS.h264 0 v13_whitecar 505,420,190,85
track VIDEO00013_19700101_010416VIS.h264 0 v13_rider    165,590,40,90
track VIDEO00015_19700101_010552VIS.h264 0 v15_blackcar 905,455,175,170
track VIDEO00015_19700101_010552VIS.h264 0 v15_rider    1318,435,55,105
track VIDEO00017_19700101_010835VIS.h264 0 v17_bus      490,610,290,400
track VIDEO00009_19700101_012439IR.h264  0 v09_ir_car   238,203,30,27

echo "== 全部产物 =="
ls -la "$OUT" | tail -40
