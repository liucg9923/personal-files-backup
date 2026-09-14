#!/usr/bin/env bash
set -euo pipefail

src_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dest="${1:-vm:~/network-lab}"

echo "Syncing ${src_dir} -> ${dest}"
rsync -az --delete \
  --force \
  --exclude '.DS_Store' \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  "${src_dir}/" "${dest}/"

echo "Done. Try:"
echo "  ssh vm 'cd ~/network-lab && ./90_工具脚本/检查环境.sh && ./90_工具脚本/运行第01实验.sh'"
