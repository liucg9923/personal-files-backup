#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
MYSQL_DEFAULTS_FILE="${MYSQL_DEFAULTS_FILE:-$HOME/.my.cnf.root}"
MYSQL="/opt/homebrew/opt/mysql@8.4/bin/mysql"
BASELINE="$SCRIPT_DIR/university-book-baseline.sql"
HASH_FILE="$SCRIPT_DIR/university-book-baseline.sha256"

if [[ ! -r "$MYSQL_DEFAULTS_FILE" ]]; then
  print -u2 "找不到 MySQL 管理员客户端配置：$MYSQL_DEFAULTS_FILE"
  exit 1
fi
if [[ ! -r "$BASELINE" || ! -r "$HASH_FILE" ]]; then
  print -u2 "书本基线文件不完整，已停止恢复。"
  exit 1
fi
EXPECTED="$(awk '{print $1}' "$HASH_FILE")"
ACTUAL="$(shasum -a 256 "$BASELINE" | awk '{print $1}')"
if [[ "$EXPECTED" != "$ACTUAL" ]]; then
  print -u2 "书本基线校验失败，未执行恢复。"
  exit 1
fi

if [[ "${1:-}" != "--no-safety-backup" ]]; then
  "$SCRIPT_DIR/保存当前-university.sh"
fi

"$MYSQL" --defaults-file="$MYSQL_DEFAULTS_FILE" < "$BASELINE"
"$MYSQL" --defaults-file="$MYSQL_DEFAULTS_FILE" -e \
  "USE university; SELECT COUNT(*) AS departments FROM department; SELECT COUNT(*) AS courses FROM course; SELECT COUNT(*) AS students FROM student;"
print "已恢复到大黑书第六版 University 基线。"
