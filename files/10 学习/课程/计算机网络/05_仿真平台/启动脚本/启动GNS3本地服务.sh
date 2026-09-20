#!/usr/bin/env bash
set -euo pipefail

BASE="/Users/liucg/GNS3-NetLab"
PLIST="/Users/liucg/GNS3-NetLab/launchd/local.netlab.gns3server.plist"
UID_NUM="$(id -u)"
LABEL="local.netlab.gns3server"

if curl --noproxy '*' -fsS --connect-timeout 1 --max-time 2 http://127.0.0.1:3080/v3/version >/dev/null 2>&1; then
  echo "GNS3 本地服务已经在 127.0.0.1:3080 运行。"
  lsof -nP -iTCP:3080 -sTCP:LISTEN
  exit 0
fi

launchctl enable "gui/$UID_NUM/$LABEL" >/dev/null 2>&1 || true

# launchd may need a moment to finish a preceding bootout before the same
# agent can be bootstrapped again.
for _ in $(seq 1 10); do
  launchctl bootstrap "gui/$UID_NUM" "$PLIST" >/dev/null 2>&1 || true
  if launchctl print "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; then
    launchctl kickstart "gui/$UID_NUM/$LABEL" >/dev/null 2>&1 || true
    break
  fi
  sleep 1
done

for _ in $(seq 1 30); do
  if curl --noproxy '*' -fsS --connect-timeout 1 --max-time 2 http://127.0.0.1:3080/v3/version >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if curl --noproxy '*' -fsS --connect-timeout 1 --max-time 2 http://127.0.0.1:3080/v3/version >/dev/null 2>&1; then
  echo "GNS3 本地服务已启动：127.0.0.1:3080"
  echo "日志：$BASE/workspace/logs/gns3server-launchd.log"
else
  echo "GNS3 本地服务启动后未监听 3080，请查看日志：$BASE/workspace/logs/gns3server-launchd.err.log"
  exit 1
fi
