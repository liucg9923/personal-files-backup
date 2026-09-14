# PPI ΔΔG Research

蛋白质-蛋白质相互作用突变效应预测（PPI ΔΔG）的研究仓库，基准数据集 SKEMPI v2.0。

合作者：Chester（liucg9923） + 李哥

## 目录速览

| 目录 | 用途 |
|------|------|
| [`papers/`](papers/) | 12 篇相关论文的阅读笔记（四件套格式：主任务 + 辅助状态 + loss + 可迁移哲学）|
| [`ideas/`](ideas/) | 创新点 idea board，按提出日期归档 |
| [`baselines/`](baselines/) | baseline 复现（patch 模式：不 vendor upstream，存改动 diff + setup 脚本）|
| [`models/`](models/) | 自研模型迭代（v0/v1/v2…）|
| [`experiments/`](experiments/) | 每次实验的记录（日期+结果+log 路径）|
| [`scripts/`](scripts/) | 通用工具脚本（log 解析、可视化等）|
| [`docs/`](docs/) | 复现报告、与李哥的讨论 notes |

## 投稿目标

| 场地 | 截止 | 备注 |
|------|------|------|
| AAAI 2027 | 2026-08 | 方向空白，本科生友好 |
| ICLR 2027 | 2026-09~10 | MAPE-PPI / PPIFormer / Light-DDG 主战场 |
| NeurIPS 2026 | 2026-05 | RDE-Network / DiffAffinity 系列 |
| ICML 2027 | 2027-01 | Prompt-DDG 同会场 |

## 当前进度

- [x] 12 篇推荐论文调研、投稿场地分析
- [x] Prompt-DDG (ICML 2024) 复现环境搭建（M4 Pro + MPS）
- [ ] Prompt-DDG 完整训练（M4 Pro 约 38 小时 / 等 5090 一晚）
- [ ] DGCddG 复现（备选 baseline）
- [ ] 自研 idea v0

## 环境

- Mac M4 Pro（24GB 统一内存，MPS 加速）— 当前主开发机
- 5090 服务器 — 后期接入

详见 [`baselines/prompt-ddg/setup.sh`](baselines/prompt-ddg/setup.sh)。
