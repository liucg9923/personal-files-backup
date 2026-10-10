#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
ROOT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
MYSQL_DEFAULTS_FILE="${MYSQL_DEFAULTS_FILE:-$HOME/.my.cnf.root}"
MYSQL="/opt/homebrew/opt/mysql@8.4/bin/mysql"
MYSQLDUMP="/opt/homebrew/opt/mysql@8.4/bin/mysqldump"

if [[ ! -r "$MYSQL_DEFAULTS_FILE" ]]; then
  print -u2 "找不到 MySQL 管理员客户端配置：$MYSQL_DEFAULTS_FILE"
  exit 1
fi

STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$SCRIPT_DIR/university-checkpoint-$STAMP.sql"
"$MYSQLDUMP" --defaults-file="$MYSQL_DEFAULTS_FILE" \
  --single-transaction --routines --events --triggers --hex-blob \
  --set-gtid-purged=OFF university > "$OUT"

shasum -a 256 "$OUT" > "$OUT.sha256"
print "已保存 University 当前状态：$OUT"
print "校验文件：$OUT.sha256"
