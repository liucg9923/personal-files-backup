# 文献快照目录

这个目录是研究控制根与 Zotero/Better BibTeX 之间的文件接口。`zotero-export.bib` 已由用户在 Zotero 图形界面选中 `乳房超声实验` 集合后导出；本次没有读取 Zotero 数据库，也没有启用后台自动更新。

## 约定路径

```text
references/zotero-export.bib
```

当前快照包含 8 个有实际元数据的条目，已移除 Better BibTeX 自动写入的本机附件路径和空占位条目。以后重新导出前仍应先选定研究集合，再使用 Better BibTeX 导出到该路径；建议保持 Export Notes、Export Files 和 Keep updated 关闭。

## 使用规则

- 这里的 `.bib` 是可审阅、可版本化的导出快照，不是 Zotero 数据库。
- 不要把 Zotero profile、数据库、插件目录、附件库、账号授权信息或本机绝对路径复制到这里。
- 导出文件提交前先检查 `git diff`，核对 citation key、作者、年份、题名、DOI 和文献类型。
- 个人论文可以在临时副本中引用该快照；正式项目应优先保存项目内的经审阅副本，避免依赖控制根外部路径。
- MCM/ICM 项目仍使用 `projects/mcm-team/references.bib`。从本目录挑选条目后人工复制，不要自动覆盖团队文献文件。
- 未使用的导出条目不等于论文已经引用；正文必须明确出现相应的 `\cite` 命令。

## 快速检查

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
test -s references/zotero-export.bib
rg '^@' references/zotero-export.bib
git diff --check
shasum -a 256 references/zotero-export.bib
```

如果以后重新建立工作区，`test -s` 失败表示尚未完成 Zotero GUI 导出；不要通过读取 Zotero 数据库来绕过这个步骤。

## LaTeX 接口示例

BibLaTeX + Biber：

```latex
\addbibresource{../../references/zotero-export.bib}
```

MCM 的 natbib/BibTeX：

```text
projects/mcm-team/references.bib
```

完整流程、GUI 操作和边界见 [`docs/ZOTERO_WORKFLOW.md`](../docs/ZOTERO_WORKFLOW.md)。
