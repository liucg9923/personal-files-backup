#!/usr/bin/env python3
"""演示活动记录、动态链、局部 Display 和全局 Display 的更新。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Mapping


@dataclass
class ActivationRecord:
    number: int
    procedure: str
    level: int
    dynamic_link: int | None
    local_display: tuple[int, ...]
    saved_global_display: int | None
    parameters: dict[str, object] = field(default_factory=dict)
    locals: dict[str, object] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"AR{self.number}({self.procedure})"


class RuntimeStack:
    def __init__(self) -> None:
        self.records: list[ActivationRecord] = []
        self.global_display: list[int | None] = []

    @property
    def current(self) -> ActivationRecord | None:
        return self.records[-1] if self.records else None

    def call(
        self,
        procedure: str,
        level: int,
        *,
        parameters: Mapping[str, object] | None = None,
        locals_: Mapping[str, object] | None = None,
    ) -> ActivationRecord:
        if level < 0:
            raise ValueError("静态层数不能为负数")
        caller = self.current
        if caller is None and level != 0:
            raise ValueError("第一个活动记录必须位于第 0 层")
        if caller is not None and level > caller.level + 1:
            raise ValueError("过程调用不能跨过未建立的外层作用域")

        number = len(self.records)
        dynamic_link = caller.number if caller is not None else None

        if caller is None:
            local_display = (number,)
        else:
            if len(caller.local_display) < level:
                raise ValueError("调用者的 Display 不足以构造被调过程的访问环境")
            local_display = caller.local_display[:level] + (number,)

        while len(self.global_display) <= level:
            self.global_display.append(None)
        saved = self.global_display[level]
        self.global_display[level] = number

        record = ActivationRecord(
            number=number,
            procedure=procedure,
            level=level,
            dynamic_link=dynamic_link,
            local_display=local_display,
            saved_global_display=saved,
            parameters=dict(parameters or {}),
            locals=dict(locals_ or {}),
        )
        self.records.append(record)
        return record

    def return_from_call(self) -> ActivationRecord:
        if not self.records:
            raise RuntimeError("运行时栈为空")
        record = self.records.pop()
        self.global_display[record.level] = record.saved_global_display
        while self.global_display and self.global_display[-1] is None:
            self.global_display.pop()
        return record

    def local_display_labels(self, record: ActivationRecord) -> tuple[str, ...]:
        return tuple(self.records[number].label for number in record.local_display)

    def global_display_labels(self) -> tuple[str, ...]:
        result: list[str] = []
        for number in self.global_display:
            result.append("空" if number is None else self.records[number].label)
        return tuple(result)


def recursive_50_example() -> RuntimeStack:
    stack = RuntimeStack()
    stack.call("main", 0)
    for argument in range(100, 50, -1):
        stack.call("P", 1, parameters={"X": argument})
    return stack


def same_level_example() -> RuntimeStack:
    stack = RuntimeStack()
    stack.call("main", 0)
    stack.call("Outer", 1)
    stack.call("P", 2, locals_={"x": 7})
    stack.call("Q", 2, locals_={"y": 9})
    return stack


def outer_level_example() -> RuntimeStack:
    stack = RuntimeStack()
    stack.call("main", 0)
    stack.call("A", 1)
    stack.call("B", 2)
    stack.call("C", 3)
    stack.call("Q", 2)
    return stack


def print_record(stack: RuntimeStack, record: ActivationRecord) -> None:
    dynamic = (
        "无"
        if record.dynamic_link is None
        else stack.records[record.dynamic_link].label
    )
    saved = (
        "空"
        if record.saved_global_display is None
        else stack.records[record.saved_global_display].label
    )
    display = ", ".join(stack.local_display_labels(record))
    print(
        f"{record.label}: 层数={record.level}, 动态链→{dynamic}, "
        f"局部Display=[{display}], 保存的旧全局项={saved}"
    )
    if record.parameters:
        print(f"  形参：{record.parameters}")
    if record.locals:
        print(f"  局部变量：{record.locals}")


def print_stack(stack: RuntimeStack, *, show_all: bool = True) -> None:
    print(f"活动记录总数：{len(stack.records)}")
    records = stack.records if show_all else stack.records[-3:]
    for record in records:
        print_record(stack, record)
    print("当前全局 Display：[" + ", ".join(stack.global_display_labels()) + "]")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--示例",
        choices=("递归50", "同层调用", "调用外层过程"),
        default="递归50",
    )
    args = parser.parse_args()

    if args.示例 == "递归50":
        stack = recursive_50_example()
        print("教材专项：P 被第 50 次调用并刚进入函数体\n")
        print_stack(stack, show_all=False)
        current = stack.current
        assert current is not None
        print(
            "\n当前局部 Display 共有 "
            f"{len(current.local_display)} 项："
            + ", ".join(stack.local_display_labels(current))
        )
    elif args.示例 == "同层调用":
        stack = same_level_example()
        print("A 卷一（6）：P 与 Q 位于同一静态层\n")
        print_stack(stack)
        current = stack.current
        assert current is not None
        print(
            "\nQ 的活动记录保存旧的同层全局 Display 项；"
            "返回时用它恢复 P。"
        )
    else:
        stack = outer_level_example()
        print("专项题：第 3 层过程调用第 2 层过程\n")
        print_stack(stack)
        current = stack.current
        assert current is not None
        print(
            "\n新局部 Display = 调用者 Display 的前 2 层 + Q 的新活动记录。"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
