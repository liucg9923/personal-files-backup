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
| MPS | `torch.backends.mps.is_built()` 为真；当前 `is_available()` 为假，设备数为 0 |
| VS Code | 1.141.0 arm64；Python、Jupyter、Pylance、Remote-SSH 扩展已存在 |
| 默认 VS Code 解释器 | `${workspaceFolder}/.venv-research/bin/python` |
| SSH | 已有 `autodl-new4090`、`autodl`/`search`、`autodl-vgpu` 等别名和密钥；没有修改 |

当前项目 `train.py` 和模型文件还需要 `timm`、`einops`；任务书要求的 Albumentations、TensorBoard 也尚未安装。受限环境下访问 PyPI 时 DNS 失败，所以没有用不可靠的第三方安装脚本或破坏现有环境。

## AutoDL 控制台（当前页面已核验，SSH 尚未核验）

当前页面显示两台运行中的北京 B 区实例，均为 RTX 4090 × 1、无卡模式、按量计费：

| 实例 | 当前页面状态 | 磁盘占用 | 驱动/CUDA 提示 |
|---|---|---|---|
| `1a6545bae8-f9dbe49f`，乳房超声图像分割全 | 运行中、无卡模式 | 系统盘 4.45%，数据盘 0.00% | GPU 驱动 595.71.05，CUDA ≤ 13.2（主机提示） |
| `rtgh0xprc8-af64d4d9`，乳腺超声图像分割 | 运行中、无卡模式 | 系统盘约 5.07%，数据盘 1.40% | 同一页面分区，仍需 SSH 实测 |

用户已提供第一台的当前入口：`root@connect.bjb1.seetacloud.com`，端口 `32211`。现有密钥别名 `autodl-new4090` 与这个入口一致，但本轮本机 DNS 无法解析该域名，因此尚未声称 SSH 通过。第二台当前 HostName/Port 未从页面的掩码文本中获得，不能根据旧记录猜测。

## 兼容性判断

Mac 端用于阅读 Notebook、编辑代码和小型 CPU/MPS 实验；当前 MPS 不可用，CPU 验收仍可运行。项目训练代码直接调用 `.cuda()`，真实训练应部署到 Linux CUDA 环境。云机的 `nvidia-smi`、`torch.version.cuda`、Conda 环境、`/root/autodl-tmp` 挂载和现有服务必须在 SSH 连接恢复后分别审计。

