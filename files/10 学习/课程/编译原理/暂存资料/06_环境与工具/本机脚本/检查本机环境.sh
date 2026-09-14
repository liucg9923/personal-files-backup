#!/usr/bin/env zsh
set -euo pipefail

typeset -gi WARNINGS=0

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$ROOT/06_环境与工具/本机脚本/加载本机环境.sh" >/dev/null

print_check() {
  printf "\n== %s ==\n" "$1"
}

show_version() {
  local label="$1"
  shift
  "$@" &
  local pid=$!
  local i
  for i in {1..20}; do
    if ! kill -0 "$pid" 2>/dev/null; then
      wait "$pid"
      return
    fi
    sleep 0.25
  done
  echo "WARN $label version check timed out"
  (( WARNINGS += 1 ))
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
}

need_cmd() {
  local cmd="$1"
  if command -v "$cmd" >/dev/null 2>&1; then
    printf "OK %-16s %s\n" "$cmd" "$(command -v "$cmd")"
  else
    printf "MISS %-14s not found\n" "$cmd"
    return 1
  fi
}

print_check "Commands"
need_cmd python3
need_cmd git
need_cmd make
need_cmd cmake
need_cmd clang
need_cmd java
need_cmd javac
need_cmd ant
need_cmd antlr4
need_cmd flex
need_cmd bison
need_cmd dot
need_cmd llvm-config
need_cmd lli

print_check "Versions"
show_version Python python3 --version
show_version Java java --version
show_version Javac javac --version
show_version CMake cmake --version
echo "antlr4 wrapper: $(command -v antlr4)"
show_version Graphviz dot -V
show_version LLVM llvm-config --version
show_version LLI lli --version

print_check "Python virtualenv"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  "$ROOT/.venv/bin/python" -m pytest --version
else
  echo "MISS .venv not created yet. Run: make env"
fi

print_check "Smoke compile"
tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT
cat > "$tmpdir/hello.c" <<'C'
#include <stdio.h>
int main(void) { printf("compiler env ok\n"); return 0; }
C
show_version "Clang smoke compile" clang "$tmpdir/hello.c" -o "$tmpdir/hello"
if [[ -x "$tmpdir/hello" ]]; then
  show_version "compiled program" "$tmpdir/hello"
else
  echo "WARN smoke compile did not produce an executable"
  (( WARNINGS += 1 ))
fi

print_check "Done"
if (( WARNINGS )); then
  echo "检查完成：命令均存在，但有 ${WARNINGS} 项运行超时；日常实验优先使用 Linux 虚拟机。"
else
  echo "环境检查通过。"
fi
