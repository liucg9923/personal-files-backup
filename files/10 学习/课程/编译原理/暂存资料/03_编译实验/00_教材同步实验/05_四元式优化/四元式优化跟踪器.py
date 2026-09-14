#!/usr/bin/env python3
"""跟踪基本块中的常量优化、公共子表达式，并标出循环不变式候选。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Quad:
    op: str
    arg1: str
    arg2: str
    result: str

    def __str__(self) -> str:
        return f"({self.op}, {self.arg1}, {self.arg2}, {self.result})"


@dataclass(frozen=True)
class Optimization:
    kind: str
    detail: str


ARITHMETIC = {"+", "-", "*", "/"}
COMMUTATIVE = {"+", "*"}


def is_integer(value: str) -> bool:
    try:
        int(value)
    except ValueError:
        return False
    return True


def is_temporary(name: str) -> bool:
    return name.startswith("t") and name[1:].isdigit()


def calculate(op: str, left: int, right: int) -> int:
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "/":
        if right == 0:
            raise ZeroDivisionError("常量折叠遇到除数 0")
        return int(left / right)
    raise ValueError(f"不支持的运算符 {op!r}")


def optimize_basic_block(
    quads: Sequence[Quad],
) -> tuple[list[Quad], list[Optimization]]:
    """保守优化一个无跳转基本块。

    临时变量会被传播；普通变量的赋值保留，以维持块的可观察结果。
    """

    constants: dict[str, int] = {}
    aliases: dict[str, str] = {}
    available_expressions: dict[tuple[str, str, str], str] = {}
    optimized: list[Quad] = []
    changes: list[Optimization] = []

    def resolve(operand: str) -> str:
        seen: set[str] = set()
        while operand in aliases and operand not in seen:
            seen.add(operand)
            operand = aliases[operand]
        if operand in constants:
            return str(constants[operand])
        return operand

    def forget_target(target: str) -> None:
        constants.pop(target, None)
        aliases.pop(target, None)
        for name, alias in list(aliases.items()):
            if alias == target:
                aliases.pop(name, None)
        for key, representative in list(available_expressions.items()):
            if target in key[1:] or representative == target:
                available_expressions.pop(key, None)

    for quad in quads:
        if quad.op == ":=":
            source = resolve(quad.arg1)
            forget_target(quad.result)
            if is_integer(source):
                constants[quad.result] = int(source)
            elif source != quad.result:
                aliases[quad.result] = source
            if is_temporary(quad.result):
                changes.append(
                    Optimization(
                        "复制传播",
                        f"{quad.result} 直接记为 {source}，删除临时赋值",
                    )
                )
            else:
                optimized.append(Quad(":=", source, "_", quad.result))
                if source != quad.arg1:
                    changes.append(
                        Optimization(
                            "常量或复制传播",
                            f"{quad} → (:=, {source}, _, {quad.result})",
                        )
                    )
            continue

        if quad.op not in ARITHMETIC:
            raise ValueError(
                f"{quad.op!r} 不是基本块跟踪器支持的算术或赋值操作"
            )

        left = resolve(quad.arg1)
        right = resolve(quad.arg2)
        forget_target(quad.result)

        if is_integer(left) and is_integer(right):
            value = calculate(quad.op, int(left), int(right))
            constants[quad.result] = value
            changes.append(
                Optimization("常量折叠", f"{quad} → {quad.result} = {value}")
            )
            if not is_temporary(quad.result):
                optimized.append(Quad(":=", str(value), "_", quad.result))
            continue

        key_left, key_right = left, right
        if quad.op in COMMUTATIVE and key_right < key_left:
            key_left, key_right = key_right, key_left
        key = (quad.op, key_left, key_right)
        representative = available_expressions.get(key)
        if representative is not None:
            representative = resolve(representative)
            aliases[quad.result] = representative
            changes.append(
                Optimization(
                    "公共子表达式",
                    f"{quad} 与已有表达式等价，{quad.result} 复用 {representative}",
                )
            )
            continue

        available_expressions[key] = quad.result
        optimized.append(Quad(quad.op, left, right, quad.result))

    return optimized, changes


def invariant_candidates(loop_quads: Sequence[Quad]) -> list[int]:
    """返回循环不变式候选的下标，不自动外提。

    这里只做数据依赖初筛；控制流、别名和副作用安全性必须人工判断。
    """

    assigned = {
        quad.result
        for quad in loop_quads
        if quad.result not in {"_", ""} and quad.op in ARITHMETIC | {":="}
    }
    invariant_results: set[str] = set()
    candidates: list[int] = []

    changed = True
    while changed:
        changed = False
        for index, quad in enumerate(loop_quads):
            if index in candidates or quad.op not in ARITHMETIC:
                continue
            operands_are_invariant = all(
                is_integer(operand)
                or operand not in assigned
                or operand in invariant_results
                for operand in (quad.arg1, quad.arg2)
            )
            if operands_are_invariant:
                candidates.append(index)
                invariant_results.add(quad.result)
                changed = True
    return sorted(candidates)


def execute_basic_block(
    quads: Iterable[Quad], initial_values: dict[str, int] | None = None
) -> dict[str, int]:
    values = dict(initial_values or {})

    def value(operand: str) -> int:
        return int(operand) if is_integer(operand) else values[operand]

    for quad in quads:
        if quad.op == ":=":
            values[quad.result] = value(quad.arg1)
        elif quad.op in ARITHMETIC:
            values[quad.result] = calculate(
                quad.op, value(quad.arg1), value(quad.arg2)
            )
        else:
            raise ValueError(f"无法执行 {quad.op!r}")
    return values


def example_block() -> list[Quad]:
    return [
        Quad(":=", "0", "_", "a"),
        Quad("+", "a", "1", "t1"),
        Quad("*", "t1", "5", "t2"),
        Quad(":=", "t2", "_", "j"),
        Quad("*", "x", "y", "t9"),
        Quad("*", "x", "y", "t10"),
        Quad("/", "t10", "5", "t11"),
        Quad("+", "t9", "t11", "t12"),
        Quad(":=", "t12", "_", "k"),
    ]


def example_loop() -> list[Quad]:
    return [
        Quad("-", "i", "1", "t1"),
        Quad("*", "t1", "100", "t2"),
        Quad("+", "j", "1", "t3"),
        Quad(":=", "t3", "_", "j"),
        Quad("*", "x", "y", "t4"),
        Quad("+", "t4", "n", "t5"),
    ]


def print_quads(title: str, quads: Sequence[Quad]) -> None:
    print(title)
    for index, quad in enumerate(quads, start=1):
        print(f"  {index:>2}. {quad}")


def main() -> int:
    original = example_block()
    optimized, changes = optimize_basic_block(original)
    print_quads("基本块优化前", original)
    print()
    print_quads("基本块优化后", optimized)
    print("\n变化记录")
    for change in changes:
        print(f"  [{change.kind}] {change.detail}")

    initial = {"x": 20, "y": 3}
    before = execute_basic_block(original, initial)
    after = execute_basic_block(optimized, initial)
    print("\n等价性抽查（x=20, y=3）")
    for name in ("a", "j", "k"):
        print(f"  {name}: 优化前 {before[name]}，优化后 {after[name]}")
        if before[name] != after[name]:
            raise AssertionError(f"{name} 的优化前后结果不一致")

    loop = example_loop()
    candidates = invariant_candidates(loop)
    print("\n循环不变式候选")
    for index in candidates:
        print(f"  第 {index + 1} 条 {loop[index]}")
    print("  候选仍需检查控制流、数组别名和副作用，不能直接机械外提。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
