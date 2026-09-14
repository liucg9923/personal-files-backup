#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

echo "[1/5] C/Clang"
clang -Wall -Wextra -Werror "${root}/示例/C语言/环境测试.c" -o "${work}/hello"
[[ "$("${work}/hello")" == "compiler env ok" ]]

echo "[2/5] Flex + Bison"
cp "${root}/示例/Flex与Bison/计算器.l" "${root}/示例/Flex与Bison/计算器.y" "${work}/"
(
  cd "${work}"
  bison -Wall -d 计算器.y
  flex 计算器.l
  gcc -Wall -Wextra 计算器.tab.c lex.yy.c -o calc
  [[ "$(printf '1+2*3\n' | ./calc)" == "7" ]]
)

echo "[3/5] LLVM IR"
llvm-as "${root}/示例/LLVM/返回42.ll" -o "${work}/answer.bc"
set +e
lli "${work}/answer.bc"
llvm_status=$?
set -e
[[ ${llvm_status} -eq 42 ]]
opt -passes=verify -disable-output "${work}/answer.bc"

echo "[4/5] ANTLR4 + Java"
cp "${root}/示例/ANTLR/Expr.g4" "${work}/"
(
  cd "${work}"
  antlr4 Expr.g4
  javac -cp /usr/share/java/antlr4-runtime.jar ./*.java
  printf '1+2*3\n' | /usr/share/antlr4/grun Expr prog -tree | grep -q '(prog'
)

echo "[5/5] SPIM/MIPS"
spim -file "${root}/示例/MIPS/输出测试.s" 2>&1 | grep -q 'compiler env ok'

echo "全部 5 项实验验证通过。"
