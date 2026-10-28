#!/bin/zsh
# 双击后在 VSCode 中打开 MySQL 练习工作区。
DIR="$(cd "$(dirname "$0")" && pwd)"
open "$DIR/MySQL练习.code-workspace"
