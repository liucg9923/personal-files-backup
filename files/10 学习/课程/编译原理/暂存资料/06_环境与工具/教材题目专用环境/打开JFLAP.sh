#!/usr/bin/env zsh
set -euo pipefail

SCRIPT_DIR="${${(%):-%N}:A:h}"
JFLAP_JAR="$SCRIPT_DIR/工具/JFLAP-7.1.jar"

if [[ ! -f "$JFLAP_JAR" ]]; then
  printf "没有找到 %s，请先运行教材环境配置。\n" "$JFLAP_JAR" >&2
  exit 1
fi

exec java -jar "$JFLAP_JAR"
