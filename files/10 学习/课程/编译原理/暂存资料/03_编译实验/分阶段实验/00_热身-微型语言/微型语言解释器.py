from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
import sys


class TokenKind(Enum):
    NUMBER = auto()
    IDENT = auto()
    LET = auto()
    PRINT = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    EQUAL = auto()
    LPAREN = auto()
    RPAREN = auto()
    SEMI = auto()
    EOF = auto()


KEYWORDS = {
    "let": TokenKind.LET,
    "print": TokenKind.PRINT,
}


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    lexeme: str
    line: int
    col: int


class MiniLangError(Exception):
    pass


def lex(source: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    line = 1
    col = 1

    def add(kind: TokenKind, lexeme: str, start_col: int) -> None:
        tokens.append(Token(kind, lexeme, line, start_col))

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

        start = i
        start_col = col

        if ch.isdigit():
            while i < len(source) and source[i].isdigit():
                i += 1
                col += 1
            add(TokenKind.NUMBER, source[start:i], start_col)
            continue

        if ch.isalpha() or ch == "_":
            while i < len(source) and (source[i].isalnum() or source[i] == "_"):
                i += 1
                col += 1
            text = source[start:i]
            add(KEYWORDS.get(text, TokenKind.IDENT), text, start_col)
            continue

        single = {
            "+": TokenKind.PLUS,
            "-": TokenKind.MINUS,
            "*": TokenKind.STAR,
            "/": TokenKind.SLASH,
            "=": TokenKind.EQUAL,
            "(": TokenKind.LPAREN,
            ")": TokenKind.RPAREN,
            ";": TokenKind.SEMI,
        }
        if ch in single:
            add(single[ch], ch, start_col)
            i += 1
            col += 1
            continue

        raise MiniLangError(f"Unexpected character {ch!r} at {line}:{col}")

    tokens.append(Token(TokenKind.EOF, "", line, col))
    return tokens


@dataclass(frozen=True)
class Number:
    value: int


@dataclass(frozen=True)
class Variable:
    name: str


@dataclass(frozen=True)
class Unary:
    op: TokenKind
    expr: "Expr"


@dataclass(frozen=True)
class Binary:
    left: "Expr"
    op: TokenKind
    right: "Expr"


Expr = Number | Variable | Unary | Binary


@dataclass(frozen=True)
class Let:
    name: str
    expr: Expr


@dataclass(frozen=True)
class Print:
    expr: Expr


@dataclass(frozen=True)
class ExprStmt:
    expr: Expr


Stmt = Let | Print | ExprStmt


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.current = 0

    def parse(self) -> list[Stmt]:
        statements: list[Stmt] = []
        while not self.check(TokenKind.EOF):
            statements.append(self.statement())
        return statements

    def statement(self) -> Stmt:
        if self.match(TokenKind.LET):
            name = self.consume(TokenKind.IDENT, "Expected variable name after 'let'.")
            self.consume(TokenKind.EQUAL, "Expected '=' after variable name.")
            expr = self.expression()
            self.consume(TokenKind.SEMI, "Expected ';' after let statement.")
            return Let(name.lexeme, expr)
        if self.match(TokenKind.PRINT):
            expr = self.expression()
            self.consume(TokenKind.SEMI, "Expected ';' after print statement.")
            return Print(expr)
        expr = self.expression()
        self.consume(TokenKind.SEMI, "Expected ';' after expression.")
        return ExprStmt(expr)

    def expression(self) -> Expr:
        return self.term()

    def term(self) -> Expr:
        expr = self.factor()
        while self.match(TokenKind.PLUS, TokenKind.MINUS):
            op = self.previous().kind
            right = self.factor()
            expr = Binary(expr, op, right)
        return expr

    def factor(self) -> Expr:
        expr = self.unary()
        while self.match(TokenKind.STAR, TokenKind.SLASH):
            op = self.previous().kind
            right = self.unary()
            expr = Binary(expr, op, right)
        return expr

    def unary(self) -> Expr:
        if self.match(TokenKind.MINUS):
            return Unary(TokenKind.MINUS, self.unary())
        return self.primary()

    def primary(self) -> Expr:
        if self.match(TokenKind.NUMBER):
            return Number(int(self.previous().lexeme))
        if self.match(TokenKind.IDENT):
            return Variable(self.previous().lexeme)
        if self.match(TokenKind.LPAREN):
            expr = self.expression()
            self.consume(TokenKind.RPAREN, "Expected ')' after expression.")
            return expr
        token = self.peek()
        raise MiniLangError(f"Expected expression at {token.line}:{token.col}")

    def match(self, *kinds: TokenKind) -> bool:
        if self.check(*kinds):
            self.advance()
            return True
        return False

    def consume(self, kind: TokenKind, message: str) -> Token:
        if self.check(kind):
            return self.advance()
        token = self.peek()
        raise MiniLangError(f"{message} Got {token.lexeme!r} at {token.line}:{token.col}")

    def check(self, *kinds: TokenKind) -> bool:
        return self.peek().kind in kinds

    def advance(self) -> Token:
        if not self.check(TokenKind.EOF):
            self.current += 1
        return self.previous()

    def peek(self) -> Token:
        return self.tokens[self.current]

    def previous(self) -> Token:
        return self.tokens[self.current - 1]


def evaluate(expr: Expr, env: dict[str, int]) -> int:
    if isinstance(expr, Number):
        return expr.value
    if isinstance(expr, Variable):
        if expr.name not in env:
            raise MiniLangError(f"Undefined variable {expr.name!r}")
        return env[expr.name]
    if isinstance(expr, Unary):
        value = evaluate(expr.expr, env)
        if expr.op == TokenKind.MINUS:
            return -value
    if isinstance(expr, Binary):
        left = evaluate(expr.left, env)
        right = evaluate(expr.right, env)
        if expr.op == TokenKind.PLUS:
            return left + right
        if expr.op == TokenKind.MINUS:
            return left - right
        if expr.op == TokenKind.STAR:
            return left * right
        if expr.op == TokenKind.SLASH:
            if right == 0:
                raise MiniLangError("Division by zero")
            return left // right
    raise MiniLangError(f"Cannot evaluate {expr!r}")


def run(source: str) -> list[str]:
    statements = Parser(lex(source)).parse()
    env: dict[str, int] = {}
    output: list[str] = []
    for stmt in statements:
        if isinstance(stmt, Let):
            env[stmt.name] = evaluate(stmt.expr, env)
        elif isinstance(stmt, Print):
            output.append(str(evaluate(stmt.expr, env)))
        elif isinstance(stmt, ExprStmt):
            evaluate(stmt.expr, env)
    return output


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("用法：微型语言解释器.py 'let x = 1 + 2; print x;'", file=sys.stderr)
        return 2
    try:
        for line in run(argv[1]):
            print(line)
    except MiniLangError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
