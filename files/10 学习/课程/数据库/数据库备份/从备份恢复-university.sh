#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
MYSQL_DEFAULTS_FILE="${MYSQL_DEFAULTS_FILE:-$HOME/.my.cnf.root}"
MYSQL="/opt/homebrew/opt/mysql@8.4/bin/mysql"

if [[ $# -ne 1 || ! -f "$1" ]]; then
  print -u2 "用法：$0 /绝对路径或相对路径/university-*.sql"
  exit 2
fi

"$SCRIPT_DIR/保存当前-university.sh"
"$MYSQL" --defaults-file="$MYSQL_DEFAULTS_FILE" < "$1"
print "已从备份恢复：$1"
