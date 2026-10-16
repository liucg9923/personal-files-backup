# 深度学习学习与乳腺超声分割工作区

这个目录把三件事放在一起：李沐《动手学深度学习》2.0.0 的 PyTorch Notebook、乳腺超声分割代码，以及 Mac 与 AutoDL 云机的环境记录。

当前可直接使用的本地环境是 `医学图像分割训练/.venv-research`。它已经包含 Python 3.12.13、PyTorch 2.12.0、torchvision 0.27.0、JupyterLab 4.5.8 和主要科学计算包，并已安装 `d2l==1.0.3`。`d2l/` 下保存了从李沐老师官方安装页下载的 `d2l-zh-2.0.0.zip` 解压内容，优先打开 `d2l/pytorch/`。

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
source .venv-research/bin/activate
jupyter lab
```

环境报告和验收脚本位于 `scripts/`。其中 `smoke_test_unet.py` 只生成合成圆形掩膜，不读取医学图像；它可以在 Mac CPU/MPS 或 AutoDL CUDA 上运行。

云端训练环境必须在每台 AutoDL 实例完成实时 SSH、GPU、磁盘和现有任务审计后再选择 PyTorch CUDA 构建。两台实例的代码、数据、权重和日志应分目录保存，不能把整个 `/root` 作为远程项目根目录。

