#!/usr/bin/env bash
set -euo pipefail

UID_NUM="$(id -u)"
LABEL="local.netlab.gns3server"
PLIST="/Users/liucg/Library/LaunchAgents/local.netlab.gns3server.plist"

launchctl bootout "gui/$UID_NUM/$LABEL" >/dev/null 2>&1 || \
  launchctl bootout "gui/$UID_NUM" "$PLIST" >/dev/null 2>&1 || true

for _ in $(seq 1 15); do
  if ! lsof -nP -iTCP:3080 -sTCP:LISTEN >/dev/null 2>&1; then
    echo "GNS3 本地服务已停止或当前没有运行。"
    exit 0
  fi
  sleep 1
done

echo "GNS3 本地服务仍在监听 3080，请检查是否有另一个手动启动的服务。"
exit 1
