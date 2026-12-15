#!/usr/bin/env bash
# 从服务器回灌 harness 产物到本地，并做 md5 双侧比对。
# 用法（本地）：ARMS="A0 A0h A1 A2 A3 A4 A5" DEST=/tmp/gimbal-sot-harness bash scripts/harness_sync_back.sh
# 🔴 本沙箱对 workspace/cache/gimbal-sot/ 只读 ⇒ 默认落 /tmp/gimbal-sot-harness（memory.md 已记录同一降级）。
set -uo pipefail

W=/mnt/data/siping/gimbal_sot
H=$W/out/harness
DEST=${DEST:-/tmp/gimbal-sot-harness}
ARMS=${ARMS:-"A0 A0h A1 A2 A3 A4 A5"}
CLIP_ARMS=${CLIP_ARMS:-"A0 A1 A3"}
SSHOPT="-F /dev/null -p 32222 -o BatchMode=yes -o LogLevel=ERROR"   # ssh 用 -p
SCPOPT="-F /dev/null -P 32222 -o BatchMode=yes -o LogLevel=ERROR"   # scp 用 -P
HOST=huangzhe@192.168.99.40

mkdir -p "$DEST"/{metrics,judge,clips,scan,logs}

pull() {  # pull <remote path> <local dir>
  scp $SCPOPT "$HOST:$1" "$2" >/dev/null 2>&1 || echo "  [miss] $1"
}

echo "=== [1] 全量臂指标 ==="
for a in $ARMS; do
  mkdir -p "$DEST/metrics/$a"
  for f in metrics_global.json metrics_per_sequence.csv metrics_summary.txt; do
    pull "$H/$a/$f" "$DEST/metrics/$a/"
  done
  pull "$H/$a.arm.log" "$DEST/logs/"
  echo "  $a: $(ls "$DEST/metrics/$a" | wc -l) files"
done

echo "=== [2] 判定报告 ==="
for d in $(ssh $SSHOPT $HOST "find $H -maxdepth 1 -type d -name 'judge*' 2>/dev/null"); do
  tag=$(basename "$d")
  mkdir -p "$DEST/judge/$tag"
  pull "$d/judge_report.json" "$DEST/judge/$tag/"
  pull "$d/judge_report.md" "$DEST/judge/$tag/"
done

echo "=== [3] 吊舱片段（mp4 + sheet + proxy 指标）==="
for a in $CLIP_ARMS; do
  mkdir -p "$DEST/clips/$a/osd"
  pull "$H/clips/$a/metrics_global.json" "$DEST/clips/$a/"
  pull "$H/clips/$a/metrics_per_sequence.csv" "$DEST/clips/$a/"
  pull "$H/clips/$a/metrics_summary.txt" "$DEST/clips/$a/"
  scp $SCPOPT "$HOST:$H/clips/$a/osd/*.mp4" "$DEST/clips/$a/osd/" >/dev/null 2>&1 || echo "  [miss] $a mp4"
  scp $SCPOPT "$HOST:$H/clips/$a/osd/*.jpg" "$DEST/clips/$a/osd/" >/dev/null 2>&1 || echo "  [miss] $a sheet"
  echo "  $a: mp4=$(ls "$DEST/clips/$a/osd"/*.mp4 2>/dev/null | wc -l) sheet=$(ls "$DEST/clips/$a/osd"/*.jpg 2>/dev/null | wc -l)"
done

echo "=== [4] 扫描产物 ==="
for d in $(ssh $SSHOPT $HOST "find $H -maxdepth 1 -type d -name 'scan_*' 2>/dev/null"); do
  tag=$(basename "$d")
  mkdir -p "$DEST/scan/$tag"
  pull "$d/metrics_global.json" "$DEST/scan/$tag/"
  pull "$d/metrics_per_sequence.csv" "$DEST/scan/$tag/"
done
echo "  scans: $(ls "$DEST/scan" | wc -l)"

echo "=== [5] md5 双侧比对（metrics + clips + judge）==="
ssh $SSHOPT $HOST "cd $H && find . -maxdepth 3 -type f \( -name 'metrics_global.json' -o -name 'metrics_per_sequence.csv' -o -name 'metrics_summary.txt' -o -name 'judge_report.json' -o -name '*.mp4' -o -name '*_sheet.jpg' \) -print0 | xargs -0 md5sum | sort -k2" > /tmp/_srv_md5.txt 2>/dev/null || true
( cd "$DEST" && find . -maxdepth 4 -type f \( -name 'metrics_global.json' -o -name 'metrics_per_sequence.csv' -o -name 'metrics_summary.txt' -o -name 'judge_report.json' -o -name '*.mp4' -o -name '*_sheet.jpg' \) -print0 | xargs -0 md5sum | sort -k2 ) > /tmp/_loc_md5.txt 2>/dev/null || true
python3 - <<'PY'
import re
def load(p):
    d={}
    for line in open(p, encoding='utf-8', errors='ignore'):
        parts=line.strip().split(None,1)
        if len(parts)!=2: continue
        md5, path = parts
        # 归一化：服务器 ./A0/x ↔ 本地 ./metrics/A0/x；clips / judge / scan 同名
        key = path.lstrip('./')
        # 本地多一层目录：metrics/<ARM>/、judge/<tag>/、scan/<tag>/
        key = re.sub(r'^(metrics|judge|scan)/', '', key)
        d[key]=md5
    return d
srv=load('/tmp/_srv_md5.txt'); loc=load('/tmp/_loc_md5.txt')
common=set(srv)&set(loc)
bad=[k for k in sorted(common) if srv[k]!=loc[k]]
print(f"  服务器 {len(srv)} 个 / 本地 {len(loc)} 个 / 可比 {len(common)} 个 / 不一致 {len(bad)} 个")
for k in bad[:20]:
    print("   MISMATCH", k, srv[k], loc[k])
missing=[k for k in sorted(set(srv)-set(loc))]
if missing:
    print(f"  仅服务器有 {len(missing)} 个（例：{missing[:5]}）")
PY
echo "=== 回灌完成：$DEST ==="
du -sh "$DEST"
