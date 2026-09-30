#!/usr/bin/env python3
"""A small, dependency-free TINY compiler + Tiny Machine-like VM.

The file is intentionally readable: each class/function corresponds to one
course stage so it can be opened while reading the PPT.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, is_dataclass
from pathlib import Path
import argparse
import json
import re
import sys
from typing import Iterable


class TinyError(Exception):
    """An error with a course-visible stage prefix."""


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    line: int
    col: int

    def __str__(self) -> str:
        text = self.lexeme.replace("\n", "\\n")
        return f"{self.kind:<8} {text!r:<10} @{self.line}:{self.col}"


KEYWORDS = {"if", "then", "else", "end", "repeat", "until", "read", "write"}


def lex(source: str) -> list[Token]:
    """Scanner: source characters -> tokens."""
    out: list[Token] = []
    i = 0
    line = col = 1
    while i < len(source):
        ch = source[i]
        if ch in " \t\r":
            i += 1
            col += 1
            continue
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue
        if ch == "{":  # Louden TINY-style comment
            start_line, start_col = line, col
            i += 1
            col += 1
            while i < len(source) and source[i] != "}":
                if source[i] == "\n":
                    line += 1
                    col = 1
                    i += 1
                else:
                    i += 1
                    col += 1
            if i >= len(source):
                raise TinyError(f"lexical error at {start_line}:{start_col}: unterminated comment")
            i += 1
            col += 1
            continue
        start_line, start_col = line, col
        if ch.isdigit():
            start = i
            while i < len(source) and source[i].isdigit():
                i += 1
                col += 1
            out.append(Token("NUMBER", source[start:i], start_line, start_col))
            continue
        if ch.isalpha() or ch == "_":
            start = i
            while i < len(source) and (source[i].isalnum() or source[i] == "_"):
                i += 1
                col += 1
            word = source[start:i]
            out.append(Token(word.upper() if word in KEYWORDS else "IDENT", word, start_line, start_col))
            continue
        if source.startswith(":=", i):
            out.append(Token("ASSIGN", ":=", start_line, start_col))
            i += 2
            col += 2
            continue
        one = {"+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH",
               "<": "LT", "=": "EQ", "(": "LPAREN", ")": "RPAREN", ";": "SEMI"}
        if ch in one:
            out.append(Token(one[ch], ch, start_line, start_col))
            i += 1
            col += 1
            continue
        raise TinyError(f"lexical error at {line}:{col}: unexpected character {ch!r}")
    out.append(Token("EOF", "", line, col))
    return out


@dataclass(frozen=True)
class Number:
    value: int
    line: int
    col: int

@dataclass(frozen=True)
class Variable:
    name: str
    line: int
    col: int

@dataclass(frozen=True)
class Unary:
    op: str
    expr: object
    line: int
    col: int

@dataclass(frozen=True)
class Binary:
    left: object
    op: str
    right: object
    line: int
    col: int

@dataclass(frozen=True)
class Assign:
    name: str
    expr: object
    line: int
    col: int

@dataclass(frozen=True)
class Read:
    name: str
    line: int
    col: int

@dataclass(frozen=True)
class Write:
    expr: object
    line: int
    col: int

@dataclass(frozen=True)
class If:
    test: object
    then_body: tuple
    else_body: tuple
    line: int
    col: int

@dataclass(frozen=True)
class Repeat:
    body: tuple
    test: object
    line: int
    col: int

@dataclass(frozen=True)
class Program:
    statements: tuple


class Parser:
    """Recursive-descent parser for the small TINY grammar."""
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.i = 0

    def peek(self) -> Token:
        return self.tokens[self.i]

    def previous(self) -> Token:
        return self.tokens[self.i - 1]

    def check(self, *kinds: str) -> bool:
        return self.peek().kind in kinds

    def advance(self) -> Token:
        token = self.peek()
        if token.kind != "EOF":
            self.i += 1
        return token

    def match(self, *kinds: str) -> Token | None:
        if self.check(*kinds):
            return self.advance()
        return None

    def expect(self, kind: str, message: str) -> Token:
        if not self.check(kind):
            t = self.peek()
            raise TinyError(f"syntax error at {t.line}:{t.col}: {message}; got {t.lexeme!r}")
        return self.advance()

    def parse(self) -> Program:
        return Program(tuple(self.sequence({"EOF"})))

    def sequence(self, stops: set[str]) -> list:
        statements = []
        while not self.check(*stops):
            if self.check("EOF"):
                if "EOF" in stops:
                    break
                t = self.peek()
                raise TinyError(f"syntax error at {t.line}:{t.col}: expected one of {sorted(stops)}")
            statements.append(self.statement())
            if self.match("SEMI"):
                while self.match("SEMI"):
                    pass
            elif not self.check(*stops):
                t = self.peek()
                raise TinyError(f"syntax error at {t.line}:{t.col}: expected ';' between statements")
        return statements

    def statement(self):
        t = self.peek()
        if (kw := self.match("IF")):
            test = self.expression()
            self.expect("THEN", "expected 'then' after if condition")
            then_body = self.sequence({"ELSE", "END"})
            else_body = []
            if self.match("ELSE"):
                else_body = self.sequence({"END"})
            self.expect("END", "expected 'end' after if statement")
            return If(test, tuple(then_body), tuple(else_body), kw.line, kw.col)
        if (kw := self.match("REPEAT")):
            body = self.sequence({"UNTIL"})
            self.expect("UNTIL", "expected 'until' after repeat body")
            test = self.expression()
            return Repeat(tuple(body), test, kw.line, kw.col)
        if (kw := self.match("READ")):
            name = self.expect("IDENT", "expected identifier after 'read'")
            return Read(name.lexeme, kw.line, kw.col)
        if (kw := self.match("WRITE")):
            return Write(self.expression(), kw.line, kw.col)
        if self.check("IDENT"):
            name = self.advance()
            self.expect("ASSIGN", "expected ':=' after identifier")
            return Assign(name.lexeme, self.expression(), name.line, name.col)
        raise TinyError(f"syntax error at {t.line}:{t.col}: expected statement")

    def expression(self):
        left = self.additive()
        if self.check("LT", "EQ"):
            op = self.advance()
            return Binary(left, op.lexeme, self.additive(), op.line, op.col)
        return left

    def additive(self):
        expr = self.term()
        while self.check("PLUS", "MINUS"):
            op = self.advance()
            expr = Binary(expr, op.lexeme, self.term(), op.line, op.col)
        return expr

    def term(self):
        expr = self.unary()
        while self.check("STAR", "SLASH"):
            op = self.advance()
            expr = Binary(expr, op.lexeme, self.unary(), op.line, op.col)
        return expr

    def unary(self):
        if self.check("MINUS"):
            op = self.advance()
            return Unary("-", self.unary(), op.line, op.col)
        return self.primary()

    def primary(self):
        t = self.peek()
        if t.kind == "NUMBER":
            self.advance()
            return Number(int(t.lexeme), t.line, t.col)
        if t.kind == "IDENT":
            self.advance()
            return Variable(t.lexeme, t.line, t.col)
        if self.match("LPAREN"):
            value = self.expression()
            self.expect("RPAREN", "expected ')' after expression")
            return value
        raise TinyError(f"syntax error at {t.line}:{t.col}: expected expression")


def ast_data(node):
    if isinstance(node, Program):
        return {"type": "Program", "statements": [ast_data(x) for x in node.statements]}
    if isinstance(node, (If, Repeat)):
        d = {"type": type(node).__name__}
        if isinstance(node, If):
            d.update(test=ast_data(node.test), then=[ast_data(x) for x in node.then_body], else_=[ast_data(x) for x in node.else_body])
        else:
            d.update(body=[ast_data(x) for x in node.body], until=ast_data(node.test))
        return d
    if isinstance(node, (Assign, Read, Write, Number, Variable, Unary, Binary)):
        d = {"type": type(node).__name__}
        for key, value in asdict(node).items():
            if key in {"line", "col"}:
                continue
            d[key] = ast_data(value) if is_dataclass(value) else value
        return d
    if isinstance(node, tuple):
        return [ast_data(x) for x in node]
    return node


def semantic_check(program: Program) -> list[str]:
    """Definite-assignment check; assignment/read add a name to the symbol table."""
    errors: list[str] = []

    def check_expr(node, assigned: set[str]):
        if isinstance(node, Variable) and node.name not in assigned:
            errors.append(f"semantic error at {node.line}:{node.col}: undefined variable {node.name!r}")
        elif isinstance(node, Unary):
            check_expr(node.expr, assigned)
        elif isinstance(node, Binary):
            check_expr(node.left, assigned)
            check_expr(node.right, assigned)

    def block(statements, assigned: set[str]) -> set[str]:
        current = set(assigned)
        for stmt in statements:
            if isinstance(stmt, Assign):
                check_expr(stmt.expr, current)
                current.add(stmt.name)
            elif isinstance(stmt, Read):
                current.add(stmt.name)
            elif isinstance(stmt, Write):
                check_expr(stmt.expr, current)
            elif isinstance(stmt, If):
                check_expr(stmt.test, current)
                then_set = block(stmt.then_body, set(current))
                else_set = block(stmt.else_body, set(current)) if stmt.else_body else set(current)
                current = then_set & else_set
            elif isinstance(stmt, Repeat):
                current = block(stmt.body, current)
                check_expr(stmt.test, current)
        return current

    block(program.statements, set())
    return errors


@dataclass(frozen=True)
class Quad:
    op: str
    arg1: str
    arg2: str
    result: str

    def __str__(self) -> str:
        return f"({self.op}, {self.arg1}, {self.arg2}, {self.result})"


class IRGenerator:
    def __init__(self):
        self.code: list[Quad] = []
        self.temp = 0
        self.label = 0

    def new_temp(self) -> str:
        name = f"t{self.temp}"
        self.temp += 1
        return name

    def new_label(self) -> str:
        name = f"L{self.label}"
        self.label += 1
        return name

    def emit(self, op, a="_", b="_", r="_"):
        self.code.append(Quad(op, str(a), str(b), str(r)))

    def expr(self, node) -> str:
        if isinstance(node, Number):
            t = self.new_temp(); self.emit("const", node.value, "_", t); return t
        if isinstance(node, Variable):
            return node.name
        if isinstance(node, Unary):
            value = self.expr(node.expr); t = self.new_temp(); self.emit("neg", value, "_", t); return t
        if isinstance(node, Binary):
            left, right = self.expr(node.left), self.expr(node.right)
            t = self.new_temp(); self.emit(node.op, left, right, t); return t
        raise TypeError(node)

    def statements(self, statements: Iterable):
        for stmt in statements:
            if isinstance(stmt, Assign): self.emit(":=", self.expr(stmt.expr), "_", stmt.name)
            elif isinstance(stmt, Read): self.emit("read", "_", "_", stmt.name)
            elif isinstance(stmt, Write): self.emit("write", self.expr(stmt.expr), "_", "_")
            elif isinstance(stmt, If):
                cond = self.expr(stmt.test); other = self.new_label(); done = self.new_label()
                self.emit("if_false", cond, "_", other); self.statements(stmt.then_body)
                if stmt.else_body:
                    self.emit("goto", "_", "_", done); self.emit("label", "_", "_", other)
                    self.statements(stmt.else_body); self.emit("label", "_", "_", done)
                else:
                    self.emit("label", "_", "_", other)
            elif isinstance(stmt, Repeat):
                start = self.new_label(); self.emit("label", "_", "_", start)
                self.statements(stmt.body); cond = self.expr(stmt.test); self.emit("if_false", cond, "_", start)

    def generate(self, program: Program) -> list[Quad]:
        self.statements(program.statements)
        return self.code


def tm_codegen(code: list[Quad]) -> list[str]:
    """Lower quadruples to a tiny symbolic register machine assembly."""
    out: list[str] = []
    for q in code:
        if q.op == "label": out.append(f"{q.result}:")
        elif q.op == "const": out += [f"LDC R0 {q.arg1}", f"ST R0 {q.result}"]
        elif q.op == ":=": out += [f"LD R0 {q.arg1}", f"ST R0 {q.result}"]
        elif q.op == "read": out += ["IN R0", f"ST R0 {q.result}"]
        elif q.op == "write": out += [f"LD R0 {q.arg1}", "OUT R0"]
        elif q.op == "neg": out += ["LDC R0 0", f"LD R1 {q.arg1}", "SUB R0 R1", f"ST R0 {q.result}"]
        elif q.op in {"+", "-", "*", "/", "<", "="}:
            opname = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "<": "LT", "=": "EQ"}[q.op]
            out += [f"LD R0 {q.arg1}", f"LD R1 {q.arg2}", f"{opname} R0 R1", f"ST R0 {q.result}"]
        elif q.op == "if_false": out += [f"LD R0 {q.arg1}", f"JZ R0 {q.result}"]
        elif q.op == "goto": out.append(f"JMP {q.result}")
        else: raise TinyError(f"codegen error: unknown IR op {q.op}")
    out.append("HALT")
    return out


class TinyMachine:
    def __init__(self, program: list[str], inputs: Iterable[int] = ()):
        self.program = program
        self.inputs = iter(inputs)
        self.outputs: list[int] = []
        self.reg = [0] * 8
        self.mem: dict[str, int] = {}
        self.pc = 0
        self.labels = {}
        for i, raw in enumerate(program):
            line = raw.strip()
            if line.endswith(":"):
                self.labels[line[:-1]] = i

    def run(self, max_steps: int = 100_000) -> list[int]:
        steps = 0
        while self.pc < len(self.program):
            steps += 1
            if steps > max_steps:
                raise TinyError("runtime error: step limit exceeded (possible infinite loop)")
            text = self.program[self.pc].strip()
            self.pc += 1
            if not text or text.endswith(":"):
                continue
            parts = text.split()
            op = parts[0]
            if op == "HALT": break
            if op == "LDC": self.reg[int(parts[1][1:])] = int(parts[2])
            elif op == "LD": self.reg[int(parts[1][1:])] = self.mem.get(parts[2], 0)
            elif op == "ST": self.mem[parts[2]] = self.reg[int(parts[1][1:])]
            elif op == "IN":
                try: self.reg[0] = int(next(self.inputs))
                except StopIteration: raise TinyError("runtime error: input exhausted")
            elif op == "OUT": self.outputs.append(self.reg[int(parts[1][1:])])
            elif op in {"ADD", "SUB", "MUL", "DIV", "LT", "EQ"}:
                a, b = int(parts[1][1:]), int(parts[2][1:])
                if op == "ADD": self.reg[a] += self.reg[b]
                elif op == "SUB": self.reg[a] -= self.reg[b]
                elif op == "MUL": self.reg[a] *= self.reg[b]
                elif op == "DIV":
                    if self.reg[b] == 0: raise TinyError("runtime error: division by zero")
                    self.reg[a] = int(self.reg[a] / self.reg[b])
                elif op == "LT": self.reg[a] = int(self.reg[a] < self.reg[b])
                elif op == "EQ": self.reg[a] = int(self.reg[a] == self.reg[b])
            elif op == "JZ":
                if self.reg[int(parts[1][1:])] == 0: self.pc = self.labels[parts[2]]
            elif op == "JMP": self.pc = self.labels[parts[1]]
            else: raise TinyError(f"runtime error: unknown instruction {op}")
        return self.outputs


def compile_source(source: str):
    tokens = lex(source)
    program = Parser(tokens).parse()
    errors = semantic_check(program)
    if errors:
        raise TinyError("\n".join(errors))
    ir = IRGenerator().generate(program)
    tm = tm_codegen(ir)
    return tokens, program, ir, tm


def read_inputs(text: str) -> list[int]:
    return [int(x) for x in re.split(r"[ ,\n]+", text.strip()) if x] if text.strip() else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="TINY -> tokens/AST/symbols/IR/TM/execute")
    p.add_argument("source", type=Path)
    p.add_argument("--dump", nargs="*", choices=["tokens", "ast", "symbols", "ir", "tm"], default=[])
    p.add_argument("--run", action="store_true", help="execute generated Tiny Machine code")
    p.add_argument("--input", default="", help="space/comma separated integers for read")
    args = p.parse_args(argv)
    try:
        tokens, program, ir, tm = compile_source(args.source.read_text(encoding="utf-8"))
        requested = args.dump
        if "tokens" in requested:
            print("== TOKENS =="); print("\n".join(map(str, tokens)))
        if "ast" in requested:
            print("== AST =="); print(json.dumps(ast_data(program), ensure_ascii=False, indent=2))
        if "symbols" in requested:
            names: set[str] = set()
            def collect_names(node) -> None:
                if isinstance(node, Program):
                    for child in node.statements: collect_names(child)
                elif isinstance(node, Assign):
                    names.add(node.name); collect_names(node.expr)
                elif isinstance(node, Read):
                    names.add(node.name)
                elif isinstance(node, Write):
                    collect_names(node.expr)
                elif isinstance(node, If):
                    collect_names(node.test)
                    for child in node.then_body + node.else_body: collect_names(child)
                elif isinstance(node, Repeat):
                    for child in node.body: collect_names(child)
                    collect_names(node.test)
                elif isinstance(node, Variable):
                    names.add(node.name)
                elif isinstance(node, Unary):
                    collect_names(node.expr)
                elif isinstance(node, Binary):
                    collect_names(node.left); collect_names(node.right)
            collect_names(program)
            names = sorted(names)
            print("== SYMBOL TABLE =="); print("\n".join(names) if names else "(empty)")
        if "ir" in requested:
            print("== THREE-ADDRESS IR =="); print("\n".join(f"{i:02d}: {q}" for i, q in enumerate(ir)))
        if "tm" in requested:
            print("== TM-LITE CODE =="); print("\n".join(f"{i:02d}: {line}" for i, line in enumerate(tm)))
        if args.run:
            outputs = TinyMachine(tm, read_inputs(args.input)).run()
            print("== PROGRAM OUTPUT ==")
            print("\n".join(map(str, outputs)) if outputs else "(no output)")
        return 0
    except (OSError, ValueError, TinyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
