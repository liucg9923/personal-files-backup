#!/usr/bin/env zsh
set -euo pipefail

SCRIPT_DIR="${${(%):-%N}:A:h}"
ROOT="${SCRIPT_DIR:h:h}"
source "$ROOT/06_环境与工具/本机脚本/加载本机环境.sh" >/dev/null

typeset -a required=(python3 clang make java javac flex bison dot jar)

print_section() {
  printf "\n== %s ==\n" "$1"
}

require_command() {
  local command_name="$1"
  if ! command -v "$command_name" >/dev/null 2>&1; then
    printf "缺失：%s\n" "$command_name" >&2
    return 1
  fi
  printf "通过：%-8s %s\n" "$command_name" "$(command -v "$command_name")"
}

print_section "命令"
for command_name in "${required[@]}"; do
  require_command "$command_name"
done

print_section "关键版本"
python3 --version
flex --version
bison --version | sed -n '1p'
dot -V
java --version 2>&1 | sed -n '1p'

if [[ "$(command -v bison)" == "/usr/bin/bison" ]]; then
  printf "错误：当前仍在使用 macOS 系统 Bison 2.3，请先加载本机环境脚本。\n" >&2
  exit 1
fi

JFLAP_JAR="$SCRIPT_DIR/工具/JFLAP-7.1.jar"
print_section "JFLAP"
if [[ ! -f "$JFLAP_JAR" ]]; then
  printf "缺失：%s\n" "$JFLAP_JAR" >&2
  exit 1
fi
jar tf "$JFLAP_JAR" >/dev/null
printf "通过：JAR 结构可读取，大小 %s 字节\n" "$(stat -f %z "$JFLAP_JAR")"

work="$(mktemp -d)"
cleanup() {
  find "$work" -depth -delete
}
trap cleanup EXIT

print_section "Flex + Bison 实际运行"
cp \
  "$ROOT/06_环境与工具/Linux虚拟机实验环境/示例/Flex与Bison/计算器.l" \
  "$ROOT/06_环境与工具/Linux虚拟机实验环境/示例/Flex与Bison/计算器.y" \
  "$work/"
(
  cd "$work"
  bison -Wall -d "计算器.y"
  flex "计算器.l"
  clang -Wno-unused-function "计算器.tab.c" "lex.yy.c" -o calc
  result="$(printf '1+2*3\n' | ./calc)"
  [[ "$result" == "7" ]]
)
printf "通过：1+2*3 = 7\n"

print_section "Graphviz 实际运行"
printf 'digraph G { source -> token -> syntax_tree; }\n' > "$work/pipeline.dot"
dot -Tsvg "$work/pipeline.dot" -o "$work/pipeline.svg"
[[ -s "$work/pipeline.svg" ]]
printf "通过：成功生成 SVG\n"

print_section "教材校验器"
python_bin="$ROOT/.venv/bin/python"
if [[ ! -x "$python_bin" ]]; then
  python_bin="$(command -v python3)"
fi
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/03_LL1分析/LL1集合校验器.py" \
  --示例 2020A卷 >/dev/null
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/04_符号表/符号表偏移练习.py" \
  >/dev/null
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/05_四元式优化/四元式优化跟踪器.py" \
  >/dev/null
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/06_运行时栈/活动记录演示器.py" \
  --示例 递归50 >/dev/null
printf "通过：LL(1)、符号表、四元式和活动记录工具均可运行\n"

print_section "结论"
printf "教材题目专用环境检查通过。\n"
