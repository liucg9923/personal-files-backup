#!/usr/bin/env python3
"""教学用微型编译流水线；仅 Python 标准库。

本文件由本次 AI 助手编写，是演示脚手架，不是受控模型评测结果。
naive_cse 是故意植入错误的对照，不是某次模型真实输出。
语言：顺序赋值，+ - *，括号，一元负号；数学整数，无别名/循环/除法。
"""
import argparse
import json
import operator
import platform
import random
import re
from pathlib import Path

OPS = {'+': operator.add, '-': operator.sub, '*': operator.mul}
TOKEN = re.compile(r'\s+|:=|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|[+*();-]')


def tokenize(source):
    result, pos = [], 0
    while pos < len(source):
        m = TOKEN.match(source, pos)
        if not m:
            raise SyntaxError(f'非法字符，偏移 {pos}: {source[pos]!r}')
        if not m.group().isspace():
            result.append(m.group())
        pos = m.end()
    return result + ['<EOF>']


class Parser:
    def __init__(self, source):
        self.tokens, self.i = tokenize(source), 0

    def peek(self):
        return self.tokens[self.i]

    def take(self, expected=None):
        t = self.peek()
        if expected is not None and t != expected:
            raise SyntaxError(f'预期 {expected!r}，实际 {t!r}')
        self.i += 1
        return t

    def factor(self):
        t = self.peek()
        if t == '-':
            self.take()
            return ('-', 0, self.factor())
        if t == '(':
            self.take()
            node = self.expr()
            self.take(')')
            return node
        if t.isdigit():
            return int(self.take())
        if re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', t):
            return self.take()
        raise SyntaxError(f'预期表达式，实际 {t!r}')

    def term(self):
        node = self.factor()
        while self.peek() == '*':
            node = (self.take(), node, self.factor())
        return node

    def expr(self):
        node = self.term()
        while self.peek() in ('+', '-'):
            node = (self.take(), node, self.term())
        return node

    def parse(self):
        result = []
        while self.peek() != '<EOF>':
            dest = self.take()
            if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', dest):
                raise SyntaxError('赋值左侧必须是变量')
            self.take(':=')
            result.append((dest, self.expr()))
            self.take(';')
        return result


def eval_ast(statements, inputs):
    env = dict(inputs)
    def value(node):
        if isinstance(node, int):
            return node
        if isinstance(node, str):
            return env[node]
        op, a, b = node
        return OPS[op](value(a), value(b))
    for dest, expr in statements:
        env[dest] = value(expr)
    return env


def lower(statements, inputs):
    code, defined = [], set(inputs)
    def emit(node):
        if isinstance(node, int):
            return node
        if isinstance(node, str):
            if node not in defined:
                raise NameError(f'变量尚未定义: {node}')
            return node
        op, a, b = node
        a, b = emit(a), emit(b)
        dest = f'%t{len(code)}'  # 用户变量不允许 %，避免名称冲突。
        code.append((op, a, b, dest))
        return dest
    for dest, node in statements:
        a = emit(node)
        code.append((':=', a, None, dest))
        defined.add(dest)
    return code


def execute(code, inputs):
    env = dict(inputs)
    def value(a):
        return a if isinstance(a, int) else env[a]
    for op, a, b, dest in code:
        env[dest] = value(a) if op == ':=' else OPS[op](value(a), value(b))
    return {k: v for k, v in env.items() if not k.startswith('%')}


def optimize(code, fold=True):
    """局部值编号。表达式表保存不可变临时量，变量赋值更新其值编号。"""
    aliases, numbers, exprs, result = {}, {}, {}, []
    next_vn = 0
    def resolve(a):
        while isinstance(a, str) and a in aliases:
            a = aliases[a]
        return a
    def vn(a):
        nonlocal next_vn
        if isinstance(a, int):
            return ('constant', a)
        if a not in numbers:
            numbers[a] = ('value', next_vn)
            next_vn += 1
        return numbers[a]
    for op, a, b, dest in code:
        a, b = resolve(a), resolve(b)
        if op == ':=':
            numbers[dest] = vn(a)  # 必须先求右侧的旧值编号。
            result.append((op, a, b, dest))
        elif fold and isinstance(a, int) and isinstance(b, int):
            aliases[dest] = OPS[op](a, b)
        else:
            key = (op, vn(a), vn(b))
            if key in exprs:
                aliases[dest] = exprs[key]
            else:
                exprs[key] = dest
                vn(dest)
                result.append((op, a, b, dest))
    return result


