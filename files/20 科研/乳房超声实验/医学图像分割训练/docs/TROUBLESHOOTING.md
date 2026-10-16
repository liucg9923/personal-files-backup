# 常见问题

## `pip` 报 PyPI DNS 错误

这表示当前终端无法解析 `pypi.org`，不是“包不存在”。保持已安装环境不变，恢复网络后先运行：

```bash
source .venv-research/bin/activate
python -m pip install albumentations tensorboard timm einops
```

安装后运行 `python scripts/verify_environment.py`，确认每个模块能导入，再把版本写入 `envs/macos-seg-research.txt`。

## `mps.is_built()` 为真但 `is_available()` 为假

这表示 PyTorch 包含 MPS 支持，但当前进程没有可用的 MPS 设备。先用 CPU 验收；不要把 `built=True` 当作 GPU 运算通过，也不要全局打开不透明的 CPU fallback。

## `torch.cuda.is_available()` 为假

Mac 没有 NVIDIA CUDA。项目训练代码中的 `.cuda()` 需要在 AutoDL 的 Linux CUDA 环境运行；在 Mac 上应使用脚本的设备选择函数或显式 CPU/MPS 分支。

## AutoDL 页面显示运行但 SSH 失败

页面运行状态不能代替 SSH、GPU 或 Python 验证。重新从当前实例的“登录指令”获取 HostName、端口和用户，检查 `ssh -G alias`、主机 DNS、端口可达性和密钥指纹；不要猜旧端点，不要关闭主机身份验证。

