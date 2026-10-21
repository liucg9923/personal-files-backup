# 医学图像分割科研工作流：阶段 0 环境审计

审计日期：2026-10-17（America/Los_Angeles）
审计方式：只读检查；未读取账号凭据、Git token、Zotero 数据库或远程仓库内容；未修改原始数据、训练脚本、正式论文或团队项目。

## 结论

本机已经具备可运行的本地 PyTorch/MPS、JupyterLab、VS Code、MacTeX 和 Zotero 基础环境。现有 `医学图像分割训练/.venv-research` 可以运行合成 TinyUNet 的 MPS smoke test；当前没有 CUDA/NVIDIA GPU。

真正需要先处理的是项目边界和可复现性：医学图像分割目录目前没有 Git 仓库，存在两个近似重复的代码树；完整的 BUS-UCLM 图像和掩膜只在 `rufangchaoshengtxfg` 中；现有训练脚本硬编码 CUDA、使用按文件排序的 80/20 holdout，并在每个 epoch 反复使用 holdout 选择模型，因此不能直接作为论文可复现实验流程。

## 本机与工具

- macOS 27.0.1，Apple arm64。
- Git 2.54.0；credential helper 为 macOS Keychain。
- VS Code 1.141.0 arm64。
- LaTeX Workshop 10.19.0。
- TeX Live/MacTeX 2026：`latexmk` 4.88、pdfLaTeX、XeLaTeX、LuaLaTeX 可用。
- 系统 `biber` 启动器仍有 macOS universal launcher 的 `lipo` 报错；项目内已有 arm64 wrapper，可用于当前 LaTeX 项目，不需要重复安装 MacTeX。
- Zotero 10.0.6；Better BibTeX 9.0.71 已安装。后续已由用户在可见 GUI 中完成一次性集合导出；仍未读取 Zotero 数据库，也未启用自动更新。

## Python 与深度学习环境

主环境：

`/Users/liucg/我的文件/20 科研/乳房超声实验/医学图像分割训练/.venv-research`

- Python 3.12.13 arm64。
- PyTorch 2.12.0、torchvision 0.27.0、torchaudio 2.11.0。
- numpy 2.4.6、pandas 3.0.3、scipy 1.17.1、scikit-learn 1.9.0、scikit-image 0.26.0、Pillow 12.2.0、OpenCV 4.13.0.92、PyYAML 6.0.3。
- d2l 1.0.3、JupyterLab 4.5.8、albumentations 2.0.8、tensorboard 2.21.0、timm 1.0.30、einops 0.8.2、tqdm 4.68.2。
- `torch.backends.mps.is_built()` 和 `is_available()` 均为 true；CUDA 不可用。
- 已运行 `scripts/verify_environment.py`。
- 已运行 `scripts/smoke_test_unet.py --device auto`：自动选择 MPS，loss 约 0.81024，梯度张量 8 个，参数确实发生变化，临时 checkpoint 已清理。

辅助环境 `conda dl` 也可运行 MPS，但不是本项目的主环境，并且包版本与主环境不同。当前全局 `python` 解析到 uv 的 Python 3.14，不能作为本项目解释器；VS Code 应固定到 `.venv-research/bin/python`。

## 依赖完整性风险

`pip check` 不是 clean：TensorBoard/Albumentations 仍有部分声明依赖缺失，d2l 的历史精确版本声明与当前较新版本不完全匹配。这些问题不影响 verify/smoke test 或 MLflow DEMO，但说明“能运行”不等于依赖已经闭合。当前 `df -h` 显示可用空间约 67 GiB；后续仍需避免不必要的大规模复制和 checkpoint 堆积。

MONAI 1.6.1 和 MLflow 3.17.1 已在用户确认后安装到 `.venv-research`；SimpleITK、nibabel 仍未安装。MLflow DEMO 使用项目内 SQLite tracking backend。

## 研究目录与数据

研究根目录：

`/Users/liucg/我的文件/20 科研/乳房超声实验`

已发现：

