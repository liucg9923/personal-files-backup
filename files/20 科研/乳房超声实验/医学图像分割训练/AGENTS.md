# 医学图像分割研究控制根

## 目录边界

- 本目录是研究流程的控制面：配置、脚本、文档、manifest 和可复现实验入口可以进入 Git。
- 当前 canonical 数据与历史代码源位于相邻目录 `../rufangchaoshengtxfg`。
- 原始医学图像、掩膜、虚拟环境、MLflow 数据库/工件、日志、结果图和模型权重不进入 Git。
- `../历史副本_20260930`（原 `../乳房超声实验`）是历史副本；未经单独审计，不删除、覆盖或继续维护第二套训练源。

## 运行约定

- 使用 `.venv-research/bin/python`，不要使用全局 uv Python 3.14，也不要混用 conda `dl` 环境。
- Jupyter 使用 `.venv-research/bin/python -m jupyter lab`，避免旧 kernelspec 的历史绝对路径。
- 设备选择使用 `research_env.runtime.device.select_device("auto")`；不要在新代码中直接写死 `.cuda()`。
- 运行真实医学数据前，先确认 manifest、分组切分、数据路径和 Run ID；合成 DEMO 必须显式标记为 `DEMO`。

## 安全与复现

- 不把 token、密码、SSH 私钥、`.env` 或账号授权写入代码、日志、manifest 或 Git。
- 不执行来源不明仓库的安装脚本。
- 不启动长时间训练、不上传医学数据、不配置远程仓库，除非已有明确的阶段授权和可回滚方案。
- 任何论文指标必须能追溯到代码版本、配置、split manifest、数据清单和 MLflow Run ID。
