-- 01 连接与浏览：确认连上了，看看有哪些库、表和字段
--
-- 运行方式（先完成连接）：
--   把光标放到某条语句里，按 Cmd+Enter   → 只运行光标所在的那一条
--   选中一段 SQL 再按 Cmd+Enter          → 运行选中部分
--   按 Shift+Cmd+Enter                    → 运行整个文件
--
-- 注意：\G、\dt、\s、exit 这类是 mysql 命令行专用写法，VSCode 里会报错；
--       每条语句以分号结尾，一次 Cmd+Enter 只运行一条语句。

-- 1. 这个练习账号能访问哪些数据库（应该能看到 db_lab、university、Chinook）
SHOW DATABASES;

-- 2. 当前默认数据库和登录账号
SELECT DATABASE() AS 当前数据库, USER() AS 当前账号;

-- 3. db_lab 里有哪些表
SHOW TABLES;

-- 4. 看表结构：三种写法都行
DESCRIBE student;
SHOW COLUMNS FROM course;
SHOW CREATE TABLE enrollment;

-- 5. 看看表里的数据
SELECT * FROM student;
SELECT * FROM course;
SELECT * FROM enrollment;
SELECT * FROM orders ORDER BY ordered_at;

-- 6. 切换到《数据库系统概念》的示例库
USE university;
SELECT DATABASE() AS 当前数据库;
SHOW TABLES;
SELECT * FROM student;

-- 7. 再切回自己的练习库（之后的语句默认在 db_lab 里执行）
USE db_lab;
