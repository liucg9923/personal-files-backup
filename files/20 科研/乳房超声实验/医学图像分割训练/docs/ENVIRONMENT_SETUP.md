# 环境配置记录

## 已完成的本地增量配置

先检查了已有环境，再复用 `医学图像分割训练/.venv-research`。没有卸载、升级系统 Python、修改 VS Code 用户配置，也没有覆盖原有科研代码。

- 已确认 PyTorch 2.12.0、torchvision 0.27.0、JupyterLab、科学计算库和 OpenCV 已存在。
- 通过李沐老师官方安装页下载并解压 `d2l-zh-2.0.0.zip` 到 `d2l/`，保留 `pytorch/`、`mxnet/`、`tensorflow/`、`paddle/` 四套原始 Notebook。
- 通过 PyPI 官方 wheel 安装 `d2l==1.0.3`，使用 `--no-deps`，因为现有环境已包含其核心运行依赖；这一版本是现代辅助包，书中历史组合 `d2l==0.17.6` 没有覆盖现有环境。
- `albumentations`、`tensorboard`、`timm`、`einops` 在本机安装阶段遇到 PyPI DNS 不可达，保持待安装状态。当前代码的 `timm`、`einops` 依赖不能被假装成已验收。

运行本地检查：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
source .venv-research/bin/activate
python scripts/verify_environment.py
python scripts/smoke_test_unet.py --device cpu
```

## 逻辑环境边界

当前 `.venv-research` 是已经存在且可运行的科研环境，文档把它作为 `seg-research` 的本地实现。`d2l-modern` 的依赖清单单独记录在 `envs/d2l-modern-macos.yml`；在网络可达后应新建独立环境并注册 Jupyter kernel，不能把旧教材依赖回装进科研环境。

AutoDL 两台机器应分别创建同名但物理隔离的 `d2l-modern` 和 `seg-research`。PyTorch 的 CUDA wheel 必须根据每台机器实际 `nvidia-smi` 和 Python 版本选择；不能把 Mac ARM64 锁文件直接用于 Linux CUDA。

## 不自动执行的动作

本轮没有升级 NVIDIA 驱动、安装完整 CUDA Toolkit、修改 base 环境、开关机、续租、重建实例、开放公网 Jupyter 或上传真实医学图像。它们要么超出环境安装范围，要么需要实时硬件/安全信息和额外授权。

