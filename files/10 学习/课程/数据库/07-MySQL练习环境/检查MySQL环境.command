#!/bin/zsh
# 只读检查：MySQL 服务、练习账号、三个练习库是否正常。不修改任何数据。
export PATH="/opt/homebrew/opt/mysql@8.4/bin:$PATH"

print "== MySQL 程序 =="
mysql --version 2>/dev/null || print "未找到 mysql 客户端"

print ""
print "== Homebrew 服务 =="
brew services info mysql@8.4 2>/dev/null | head -6

print ""
print "== 用 SQLTools 相同的方式连接（TCP 127.0.0.1:3306）=="
mysql --defaults-file="$HOME/.my.cnf" --protocol=TCP -h 127.0.0.1 -P 3306 -e \
    "SELECT CURRENT_USER() AS 账号, VERSION() AS 版本, DATABASE() AS 默认库;"

print ""
print "== 三个练习库的表数量 =="
mysql --defaults-file="$HOME/.my.cnf" --protocol=TCP -h 127.0.0.1 -P 3306 -e \
    "SELECT table_schema AS 数据库, COUNT(*) AS 表数量
     FROM information_schema.tables
     WHERE table_schema IN ('db_lab','university','Chinook')
     GROUP BY table_schema
     ORDER BY 表数量 DESC;"

print ""
print "检查结束。如果上面能看到账号、版本和三个库，VSCode 里的连接就可以用。"
