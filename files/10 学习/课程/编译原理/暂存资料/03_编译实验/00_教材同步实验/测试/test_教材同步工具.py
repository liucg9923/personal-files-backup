from __future__ import annotations

import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, relative_path: str) -> ModuleType:
    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ll1 = load_module("ll1_checker", "03_LL1分析/LL1集合校验器.py")
symbols = load_module("symbol_layout", "04_符号表/符号表偏移练习.py")
optimizer = load_module("quad_optimizer", "05_四元式优化/四元式优化跟踪器.py")
runtime = load_module("runtime_stack", "06_运行时栈/活动记录演示器.py")


def analyzer_for(example: str):
    start, grammar, _ = ll1.EXAMPLES[example]
    return ll1.GrammarAnalyzer(start, grammar)


def test_课后题1的集合与冲突() -> None:
    analyzer = analyzer_for("课后题1")
    assert analyzer.first["S"] == {"a", ll1.EPSILON}
    assert analyzer.first["A"] == {"a", "d", ll1.EPSILON}
    assert analyzer.follow["S"] == {"#", "a", "d", "h", "f"}
    assert analyzer.follow["B"] == {"b"}
    assert analyzer.conflicts()


def test_2020A卷最小DFA示例语言() -> None:
    tree = ET.parse(ROOT / "02_自动机/2020A卷-最小DFA.jff")
    automaton = tree.getroot().find("automaton")
    assert automaton is not None
    states = automaton.findall("state")
    start = next(state.attrib["id"] for state in states if state.find("initial") is not None)
    finals = {
        state.attrib["id"] for state in states if state.find("final") is not None
    }
    transitions = {
        (
            transition.findtext("from"),
            transition.findtext("read"),
        ): transition.findtext("to")
        for transition in automaton.findall("transition")
    }

    def accepts(text: str) -> bool:
        state = start
        for symbol in text:
            state = transitions[(state, symbol)]
        return state in finals

    assert all(accepts(text) for text in ("ac", "bc", "abc", "bccc"))
    assert all(not accepts(text) for text in ("", "c", "ab", "ca"))


def test_课后题5的输入串可接受() -> None:
    analyzer = analyzer_for("课后题5")
    assert not analyzer.conflicts()
    accepted, steps = analyzer.parse("aade")
    assert accepted
    assert steps[-1].action == "接受"


def test_2020A卷文法为LL1且_befda_会在M处被拒绝() -> None:
    analyzer = analyzer_for("2020A卷")
    assert not analyzer.conflicts()
    accepted, steps = analyzer.parse("befda")
    assert not accepted
    assert "M[M, a] 为空" in steps[-1].action


def test_结构体数组宽度与偏移() -> None:
    table, student = symbols.exam_declaration_example()
    assert student.width == 23
    assert [row[4] for row in table.rows()] == ["—", "off0", "off0+100"]
    assert table.next_offset == 330


def test_基本块优化保持可观察结果() -> None:
    original = optimizer.example_block()
    optimized, changes = optimizer.optimize_basic_block(original)
    before = optimizer.execute_basic_block(original, {"x": 20, "y": 3})
    after = optimizer.execute_basic_block(optimized, {"x": 20, "y": 3})
    assert {name: before[name] for name in ("a", "j", "k")} == {
        name: after[name] for name in ("a", "j", "k")
    }
    assert any(change.kind == "常量折叠" for change in changes)
    assert any(change.kind == "公共子表达式" for change in changes)


def test_循环不变式只返回候选() -> None:
    candidates = optimizer.invariant_candidates(optimizer.example_loop())
    assert candidates == [0, 1, 4, 5]


def test_第50次递归活动记录与局部display() -> None:
    stack = runtime.recursive_50_example()
    assert len(stack.records) == 51
    assert stack.current is not None
    assert len(stack.current.local_display) == 2
    assert stack.local_display_labels(stack.current) == (
        "AR0(main)",
        "AR50(P)",
    )


def test_同层调用保存并恢复全局display() -> None:
    stack = runtime.same_level_example()
    current = stack.current
    assert current is not None
    assert current.procedure == "Q"
    assert current.saved_global_display == 2
    returned = stack.return_from_call()
    assert returned.procedure == "Q"
    assert stack.global_display_labels()[-1] == "AR2(P)"
