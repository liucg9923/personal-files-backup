#!/bin/zsh

set -e
export PATH="/opt/homebrew/opt/postgresql@18/bin:/opt/homebrew/bin:$PATH"
DIR="$(cd "$(dirname "$0")" && pwd)"

print '=== 软件版本 ==='
print "DBeaver：$(/Applications/DBeaver.app/Contents/MacOS/dbeaver -version 2>/dev/null)"
print "pgAdmin 4：$(defaults read '/Applications/pgAdmin 4.app/Contents/Info' CFBundleShortVersionString)"
print "pgModeler：$(/Applications/pgModeler.app/Contents/MacOS/pgmodeler-cli --version 2>/dev/null | head -1)"

print '\n=== PostgreSQL ==='
pg_isready -h 127.0.0.1 -p 5432
psql -d university -Atqc "SELECT '数据库=' || current_database() || '，用户=' || current_user;"
psql -d university -Atqc "SELECT '表=' || count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';"
psql -d university -Atqc "SELECT '外键=' || count(*) FROM information_schema.table_constraints WHERE constraint_schema='public' AND constraint_type='FOREIGN KEY';"

print '\n=== 模型文件 ==='
for file in \
  "$DIR/ER关系图与建模/university-可编辑模型.dbm" \
  "$DIR/ER关系图与建模/导出图/university-关系模型.png" \
  "$DIR/ER关系图与建模/导出图/university-关系模型.svg"; do
  [[ -s "$file" ]] && print "正常：${file:t}" || print "缺失：${file:t}"
done

print '\n检查完成。'
read -k 1 '?按任意键关闭...'
