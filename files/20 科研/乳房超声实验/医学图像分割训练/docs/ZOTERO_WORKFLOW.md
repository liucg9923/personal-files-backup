# Zotero / Better BibTeX / LaTeX 接口规范

更新时间：2026-10-17（America/Los_Angeles）

本文定义本地研究控制根与 Zotero 文献库之间的文件接口和人工操作边界。本轮由用户在可见的 Zotero 界面中选择 `乳房超声实验` 集合并授权一次性导出；没有读取 Zotero 数据库、没有修改 Zotero 原库，也没有启用后台自动更新。

## 1. 项目边界

控制根为：

```text
/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练
```

建议使用下面的单向接口：

```text
Zotero collection
    └─ Better BibTeX GUI export
       └─ references/zotero-export.bib
          ├─ 人工审阅后供个人医学论文使用
          └─ 人工挑选条目后复制到 MCM 项目的 references.bib
```

`references/zotero-export.bib` 是可追踪的本地导出快照，不是 Zotero 数据库本身。不要把 Zotero 数据库目录、profile、插件缓存或附件库放进这个控制根，也不要把它们提交到 Git。

当前项目的文献入口分开维护：

| 项目 | 当前入口 | 编译链 | 处理规则 |
|---|---|---|---|
| 个人图像分割论文的本地验证模板 | `research_env/latex/biblatex-template/refs.bib` | XeLaTeX + Biber | 仅用于验证 `biblatex` 接口；不要自动覆盖现有模板 |
| 四人 MCM/ICM 项目 | `projects/mcm-team/references.bib` | pdfLaTeX + natbib/BibTeX | 只加入已经人工核验且确实引用的条目 |
| 个人 BUS 正式 Overleaf 项目 | 云端项目中的 `refs.bib` | Overleaf 当前 XeLaTeX 设置 | 在正式项目连接前，先在 Practice/本地模板验收 |

不要让 Zotero 导出直接覆盖 `projects/mcm-team/references.bib` 或正式论文项目中的 `refs.bib`。团队文献和个人论文文献属于不同协作边界。

## 2. 导出文件约定

推荐的导出目标是：

```text
references/zotero-export.bib
```

推荐的 Better BibTeX 选项（由用户在 Zotero 界面选择）：

1. 格式选择 **Better BibTeX**，不要选择只适合一次性复制的临时格式。
2. 选择目标集合，而不是整个个人库。建议先建立一个与研究主题对应的集合，例如 `BUS-Ultrasound-Segmentation`；集合名称以用户的实际 Zotero 结构为准。
3. 如果启用 **Keep updated / 自动更新**，只把更新范围限定为该集合，并确认导出路径是上面的项目内路径。
4. 使用稳定 citation key。不要在正文中使用自动变化的数字序号作为源文件引用键。
5. 导出后先检查 diff，再决定是否提交 `zotero-export.bib`。自动更新不等于自动接受：作者、年份、标题、DOI 和文献类型仍需人工复核。

本轮已完成一次性导出：`references/zotero-export.bib` 包含 8 个有实际元数据的条目，未导出笔记、附件文件或后台自动更新。Better BibTeX 生成的本机附件 `file` 字段和一个空占位条目已从项目快照中移除，避免路径泄露和无效引用。

## 3. 引用键与正文接口

### BibLaTeX + Biber（个人论文推荐）

在论文的主文件中使用相对路径：

```latex
\usepackage[backend=biber,style=gb7714-2015]{biblatex}
\addbibresource{../../references/zotero-export.bib}
```

相对路径应以主 `.tex` 所在目录为基准。若正式论文项目具有独立的 `references/` 目录，优先把经审阅的快照复制到该项目内，再使用项目内相对路径，减少跨项目依赖。

文中引用示例：

```latex
经典 U-Net 架构可用于医学图像分割\cite{ronneberger2015unet}。
```

### natbib + BibTeX（MCM 项目当前模板）

MCM 当前入口仍然是：

```latex
\usepackage[numbers,sort&compress]{natbib}
...
\bibliographystyle{plainnat}
\bibliography{references}
```

从 Zotero 快照中加入条目时，先人工复制需要的 entry 到 `projects/mcm-team/references.bib`，再在章节文件中使用 `\citep{key}` 或 `\citet{key}`。不要让团队项目直接依赖控制根外部的绝对路径。

