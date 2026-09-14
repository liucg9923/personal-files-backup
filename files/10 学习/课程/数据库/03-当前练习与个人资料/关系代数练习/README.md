# 关系代数练习环境

这套环境使用 UNCW 课程页面提供的 `raevalPlus.jar` 和《数据库系统概念》第 2 章的 University 数据库。当前 Mac 已检测到 OpenJDK 17。

## 每次怎么开始

1. 双击 `启动关系代数练习.command`。
2. 启动程序会自动复制载入命令；在解释器的 `>` 后按 `Command+V`。
3. 按 `Control+Enter` 执行（解释器也支持 `Command+Enter`）。
4. 看到 11 张关系后即可练习；输入 `quit` 并执行可以退出。

载入命令是：

```text
source "loadAll.txt"
```

如果想重新查看上一条命令，按 `Control+↑`；查看帮助时输入 `help`，查看某个运算符可输入 `help select`。

## 符号与解释器语法

| 课本写法 | 解释器写法 |
|---|---|
| `σ 条件 (R)` | `select R where 条件` |
| `π A,B (R)` | `project R over A, B` |
| `R ⋈ S` | `R join S` |
| `R × S` | `R times S` |
| `ρ 新名/属性 (R)` | `R rename (旧属性 as 新属性)` |
| `R ∪ S` | `R union S` |
| `R ∩ S` | `R intersection S` |
| `R − S` | `R difference S` |
| `R ÷ S` | `divide R by S` |

三个可直接执行的例子：

```text
select instructor where salary > 65000

project instructor over name, dept_name

project (instructor join teaches) over name, course_id, semester, year
```

## 已载入的关系

```text
department(dept_name, building, budget)
instructor(id, name, dept_name, salary)
student(id, name, dept_name, tot_cred)
advisor(s_id, i_id)
classroom(building, room_no, capacity)
course(course_id, title, dept_name, credits)
prereq(course_id, prereq_id)
section(course_id, sec_id, semester, year, building, room_no, time_slot_id)
takes(id, course_id, sec_id, semester, year, grade)
teaches(id, course_id, sec_id, semester, year)
time_slot(time_slot_id, day, start_hour, start_min, end_hour, end_min)
```

注意：`join` 是自然连接，会使用两边所有同名属性。若同名属性不应该参与连接，要先用 `rename` 改名。

## 文件来源

- 课程说明：<https://people.uncw.edu/narayans/courses/csc455/Relational%20Algebra/Relational%20Algebra%20Interpreter.html>
- 原始压缩包 SHA-256：`c3c3983eb987f7b6cdba822b1b64972d66984daa094ec702341dc2f6a2a76764`
- 完整英文说明：`官方使用说明-raeval.pdf`
