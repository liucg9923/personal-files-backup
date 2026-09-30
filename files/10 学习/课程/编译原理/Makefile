SHELL := /bin/zsh

# 根目录只做入口转发，实际课程资料仍保留在 暂存资料/。
.PHONY: 学习环境 tiny-demo tiny-test test 教材检查 教材测试 检查

学习环境 tiny-demo:
	@$(MAKE) -C 暂存资料 tiny-demo

tiny-test:
	@$(MAKE) -C 暂存资料 tiny-test

test:
	@$(MAKE) -C 暂存资料 test

教材检查 检查:
	@$(MAKE) -C 暂存资料 textbook-check

教材测试:
	@$(MAKE) -C 暂存资料 textbook-test
