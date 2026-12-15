#!/usr/bin/env bash
# DTB70 指标独立复算（tracker 无关）：用**上游 TaCo-Tracker 的 metrics.py** 对任意模型的
# results/ 目录重算 AUC / P / P_Norm，并与本工程 dtb70_metrics_osd.py 的 metrics_global.json 对账。
#
# 说明：metrics.py 的 model_name 只是标签（choices 限定 TaCo-T/S/B），结果目录用 --results-dir 覆盖，
#      因此对 AVTrack / ORTrack 的结果同样适用；日志里出现的 "TaCo-T on dtb70" 是标签，不是模型。
#
# 用法（本地仓库根）：
#   bash scripts/dtb70_crosscheck.sh                       # 服务器 out/dtb70* 全部模型
#   ONLY="dtb70,dtb70_TaCo-B" bash scripts/dtb70_crosscheck.sh
#
# 日志落服务器 $REMOTE_ROOT/out/crosscheck/（不写进各模型 out 目录，避免破坏已比对的 md5 清单），
# 并回灌到本机 cache/gimbal-sot/crosscheck/。
set -euo pipefail

SSH_HOST="huangzhe@192.168.99.40"
SSH_PORT=32222
SSH_OPTS=(-F /dev/null -p "$SSH_PORT" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20)
REMOTE_ROOT=/mnt/data/siping/gimbal_sot
DATA_ROOT=/mnt/data/siping/datasets/manu/DTB70/DTB70
LOCAL_DIR="${LOCAL_DIR:-/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/crosscheck}"
ONLY="${ONLY:-}"

echo "[0] 本机资源："; free -m | head -2; uptime

ssh "${SSH_OPTS[@]}" "$SSH_HOST" bash -s <<REMOTE_EOF
set -euo pipefail
source /home/huangzhe/anaconda3/etc/profile.d/conda.sh
conda activate uav
mkdir -p '$REMOTE_ROOT/out/crosscheck'
cd '$REMOTE_ROOT/code/TaCo-Tracker'
for d in '$REMOTE_ROOT'/out/dtb70*; do
  [ -d "\$d" ] || continue
  name=\$(basename "\$d")
  case "\$name" in crosscheck) continue;; esac
  if [ -n '$ONLY' ] && [[ ",$ONLY," != *",\$name,"* ]]; then continue; fi
  [ -d "\$d/results" ] || { echo "[skip] \$name: 无 results/"; continue; }
  echo "=== \$name ==="
  python metrics.py TaCo-T --dataset dtb70 --data-root '$DATA_ROOT' --results-dir "\$d/results" \
    > '$REMOTE_ROOT/out/crosscheck/'"\$name"'_upstream_metrics.log' 2>&1 || echo "[warn] metrics.py 非零退出：\$name"
  tail -5 '$REMOTE_ROOT/out/crosscheck/'"\$name"'_upstream_metrics.log'
  python - "\$d/metrics_global.json" '$REMOTE_ROOT/out/crosscheck/'"\$name"'_upstream_metrics.log' <<'PY'
import json, re, sys
gj, lg = sys.argv[1], sys.argv[2]
g = json.load(open(gj))
txt = open(lg, encoding='utf-8', errors='ignore').read()
def grab(pat):
    m = re.findall(pat, txt)
    return float(m[-1]) / 100.0 if m else None
up = {"auc": grab(r"AUC\s*:\s*([0-9.]+)%"), "p_norm": grab(r"P_Norm\s*:\s*([0-9.]+)%"), "precision": grab(r"P\s*:\s*([0-9.]+)%")}
mine = {"auc": g["auc"], "p_norm": g["p_norm"], "precision": g["precision"]}
ok = all(up[k] is not None and abs(up[k] - mine[k]) < 5e-4 for k in mine)
print(f"  ours : AUC={mine['auc']*100:.2f}% P={mine['precision']*100:.2f}% P_Norm={mine['p_norm']*100:.2f}%")
print(f"  upstr: AUC={up['auc']*100:.2f}% P={up['precision']*100:.2f}% P_Norm={up['p_norm']*100:.2f}%" if all(v is not None for v in up.values()) else f"  upstr: 解析失败 {up}")
print("  => 一致" if ok else "  => 不一致（需人工核对）")
PY
done
REMOTE_EOF

echo "[1] 回灌 crosscheck 日志 → $LOCAL_DIR"
mkdir -p "$LOCAL_DIR"
rsync -a -e "ssh ${SSH_OPTS[*]}" "$SSH_HOST:$REMOTE_ROOT/out/crosscheck/" "$LOCAL_DIR/"
echo "产物：$LOCAL_DIR/*.log"
