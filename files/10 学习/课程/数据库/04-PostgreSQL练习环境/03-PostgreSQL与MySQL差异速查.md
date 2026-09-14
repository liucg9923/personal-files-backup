# PostgreSQL 与 MySQL 初学差异

| 场景 | PostgreSQL | MySQL |
|---|---|---|
| 自动增长主键 | `GENERATED ... AS IDENTITY` | `AUTO_INCREMENT` |
| 当前时间 | `CURRENT_TIMESTAMP` | `CURRENT_TIMESTAMP` |
| 限制行数 | `LIMIT 10` | `LIMIT 10` |
| 字符串连接 | `a || b` 或 `concat()` | `concat()` |
| 布尔类型 | 原生 `boolean` | 常以 `tinyint(1)` 表示 |
| 冲突时忽略插入 | `ON CONFLICT DO NOTHING` | `INSERT IGNORE` |
| 返回修改后的行 | `INSERT/UPDATE ... RETURNING` | 支持方式不同 |
| 切换模式 | `SET search_path` | 通常切换数据库 |

学习SQL标准概念时，两者大部分基本语法相通；研究事务、MVCC、查询计划、复杂类型和扩展时，再有意识比较差异。
