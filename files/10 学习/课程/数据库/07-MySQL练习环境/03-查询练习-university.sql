-- 03 查询练习：university（《数据库系统概念》教材示例库）
--
-- 表：student、course、instructor、department、takes、teaches、section、
--     advisor、prereq、classroom、time_slot
-- 课本上的例题几乎都能原样拿到这里验证。先用 USE university; 切库。

USE university;

-- 题目 1：全部学生
SELECT * FROM student;

-- 题目 2：计算机系（Comp. Sci.）的学生，按总学分排序
SELECT ID, name, dept_name, tot_cred
FROM student
WHERE dept_name = 'Comp. Sci.'
ORDER BY tot_cred DESC;

-- 题目 3：2009 年秋季（Fall 2009）开课的课程号、课名、楼栋、教室
SELECT c.course_id, c.title, s.sec_id, s.building, s.room_number
FROM section AS s
JOIN course AS c ON c.course_id = s.course_id
WHERE s.year = 2009 AND s.semester = 'Fall';

-- 题目 4：每个系的教师人数和平均工资
SELECT dept_name AS 系, COUNT(*) AS 教师数, ROUND(AVG(salary), 2) AS 平均工资
FROM instructor
GROUP BY dept_name
ORDER BY 平均工资 DESC;

-- 题目 5：工资高于全校平均工资的教师
SELECT name, dept_name, salary
FROM instructor
WHERE salary > (SELECT AVG(salary) FROM instructor)
ORDER BY salary DESC;

-- 题目 6：每个学生选了几门课（LEFT JOIN，没选课的显示 0）
SELECT s.ID, s.name, COUNT(t.course_id) AS 选课数
FROM student AS s
LEFT JOIN takes AS t ON t.ID = s.ID
GROUP BY s.ID, s.name
ORDER BY 选课数 DESC, s.ID;

-- 题目 7：选了 CS-101 这门课的学生（EXISTS 写法）
SELECT s.ID, s.name
FROM student AS s
WHERE EXISTS (
    SELECT 1
    FROM takes AS t
    WHERE t.ID = s.ID AND t.course_id = 'CS-101'
)
ORDER BY s.ID;

-- 题目 8：所有不及格（F）的选课记录
SELECT s.ID, s.name, t.course_id, t.semester, t.year, t.grade
FROM takes AS t
JOIN student AS s ON s.ID = t.ID
WHERE t.grade = 'F';

-- 题目 9：课程和它的先修课（prereq 自连接 course）
SELECT c.course_id AS 课程号, c.title AS 课程,
       p.course_id AS 先修课号, p.title AS 先修课
FROM prereq AS r
JOIN course AS c ON c.course_id = r.course_id
JOIN course AS p ON p.course_id = r.prereq_id
ORDER BY c.course_id, p.course_id;

-- 题目 10：每个系的学生人数和平均已修学分
SELECT dept_name AS 系, COUNT(*) AS 学生数, ROUND(AVG(tot_cred), 1) AS 平均已修学分
FROM student
GROUP BY dept_name
ORDER BY 平均已修学分 DESC;
