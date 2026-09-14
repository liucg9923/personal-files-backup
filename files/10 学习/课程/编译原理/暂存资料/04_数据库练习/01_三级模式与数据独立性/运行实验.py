from __future__ import annotations

import sqlite3
from pathlib import Path
from textwrap import dedent


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "大学示例.db"


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS v_student_transcript;
DROP VIEW IF EXISTS v_teacher_gradebook;
DROP VIEW IF EXISTS v_finance_billing;
DROP TABLE IF EXISTS enrollments;
DROP TABLE IF EXISTS courses;
DROP TABLE IF EXISTS students;

CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    tuition_status TEXT NOT NULL CHECK (tuition_status IN ('paid', 'unpaid'))
);

CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    teacher TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    grade INTEGER CHECK (grade BETWEEN 0 AND 100),
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);

INSERT INTO students(student_id, name, email, tuition_status) VALUES
    (1, 'Alice', 'alice@example.edu', 'paid'),
    (2, 'Bob', 'bob@example.edu', 'unpaid'),
    (3, 'Carol', 'carol@example.edu', 'paid');

INSERT INTO courses(course_id, code, title, teacher) VALUES
    (10, 'DB101', 'Database Systems', 'Dr. Chen'),
    (20, 'CS143', 'Compilers', 'Dr. Wang'),
    (30, 'OS201', 'Operating Systems', 'Dr. Chen');

INSERT INTO enrollments(student_id, course_id, grade) VALUES
    (1, 10, 95),
    (1, 20, 88),
    (2, 10, 76),
    (2, 30, 81),
    (3, 10, 91),
    (3, 20, 93);

CREATE VIEW v_student_transcript AS
SELECT
    s.student_id,
    s.name AS student_name,
    c.code AS course_code,
    c.title AS course_title,
    e.grade
FROM students AS s
JOIN enrollments AS e ON e.student_id = s.student_id
JOIN courses AS c ON c.course_id = e.course_id;

CREATE VIEW v_teacher_gradebook AS
SELECT
    c.teacher,
    c.code AS course_code,
    s.student_id,
    s.name AS student_name,
    e.grade
FROM courses AS c
JOIN enrollments AS e ON e.course_id = c.course_id
JOIN students AS s ON s.student_id = e.student_id;

CREATE VIEW v_finance_billing AS
SELECT
    student_id,
    name AS student_name,
    tuition_status
FROM students;
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def print_section(title: str) -> None:
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}")


def print_rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> None:
    print(f"SQL> {sql}")
    rows = conn.execute(sql, params).fetchall()
    if not rows:
        print("(no rows)")
        return

    headers = rows[0].keys()
    widths = {
        h: max(len(h), *(len(str(row[h])) for row in rows))
        for h in headers
    }
    print(" | ".join(h.ljust(widths[h]) for h in headers))
    print("-+-".join("-" * widths[h] for h in headers))
    for row in rows:
        print(" | ".join(str(row[h]).ljust(widths[h]) for h in headers))


def explain(conn: sqlite3.Connection, sql: str) -> None:
    print(f"EXPLAIN QUERY PLAN> {sql}")
    for row in conn.execute(f"EXPLAIN QUERY PLAN {sql}"):
        print(f"- {row['detail']}")


def main() -> int:
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = connect()
    conn.executescript(SCHEMA_SQL)

    print_section("0. 本实验创建了一所大学的最小数据库")
    print(f"Database file: {DB_PATH}")

    print_section("1. 模式 / conceptual schema：全局逻辑结构")
    print_rows(
        conn,
        """
        SELECT type, name, sql
        FROM sqlite_master
        WHERE type IN ('table', 'view')
          AND name NOT LIKE 'sqlite_%'
        ORDER BY type, name
        """.strip(),
    )

    print_section("2. 外模式 / external schema：不同用户看到不同视图")
    print_rows(
        conn,
        "SELECT * FROM v_student_transcript WHERE student_id = 1",
    )
    print()
    print_rows(
        conn,
        "SELECT * FROM v_teacher_gradebook WHERE teacher = 'Dr. Chen'",
    )
    print()
    print_rows(conn, "SELECT * FROM v_finance_billing")

    print_section("3. 安全性直觉：财务视图看不到成绩，成绩视图看不到邮箱")
    print(dedent(
        """
        这里的隔离来自视图定义：v_finance_billing 没有 grade，v_student_transcript
        没有 email 和 tuition_status。真实数据库还会配合 GRANT/REVOKE 权限控制。
        SQLite 没有完整多用户权限系统，所以本实验只演示“外模式如何限制可见字段”。
        """
    ).strip())

    query = "SELECT * FROM v_teacher_gradebook WHERE teacher = 'Dr. Chen'"
    print_section("4. 内模式变化前：查询计划")
    explain(conn, query)

    print_section("5. 改变内模式：增加索引")
    conn.executescript(
        """
        CREATE INDEX idx_courses_teacher ON courses(teacher);
        CREATE INDEX idx_enrollments_course ON enrollments(course_id);
        """
    )
    print_rows(
        conn,
        """
        SELECT name, tbl_name, sql
        FROM sqlite_master
        WHERE type = 'index'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """.strip(),
    )

    print_section("6. 内模式变化后：同一条外模式查询不需要修改")
    explain(conn, query)
    print()
    print_rows(conn, query)

    print_section("7. 逻辑数据独立性简化演示：概念模式增加字段，旧外模式仍可用")
    conn.execute("ALTER TABLE students ADD COLUMN phone TEXT")
    conn.execute("UPDATE students SET phone = '555-0101' WHERE student_id = 1")
    print_rows(conn, "SELECT student_id, name, phone FROM students WHERE student_id = 1")
    print()
    print_rows(conn, "SELECT * FROM v_student_transcript WHERE student_id = 1")

    print_section("8. 你现在应该能说出的结论")
    print(dedent(
        """
        - 外模式：v_student_transcript / v_teacher_gradebook / v_finance_billing。
        - 模式：students / courses / enrollments 及其主键、外键、约束。
        - 内模式：idx_courses_teacher / idx_enrollments_course 这样的访问路径。
        - 物理数据独立性：增加索引后，应用查询 SQL 不变，结果不变。
        - 逻辑数据独立性：students 增加 phone 后，旧视图仍能按原接口工作。
        """
    ).strip())

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
