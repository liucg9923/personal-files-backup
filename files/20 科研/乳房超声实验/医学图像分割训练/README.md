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

## 两类论文项目的边界

当前工作区只保留两个写作入口：

| 目标 | 本地入口 | Overleaf 用途 |
|---|---|---|
| 个人乳腺超声图像分割论文 | 本工作区现有代码、实验结果与 `research_env/latex/` 模板 | 个人项目，只邀请需要审阅的人 |
| 四人 MCM/ICM 协作论文 | `projects/mcm-team/` | 单独的团队项目，邀请三位队友 |

不要把 MCM 草稿复制到乳腺超声项目，也不要把个人论文的原始数据、模型权重或私有实验日志上传到团队项目。MCM 项目的结构、分工和本地编译方式见 [`projects/mcm-team/README.md`](projects/mcm-team/README.md)。

## 当前医学分割控制面

本目录现在也是医学图像分割研究的控制根。完整 BUS-UCLM 数据仍保留在相邻目录：

```text
../rufangchaoshengtxfg/BUS-UCLM
```

不复制原始图像和掩膜；Git 只跟踪配置、脚本、文档与 metadata manifest。canonical 数据清单见 [`research_env/manifests/canonical_inventory_2026-10-17.json`](research_env/manifests/canonical_inventory_2026-10-17.json)，候选分组切分见 [`research_env/manifests/candidate_group_split_2026-10-17.json`](research_env/manifests/candidate_group_split_2026-10-17.json)。候选切分尚未与真实患者 ID 核对，不能当作论文独立测试集。

canonical 训练代码目录自身也有一个轻量 Git 边界：

```text
../rufangchaoshengtxfg/.git
```

它只跟踪 `train.py`、`models/*.py`、许可证和忽略规则；BUS-UCLM 原始数据、旧结果、日志和权重不会进入该仓库。控制根的 manifest 同时记录 canonical 代码 commit 和 `train.py` SHA-256。

正式运行候选 split 时必须明确写出 `--allow-candidate-split`；不带该参数会安全失败，因为当前文件名前缀尚未证明是真实患者级分组。dry-run 会自动放行，但只代表管线测试。结果目录默认不能非空覆盖，重复运行请改用新的目录；`--reuse-work-dir` 只用于你已经检查过内容的本地调试。

使用当前研究解释器：

```bash
cd "/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练"
./.venv-research/bin/python scripts/verify_environment.py
./.venv-research/bin/python scripts/smoke_test_unet.py --device auto
./.venv-research/bin/python -m jupyter lab
```

运行本地 MLflow 合成 DEMO：

```bash
MLFLOW_DISABLE_AGENT_HINT=1 ./.venv-research/bin/python scripts/mlflow_demo.py \
  --tracking-dir research_env/mlruns --device auto
```

常用的可逆检查也可以通过 `Makefile` 执行：

```bash
make env-report   # 只读环境报告
make smoke        # 合成 CPU/MPS/CUDA smoke test
make mlflow-demo  # 本地 SQLite tracking 的 DEMO
make manifest     # 更新数据元信息清单
make split        # 更新候选 group split（仍需患者 ID 核验）
make dry-run      # 读取 4 对真实图像/掩膜，做一次前向/反向，不保存权重
```

该 DEMO 只验证设备选择、梯度更新和 MLflow tracking，结果标记为 `DEMO`，不读取医学图像，也不代表论文实验结果。完整边界和安全约定见 [`AGENTS.md`](AGENTS.md) 与 [`research_status.md`](research_status.md)。

canonical 训练入口位于相邻的 `rufangchaoshengtxfg/train.py`。它要求显式提供 split manifest，每个 epoch 只看 validation，恢复 validation 最优 checkpoint 后才评估 test。EGE-UNet、EfficientViM 和 MaskUNet 已完成 Mac MPS 小规模 dry-run；MaskUNet 的非连续张量兼容问题已在模型边界修复。

## 文献、实验与论文导出接口

- Zotero/Better BibTeX 接口规范：[`docs/ZOTERO_WORKFLOW.md`](docs/ZOTERO_WORKFLOW.md)
- 文献快照入口：[`references/README.md`](references/README.md)
- 实验假设与门禁：[`docs/EXPERIMENT_PLAN.md`](docs/EXPERIMENT_PLAN.md)
- 实验矩阵：[`config/experiment_matrix.yaml`](config/experiment_matrix.yaml)
- Run 导出脚本：`scripts/export_run_artifacts.py`
- LaTeX 管线测试：`projects/segmentation-paper-test/`

本地结构链路现在是：

```text
Zotero GUI export -> references/zotero-export.bib
canonical train.py -> local MLflow SQLite Run
Run directory -> CSV/LaTeX table/manifest
LaTeX test project -> PDF
```

正式论文和正式 Overleaf 项目仍然需要在文献快照、患者分组和真实 CUDA Run 验证后再连接。

