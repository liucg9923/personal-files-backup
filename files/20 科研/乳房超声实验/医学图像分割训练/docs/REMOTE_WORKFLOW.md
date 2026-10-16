# Mac 与 AutoDL 远程工作流

## SSH

使用已有 `~/.ssh/id_ed25519_autodl`，保持主机指纹校验。第一台当前入口可以写成：

```sshconfig
Host autodl-new4090
    HostName connect.bjb1.seetacloud.com
    User root
    Port 32211
    IdentityFile ~/.ssh/id_ed25519_autodl
    IdentitiesOnly yes
    ServerAliveInterval 30
    ServerAliveCountMax 3
```

联通后先运行只读审计：

```bash
ssh -o BatchMode=yes autodl-new4090 \
  'hostname; id -un; uname -a; nvidia-smi; python3 -V; df -h / /root/autodl-tmp'
```

第二台实例必须从 AutoDL 当前页面取得 HostName 和端口后再增加独立别名，不能复用旧端点。

## 远程项目目录

建议将代码放在 `/root/autodl-tmp/deep-learning-lab/research`，数据集放在经过核验的持久化目录，权重和日志分别放在 `checkpoints/`、`logs/`。先清点目录与任务，再增量安装；不把原始病灶图像、患者信息、SSH 私钥或 `auth.json` 纳入 Codex 项目根目录。

## VS Code 与 Jupyter

优先使用 Remote-SSH 打开代码目录，并在远程解释器中选择 `seg-research`。如果需要独立 Jupyter 服务，远端只绑定 `127.0.0.1`，通过 SSH 转发：

```bash
# 本地
ssh -N -L 8889:127.0.0.1:8888 autodl-new4090

# 另一个 SSH 会话，在云端
conda activate d2l-modern
jupyter lab --no-browser --ip=127.0.0.1 --port=8888
```

浏览器访问本地 `http://127.0.0.1:8889`，保留 Jupyter token。训练任务使用 `tmux`，验收只运行合成 U-Net：

```bash
tmux new -s smoke
python scripts/smoke_test_unet.py --device cuda
```

退出 SSH 前按 `Ctrl-b`、`d` 脱离；测试结束后在同一会话中退出进程，避免留下不明后台服务。