def naive_cse(code):
    """故意错误：用变量名字匹配表达式，忽略变量重新赋值。"""
    exprs, aliases, result = {}, {}, []
    def resolve(a):
        while isinstance(a, str) and a in aliases:
            a = aliases[a]
        return a
    for op, a, b, dest in code:
        a, b = resolve(a), resolve(b)
        key = (op, a, b)
        if op != ':=' and key in exprs:
            aliases[dest] = exprs[key]
        else:
            result.append((op, a, b, dest))
            if op != ':=':
                exprs[key] = dest
    return result


TEXTBOOK = 't := b*c; e := b*c+b*c; c := b*c+10; d := b*c+d;'


def inspect_case(source, inputs):
    ast = Parser(source).parse()
    raw = lower(ast, inputs)
    good, bad = optimize(raw), naive_cse(raw)
    reference = eval_ast(ast, inputs)
    assert execute(raw, inputs) == reference
    assert execute(good, inputs) == reference
    return {'source': source, 'inputs': inputs, 'reference': reference,
            'raw_ir': raw, 'optimized_ir': good, 'deliberately_wrong_ir': bad,
            'optimized_result': execute(good, inputs),
            'deliberately_wrong_result': execute(bad, inputs),
            'multiplications': {k: sum(q[0] == '*' for q in v)
                               for k, v in [('raw', raw), ('correct', good), ('wrong', bad)]}}


def verify():
    rng = random.Random(20260909)
    fixed = [
        ('a:=2+3*4;', {}, {'a': 14}),
        ('a:=(2+3)*4;', {}, {'a': 20}),
        ('a:=10-3-2;', {}, {'a': 5}),
        ('a:=-3*2;', {}, {'a': -6}),
        ('x:=10; y:=x+1; x:=a; z:=y+5;', {'a': 7}, {'a':7,'x':7,'y':11,'z':16}),
        ('a:=b*c+b*c; d:=b; e:=d*c+b*c;', {'b':2,'c':3}, {'b':2,'c':3,'a':12,'d':2,'e':12}),
        ('x:=x+1; y:=x+1;', {'x':3}, {'x':4,'y':5}),
        (TEXTBOOK, {'b':2,'c':3,'d':4}, {'b':2,'c':16,'d':36,'e':12,'t':6}),
    ]
    for src, inp, expected in fixed:
        assert inspect_case(src, inp)['reference'] == expected
    negatives = [('x:=2/1;', SyntaxError), ('x:=1+;', SyntaxError),
                 ('x:=(1+2;', SyntaxError), ('x:=1', SyntaxError),
                 ('1:=2;', SyntaxError), ('x:=missing+1;', NameError)]
    for src, error in negatives:
        try:
            lower(Parser(src).parse(), {})
        except error:
            pass
        else:
            raise AssertionError(f'应拒绝: {src}')
    names = ['a','b','c','d','e']
    def expr(depth):
        if depth == 0 or rng.random() < .4:
            return str(rng.randint(-5, 5)) if rng.random() < .4 else rng.choice(names)
        return '(' + expr(depth-1) + rng.choice(list(OPS)) + expr(depth-1) + ')'
    wrong_failures = 0
    for _ in range(1000):
        inputs = {n:rng.randint(-5,5) for n in names}
        src = ''.join(rng.choice(names)+':='+expr(3)+';' for _ in range(8))
        record = inspect_case(src, inputs)
        wrong_failures += record['deliberately_wrong_result'] != record['reference']
    # 教材程序覆盖小输入域；不是全体整数/全部程序的形式化证明。
    for b in range(-3,4):
        for c in range(-3,4):
            for d in range(-3,4):
                inspect_case(TEXTBOOK, {'b':b,'c':c,'d':d})
    return {'fixed_valid_cases': len(fixed), 'fixed_invalid_cases':len(negatives),
            'random_program_input_pairs':1000, 'random_seed':20260909,
            'textbook_exhaustive_inputs':343,
            'deliberately_wrong_random_mismatches': wrong_failures,
            'correct_optimizer_all_checks_passed':True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--save', type=Path, help='将可复查的结果保存为 JSON')
    args = parser.parse_args()
    record = {'provenance':'AI-authored teaching scaffold; seeded bug, not a model benchmark',
              'python':platform.python_version(), 'platform':platform.platform(),
              'demo':inspect_case(TEXTBOOK, {'b':2,'c':3,'d':4}), 'checks':verify()}
    print('教材例子:', TEXTBOOK)
    for key in ['raw_ir', 'optimized_ir', 'deliberately_wrong_ir']:
        print('\n'+key)
        for q in record['demo'][key]:
            print(q)
    print('\n正确结果:', record['demo']['reference'])
    print('故意错误的优化结果:',record['demo']['deliberately_wrong_result'])
    print('乘法次数:',record['demo']['multiplications'])
    print('检查:',record['checks'])
    if args.save:
        args.save.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')


if __name__ == '__main__':
    main()
