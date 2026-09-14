-- 手动练习：三级模式与数据独立性
-- 使用方式：
--   cd /Users/liucg/Downloads/编译原理
--   python3 04_数据库练习/01_三级模式与数据独立性/运行实验.py
--   sqlite3 04_数据库练习/01_三级模式与数据独立性/大学示例.db
--   .read 04_数据库练习/01_三级模式与数据独立性/手动练习.sql

.headers on
.mode column

-- 1. 看整体逻辑结构：这对应“模式 / conceptual schema”
SELECT type, name
FROM sqlite_master
WHERE type IN ('table', 'view', 'index')
  AND name NOT LIKE 'sqlite_%'
ORDER BY type, name;

-- 2. 看学生外模式：学生只关心自己的课程和成绩
SELECT *
FROM v_student_transcript
WHERE student_id = 1;

-- 3. 看教师外模式：教师只关心自己课程下的学生成绩
SELECT *
FROM v_teacher_gradebook
WHERE teacher = 'Dr. Chen';

-- 4. 看财务外模式：财务只关心缴费状态，看不到成绩
SELECT *
FROM v_finance_billing;

-- 5. 故意查询一个不存在于财务外模式的字段。应该报错：no such column: grade
-- 这说明外模式限制了“用户能看见的列”。
-- 如果要观察错误，把下面两行取消注释：
-- SELECT grade
-- FROM v_finance_billing;

-- 6. 清掉索引，观察没有索引时的查询计划
DROP INDEX IF EXISTS idx_courses_teacher;
DROP INDEX IF EXISTS idx_enrollments_course;

EXPLAIN QUERY PLAN
SELECT *
FROM v_teacher_gradebook
WHERE teacher = 'Dr. Chen';

-- 7. 增加索引：这对应“内模式 / internal schema”的改变
CREATE INDEX idx_courses_teacher ON courses(teacher);
CREATE INDEX idx_enrollments_course ON enrollments(course_id);

-- 8. 再观察查询计划。结果语义不变，但访问路径变了
EXPLAIN QUERY PLAN
SELECT *
FROM v_teacher_gradebook
WHERE teacher = 'Dr. Chen';

-- 9. 验证应用层 SQL 不需要变，结果仍然能查
SELECT *
FROM v_teacher_gradebook
WHERE teacher = 'Dr. Chen';

-- 10. 概念模式扩展：增加 major 字段。旧外模式仍然可以查
ALTER TABLE students ADD COLUMN major TEXT;
UPDATE students SET major = 'Computer Science' WHERE student_id = 1;

SELECT student_id, name, major
FROM students
WHERE student_id = 1;

SELECT *
FROM v_student_transcript
WHERE student_id = 1;
