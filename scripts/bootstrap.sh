#!/usr/bin/env bash
# 一键拉取两个上游底座（submodule），并打印固定 commit 供核对。
# 用法：bash scripts/bootstrap.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "[bootstrap] git = $(git --version)"
echo "[bootstrap] 拉取 submodule（third_party/TaCo-Tracker, third_party/LightFC）..."
git submodule update --init --recursive

echo
echo "[bootstrap] submodule 状态（前缀为空 = 与父仓库记录的 commit 一致）："
git submodule status

echo
echo "[bootstrap] 上游 HEAD："
for m in third_party/TaCo-Tracker third_party/LightFC; do
  if [ -d "$m/.git" ] || [ -f "$m/.git" ]; then
    printf '  %-28s %s\n' "$m" "$(git -C "$m" log -1 --date=short --pretty='%h %ad %s')"
  else
    printf '  %-28s %s\n' "$m" "(未初始化)"
  fi
done

echo
echo "[bootstrap] 完成。权重不在仓库内，下载入口见："
echo "  third_party/TaCo-Tracker/weights/README.md"
echo "  third_party/LightFC/README.md（Google Drive 链接）"
