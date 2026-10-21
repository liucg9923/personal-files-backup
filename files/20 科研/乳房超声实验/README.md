# 乳腺超声病灶分割

更新时间：2026-10-20

| 目录 | 内容 |
|---|---|
| [医学图像分割训练](医学图像分割训练/README.md) | 研究控制根：配置、脚本、manifest、MLflow、LaTeX 链路和 `.venv-research` 环境（Git） |
| `rufangchaoshengtxfg` | canonical 训练代码 `train.py`、`models/`、BUS-UCLM 数据和各模型结果目录（Git） |
| 论文写作 | 论文草稿（md/docx）、早期报告、基础模型实验结果、U-Net 中文翻译 |
| [文献](文献/图像分割领域与乳腺超声实验综述.md) | 核心论文、补充论文、综述和 Zotero 导出 `My Library` |
| 历史副本_20260930 | 9/30 的旧代码快照（含 10/4 未入库的 `train.py` 改动），只读保留 |
| mlruns | 10/17 在本目录运行产生的一次 MLflow 记录，未迁移 |

## 注意

- `医学图像分割训练` 通过相对路径 `../rufangchaoshengtxfg` 读取代码和数据；两者需保持同级、名称不变。
- `.venv-research` 的命令行脚本和 Jupyter 内核 `seg-research` 写死了当前绝对路径，移动目录前需要重建环境。
- `医学图像分割训练` 根部的 4 个论文 PDF 是 `论文学习指导手册.md` 引用的本地副本，与 `文献/` 中的规范命名版本内容相同。
