#!/bin/zsh

export PATH="/opt/homebrew/opt/postgresql@18/bin:/opt/homebrew/bin:$PATH"
export PGSERVICEFILE="$HOME/.pg_service.conf"

print "PostgreSQL 程序：$(postgres --version 2>/dev/null || print '未找到')"
print "psql 客户端：$(psql --version 2>/dev/null || print '未找到')"
print "pgcli：$(pgcli --version 2>/dev/null || print '未找到')"
print ""
pg_isready -h 127.0.0.1 -p 5432
print ""
psql "service=practice" -P pager=off -c \
  "SELECT current_database() AS 数据库, current_user AS 用户, current_setting('server_version') AS 版本;"
psql "service=practice" -P pager=off -c \
  "SELECT count(*) AS 示例学生数 FROM university.student;"
