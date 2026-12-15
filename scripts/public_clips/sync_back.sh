#!/usr/bin/env bash
# 本地：从服务器回灌 public_clips 产物（OSD mp4 + 联系表 + results），并做 md5 双侧比对。
# 用法（本地）：ARM=A3 DEST=/tmp/sot_osd_20261214 bash scripts/public_clips/sync_back.sh
set -uo pipefail
W=/mnt/data/siping/gimbal_sot
ARM=${ARM:-A3}
DEST=${DEST:-/tmp/sot_osd_20261214}
SSHOPT="-F /dev/null -p 32222 -o BatchMode=yes -o LogLevel=ERROR"
SCPOPT="-F /dev/null -P 32222 -o BatchMode=yes -o LogLevel=ERROR"
HOST=huangzhe@192.168.99.40
R=$W/out/public_clips/$ARM

mkdir -p "$DEST/_sheets" "$DEST/results"
scp $SCPOPT "$HOST:$R/osd/osd_*_${ARM}.mp4" "$DEST/" 2>/dev/null || echo "[miss] mp4"
scp $SCPOPT "$HOST:$R/osd/osd_*_${ARM}_sheet.jpg" "$DEST/_sheets/" 2>/dev/null || echo "[miss] sheet"
scp $SCPOPT "$HOST:$R/results/*" "$DEST/results/" 2>/dev/null || echo "[miss] results"

ssh $SSHOPT $HOST "cd $R && md5sum osd/osd_*_${ARM}.mp4 osd/osd_*_${ARM}_sheet.jpg results/*" 2>/dev/null \
  | sed 's#  osd/#  #' | sed 's#  results/#  #' | sort -k2 > "$DEST/_md5_server.txt"
( cd "$DEST" && md5sum osd_*_${ARM}.mp4 _sheets/osd_*_${ARM}_sheet.jpg results/* 2>/dev/null \
  | sed 's#  _sheets/#  #' | sed 's#  results/#  #' | sort -k2 ) > "$DEST/_md5_local.txt"

python3 - "$DEST" <<'PY'
import os
import sys

d = sys.argv[1]


def load(p):
    m = {}
    for line in open(p, encoding="utf-8", errors="ignore"):
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            m[parts[1]] = parts[0]
    return m


srv, loc = load(os.path.join(d, "_md5_server.txt")), load(os.path.join(d, "_md5_local.txt"))
common = set(srv) & set(loc)
bad = sorted(k for k in common if srv[k] != loc[k])
print(f"md5 比对：服务器 {len(srv)} / 本地 {len(loc)} / 可比 {len(common)} / 不一致 {len(bad)}")
for k in bad[:20]:
    print("  MISMATCH", k, srv[k], loc[k])
miss = sorted(set(srv) - set(loc))
if miss:
    print(f"  仅服务器有 {len(miss)} 个（例：{miss[:5]}）")
PY
du -sh "$DEST"
