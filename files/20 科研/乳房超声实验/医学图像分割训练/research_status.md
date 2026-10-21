# 研究工作流状态

更新时间：2026-10-17

## 已完成

- 阶段 0 只读环境审计；报告见 `docs/ENVIRONMENT_AUDIT_2026-10-17.md`。
- 采用 `../rufangchaoshengtxfg/BUS-UCLM` 作为当前 canonical 数据源，未复制或删除原始数据。
- 本地控制根已初始化 Git `main` 分支，尚未配置远程或推送。
- `.venv-research` 中已安装并验证：`monai==1.6.1`、`mlflow==3.17.1`。
- `scripts/smoke_test_unet.py --device auto` 通过，自动选择 MPS。
- `scripts/mlflow_demo.py` 通过，生成本地 SQLite tracking database；每次 DEMO 都输出独立 Run ID，仅使用合成数据并标记为 `DEMO`。
- 生成 `research_env/manifests/canonical_inventory_2026-10-17.json`：683/683 图像和掩膜，683 个匹配 stem，38 个文件名前缀组。
- 生成 `research_env/manifests/candidate_group_split_2026-10-17.json`：27/5/6 个前缀组，状态为 `candidate_requires_patient_id_validation`。
- 已加入 `research_env/runtime/device.py`，为 CPU/MPS/CUDA 提供显式选择。
- 已完成 4 对真实 BUS-UCLM 图像/掩膜的 MPS dry-run：前向、反向和参数更新通过；未保存权重、未计算论文指标。
- 阶段 2 已完成文件接口验收：用户在可见 Zotero GUI 中导出 `乳房超声实验` 集合，生成 8 条目 `references/zotero-export.bib`；未导出笔记和附件路径，未启用后台自动更新。
- 阶段 3 已完成计划层：建立 H1-H4 假设、实验矩阵、门禁、评价协议和 Run ID 交付要求；未启动正式实验。
- 已改造 canonical `rufangchaoshengtxfg/train.py`：读取 candidate split manifest，严格分离 train/validation/test；每个 epoch 只评估 validation，并只按 `validation_loss` 保存最佳 checkpoint；恢复最佳 checkpoint 后仅评估一次 test。
- `train.py` 已支持可选本地 MLflow tracking；会记录代码 commit、dirty 状态、源代码快照 hash、`INFO.csv` hash、split manifest hash、配置、validation/test 指标和 checkpoint artifact，Run ID 会写入 config、summary 和导出 manifest。
- 新 checkpoint 使用纯 Python 标量并以 `weights_only=True` 恢复，降低不可信 checkpoint 触发任意反序列化的风险；旧 checkpoint 不会自动加载。
- 已建立 `scripts/export_run_artifacts.py` 与 `projects/segmentation-paper-test/`，完成 DEMO Run → CSV/LaTeX 表格/元数据 → PDF 的本地链路验证。
- 改造后的 `train.py` 已在 CPU、MPS 上完成小规模 dry-run；显式 CUDA 请求在本机无 CUDA 时按预期失败。
- 额外完成 2 epoch、每 epoch 1 batch 的 MPS 验证：best epoch 由 validation loss 变为第 2 轮，test 只在恢复 best checkpoint 后评估 1 次。
- 最终完整性回归通过：正式运行默认拒绝未经患者级核验的候选 split；非空结果目录默认拒绝覆盖；自定义 MLflow artifact 根目录隔离；导出脚本拒绝符号链接并对论文交付 manifest 脱敏；指标聚合不再产生负的 `accuracy_micro`。

## 当前限制

- 文件名前缀只是病例/患者分组候选，尚未与真实 patient ID 核对；候选 split 不能用于论文独立测试结论。
- canonical `train.py` 已完成第一轮设备与三分集改造；旧版本备份位于 `/Users/liucg/.codex/backups/medical-segmentation-20261017/`，尚未进行正式多 epoch 训练。
- canonical 代码源已建立独立本地 Git 边界，当前 commit 为 `5a2ffa0d854253dc747005829a228cfaa204b737`；原始数据和结果目录被忽略。
- `pip check` 仍报告 d2l 历史精确版本声明、TensorBoard/Albumentations 部分依赖声明差异；没有为此降级现有科学栈。
- Jupyter `research-ai` kernelspec 和部分旧入口脚本含迁移前绝对路径，当前推荐使用模块调用。
- 当前 `df -h` 显示本机磁盘剩余约 67 GiB；仍未执行大数据复制、长时间训练或大量 checkpoint 生成。
- dry-run 仅验证数据读取和设备通路，不代表模型训练或科学结果已验证。
- EGE-UNet、EfficientViM 和 MaskUNet 的 CPU/MPS dry-run 均通过；MaskUNet 已在 ConvBlock/UpSample 边界修复 Apple MPS 非连续张量反向传播问题。
- 结构互联的账号边界仍未完成：正式 Overleaf 项目连接、GitHub 私有远程和云服务器 CUDA 验收仍需要用户可见授权或目标仓库信息；Zotero 文件快照接口已经完成。
- 当前 candidate manifest 只记录相对数据根路径，原始图像仍在 canonical 目录外；其中的文件名分组仍需与真实 patient ID 核验，核验前不能用于独立测试结论。

## 下一步

1. 核对 filename prefix 与真实病例/患者字段，确认或否决候选 group split。
2. 在不触碰原始数据的前提下，建立可配置的数据加载和 CPU/MPS/CUDA 训练入口。
3. 先运行极小真实数据 dry-run，再决定是否进行正式训练。
4. 将配置、split manifest、代码 hash、环境锁定文件和 MLflow Run ID 一起写入实验记录。
5. 通过 Practice 测试项目验证图表/表格导出，再连接正式医学论文项目。