- `rufangchaoshengtxfg`：约 385 MB；包含 683 张 images、683 张 masks 和同名匹配的 `INFO.csv`；`train.py` 可通过语法检查并可导入。
- `乳房超声实验`：约 30 MB；含近似代码/结果，但其 BUS-UCLM 目录只有 `INFO.csv`，没有 images/masks；其 `train.py` 存在 `IndentationError`，不能导入。
- `医学图像分割训练`：约 2.2 GB，主要是 `.venv-research`、D2L 学习材料、环境脚本和文档；当前没有 `.git`。
- 整个医学分割研究目录没有 Git 仓库，也没有可验证的远程仓库。
- 没有可恢复的模型权重（`.pt/.pth/.ckpt/.safetensors` 为 0）；现有 metrics/PNG 只能作为待审计产物。

数据文件名去掉末尾数字后形成约 38 个前缀组，image/mask stem 完全匹配。这个结构可以支持病例/患者组级切分，但现有训练脚本没有这样做。

## 现有训练流程的科学风险

两个训练脚本都包含 `.cuda()`、CUDA AMP 和 CUDA seed 逻辑，不能直接在本机 MPS 上训练。`rufangchaoshengtxfg/train.py` 使用按排序后的文件做 80/20 holdout，没有独立 validation，也没有 patient-level split；每个 epoch 都在 holdout 上评估并据此保存 best checkpoint，存在测试集反复使用和选择偏差。现有报告中 micro 指标很高而 foreground/balanced 指标偏低，且部分 AUC/AvgPrecision 为 0，不能直接写入论文结论。

## 与既有论文/Overleaf 工作流的边界

- Practice 本地仓库：`/Users/liucg/Documents/Overleaf/Practice`，已有 Overleaf/GitHub 双远程和本地 LaTeX 编译；本次不改动。
- MCM-ICM 正式项目和 BUS 医学论文正式项目均不修改。
- 当前没有 BUS 医学论文的本地 Git clone；后续必须先用 Practice/测试副本验证同步流程。

## 阶段 1 实施记录与后续方案

1. 把 `rufangchaoshengtxfg` 认定为当前“数据完整、代码可运行”的候选 canonical 研究源；保留两个旧目录，不删除、不覆盖。
2. 先生成文件清单、SHA256 和数据/结果 provenance manifest，确认哪些文件是同一份副本；在确认前不移动数据、不合并目录。
3. 在一个不包含 `.venv-research`、原始数据、结果大文件和秘密的项目根目录建立 Git 边界；优先把配置、脚本、文档和可复现实验代码纳入版本控制，数据用明确的本地路径配置和 manifest 引用。
4. 修正 Python 解释器入口（VS Code 固定 `.venv-research/bin/python`，Jupyter 使用 `python -m jupyter lab`），再补充 CPU/MPS/CUDA device abstraction；先只做合成 smoke test。
5. 设计病例/患者组级 train/validation/test split，并把 split manifest 固化到版本库；没有可识别病例键之前，不宣称 patient-level split 已完成。
6. MONAI/MLflow 已完成安装和本地 DEMO；后续继续使用环境锁定文件，不连接外部 MLflow 服务。
7. Zotero 只通过用户可见的 GUI 操作授权 Better BibTeX 导出；不读取 Zotero 数据库，不自动登录。
8. 通过 Practice 测试项目验证 LaTeX 图表/表格导出，再考虑连接 BUS 正式论文。

## 当前状态

- 阶段 0：完成（只读审计、环境验证、合成 MPS smoke test）。
- 阶段 1：已开始；控制工作区已初始化本地 Git，生成 canonical inventory、候选 group split、device abstraction、MLflow DEMO 和 4 对真实数据 dry-run。
- canonical `rufangchaoshengtxfg/train.py` 已完成第一轮重构：设备选择不再硬编码 CUDA；按 manifest 建立 train/validation/test；best checkpoint 只由 validation loss 选择；test 在恢复 best 后只评估一次。CPU/MPS 小规模 dry-run 已通过。
- EGE-UNet、EfficientViM 和 MaskUNet 的 CPU/MPS dry-run 已通过；MaskUNet 的非连续张量 `view` 兼容问题已在 ConvBlock/UpSample 边界修复。
- 真实数据训练、长时间训练、远程仓库创建/推送：均未执行。
