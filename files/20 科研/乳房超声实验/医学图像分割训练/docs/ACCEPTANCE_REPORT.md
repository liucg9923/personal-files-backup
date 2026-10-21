# 环境验收报告

状态标签：通过、失败、跳过、阻塞。安装命令成功不等于验收通过。

| 项目 | 状态 | 证据 |
|---|---|---|
| Mac Python 与现有科研环境 | 通过 | `.venv-research` Python 3.12.13，torch 2.12.0，torchvision 0.27.0 |
| Mac CPU PyTorch 张量 | 通过 | `scripts/verify_environment.py` 可运行；合成 U-Net smoke test 已完成 |
| Mac MPS | 通过（合成测试） | `mps_built=True`、`mps_available=True`；`smoke_test_unet.py --device auto` 选择 `mps`，梯度和 checkpoint 恢复均通过 |
| D2L 官方 Notebook | 通过（文件已获取） | `d2l/pytorch/` 来自官方 `d2l-zh-2.0.0.zip` |
| d2l 辅助包 | 部分通过 | `d2l==1.0.3` 已安装并保留；关键 Notebook 导入仍需逐章运行 |
| Albumentations/TensorBoard/timm/einops | 已安装，部分依赖声明待清理 | 版本为 2.0.8/2.21.0/1.0.30/0.8.2；`pip check` 仍报告部分声明依赖 |
| MONAI | 通过 | `monai==1.6.1` 导入成功 |
| MLflow 本地 DEMO | 通过 | `mlflow==3.17.1`；SQLite tracking database；Run ID 由 `scripts/mlflow_demo.py` 输出，run 标记为 `DEMO` |
| canonical train.py → MLflow | 通过（小规模 DEMO） | `--mlflow` 可记录 code commit、dirty 状态、源代码快照 hash、`INFO.csv` hash、split hash、参数、validation/test 指标和 checkpoint artifact；自定义 tracking 目录的 artifact URI 已隔离；Run 标记为 `DRY_RUN` 或 `RESEARCH` |
| checkpoint 安全恢复 | 通过（新产物） | 新 checkpoint 可用 `weights_only=True` 加载；历史不可信 checkpoint 不会自动恢复 |
| Run → LaTeX/PDF 导出 | 通过（DEMO） | `scripts/export_run_artifacts.py` 生成 CSV、LaTeX table、脱敏 run manifest 和 Run ID；目录/输出文件符号链接会被拒绝；`make latex-test` 编译 `projects/segmentation-paper-test/build/main.pdf` |
| AutoDL 第一台 SSH/GPU | 阻塞 | 用户给出端口 32211，但本机当前 DNS 无法解析 `connect.bjb1.seetacloud.com` |
| AutoDL 第二台 SSH/GPU | 阻塞 | 当前页面只显示实例行和掩码登录指令，未获得当前 HostName/端口 |
| CUDA U-Net | 跳过 | 两台云机实时 SSH/GPU 审计尚未完成 |
| 真实数据训练 | 跳过 | 当前只完成环境、manifest、设备抽象和合成 DEMO；未启动长时间或收费训练 |

## 本地研究控制根验收

| 项目 | 状态 | 证据 |
|---|---|---|
| canonical 数据清单 | 通过 | 683 images、683 masks、683 个匹配 stem、38 个文件名前缀组；原始数据未复制 |
| 候选 group split | 部分通过 | 固定 seed 20261017，27/5/6 个前缀组；标记为 `candidate_requires_patient_id_validation` |
| Git 控制根 | 通过（本地） | 当前目录已初始化 `main` 分支；尚未配置远程或推送 |
| canonical 代码 Git 边界 | 通过（本地） | `rufangchaoshengtxfg` commit `5a2ffa0d854253dc747005829a228cfaa204b737`；原始数据和结果被忽略 |
| device abstraction | 通过 | `research_env/runtime/device.py`；`auto` 在本机选择 MPS |
| 真实数据读取 dry-run | 通过（管线级） | `scripts/real_data_dry_run.py` 读取 4 对 canonical 图像/掩膜，在 MPS 完成一次前向、反向和参数更新；未保存权重、未计算论文指标 |
| canonical `train.py` 重构 | 通过（小规模） | 使用 candidate split manifest；train/validation/test 无重叠；2 epoch/1 batch MPS 验证中 best epoch 由 validation loss 选择；恢复后 test 只评估一次；EGE-UNet/EfficientViM 的 CPU/MPS dry-run 通过 |
| MaskUNet MPS 兼容性 | 通过（小规模） | 在 ConvBlock/UpSample 边界整理非连续张量后，CPU/MPS dry-run 均完成反向、validation checkpoint 恢复和 test 一次性评估 |
| Jupyter 入口 | 部分通过 | `python -m jupyter lab` 可用；旧 `research-ai` kernelspec 仍需后续修复 |
| Zotero/Better BibTeX 文件接口 | 通过（文件快照） | 用户在可见 GUI 中导出 `乳房超声实验` 集合；`references/zotero-export.bib` 有 8 个条目，已移除本机附件路径和空占位条目 |
| 实验假设与矩阵 | 通过（计划层） | H1-H4、11 个实验条目、7 个门禁已写入 `docs/EXPERIMENT_PLAN.md` 和 `config/experiment_matrix.yaml` |
| 最终安全门禁 | 通过 | 正式运行拒绝未经患者级核验的候选 split；非空 work directory 默认拒绝覆盖；指标聚合不再产生负 accuracy；checkpoint 使用 `weights_only=True`；本地插件包、MLflow 产物和临时脚本已加入忽略规则 |

远端验收必须重新记录 `nvidia-smi` 的驱动/CUDA 提示、`torch.version.cuda`、GPU 名称/显存、磁盘挂载、Conda 环境和合成 U-Net 输出。

## 最终完整性回归边界

本轮回归覆盖了环境导入、CPU/MPS 设备选择、真实数据小样本读写、候选 split 交叉污染检查、validation-only checkpoint 选择、一次性 test 评估、MLflow 自定义 artifact 根目录、Run ID 写入、导出目录符号链接防护、LaTeX 编译和错误参数拒绝。结果均符合预期。

这仍然是本地结构验证，不等于患者级独立测试集已确认，也不等于两台云服务器的 CUDA/SSH 已验收。MaskUNet 的本机 MPS 结构问题已修复，但正式实验仍需在固定数据划分和目标 CUDA 环境上重新验证。

