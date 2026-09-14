#!/bin/zsh
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
START_URL="${1:-https://www.bilibili.com/?bsm=launcher}"
CODEX_NODE="/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
CODEX_NODE_MODULES="/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"

if [[ -x "$CODEX_NODE" ]]; then
  NODE_BIN="$CODEX_NODE"
elif command -v node >/dev/null 2>&1; then
  NODE_BIN="$(command -v node)"
else
  echo "没有找到 Node.js。请先安装 Node，或在 Codex 环境中运行。"
  exit 1
fi

if [[ -d "$CODEX_NODE_MODULES" ]]; then
  export NODE_PATH="$CODEX_NODE_MODULES${NODE_PATH:+:$NODE_PATH}"
fi

"$NODE_BIN" "$DIR/study-mode-controller.js" "$START_URL"
