#!/bin/zsh
set -e
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
BASE="$(cd "$(dirname "$0")" && pwd)"
/usr/bin/env python3 "$BASE/工具/status.py" 
read "?按回车关闭"
