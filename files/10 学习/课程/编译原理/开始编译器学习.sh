#!/bin/zsh
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$ROOT/暂存资料"
exec make tiny-demo
