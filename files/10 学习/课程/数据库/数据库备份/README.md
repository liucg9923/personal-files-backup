# University 数据库备份与恢复

这里管理《数据库系统概念》第六版 University 示例数据库的恢复基线和练习过程备份。

## 直接使用

在任意终端中：

```bash
mysqlbookbackup     # 保存当前 university 状态
mysqlbookrestore    # 先自动备份当前状态，再恢复书本基线
```

恢复书本基线后，数据库会回到第六版示例数据：11 张表、7 个系、13 门课程、12 位教师、13 位学生等。每次执行 `mysqlbookrestore` 都会先生成一个 `university-checkpoint-时间.sql`，因此误恢复也能从恢复前的状态重新导入。

需要恢复某一份历史状态时：

```bash
./从备份恢复-university.sh ./university-checkpoint-YYYYMMDD-HHMMSS.sql
```

脚本会在恢复历史文件前再次保存当前状态。

## 文件说明

- `university-book-baseline.sql`：经过校验的只读书本基线。
- `university-book-baseline.sha256`：基线校验值；校验失败时恢复脚本会拒绝执行。
- `university-before-book-restore-*.sql`：本次误删现场的安全备份。
- `university-checkpoint-*.sql`：之后每次手动备份或恢复前自动生成的检查点。

`db_lab` 不受这些脚本影响。恢复脚本只重建 `university` 中的 11 张书本示例表。
