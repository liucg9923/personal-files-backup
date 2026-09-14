#!/usr/bin/env bash
set -euo pipefail

tools=(gcc g++ make cmake ninja flex bison clang llvm-config lli opt llc git python3 java javac antlr4 spim gdb valgrind dot)
missing=0

echo "系统: $(. /etc/os-release && echo "${PRETTY_NAME}") / $(uname -m)"
for tool in "${tools[@]}"; do
  if command -v "${tool}" >/dev/null 2>&1; then
    printf '[OK] %-12s %s\n' "${tool}" "$(command -v "${tool}")"
  else
    printf '[缺失] %s\n' "${tool}"
    missing=1
  fi
done

if (( missing )); then
  exit 1
fi
echo "环境检查通过。"
