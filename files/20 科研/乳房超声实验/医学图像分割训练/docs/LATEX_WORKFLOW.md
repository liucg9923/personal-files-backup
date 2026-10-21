# MacTeX + VS Code + LaTeX Workshop 工作流

审计时间：2026-10-16（America/Los_Angeles）。

## 当前状态

本机已经具备完整的本地 LaTeX 工作流：

| 组件 | 状态 | 当前证据 |
|---|---|---|
| MacTeX/TeX Live | 通过 | `/Library/TeX/texbin/`，TeX Live 2026 |
| XeLaTeX | 通过 | `XeTeX 3.141592653-2.6-0.999998` |
| pdfLaTeX/LuaLaTeX | 通过 | 命令位于 `/Library/TeX/texbin/` |
| latexmk | 通过 | 4.88 |
| Biber | 通过（项目兼容 wrapper） | `/Library/TeX/texbin/biber` 本体存在；项目通过 `research_env/tools/biber-arm64` 调用 arm64 薄二进制 |
| VS Code | 通过 | 1.141.0，Apple Silicon arm64 |
| LaTeX Workshop | 通过 | `james-yu.latex-workshop` 已安装 |
| 中文论文模板 | 已配置 | `research_env/latex/chinese-paper-template/` |
| BibLaTeX 模板 | 已配置 | `research_env/latex/biblatex-template/` |

不需要重新安装 MacTeX、VS Code 或 LaTeX Workshop。当前项目原本已经有 LaTeX Workshop 的 XeLaTeX 和 pdfLaTeX recipe；本轮补充了保存时自动编译、默认使用上次 recipe、临时文件清理规则，并把两个 tool 的 `cwd` 固定为当前 `.tex` 所在目录，确保对应的 `.latexmkrc` 会被加载。随后修复了新 macOS 上 `STHeiti` 字体别名缺失的问题，并为 macOS 27 上失效的 Biber universal launcher 加入了项目级 arm64 wrapper。

## 推荐打开方式

打开整个项目文件夹：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
code .
```

然后打开一个模板的 `main.tex`。中文论文模板使用 XeLaTeX；文献模板使用 XeLaTeX + Biber。

在 VS Code 中按 `Command + Shift + P`，运行 `LaTeX Workshop: Build LaTeX project`。PDF 会显示在 VS Code 标签页中，编译产物放在各模板自己的 `build/` 目录。

## 命令行等价操作

中文模板：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练/research_env/latex/chinese-paper-template"
latexmk -xelatex main.tex
open build/main.pdf
```

BibLaTeX 模板：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练/research_env/latex/biblatex-template"
latexmk -xelatex main.tex
open build/main.pdf
```

`.latexmkrc` 会让 `latexmk` 自动重复 XeLaTeX；BibLaTeX 模板的 `.latexmkrc` 调用 `research_env/tools/biber-arm64`，该脚本只在用户缓存目录中用系统 `lipo -thin arm64` 提取本机切片，不修改 `/Library/TeX/texbin/`。不要只运行一次 `xelatex` 来判断参考文献是否完成。

## 本轮验收结果

以下命令已在本机实际运行并返回成功：

| 模板 | 命令 | 结果 |
|---|---|---|
| 中文 XeLaTeX | `latexmk -xelatex -interaction=nonstopmode -file-line-error -synctex=1 -outdir=build main.tex` | 通过，生成 2 页 `build/main.pdf` |
| BibLaTeX + Biber | 同上 | 通过，生成 1 页 `build/main.pdf`，参考文献已由 Biber 处理 |
| 传统 pdfLaTeX+CJK | `latexmk -pdf -interaction=nonstopmode -file-line-error -synctex=1 -outdir=build main.tex` | 通过，生成 1 页 `build/main.pdf` |

生成的三个 PDF 均可被 `pdfinfo` 读取；`pdftotext` 也确认了中文正文、公式示例和 BibLaTeX 参考文献内容。直接运行系统 `/Library/TeX/texbin/biber --version` 在本机仍会触发 `lipo -extract_family` 兼容性错误；这是 TeX Live universal launcher 与当前 macOS `lipo` 参数的兼容问题。项目模板已经绕开这个入口，因此 VS Code/LaTeX Workshop 的 BibLaTeX 构建可用。

## 当前字体修复

旧版 ctex macOS fontset 会寻找 `STHeiti`。当前系统默认路径会触发 `STHeiti cannot be found`，所以两个 XeLaTeX 中文模板使用 `fontset=none`，并显式设置 `Songti SC`（正文/等宽）与 `PingFang SC`（无衬线），不依赖旧字体别名。

## 日常文件分工

编辑和版本管理：`main.tex`、`refs.bib`、图片和自定义样式文件。编译生成的 `build/` 内容用于查看 PDF，临时文件可以用：

```bash
latexmk -c
```

不要把 SSH 私钥、密码、API token、原始医学数据或模型权重放进 LaTeX 项目目录。
