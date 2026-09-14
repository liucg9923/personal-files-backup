#!/usr/bin/env zsh
set -euo pipefail

SCRIPT_DIR="${${(%):-%N}:A:h}"
ROOT="${SCRIPT_DIR:h:h}"
python_bin="$ROOT/.venv/bin/python"
if [[ ! -x "$python_bin" ]]; then
  python_bin="$(command -v python3)"
fi

printf "\n== LL(1)：2020 A 卷第三题 ==\n"
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/03_LL1分析/LL1集合校验器.py" \
  --示例 2020A卷

printf "\n== 符号表：2020 A 卷一（4）==\n"
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/04_符号表/符号表偏移练习.py"

printf "\n== 四元式优化 ==\n"
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/05_四元式优化/四元式优化跟踪器.py"

printf "\n== 活动记录：第 50 次递归调用 ==\n"
"$python_bin" \
  "$ROOT/03_编译实验/00_教材同步实验/06_运行时栈/活动记录演示器.py" \
  --示例 递归50
