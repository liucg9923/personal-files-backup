import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from 微型语言解释器 import MiniLangError, TokenKind, lex, run


def token_kinds(source: str):
    return [token.kind for token in lex(source)]


def test_lexer_recognizes_keywords_identifiers_and_numbers():
    assert token_kinds("let x = 42; print x;") == [
        TokenKind.LET,
        TokenKind.IDENT,
        TokenKind.EQUAL,
        TokenKind.NUMBER,
        TokenKind.SEMI,
        TokenKind.PRINT,
        TokenKind.IDENT,
        TokenKind.SEMI,
        TokenKind.EOF,
    ]


def test_operator_precedence():
    assert run("print 1 + 2 * 3;") == ["7"]
    assert run("print (1 + 2) * 3;") == ["9"]


def test_variables_and_unary_minus():
    assert run("let x = 10; let y = -x + 3; print y;") == ["-7"]


def test_undefined_variable_reports_error():
    try:
        run("print missing;")
    except MiniLangError as exc:
        assert "Undefined variable" in str(exc)
    else:
        raise AssertionError("Expected MiniLangError")


def test_missing_semicolon_reports_error():
    try:
        run("print 1")
    except MiniLangError as exc:
        assert "Expected ';'" in str(exc)
    else:
        raise AssertionError("Expected MiniLangError")
