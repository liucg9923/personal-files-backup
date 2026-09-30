import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tiny"))
from cli import TinyError, TinyMachine, compile_source, lex


def test_pipeline_factorial():
    source = (ROOT / "examples" / "factorial.tiny").read_text()
    tokens, program, ir, tm = compile_source(source)
    assert tokens[-1].kind == "EOF"
    assert len(ir) > 0
    assert TinyMachine(tm, [5]).run() == [120]


def test_operator_precedence():
    _, _, ir, tm = compile_source("write 2 + 3 * 4")
    assert TinyMachine(tm).run() == [14]
    assert any(q.op == "*" for q in ir)


def test_comment_and_tokens():
    assert [t.kind for t in lex("{x}\nread n")] == ["READ", "IDENT", "EOF"]


def test_undefined_variable_is_semantic_error():
    try:
        compile_source("write missing")
    except TinyError as exc:
        assert "semantic error" in str(exc)
    else:
        raise AssertionError("expected semantic error")


def test_lexical_error_has_stage():
    try:
        compile_source("write 1 @ 2")
    except TinyError as exc:
        assert "lexical error" in str(exc)
    else:
        raise AssertionError("expected lexical error")