## 4. 用户在 Zotero 中启用接口的步骤

以下步骤记录本轮已经完成的用户可见操作；以后重新导出时仍应保持相同边界，不要把 Zotero 数据库、账号信息或附件发到聊天中。

1. 打开 Zotero，确认 Better BibTeX 扩展已经启用。
2. 创建或选中研究集合。先从少量已核验文献开始，不要立即导出整个库。
3. 在集合上执行 Better BibTeX 导出，目标选择控制根下的 `references/zotero-export.bib`。
4. 如果选择自动更新，确认 Zotero 能在该路径写文件，并保留 Zotero 界面中的集合与导出设置截图或文字记录。
5. 在终端检查文件，不要打开或复制 Zotero 数据库：

   ```bash
   cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
   test -s references/zotero-export.bib
   rg '^@|^\s*title\s*=|^\s*author\s*=|^\s*year\s*=' references/zotero-export.bib
   git diff -- references/zotero-export.bib
   ```

6. 逐条检查新增或修改的 citation key、作者、年份、标题、DOI、期刊/会议字段和文献类型。
7. 只把真实引用的条目接入论文项目。未使用的导出条目可以留在快照中，但不要据此宣称论文已经引用这些文献。

## 5. 本地编译与验收

导出快照出现后，先在验证模板中编译：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练/research_env/latex/biblatex-template"
latexmk -xelatex -interaction=nonstopmode -file-line-error -synctex=1 main.tex
```

如果使用控制根的导出文件，先在一个临时副本中修改 `\addbibresource{...}`，不要直接修改正式项目。成功标准是：

- Biber 能够完成且日志中没有 `cannot find` 或 `missing` 的 `.bib` 文件错误；
- 正文中的 citation key 都能解析；
- 参考文献列表出现，作者、年份、标题和 DOI 格式合理；
- `build/main.pdf` 能被 `pdfinfo`/VS Code 预览打开；
- `git diff --check` 无空白错误。

当前 macOS 上系统 Biber universal launcher 有兼容性问题，模板通过项目级 `research_env/tools/biber-arm64` 调用 arm64 wrapper。不要用系统包管理器覆盖这个 wrapper，也不要修改 `/Library/TeX/texbin/`。

## 6. 可追溯性与提交规则

当导出快照经过审阅后，建议在同一次提交中记录：

- `references/zotero-export.bib` 的内容变更；
- 导出日期和使用的 Zotero/Better BibTeX 版本；
- 对应的论文项目或实验 Run ID；
- 需要时记录快照 SHA-256：

  ```bash
  shasum -a 256 references/zotero-export.bib
  ```

不记录：

- Zotero 数据库路径和数据库文件；
- 登录信息、token、密码、cookies 或私钥；
- 不必要的个人附件和本地绝对路径；
- 未经脱敏的患者信息。

如果 `zotero-export.bib` 含有仅限个人库使用的笔记或附件链接，先在 Zotero/Better BibTeX 导出选项中排除它们，再考虑提交。普通公开 DOI、作者和题名可以进入文献快照，但仍应遵守目标期刊和数据许可要求。

## 7. 故障排查边界

- **文件没有出现**：先由用户在 Zotero 中检查集合、导出路径和写入权限；不要通过读取 Zotero 数据库猜测集合。
- **Biber 找不到文件**：检查 `\addbibresource` 相对路径和主文件目录，确认文件名大小写一致。
- **citation key 重复**：在 Zotero/Better BibTeX 中调整 key 后重新导出，并在 diff 中确认正文引用同步更新。
- **条目字段不完整**：回到 Zotero 原条目补齐作者、年份、标题、期刊/会议、卷期页码或 DOI，再重新导出。
- **团队项目编译失败**：确认 MCM 使用 natbib/BibTeX，不能直接把 `biblatex` 的导言区配置复制过去。
- **Overleaf 编译失败**：先在本地 Practice/模板复现；确认上传了 `.bib`、图片和样式文件，再检查 Overleaf 的编译器与本地是否一致。

本接口只负责“文献库 → `.bib` 快照 → LaTeX”的结构连接。它不会自动决定论文引用哪些文献，也不会替代作者对文献内容、许可和研究结论的核验。
