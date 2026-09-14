-- 建议先独立完成，再让 Codex 检查结果和思路。

SET search_path TO university, public;

-- 1. 查看所有学生。
SELECT * FROM student ORDER BY id;

-- 2. 找出计算机系学生的学号、姓名和总学分。
-- 在这里写 SQL：


-- 3. 统计每个系的学生人数，包括暂时没有学生的系。
-- 在这里写 SQL：


-- 4. 找出至少选过一门课程的学生姓名和课程名称。
-- 在这里写 SQL：


-- 5. 找出总学分高于全体学生平均值的学生。
-- 在这里写 SQL：


-- 6. 在事务中把 Alice 的总学分增加 4，查询结果，然后回滚。
BEGIN;
UPDATE student SET tot_cred = tot_cred + 4 WHERE name = 'Alice';
SELECT * FROM student WHERE name = 'Alice';
ROLLBACK;

-- 验证回滚后数据未被永久修改。
SELECT * FROM student WHERE name = 'Alice';
