-- 02 查询练习：db_lab 的四张小表
--
-- 表结构：
--   student(student_id, name, major)
--   course(course_id, title, credits)
--   enrollment(student_id, course_id, score)   -- 选课成绩，score 可能为 NULL
--   orders(order_id, customer_name, city, amount, ordered_at)
--
-- 每题先自己写，写不出来再看下面的参考 SQL；把光标放进语句按 Cmd+Enter 运行。

-- 题目 1：列出所有计算机专业（CS）的学生
SELECT student_id, name, major
FROM student
WHERE major = 'CS';

-- 题目 2：列出所有课程，按学分从高到低，学分相同的按课程号排序
SELECT course_id, title, credits
FROM course
ORDER BY credits DESC, course_id;

-- 题目 3：查成绩表，显示学生姓名、课程名、分数（三表连接）
SELECT s.name AS 学生, c.title AS 课程, e.score AS 分数
FROM enrollment AS e
JOIN student AS s ON s.student_id = e.student_id
JOIN course AS c ON c.course_id = e.course_id
ORDER BY e.score DESC;

-- 题目 4：每门课的平均分、最高分、选课人数
SELECT c.title AS 课程,
       ROUND(AVG(e.score), 2) AS 平均分,
       MAX(e.score) AS 最高分,
       COUNT(*) AS 选课人数
FROM course AS c
JOIN enrollment AS e ON e.course_id = c.course_id
GROUP BY c.course_id, c.title
ORDER BY 平均分 DESC;

-- 题目 5：平均分高于 80 的课程（HAVING 过滤分组之后的结果）
SELECT c.title AS 课程, ROUND(AVG(e.score), 2) AS 平均分
FROM course AS c
JOIN enrollment AS e ON e.course_id = c.course_id
GROUP BY c.course_id, c.title
HAVING AVG(e.score) > 80;

-- 题目 6：分数高于全体平均分的学生（子查询）
SELECT s.name AS 学生, c.title AS 课程, e.score AS 分数
FROM enrollment AS e
JOIN student AS s ON s.student_id = e.student_id
JOIN course AS c ON c.course_id = e.course_id
WHERE e.score > (SELECT AVG(score) FROM enrollment)
ORDER BY e.score DESC;

-- 题目 7：每个学生修了几门课、总共多少学分
SELECT s.name AS 学生,
       COUNT(*) AS 课程数,
       SUM(c.credits) AS 总学分
FROM student AS s
JOIN enrollment AS e ON e.student_id = s.student_id
JOIN course AS c ON c.course_id = e.course_id
GROUP BY s.student_id, s.name
ORDER BY 总学分 DESC;

-- 题目 8：没选任何课的学生（LEFT JOIN 后找 NULL；现在数据里大家都有课，结果为空）
SELECT s.student_id, s.name
FROM student AS s
LEFT JOIN enrollment AS e ON e.student_id = s.student_id
WHERE e.student_id IS NULL;

-- 题目 9：把分数翻译成等级（CASE 表达式）
SELECT s.name AS 学生, e.score AS 分数,
       CASE
           WHEN e.score >= 90 THEN '优秀'
           WHEN e.score >= 80 THEN '良好'
           WHEN e.score >= 60 THEN '及格'
           ELSE '不及格'
       END AS 等级
FROM enrollment AS e
JOIN student AS s ON s.student_id = e.student_id
ORDER BY e.score DESC;

-- 题目 10：订单表按城市汇总：订单数、总金额、客单价
SELECT city AS 城市,
       COUNT(*) AS 订单数,
       SUM(amount) AS 总金额,
       ROUND(AVG(amount), 2) AS 客单价
FROM orders
GROUP BY city
ORDER BY 总金额 DESC;

-- 题目 11：只取金额最大的两笔订单（LIMIT）
SELECT order_id, customer_name, amount
FROM orders
ORDER BY amount DESC
LIMIT 2;
