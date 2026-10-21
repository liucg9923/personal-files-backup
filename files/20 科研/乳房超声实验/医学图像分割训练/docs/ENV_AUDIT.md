# 安装前环境审计

审计时间：2026-10-15（America/Los_Angeles）。来源分为本机只读命令、AutoDL 控制台当前页面和用户提供的 SSH 入口；旧审计报告中的数值没有当作当前云机状态。

## Mac（已核验）

| 项目 | 当前证据 |
|---|---|
| 系统/架构 | macOS 27.0.1，Apple Silicon，`arm64` |
| 默认 `python3` | uv 管理的 CPython 3.14.7，未装 PyTorch/Jupyter/NumPy |
| Conda | `/opt/homebrew/bin/conda`，conda 26.1.1，mamba 2.5.0 |
| 现有研究环境 | `.venv-research`，Python 3.12.13 |
| 研究环境核心 | torch 2.12.0、torchvision 0.27.0、NumPy 2.4.6、Pandas 3.0.3、SciPy 1.17.1、JupyterLab 4.5.8、ipykernel 7.3.0 |
| MPS | `torch.backends.mps.is_built()` 和 `is_available()` 均为真；合成 U-Net smoke test 已在 MPS 通过 |
| VS Code | 1.141.0 arm64；Python、Jupyter、Pylance、Remote-SSH 扩展已存在 |
| 默认 VS Code 解释器 | `${workspaceFolder}/.venv-research/bin/python` |
| SSH | 已有 `autodl-new4090`、`autodl`/`search`、`autodl-vgpu` 等别名和密钥；没有修改 |

当前研究环境已确认 `albumentations==2.0.8`、`tensorboard==2.21.0`、`timm==1.0.30`、`einops==0.8.2`，并已按确认安装 `monai==1.6.1`、`mlflow==3.17.1`。MLflow 使用项目内 SQLite tracking backend；没有使用第三方安装脚本。

## AutoDL 控制台（当前页面已核验，SSH 尚未核验）

当前页面显示两台运行中的北京 B 区实例，均为 RTX 4090 × 1、无卡模式、按量计费：

| 实例 | 当前页面状态 | 磁盘占用 | 驱动/CUDA 提示 |
|---|---|---|---|
| `1a6545bae8-f9dbe49f`，乳房超声图像分割全 | 运行中、无卡模式 | 系统盘 4.45%，数据盘 0.00% | GPU 驱动 595.71.05，CUDA ≤ 13.2（主机提示） |
| `rtgh0xprc8-af64d4d9`，乳腺超声图像分割 | 运行中、无卡模式 | 系统盘约 5.07%，数据盘 1.40% | 同一页面分区，仍需 SSH 实测 |

用户已提供第一台的当前入口：`root@connect.bjb1.seetacloud.com`，端口 `32211`。现有密钥别名 `autodl-new4090` 与这个入口一致，但本轮本机 DNS 无法解析该域名，因此尚未声称 SSH 通过。第二台当前 HostName/Port 未从页面的掩码文本中获得，不能根据旧记录猜测。

## 兼容性判断

Mac 端用于阅读 Notebook、编辑代码和小型 CPU/MPS 实验；现有旧训练代码仍直接调用 `.cuda()`，需要使用控制工作区的 device abstraction 改造后才适合真实训练。云机的 `nvidia-smi`、`torch.version.cuda`、Conda 环境、`/root/autodl-tmp` 挂载和现有服务必须在 SSH 连接恢复后分别审计。

## 2026-10-17 阶段 1 增量

- 已确定 `../rufangchaoshengtxfg/BUS-UCLM` 为当前完整数据源；未复制或删除原始图像。
- 已在本目录初始化本地 Git 控制根；没有配置远程，也没有推送。
- 已生成 `research_env/manifests/canonical_inventory_2026-10-17.json` 和候选分组切分清单。
- 原始数据、虚拟环境、MLflow 数据库/工件、结果和权重均被 Git 忽略。
- 已实现 `research_env/runtime/device.py` 和 `scripts/mlflow_demo.py`；合成 MPS smoke test 与本地 MLflow DEMO 均通过。

