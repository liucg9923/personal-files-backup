# Jack / Lox 对照卡

这张卡只用于建立直觉。主线仍是本目录的 TINY 和老师 PPT；不要为了“同时学三门课”再开一套复杂工程。

| 编译器阶段 | TINY（本地可运行） | Jack（Nand2Tetris） | Lox（Crafting Interpreters） |
|---|---|---|---|
| 字符 → Token | `lex()`，支持 TINY 关键字与 `{...}` 注释 | Tokenizer | Scanner |
| Token → 结构 | 递归下降 Parser，生成 AST | Parser，先生成 XML 结构 | Parser，生成 AST |
| 语义信息 | definite-assignment + 符号名集合 | class/subroutine/var symbol tables | Resolver 处理作用域与变量绑定 |
| 中间/目标表示 | 三地址四元式 → TM-Lite | VM code | tree-walk interpreter，后续可到 bytecode/VM |
| 课程对应 | 正则/DFA、文法、LL/LR、语义、IR、代码生成 | “真的把一门小语言编译到 VM” | 用最少代码理解 Scanner、Parser、AST、作用域 |

看不懂 PPT 中的一个概念时，先问它在 TINY 管线中改变了哪一种表示：

```text
source → tokens → AST → checked AST information → IR → TM code → output
```

例如：

- `FIRST/FOLLOW` 影响的是 Parser 如何决定下一步产生式；它不改变 Token 的内容。
- 符号表回答“这个名字绑定到什么”；它不负责把 `2 + 3` 算成 5。
- 四元式是 IR 的一种写法；TM-Lite code 是更靠后的目标指令写法。

## 同一个问题的三种写法

先在 TINY 里运行：

```tiny
write 2 + 3 * 4
```

只改变语言外壳，Jack 和 Lox 中可以看到类似的表示变化：

```jack
class Main {
  function void main() {
    do Output.printInt(2 + 3 * 4);
    return;
  }
}
```

```lox
print 2 + 3 * 4;
```

三者都应该先把 `2 + 3 * 4` 识别成带优先级的表达式结构，再交给后续语义/执行阶段；区别在于 Jack 的课程路线会继续生成 VM code，Lox 的入门路线常先由解释器直接执行。学习时只比较“表示怎样变化”，不要求一次安装三套工具。
