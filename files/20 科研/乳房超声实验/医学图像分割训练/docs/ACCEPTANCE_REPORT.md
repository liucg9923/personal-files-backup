# 环境验收报告

状态标签：通过、失败、跳过、阻塞。安装命令成功不等于验收通过。

| 项目 | 状态 | 证据 |
|---|---|---|
| Mac Python 与现有科研环境 | 通过 | `.venv-research` Python 3.12.13，torch 2.12.0，torchvision 0.27.0 |
| Mac CPU PyTorch 张量 | 待运行 | `scripts/verify_environment.py` 与 `smoke_test_unet.py --device cpu` |
| Mac MPS | 阻塞/不可用 | `mps.is_built=True`，`mps.is_available=False`，设备数 0 |
| D2L 官方 Notebook | 通过（文件已获取） | `d2l/pytorch/` 来自官方 `d2l-zh-2.0.0.zip` |
| d2l 辅助包 | 部分通过 | `d2l==1.0.3` 已安装并保留；关键 Notebook 导入仍需逐章运行 |
| Albumentations/TensorBoard/timm/einops | 阻塞 | 本机 PyPI DNS 不可达，未伪造安装成功 |
| AutoDL 第一台 SSH/GPU | 阻塞 | 用户给出端口 32211，但本机当前 DNS 无法解析 `connect.bjb1.seetacloud.com` |
| AutoDL 第二台 SSH/GPU | 阻塞 | 当前页面只显示实例行和掩码登录指令，未获得当前 HostName/端口 |
| CUDA U-Net | 跳过 | 两台云机实时 SSH/GPU 审计尚未完成 |
| 真实数据训练 | 跳过 | 本轮只做环境准备，不启动收费训练 |

远端验收必须重新记录 `nvidia-smi` 的驱动/CUDA 提示、`torch.version.cuda`、GPU 名称/显存、磁盘挂载、Conda 环境和合成 U-Net 输出。

