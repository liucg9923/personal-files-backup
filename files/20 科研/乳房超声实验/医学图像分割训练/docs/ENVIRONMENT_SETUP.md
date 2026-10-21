# 环境配置记录

## 已完成的本地增量配置

先检查了已有环境，再复用 `医学图像分割训练/.venv-research`。没有卸载、升级系统 Python、修改 VS Code 用户配置，也没有覆盖原有科研代码。

- 已确认 PyTorch 2.12.0、torchvision 0.27.0、JupyterLab、科学计算库和 OpenCV 已存在。
- 通过李沐老师官方安装页下载并解压 `d2l-zh-2.0.0.zip` 到 `d2l/`，保留 `pytorch/`、`mxnet/`、`tensorflow/`、`paddle/` 四套原始 Notebook。
- 通过 PyPI 官方 wheel 安装 `d2l==1.0.3`，使用 `--no-deps`，因为现有环境已包含其核心运行依赖；这一版本是现代辅助包，书中历史组合 `d2l==0.17.6` 没有覆盖现有环境。
- 当前已确认 `albumentations==2.0.8`、`tensorboard==2.21.0`、`timm==1.0.30`、`einops==0.8.2` 已存在；在用户确认后又安装了 `monai==1.6.1` 和 `mlflow==3.17.1`。MLflow 使用本地 SQLite tracking backend，不连接外部服务。
- `pip check` 仍会报告 d2l 的历史精确版本声明与现代 NumPy/Pandas/SciPy 组合不一致，以及 TensorBoard/Albumentations 的部分声明依赖缺失；本项目保留现有可运行的现代科学栈，不为消除声明差异而降级 PyTorch 依赖。

运行本地检查：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
source .venv-research/bin/activate
python scripts/verify_environment.py
python scripts/smoke_test_unet.py --device cpu

# 当前 Apple Silicon 会优先选择 MPS；Jupyter 入口使用模块调用，避免旧 shebang：
./.venv-research/bin/python -m jupyter lab

# 本地 MLflow DEMO（只使用合成数据，结果明确标记为 DEMO）：
MLFLOW_DISABLE_AGENT_HINT=1 ./.venv-research/bin/python scripts/mlflow_demo.py \
  --tracking-dir research_env/mlruns --device auto
```

## 逻辑环境边界

当前 `.venv-research` 是已经存在且可运行的科研环境，文档把它作为 `seg-research` 的本地实现。`d2l-modern` 的依赖清单单独记录在 `envs/d2l-modern-macos.yml`；在网络可达后应新建独立环境并注册 Jupyter kernel，不能把旧教材依赖回装进科研环境。

AutoDL 两台机器应分别创建同名但物理隔离的 `d2l-modern` 和 `seg-research`。PyTorch 的 CUDA wheel 必须根据每台机器实际 `nvidia-smi` 和 Python 版本选择；不能把 Mac ARM64 锁文件直接用于 Linux CUDA。

## 不自动执行的动作

本轮没有升级 NVIDIA 驱动、安装完整 CUDA Toolkit、修改 base 环境、开关机、续租、重建实例、开放公网 Jupyter 或上传真实医学图像。它们要么超出环境安装范围，要么需要实时硬件/安全信息和额外授权。

