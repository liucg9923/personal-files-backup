# Overleaf 协作与个人论文工作流

审计时间：2026-10-17（America/Los_Angeles）。

本工作区只保留两个写作入口：一个四人 MCM/ICM 团队项目和一个个人乳房超声图像分割论文项目。资料库、实验代码、原始医学数据和模型权重继续留在本机，不复制到每个论文项目。

## 已配置的 Overleaf 项目

| 用途 | 项目 | 状态 |
|---|---|---|
| MCM/ICM 四人协作 | [MCM-ICM 团队协作主项目](https://www.overleaf.com/project/6ad312ab9bc2ef659dd45bd6) | 已将用户拥有的副本改为主协作项目；链接分享保持关闭 |
| 个人图像分割论文 | [BUS-Ultrasound-Segmentation-Paper](https://www.overleaf.com/project/6ad324f1a6adc88e171fd15a) | 已创建、写入中文 LaTeX 模板和 `refs.bib`，XeLaTeX/TeX Live 2026/自动编译已设置并通过编译 |

原先由“鸣 蒋”拥有的同名 MCM 项目仍然保留，因为它属于另一位所有者；没有归档或删除，避免影响已有协作关系。用户自己的副本已经改名为上表中的唯一主协作项目。

## MCM 协作规则

本地源文件位于 `projects/mcm-team/`，其中 `main.tex` 只负责整合，`sections/` 按工作阶段拆分，`references.bib` 是共享文献入口。四人同时工作时按章节分工，跨章节决定用 Overleaf comment 留痕。

在主项目的 Share 对话框中邀请三位队友，角色使用 `Editor`。当前不知道三位队友的 Overleaf 邮箱或用户名，因此邀请框已打开但没有代填，也没有启用“Anyone with link can edit”。

本地验收命令：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练/projects/mcm-team"
latexmk -pdf -interaction=nonstopmode main.tex
```

## 个人论文规则

个人论文继续使用现有的 `/Users/liucg/我的文件/20 科研/乳房超声实验` 作为本地研究真源；Overleaf 项目只放 LaTeX 源文件和参考文献。个人项目已验证生成 2 页 PDF，正文、公式和 U-Net 参考文献均可见。

不要上传乳腺超声原始图像、患者信息、模型权重、私有实验日志或 SSH/API 凭据。需要本地编译时，继续使用 [MacTeX + VS Code + LaTeX Workshop 工作流](</Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练/docs/LATEX_WORKFLOW.md>)。

## GitHub 与账号验证边界

Overleaf 的 GitHub Sync 入口已检查，当前 MCM 项目尚未绑定 GitHub 仓库；没有额外创建仓库，以免把实时协作论文复制成第二个远程项目。MCM 论文优先使用 Overleaf 实时协作，GitHub 只在以后确实需要时托管代码和脱敏结果。

Chrome 中出现的 GitHub `Confirm access` 是 GitHub sudo mode。验证码、Passkey、密码或二次验证必须由账户本人完成；不要把验证码、Overleaf Git token 或 GitHub token 写入项目文件、剪贴板或聊天。
