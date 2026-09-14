#!/bin/zsh
set -euo pipefail

practice_dir="${0:A:h}"
evaluator_dir="$practice_dir/raeval-university"

cd "$evaluator_dir"

if ! command -v java >/dev/null 2>&1; then
  print -u2 "没有找到 Java。请先安装 JDK，再重新双击本文件。"
  read -r "?按回车关闭窗口……"
  exit 1
fi

printf '%s' 'source "loadAll.txt"' | /usr/bin/pbcopy

print "关系代数解释器即将启动。"
print '载入11张关系的命令已复制：source "loadAll.txt"'
print "进入解释器后按 Command+V 粘贴，再按 Control+Enter 执行。"
print ""

java -jar raevalPlus.jar
