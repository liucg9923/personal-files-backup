#!/usr/bin/env zsh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$ROOT/06_环境与工具/本机脚本/加载本机环境.sh" >/dev/null

download() {
  local url="$1"
  local dest="$2"
  mkdir -p "$(dirname "$dest")"
  if [[ -s "$dest" ]]; then
    echo "skip $(basename "$dest")"
  else
    echo "download $(basename "$dest")"
    curl -L --fail --retry 3 --connect-timeout 20 -o "$dest" "$url"
  fi
}

download_ocw_pdf() {
  local page="$1"
  local dest="$2"
  local html pdf
  html="$(curl -L -s "https://ocw.mit.edu${page}")"
  pdf="$(printf "%s" "$html" | perl -ne 'if(/href="([^"]+\.pdf)"/){ print $1; exit }')"
  if [[ -z "$pdf" ]]; then
    echo "Could not find PDF on $page"
    return 1
  fi
  download "https://ocw.mit.edu${pdf}" "$dest"
}

course_root="$ROOT/02_教材与课程/公开课程"
stanford="$course_root/02_斯坦福CS143"
mit2010="$course_root/03_MIT6.035/02_2010春季版"
mit2005="$course_root/03_MIT6.035/01_2005秋季版"
llvm="$course_root/04_LLVM语言实现教程"

echo "\n== Stanford CS143 =="
download "https://web.stanford.edu/class/cs143/" "$stanford/00_课程信息/课程主页.html"
download "https://web.stanford.edu/class/cs143/syllabus.html" "$stanford/00_课程信息/教学大纲.html"
pa_names=(作业1-词法分析.pdf 作业2-语法分析.pdf 作业3-语义分析.pdf 作业4-MIPS代码生成.pdf 作业5-扩展挑战.pdf)
for n in {1..5}; do
  download "https://web.stanford.edu/class/cs143/handouts/PA${n}.pdf" "$stanford/02_编程作业/${pa_names[$n]}"
done
wa_names=(练习1-正则语言与词法分析 练习2-上下文无关文法与语法分析 练习3-语义分析与类型系统 练习4-代码生成与优化)
for n in {1..4}; do
  download "https://web.stanford.edu/class/cs143/handouts/WA${n}.pdf" "$stanford/03_书面作业/${wa_names[$n]}.pdf"
  download "https://web.stanford.edu/class/cs143/handouts/WA${n}sol.pdf" "$stanford/03_书面作业/${wa_names[$n]}-参考答案.pdf"
done
download "https://web.stanford.edu/class/cs143/materials/cool-manual.pdf" "$stanford/04_COOL语言资料/COOL语言参考手册.pdf"
download "https://web.stanford.edu/class/cs143/materials/cool-tour.pdf" "$stanford/04_COOL语言资料/COOL辅助代码导览.pdf"
download "https://web.stanford.edu/class/cs143/materials/cool-runtime.pdf" "$stanford/04_COOL语言资料/COOL运行时系统.pdf"
download "https://web.stanford.edu/class/cs143/materials/SPIM_Manual.pdf" "$stanford/04_COOL语言资料/SPIM模拟器手册.pdf"
lecture_names=(
  第01讲-编译器概览.pdf 第02讲-语言设计与COOL概览.pdf 第03讲-词法分析.pdf
  第04讲-词法分析的实现.pdf 第05讲-语法分析导论.pdf 第06讲-错误处理与递归下降.pdf
  第07讲-自顶向下语法分析.pdf 第08讲-自底向上语法分析.pdf 第09讲-语义分析与类型检查一.pdf
  第10讲-类型检查二.pdf 第11讲-运行时环境.pdf 第12讲-代码生成.pdf 第13讲-COOL操作语义.pdf
  第14讲-中间代码与局部优化.pdf 第15讲-全局优化.pdf 第16讲-寄存器分配.pdf
  第17讲-自动内存管理.pdf 第18讲-课程总结.pdf
)
for n in {01..18}; do
  index=$((10#$n))
  download "https://web.stanford.edu/class/cs143/lectures/lecture${n}.pdf" "$stanford/01_课程讲义/${lecture_names[$index]}" || echo "skip missing Stanford lecture${n}.pdf"
done

echo "\n== MIT 6.035 Spring 2010 =="
download "https://ocw.mit.edu/courses/6-035-computer-language-engineering-spring-2010/" "$mit2010/课程主页.html"
download "https://ocw.mit.edu/courses/6-035-computer-language-engineering-spring-2010/pages/syllabus/" "$mit2010/教学大纲.html"
download "https://ocw.mit.edu/courses/6-035-computer-language-engineering-spring-2010/pages/projects/" "$mit2010/项目页面.html"
download_ocw_pdf "/courses/6-035-computer-language-engineering-spring-2010/resources/mit6_035s10_athena/" "$mit2010/Athena与Java工具说明.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-spring-2010/resources/mit6_035s10_overview/" "$mit2010/项目总览.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-spring-2010/resources/mit6_035s10_decaf/" "$mit2010/Decaf语言规范.pdf"

echo "\n== MIT 6.035 Fall 2005 =="
download "https://ocw.mit.edu/courses/6-035-computer-language-engineering-sma-5502-fall-2005/" "$mit2005/课程主页.html"
download "https://ocw.mit.edu/courses/6-035-computer-language-engineering-sma-5502-fall-2005/pages/projects/" "$mit2005/项目页面.html"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/project_overview/" "$mit2005/项目总览.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/decaf_spec/" "$mit2005/Decaf语言规范.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/scannerparser_pr/" "$mit2005/词法与语法分析项目.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/semantics_proj/" "$mit2005/语义分析项目.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/codegen_project/" "$mit2005/代码生成项目.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/x86_64_guide/" "$mit2005/x86-64体系结构指南.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/dataflow_project/" "$mit2005/数据流优化项目.pdf"
download_ocw_pdf "/courses/6-035-computer-language-engineering-sma-5502-fall-2005/resources/lowlevel_project/" "$mit2005/底层优化与寄存器分配项目.pdf"

echo "\n== LLVM Kaleidoscope =="
download "https://llvm.org/docs/tutorial/" "$llvm/教程主页.html"
llvm_names=(第01章-教程简介与词法分析.html 第02章-语法分析与抽象语法树.html 第03章-生成LLVM中间代码.html 第04章-即时编译与优化.html 第05章-控制流.html 第06章-用户自定义运算符.html 第07章-可变变量.html 第08章-生成目标文件.html 第09章-调试信息.html 第10章-总结与扩展.html)
for n in {1..9}; do
  download "https://llvm.org/docs/tutorial/MyFirstLanguageFrontend/LangImpl0${n}.html" "$llvm/${llvm_names[$n]}" || true
done
download "https://llvm.org/docs/tutorial/MyFirstLanguageFrontend/LangImpl10.html" "$llvm/${llvm_names[10]}" || true

echo "\nResources downloaded under:"
echo "$course_root"
