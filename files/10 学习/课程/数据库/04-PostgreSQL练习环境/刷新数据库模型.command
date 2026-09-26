#!/bin/zsh

set -e
export PATH="/opt/homebrew/opt/postgresql@18/bin:/opt/homebrew/bin:$PATH"
DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$DIR/ER关系图与建模/university-最新反向工程.dbm"
CLI='/Applications/pgModeler.app/Contents/MacOS/pgmodeler-cli'

if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
  brew services start postgresql@18 >/dev/null
  sleep 1
fi

"$CLI" --import-db \
  --host 127.0.0.1 --port 5432 --user liucg \
  --initial-db university --input-db university \
  --output "$OUT"

print "\n已生成：$OUT"
print "原有的排版模型没有被覆盖。"
read -k 1 '?按任意键关闭...'
