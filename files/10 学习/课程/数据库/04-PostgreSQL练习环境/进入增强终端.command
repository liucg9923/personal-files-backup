#!/bin/zsh

set -e
export PATH="/opt/homebrew/opt/postgresql@18/bin:/opt/homebrew/bin:$PATH"
export PGSERVICEFILE="$HOME/.pg_service.conf"

if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
  brew services start postgresql@18 >/dev/null
  sleep 1
fi

exec pgcli "service=practice"
