#!/usr/bin/env bash
# 把**一整段源视频**（不是 180 帧窗口）跟完并渲染 OSD。
#
# 用法（服务器，conda env uav）：
#   bash render_full_video.sh <src_h264 文件名> <tag> <init_bbox> [期望帧数]
# 例（VIDEO00011 整段 1505 帧，目标 = v11_hatch 的白色两厢车）：
#   bash render_full_video.sh VIDEO00011_19700101_010155VIS.h264 v11_hatch_full 865,495,155,78 1505
#
# 纪律（memory/rules.md）：启动前读资源；进程钉 OMP/MKL/OPENBLAS=4；单任务串行；不许 nohup 常驻；
#   third_party（TaCo-Tracker）**只读调用**；产物落 $OUT（服务器）与 workspace/cache/gimbal-sot/render（本机），**不入库**。
#
# 判据：渲染 mp4 帧数 == txt 行数 == 源视频帧数，且 txt 每行恰好 4 字段（x,y,w,h）⇒ 整段渲染完成 + 单目标 SOT。
set -uo pipefail

SRC_DIR=/mnt/data/xxxu/朗基天香20260903
W=/mnt/data/siping/gimbal_sot
CODE=$W/code/TaCo-Tracker
VID=$W/video
OUT=$W/out
WEIGHTS=$W/weights/TaCo-T.pth
THREADS=${THREADS:-4}

SRC_NAME=${1:?源 h264 文件名}
TAG=${2:?产物 tag}
BBOX=${3:?init bbox x,y,w,h}
EXPECT=${4:-}

mkdir -p "$VID" "$OUT"
cd "$CODE" || exit 2

echo "== 资源 =="
uptime; free -m | head -2; nproc
echo "== 权重 md5 =="; md5sum "$WEIGHTS"

# ---- 1) 整段转 mp4（幂等：已存在且帧数对就跳过）
FULL="$VID/${SRC_NAME%.h264}_full.mp4"
if [ -f "$FULL" ]; then
  got=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$FULL")
  echo "   [skip] $FULL 已存在（$got 帧）"
else
  # 服务器 ffmpeg 4.2.7 ⇒ 不用 -fps_mode（5.1+ 才有）
  ffmpeg -hide_banner -loglevel error -y -framerate 30 -f h264 -i "$SRC_DIR/$SRC_NAME" \
    -c:v libx264 -pix_fmt yuv420p -crf 18 -threads "$THREADS" -an "$FULL" \
    || ffmpeg -hide_banner -loglevel error -y -framerate 30 -f h264 -i "$SRC_DIR/$SRC_NAME" \
         -fps_mode passthrough -c:v libx264 -pix_fmt yuv420p -crf 18 -threads "$THREADS" -an "$FULL"
fi
SRC_FRAMES=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$FULL")
echo "== 输入 $FULL 帧数=$SRC_FRAMES（期望 ${EXPECT:-未指定}）"
if [ -n "$EXPECT" ] && [ "$SRC_FRAMES" != "$EXPECT" ]; then
  echo "[FAIL] 源帧数与期望不符（$SRC_FRAMES != $EXPECT）"; exit 1
fi

# ---- 2) 跟踪 + 渲染（整段；全量日志落 $OUT/${TAG}_TaCoT.log）
echo "== RUN $TAG  input=$FULL  bbox=$BBOX  帧数=$SRC_FRAMES =="
OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS \
  python demo_video.py TaCo-T --input "$FULL" --init-bbox "$BBOX" \
    --backend pytorch --provider cpu --weights "$WEIGHTS" --cpu-threads "$THREADS" \
    --output "$OUT/${TAG}_TaCoT.mp4" --save-bbox "$OUT/${TAG}_TaCoT.txt" \
    2>&1 | tee "$OUT/${TAG}_TaCoT.log" | tail -6

# ---- 3) mp4v → H.264（播放器 / 浏览器直接看）
ffmpeg -hide_banner -loglevel error -y -i "$OUT/${TAG}_TaCoT.mp4" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -threads "$THREADS" -an "$OUT/${TAG}_TaCoT_h264.mp4"

# ---- 4) 12 宫格抽检拼图（4x3，等间隔）
STEP=$(( (SRC_FRAMES - 1) / 11 ))
ffmpeg -hide_banner -loglevel error -y -i "$OUT/${TAG}_TaCoT_h264.mp4" \
  -vf "select='not(mod(n\,${STEP}))',scale=480:-1,tile=4x3" -frames:v 1 "$OUT/${TAG}_sheet.jpg"

# ---- 5) 判据
frames=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 "$OUT/${TAG}_TaCoT_h264.mp4")
lines=$(wc -l < "$OUT/${TAG}_TaCoT.txt")
fields=$(head -1 "$OUT/${TAG}_TaCoT.txt" | awk -F, '{print NF}')
echo "-- RESULT $TAG frames=$frames txt_lines=$lines fields=$fields src_frames=$SRC_FRAMES"
if [ "$frames" = "$SRC_FRAMES" ] && [ "$lines" = "$SRC_FRAMES" ] && [ "$fields" = 4 ]; then
  echo "✅ 整段渲染完成且判据通过（frames==lines==src_frames==$SRC_FRAMES，4 字段 ⇒ 单目标 SOT）"
else
  echo "❌ 判据不过（frames=$frames lines=$lines fields=$fields src=$SRC_FRAMES）"; exit 1
fi

ls -la "$OUT/${TAG}"*
