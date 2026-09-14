#!/usr/bin/env python3
"""计算 nullable、First、Follow、Predict、LL(1) 表并演示驱动过程。

本工具用于完成纸笔推导后的核对。产生式右部用字符串元组表示，
空元组代表 ε，# 代表输入结束符。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

EPSILON = "ε"
END = "#"

ProductionMap = Mapping[str, Sequence[tuple[str, ...]]]


@dataclass(frozen=True)
class Production:
    left: str
    right: tuple[str, ...]
    number: int

    def text(self) -> str:
        body = " ".join(self.right) if self.right else EPSILON
        return f"{self.left} → {body}"


@dataclass(frozen=True)
class ParseStep:
    stack: tuple[str, ...]
    remaining_input: tuple[str, ...]
    action: str


class GrammarAnalyzer:
    def __init__(self, start: str, grammar: ProductionMap):
        if start not in grammar:
            raise ValueError(f"开始符号 {start!r} 不在文法中")
        self.start = start
        self.nonterminals = tuple(grammar.keys())
        self.nonterminal_set = set(self.nonterminals)
        self.productions: list[Production] = []
        number = 1
        for left, alternatives in grammar.items():
            if not alternatives:
                raise ValueError(f"非终结符 {left!r} 没有产生式")
            for right in alternatives:
                if EPSILON in right:
                    raise ValueError("请用空元组 () 表示 ε，不要把 ε 当普通符号")
                self.productions.append(Production(left, tuple(right), number))
                number += 1
        self.terminals = self._find_terminals()
        self.first = self._compute_first()
        self.follow = self._compute_follow()

    def _find_terminals(self) -> set[str]:
        result: set[str] = set()
        for production in self.productions:
            for symbol in production.right:
                if symbol not in self.nonterminal_set:
                    result.add(symbol)
        return result

    def nullable(self) -> set[str]:
        return {
            nonterminal
            for nonterminal, symbols in self.first.items()
            if EPSILON in symbols
        }

    def first_of_sequence(self, sequence: Sequence[str]) -> set[str]:
        if not sequence:
            return {EPSILON}
        result: set[str] = set()
        for symbol in sequence:
            if symbol in self.nonterminal_set:
                symbols = self.first[symbol]
                result.update(symbols - {EPSILON})
                if EPSILON not in symbols:
                    break
            else:
                result.add(symbol)
                break
        else:
            result.add(EPSILON)
        return result

    def _first_with_partial(
        self, sequence: Sequence[str], partial: Mapping[str, set[str]]
    ) -> set[str]:
        if not sequence:
            return {EPSILON}
        result: set[str] = set()
        for symbol in sequence:
            if symbol in self.nonterminal_set:
                symbols = partial[symbol]
                result.update(symbols - {EPSILON})
                if EPSILON not in symbols:
                    break
            else:
                result.add(symbol)
                break
        else:
            result.add(EPSILON)
        return result

    def _compute_first(self) -> dict[str, set[str]]:
        first = {nonterminal: set() for nonterminal in self.nonterminals}
        changed = True
        while changed:
            changed = False
            for production in self.productions:
                before = len(first[production.left])
                first[production.left].update(
                    self._first_with_partial(production.right, first)
                )
                changed |= len(first[production.left]) != before
        return first

    def _compute_follow(self) -> dict[str, set[str]]:
        follow = {nonterminal: set() for nonterminal in self.nonterminals}
        follow[self.start].add(END)
        changed = True
        while changed:
            changed = False
            for production in self.productions:
                for index, symbol in enumerate(production.right):
                    if symbol not in self.nonterminal_set:
                        continue
                    beta = production.right[index + 1 :]
                    first_beta = self.first_of_sequence(beta)
                    additions = first_beta - {EPSILON}
                    if not beta or EPSILON in first_beta:
                        additions |= follow[production.left]
                    before = len(follow[symbol])
                    follow[symbol].update(additions)
                    changed |= len(follow[symbol]) != before
        return follow

    def predict(self, production: Production) -> set[str]:
        result = self.first_of_sequence(production.right)
        if EPSILON in result:
            result = (result - {EPSILON}) | self.follow[production.left]
        return result

    def conflicts(self) -> list[tuple[Production, Production, set[str]]]:
        result: list[tuple[Production, Production, set[str]]] = []
        for left in self.nonterminals:
            same_left = [p for p in self.productions if p.left == left]
            for index, first_production in enumerate(same_left):
                for second_production in same_left[index + 1 :]:
                    overlap = self.predict(first_production) & self.predict(
                        second_production
                    )
                    if overlap:
                        result.append(
                            (first_production, second_production, overlap)
                        )
        return result

    def table(self) -> dict[tuple[str, str], list[Production]]:
        table: dict[tuple[str, str], list[Production]] = {}
        for production in self.productions:
            for terminal in self.predict(production):
                table.setdefault((production.left, terminal), []).append(production)
        return table

    def parse(self, tokens: Iterable[str]) -> tuple[bool, list[ParseStep]]:
        input_symbols = list(tokens)
        if END in input_symbols:
            if input_symbols[-1] != END or input_symbols.count(END) != 1:
                raise ValueError("# 只能作为输入串最后一个符号")
        else:
            input_symbols.append(END)
        table = self.table()
        stack = [END, self.start]
        position = 0
        steps: list[ParseStep] = []

        for _ in range(10_000):
            top = stack[-1]
            lookahead = input_symbols[position]
            before_stack = tuple(stack)
            remaining = tuple(input_symbols[position:])

            if top == END and lookahead == END:
                steps.append(ParseStep(before_stack, remaining, "接受"))
                return True, steps
            if top not in self.nonterminal_set:
                if top != lookahead:
                    steps.append(
                        ParseStep(
                            before_stack,
                            remaining,
                            f"错误：栈顶 {top} 与输入 {lookahead} 不匹配",
                        )
                    )
                    return False, steps
                stack.pop()
                position += 1
                steps.append(ParseStep(before_stack, remaining, f"匹配 {top}"))
                continue

            choices = table.get((top, lookahead), [])
            if not choices:
                steps.append(
                    ParseStep(
                        before_stack,
                        remaining,
                        f"错误：分析表 M[{top}, {lookahead}] 为空",
                    )
                )
                return False, steps
            if len(choices) > 1:
                numbers = ", ".join(str(choice.number) for choice in choices)
                steps.append(
                    ParseStep(
                        before_stack,
                        remaining,
                        f"错误：分析表冲突，候选产生式 {numbers}",
                    )
                )
                return False, steps
            production = choices[0]
            stack.pop()
            stack.extend(reversed(production.right))
            steps.append(
                ParseStep(
                    before_stack,
                    remaining,
                    f"用 [{production.number}] {production.text()}",
                )
            )
        raise RuntimeError("分析步骤超过 10000，文法或输入可能导致无限展开")


EXAMPLES: dict[str, tuple[str, dict[str, list[tuple[str, ...]]], str | None]] = {
    "课后题1": (
        "S",
        {
            "S": [("a", "A", "B", "b", "c", "d"), ()],
            "A": [("A", "S", "d"), ()],
            "B": [("S", "A", "h"), ("e", "C"), ()],
            "C": [("S", "f"), ("C", "g"), ()],
        },
        None,
    ),
    "课后题5": (
        "A",
        {
            "A": [("a", "A'")],
            "A'": [("A", "B", "e"), ()],
            "B": [("d", "B'")],
            "B'": [("b", "B'"), ()],
        },
        "aade",
    ),
    "2020A卷": (
        "S",
        {
            "S": [("M", "H"), ("a",)],
            "H": [("L", "S", "c"), ()],
            "K": [("d", "M", "L"), ()],
            "L": [("e", "H", "f")],
            "M": [("K",), ("b", "L", "M")],
        },
        "befda",
    ),
}


def sort_symbols(symbols: Iterable[str]) -> list[str]:
    return sorted(symbols, key=lambda item: (item == END, item == EPSILON, item))


def format_set(symbols: Iterable[str]) -> str:
    return "{" + ", ".join(sort_symbols(symbols)) + "}"


def print_report(analyzer: GrammarAnalyzer) -> None:
    print("产生式")
    for production in analyzer.productions:
        print(f"  [{production.number}] {production.text()}")

    print("\nNullable")
    print(f"  {format_set(analyzer.nullable())}")

    print("\nFirst")
    for nonterminal in analyzer.nonterminals:
        print(f"  First({nonterminal}) = {format_set(analyzer.first[nonterminal])}")

    print("\nFollow")
    for nonterminal in analyzer.nonterminals:
        print(
            f"  Follow({nonterminal}) = {format_set(analyzer.follow[nonterminal])}"
        )

    print("\nPredict")
    for production in analyzer.productions:
        print(
            f"  Predict([{production.number}]) = "
            f"{format_set(analyzer.predict(production))}"
        )

    conflicts = analyzer.conflicts()
    print("\nLL(1) 判断")
    if not conflicts:
        print("  是 LL(1) 文法：同一左部的各产生式 Predict 集两两不交。")
    else:
        print("  不是 LL(1) 文法，存在以下 Predict 集交集：")
        for first_production, second_production, overlap in conflicts:
            print(
                f"  [{first_production.number}] 与 [{second_production.number}]"
                f" 交于 {format_set(overlap)}"
            )


def print_parse_steps(steps: Sequence[ParseStep]) -> None:
    print("\n分析过程（栈底在左、栈顶在右）")
    print(f"{'符号栈':<24} {'输入串':<20} 动作")
    for step in steps:
        stack = " ".join(step.stack)
        remaining = " ".join(step.remaining_input)
        print(f"{stack:<24} {remaining:<20} {step.action}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--示例",
        choices=tuple(EXAMPLES),
        default="2020A卷",
        help="选择教材或试卷中的文法",
    )
    parser.add_argument(
        "--输入",
        help="要分析的输入串；单字符终结符可直接连续书写，例如 befda",
    )
    args = parser.parse_args()

    start, grammar, default_input = EXAMPLES[args.示例]
    analyzer = GrammarAnalyzer(start, grammar)
    print(f"示例：{args.示例}\n")
    print_report(analyzer)

    input_text = args.输入 if args.输入 is not None else default_input
    if input_text is not None:
        accepted, steps = analyzer.parse(list(input_text.rstrip(END)))
        print_parse_steps(steps)
        print(f"\n结果：{'接受' if accepted else '拒绝'} {input_text!r}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
