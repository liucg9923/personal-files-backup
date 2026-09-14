#!/usr/bin/env python3
"""用教材的“类型宽度 + 声明顺序”方法计算符号表偏移。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


class TypeInfo:
    @property
    def width(self) -> int:
        raise NotImplementedError

    def describe(self) -> str:
        raise NotImplementedError


@dataclass(frozen=True)
class Primitive(TypeInfo):
    name: str
    storage_width: int

    @property
    def width(self) -> int:
        return self.storage_width

    def describe(self) -> str:
        return self.name


@dataclass(frozen=True)
class Array(TypeInfo):
    lower: int
    upper: int
    element: TypeInfo

    def __post_init__(self) -> None:
        if self.upper < self.lower:
            raise ValueError("数组上界不能小于下界")

    @property
    def length(self) -> int:
        return self.upper - self.lower + 1

    @property
    def width(self) -> int:
        return self.length * self.element.width

    def describe(self) -> str:
        return f"array[{self.lower}..{self.upper}] of {self.element.describe()}"


@dataclass(frozen=True)
class Field:
    name: str
    type_info: TypeInfo


@dataclass(frozen=True)
class Struct(TypeInfo):
    name: str
    fields: tuple[Field, ...]

    @property
    def width(self) -> int:
        return sum(field.type_info.width for field in self.fields)

    def describe(self) -> str:
        return f"struct {self.name}"

    def field_layout(self) -> list[tuple[str, int, int]]:
        offset = 0
        result: list[tuple[str, int, int]] = []
        for field in self.fields:
            result.append((field.name, offset, field.type_info.width))
            offset += field.type_info.width
        return result


@dataclass(frozen=True)
class Symbol:
    name: str
    kind: str
    type_info: TypeInfo
    level: int
    offset: int | None


class SymbolTable:
    def __init__(self, base_name: str = "off0"):
        self.base_name = base_name
        self.next_offset = 0
        self.symbols: list[Symbol] = []

    def declare(
        self,
        name: str,
        kind: str,
        type_info: TypeInfo,
        level: int,
        *,
        occupies_storage: bool = True,
    ) -> Symbol:
        if any(symbol.name == name and symbol.level == level for symbol in self.symbols):
            raise ValueError(f"第 {level} 层重复声明 {name!r}")
        offset = self.next_offset if occupies_storage else None
        symbol = Symbol(name, kind, type_info, level, offset)
        self.symbols.append(symbol)
        if occupies_storage:
            self.next_offset += type_info.width
        return symbol

    def rows(self) -> Iterable[tuple[str, str, str, int, str, int]]:
        for symbol in self.symbols:
            offset_text = (
                "—"
                if symbol.offset is None
                else self.base_name
                if symbol.offset == 0
                else f"{self.base_name}+{symbol.offset}"
            )
            yield (
                symbol.name,
                symbol.kind,
                symbol.type_info.describe(),
                symbol.level,
                offset_text,
                symbol.type_info.width,
            )


INTEGER = Primitive("integer", 1)
CHAR = Primitive("char", 1)
REAL = Primitive("real", 2)


def exam_declaration_example() -> tuple[SymbolTable, Struct]:
    student = Struct(
        "student",
        (
            Field("number", INTEGER),
            Field("name", Array(0, 19, CHAR)),
            Field("achievement", REAL),
        ),
    )
    table = SymbolTable("off0")
    table.declare(
        "student",
        "类型",
        student,
        level=0,
        occupies_storage=False,
    )
    table.declare(
        "a",
        "变量",
        Array(0, 9, Array(0, 9, INTEGER)),
        level=0,
    )
    table.declare(
        "b",
        "变量",
        Array(0, 9, student),
        level=0,
    )
    return table, student


def print_table(table: SymbolTable) -> None:
    headers = ("名字", "种类", "类型", "层数", "偏移", "宽度")
    rows = list(table.rows())
    widths = [
        max(len(str(headers[index])), *(len(str(row[index])) for row in rows))
        for index in range(len(headers))
    ]
    print("  ".join(f"{header:<{widths[index]}}" for index, header in enumerate(headers)))
    for row in rows:
        print(
            "  ".join(
                f"{str(value):<{widths[index]}}" for index, value in enumerate(row)
            )
        )


def main() -> int:
    table, student = exam_declaration_example()
    print("2020 级 A 卷一（4）声明的类型布局\n")
    print("student 字段")
    for name, offset, width in student.field_layout():
        print(f"  {name:<12} 相对偏移 {offset:<3} 宽度 {width}")
    print(f"  student 总宽度 = {student.width}\n")
    print("符号表")
    print_table(table)
    print(f"\n下一个可用偏移 = off0+{table.next_offset}")
    print("\n提示：先独立填写，再用该输出核对类型宽度和声明顺序。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
