#!/bin/zsh
# 把本机练习账号的 MySQL 密码复制到剪贴板（不显示、不打印），
# 方便粘贴到 SQLTools 连接时弹出的密码框里。
# 密码来源：~/.my.cnf 的 password= 行，和终端里 mysql 命令用的是同一个。

PW=$(awk -F= '/^password=/{sub(/\r$/, "", $2); print $2; exit}' "$HOME/.my.cnf")

if [ -z "$PW" ]; then
    osascript -e 'display dialog "没有在 ~/.my.cnf 里找到 password 行。" buttons {"好"} default button "好" with icon stop'
    exit 1
fi

printf '%s' "$PW" | pbcopy
osascript -e 'display notification "已复制到剪贴板，去 VSCode 的密码弹窗粘贴即可。" with title "MySQL 练习密码"'
