#!/bin/zsh
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
LOG="/tmp/bilibili-study-mode-app.log"
PID_FILE="/tmp/bilibili-study-mode.pid"
CODEX_NODE="/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
CODEX_NODE_MODULES="/Users/liucg/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
START_URL="${1:-https://www.bilibili.com/?bsm=launcher}"

mkdir -p "$(dirname "$LOG")"

activate_chrome() {
  /usr/bin/osascript -e 'tell application "Google Chrome" to activate' >/dev/null 2>&1 || true
}

study_mode_window_running() {
  /usr/bin/pgrep -f "$HOME/.bilibili-study-mode-app-profile.*--app=" >/dev/null 2>&1
}

controller_running() {
  /usr/bin/pgrep -f "study-mode-controller.js" >/dev/null 2>&1
}

if controller_running && study_mode_window_running; then
  activate_chrome
  exit 0
fi

if study_mode_window_running; then
  echo "$(date): found orphan study window; restarting controller" >> "$LOG"
  /usr/bin/pkill -f "$HOME/.bilibili-study-mode-app-profile" >/dev/null 2>&1 || true
  sleep 1
fi
rm -f "$PID_FILE"

/usr/bin/pkill -f "$HOME/.bilibili-study-mode-app-profile" >/dev/null 2>&1 || true
sleep 1

if [[ -x "$CODEX_NODE" ]]; then
  NODE_BIN="$CODEX_NODE"
elif command -v node >/dev/null 2>&1; then
  NODE_BIN="$(command -v node)"
else
  echo "$(date): missing node" >> "$LOG"
  /usr/bin/osascript -e 'display notification "找不到 Node.js，无法启动" with title "B站学习模式"'
  exit 1
fi

if [[ -f "$LOG" ]]; then
  cp "$LOG" "$LOG.previous"
fi
: > "$LOG"

{
  echo "---- $(date) ----"
  echo "starting Bilibili Study Mode"
  echo "node: $NODE_BIN"
  echo "url: $START_URL"
} >> "$LOG"

if [[ -d "$CODEX_NODE_MODULES" ]]; then
  export NODE_PATH="$CODEX_NODE_MODULES${NODE_PATH:+:$NODE_PATH}"
fi

nohup "$NODE_BIN" "$DIR/study-mode-controller.js" "$START_URL" >> "$LOG" 2>&1 < /dev/null &!
echo $! > "$PID_FILE"

HEALTHY=0
for attempt in {1..30}; do
  sleep 1
  if ! kill -0 "$(cat "$PID_FILE")" >/dev/null 2>&1; then
    break
  fi
  if /usr/bin/grep -q "Bilibili Study Mode 控制器已启动" "$LOG"; then
    HEALTHY=1
    break
  fi
done

if [[ "$HEALTHY" == "1" ]]; then
  /usr/bin/osascript -e 'display notification "已打开专用学习窗口" with title "B站学习模式"' >/dev/null 2>&1 || true
else
  if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" >/dev/null 2>&1; then
    kill "$(cat "$PID_FILE")" >/dev/null 2>&1 || true
  fi
  rm -f "$PID_FILE"
  echo "$(date): controller failed health check" >> "$LOG"
  /usr/bin/osascript -e 'display notification "启动失败，已写入 /tmp/bilibili-study-mode-app.log" with title "B站学习模式"' >/dev/null 2>&1 || true
  exit 1
fi
