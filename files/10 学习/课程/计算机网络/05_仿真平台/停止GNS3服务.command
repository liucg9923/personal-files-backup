#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
echo "请先在 GNS3 中保存并关闭实验项目，再停止服务。"
exec "$SCRIPT_DIR/启动脚本/停止GNS3本地服务.sh"
