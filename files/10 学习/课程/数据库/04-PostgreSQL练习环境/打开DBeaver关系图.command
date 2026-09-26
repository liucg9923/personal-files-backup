#!/bin/zsh

set -e
export PATH="/opt/homebrew/opt/postgresql@18/bin:/opt/homebrew/bin:$PATH"
DIR="$(cd "$(dirname "$0")" && pwd)"

"$DIR/保持DBeaver舒适大图标.command" >/dev/null

if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
  brew services start postgresql@18 >/dev/null
  for _ in {1..20}; do
    pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1 && break
    sleep 0.25
  done
fi

exec /Applications/DBeaver.app/Contents/MacOS/dbeaver -nosplash \
  -con 'create=false|name=大学教学示例库-university|connect=true'
