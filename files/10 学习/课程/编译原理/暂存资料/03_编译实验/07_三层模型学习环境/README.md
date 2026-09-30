# 三层模型学习环境

这是编译原理课程的低摩擦入口，按“先跑一个完整对象，再把 PPT 理论放回对象”的顺序组织。它不替换老师的 PPT，也不要求现在同时开完整的 Nand2Tetris 或 Crafting Interpreters 课程。

## 现在就开始

在课程目录根部运行：

```zsh
cd /Users/liucg/Downloads/编译原理
./开始编译器学习.sh
```

这个命令会执行 `examples/factorial.tiny`，输入 `5`，并依次打印 Token、AST、符号表、三地址 IR、TM-Lite 代码和程序输出 `120`。也可以直接运行测试：

```zsh
cd /Users/liucg/Downloads/编译原理
make tiny-test
```

如果要手动运行某个源程序：

```zsh
cd /Users/liucg/Downloads/编译原理/暂存资料
.venv/bin/python \
  '03_编译实验/07_三层模型学习环境/tiny/cli.py' \
  '03_编译实验/07_三层模型学习环境/examples/precedence.tiny' \
  --dump tokens ast symbols ir tm --run
```

## 三层怎样对应

| 层 | 本地入口 | 用途 |
|---|---|---|
| TINY 主模型 | `tiny/cli.py`、`examples/` | 亲眼跟踪 source → token → AST → 语义/符号表 → IR → TM-Lite → 执行 |
| Jack / Lox 对照 | `compare/Jack-Lox对照卡.md` | 把 Token、AST、作用域、VM 等词换成另一套熟悉例子，暂不增加第二套安装负担 |
| 老师 PPT 主线 | `../../../编译原理 PPT/` 和 `../00_教材同步实验/` | 考试理论、FIRST/FOLLOW、LL(1)、LR、符号表、四元式和运行时栈 |

TINY 代码采用 Louden 风格的教学语法：`if/then/else/end`、`repeat/until`、`read`、`write`、`:=`，表达式支持 `+ - * / < =` 和括号。实现是 Python 标准库版本，TM-Lite 用符号内存和寄存器，便于逐条阅读；课程设计目录中的 C++ TM 源码仍作为后续真实 TM 对照，不在第一步强制编译。

## 每次学习的最小循环

1. **预测**：先看一个源程序，写下你预计的 Token、AST 根节点或下一条 IR。
2. **运行**：用 `--dump` 只打开当前 PPT 对应的阶段。
3. **对照**：找第一个不一致的位置，先改自己的推导。
4. **变式**：只改一个因素，例如把 `2 + 3 * 4` 改成 `(2 + 3) * 4`，或把 `<` 改成 `=`。
5. **记录**：保留一个正常例子、一个错误例子和一句自己的解释。

错误样例位于 `errors/`：

```zsh
cd /Users/liucg/Downloads/编译原理/暂存资料
.venv/bin/python '03_编译实验/07_三层模型学习环境/tiny/cli.py' \
  '03_编译实验/07_三层模型学习环境/errors/undefined.tiny'
```

它应报告 `semantic error`；`syntax.tiny` 和 `lexical.tiny` 分别用于比较语法阶段与词法阶段的错误边界。

## 和已有课程实验的关系

- 先用本目录的 TINY 管线建立“每阶段输入/输出”的实体模型。
- 做 FIRST/FOLLOW、LL(1)、SLR/LR 等题时，回到 `03_编译实验/00_教材同步实验/` 手算后再运行校验器。
- 学到四元式优化、运行时栈和目标代码时，把 TINY 的 IR/TM 输出与 `00_教材同步实验/05_四元式优化`、`06_运行时栈` 以及 `05_吉林大学-编译原理课程设计/05_TM虚拟机源码` 对照。
- 现有“热身-微型语言”解释器仍保留，它是表达式语言的更小入口；本目录补上了控制流、语义检查、IR 和目标执行，承担 TINY 主模型角色。

## 当前边界

这是学习用的 TM-Lite，不声称是老师课设的完整 SNL 编译器，也不替代真实的 TM C++ API。Jack/Lox 对照卡是概念索引，不会偷偷下载外部仓库或引入网络依赖。等你能预测并解释本目录的每个阶段后，再按课程需要桥接 C++ TM、JFLAP、Flex/Bison 或完整 SNL。
