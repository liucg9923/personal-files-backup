SHELL := /bin/zsh
PYTHON := .venv/bin/python
PIP := .venv/bin/pip
TOOLS := 06_环境与工具/本机脚本
DB_LAB := 04_数据库练习/01_三级模式与数据独立性
TEXTBOOK_ENV := 06_环境与工具/教材题目专用环境
TEXTBOOK_LAB := 03_编译实验/00_教材同步实验

.PHONY: env check test resources clean open db-three-schema textbook-check textbook-test textbook-demo lexer-demo vm-check 环境 检查 测试 下载资源 打开 数据库实验 教材检查 教材测试 教材示例 词法示例 虚拟机检查

env:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

check:
	zsh "$(TOOLS)/检查本机环境.sh"

test:
	source "$(TOOLS)/加载本机环境.sh" && PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -m pytest

textbook-check:
	zsh "$(TEXTBOOK_ENV)/检查教材环境.sh"

textbook-test:
	source "$(TOOLS)/加载本机环境.sh" && PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -m pytest "$(TEXTBOOK_LAB)/测试"

textbook-demo:
	zsh "$(TEXTBOOK_ENV)/运行教材示例.sh"

lexer-demo:
	source "$(TOOLS)/加载本机环境.sh" && tmpdir=$$(mktemp -d) && trap 'find "$$tmpdir" -depth -delete' EXIT && flex -o "$$tmpdir/教材词法器.c" "$(TEXTBOOK_LAB)/01_词法分析/教材小语言.l" && clang -Wno-unused-function "$$tmpdir/教材词法器.c" -o "$$tmpdir/教材词法器" && "$$tmpdir/教材词法器" < "$(TEXTBOOK_LAB)/01_词法分析/示例程序.snl"

vm-check:
	ssh -o ConnectTimeout=10 vm 'cd ~/compiler-lab && make check && make test'

resources:
	zsh "$(TOOLS)/下载课程资源.sh"

open:
	code .

db-three-schema:
	python3 "$(DB_LAB)/运行实验.py"

clean:
	find . -name "__pycache__" -type d -prune -exec find {} -depth -delete \;

环境: env
检查: check
测试: test
下载资源: resources
打开: open
数据库实验: db-three-schema
教材检查: textbook-check
教材测试: textbook-test
教材示例: textbook-demo
词法示例: lexer-demo
虚拟机检查: vm-check

TINY_LAB := 03_编译实验/07_三层模型学习环境
TINY_PYTHON := .venv/bin/python

.PHONY: tiny-demo tiny-test

tiny-demo:
	@source "06_环境与工具/本机脚本/加载本机环境.sh" && $(TINY_PYTHON) "$(TINY_LAB)/tiny/cli.py" "$(TINY_LAB)/examples/factorial.tiny" --input 5 --dump tokens ast symbols ir tm --run

tiny-test:
	@source "06_环境与工具/本机脚本/加载本机环境.sh" && PYTHONDONTWRITEBYTECODE=1 $(TINY_PYTHON) -m pytest "$(TINY_LAB)/tests"
