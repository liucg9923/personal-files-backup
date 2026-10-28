-- 05 建表与修改练习：在 db_lab 里用 lab_ 开头的表练 DDL / DML / 事务
--
-- 安全说明：只碰本文件创建的 lab_student 表，不动 student、course、
--           enrollment、orders 这四张已有的表。
-- 整个文件可以重复运行：开头会先删掉 lab_student 再重建。
-- 建议逐条 Cmd+Enter 执行，每做完一段就 SELECT 看一下结果。

USE db_lab;

-- 1. 建表
DROP TABLE IF EXISTS lab_student;
CREATE TABLE lab_student (
    id          INT PRIMARY KEY,
    name        VARCHAR(40) NOT NULL,
    major       VARCHAR(40) DEFAULT '未定',
    credits     INT NOT NULL DEFAULT 0 CHECK (credits >= 0),
    enrolled_at DATE
);

-- 2. 改表：加一列、加一个索引
ALTER TABLE lab_student ADD COLUMN email VARCHAR(80) UNIQUE;
CREATE INDEX idx_lab_student_major ON lab_student (major);

-- 3. 插入数据
INSERT INTO lab_student (id, name, major, credits, enrolled_at, email) VALUES
    (1, '张三', 'CS',     12, '2026-09-01', 'zhangsan@example.com'),
    (2, '李四', 'Math',    8, '2026-09-01', NULL),
    (3, '王五', 'CS',     15, '2026-09-01', 'wangwu@example.com'),
    (4, '赵六', 'Physics', 0, '2026-09-02', NULL);

-- 4. 更新和删除
UPDATE lab_student SET credits = credits + 3 WHERE major = 'CS';
DELETE FROM lab_student WHERE name = '李四';
SELECT * FROM lab_student;

-- 5. 事务：改一次 → 设保存点 → 再改一次 → 回滚到保存点 → 提交
--    （只用 DML 演示；MySQL 里 DDL 语句会隐式提交）
START TRANSACTION;
UPDATE lab_student SET credits = credits + 1 WHERE id = 1;
SAVEPOINT s1;
UPDATE lab_student SET credits = credits + 100 WHERE id = 3;
ROLLBACK TO SAVEPOINT s1;
COMMIT;
SELECT * FROM lab_student;

-- 6. 改列定义、删索引
ALTER TABLE lab_student MODIFY COLUMN major VARCHAR(40) NOT NULL DEFAULT '未定';
ALTER TABLE lab_student DROP INDEX idx_lab_student_major;

-- 7. 想清空重来时，取消下面一行的注释再运行
-- DROP TABLE IF EXISTS lab_student;
