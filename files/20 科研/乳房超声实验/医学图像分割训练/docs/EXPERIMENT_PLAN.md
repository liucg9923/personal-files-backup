# BUS-UCLM 阶段 3 实验计划

更新时间：2026-10-17
状态：**计划稿；未启动正式训练，不产生论文结果**

## 1. 目的和边界

本计划把 canonical BUS-UCLM 数据、候选 group split 和当前改造后的
`rufangchaoshengtxfg/train.py` 连接成一套可追溯的实验协议。阶段 3 只定义
假设、比较矩阵、指标、停止条件和 Run ID 规则；不复制、删除或改写原始图像、
掩膜、`INFO.csv`、历史结果和正式论文。

当前训练入口已经具备以下协议约束：

- 每个 epoch 只在 train split 更新参数；
- 只在 validation split 上选择 `best_validation_model.pth`；
- 恢复 validation 最优 checkpoint 后，test split 只评估一次；
- `--device auto|cpu|mps|cuda` 显式选择设备；
- manifest 覆盖、重复、交集和缺失掩膜会在训练前失败退出。

当前入口还没有把 MLflow、增强开关、损失函数和全部实验参数接入同一个配置文件，
因此下面标为“待实现”的实验不能直接当作已经支持的 CLI 功能。

## 2. 数据、分组和不可逾越的限制

| 项目 | 当前值 |
|---|---|
| canonical 数据根 | `../rufangchaoshengtxfg/BUS-UCLM` |
| 图像/掩膜 | 683 / 683，stem 全部匹配 |
| `INFO.csv` SHA-256 | `a9d5356f0639caa1bafa5d46de58c70e81894c39ddb4feff10a7858d87d9e91c` |
| 候选 manifest | `research_env/manifests/candidate_group_split_2026-10-17.json` |
| manifest SHA-256 | `800674e1aac3c10adcc68cf8490280affdd573fae5413a30f63b5044726b9810` |
| 分组键 | 去除文件名末尾 `_数字` 后的前缀 |
| 当前分组 | train 27 组/445 张，validation 5 组/132 张，test 6 组/106 张 |
| `patient_level_verified` | `false` |

文件名前缀只是候选分组键。没有真实 patient/case/study 映射前，所有结果只能
称为 **filename-prefix group split 结果**，不能写成“患者级独立测试”或“已排除
患者泄漏”。正式实验的第一道闸门是人工或数据提供方确认分组键；若无法确认，
应在论文中明确披露这一限制并避免患者级表述。

manifest 一旦通过分组审核就冻结。任何重新切分都必须生成新版本、新 SHA-256
和新的 Run ID，不能覆盖旧 manifest。

## 3. 研究问题和假设

### H1：架构比较

在相同 split、预处理、训练预算、seed 和评价协议下，EfficientViM 与 EGE-UNet
的 foreground Dice 是否存在稳定差异？EGE-UNet 作为当前可在 CPU/MPS dry-run
通过的参考模型；EfficientViM M1–M4 用于规模/容量敏感性比较。结论只能基于
冻结 validation 后的一次 test 评估和完整 Run 记录。

### H2：EfficientViM 规模敏感性

M1、M2、M3、M4 是否呈现参数量、推理成本和 foreground Dice 之间的可解释折中？
不能只按最高 Dice 选择模型，还要报告参数量、训练设备、耗时和显存/内存峰值。

### H3：增强与损失的贡献（待实现）

当前 `PairTransform` 默认使用翻转、旋转和低概率噪声，损失固定为 0.5 Dice +
0.5 Cross-Entropy。待训练入口提供可记录的开关后，比较关闭增强、当前增强和替代
损失的影响。没有同一 seed、同一预算和同一 split 时，不得把差异归因于增强或损失。

### H4：结果稳定性（待实现）

对预注册的最终候选模型使用至少 3 个 seed 重复；报告均值、标准差和每个 seed 的
完整 Run ID。单个 seed 的最佳结果只能作为探索性观察。

## 4. 评价协议

### 主要指标

1. validation：`validation_loss` 用于 checkpoint 选择，不能用 test 指标挑模型。
2. test：foreground class（class 1）的 Dice 和 IoU 作为主要分割指标。

### 次要指标

- foreground precision、recall、F1；
- macro Dice、macro IoU、macro F1；
- balanced accuracy；
- ROC-AUC 和 average precision（只在类别有正负样本时报告）；
- confusion matrix；
- 参数量、每张图推理时间和设备信息。

当前脚本的 pixel-level micro 指标会受到背景像素占比影响，只作为辅助诊断，
不得单独用于证明模型优越性。当前脚本尚未实现 HD95、ASSD、实例级或病例级汇总；
接入这些指标前必须写明定义、实现和异常值处理规则。

### 评估纪律

- test 不得出现在训练循环、早停、超参数选择或模型排名决策中；
- 不得根据旧 `results/` 中无法关联 checkpoint、代码版本和 split 的数字选模型；
- 若某个 split 没有前景或背景，AUC/AP 必须标记为不可计算，不能静默解释为 0 分；
- 所有论文数字必须能回溯到 MLflow Run ID、代码 commit、`train.py` SHA-256、
  manifest SHA-256 和 `INFO.csv` SHA-256。

## 5. 实验矩阵

详细的机器可读版本见 `config/experiment_matrix.yaml`。矩阵分为三层：

### P0：管线门禁（无科学结论）

- 4 对真实图像/掩膜的读取、变换、前向、反向和参数更新；
- EGE-UNet 和 EfficientViM 的 CPU/MPS dry-run；
- CUDA 主机上的单 batch dry-run；
- 只写临时目录，不能写正式结果目录和论文项目。

### B：基线与架构探索

- `B-EGE`：EGE-UNet，作为参考 baseline；
- `B-EV-M1`、`B-EV-M2`、`B-EV-M3`、`B-EV-M4`：EfficientViM 变体；
- `B-MASK`：MaskUNet，仅在目标设备反向通过后运行；
- `B-SWIN`：SwinUNet，仅在输入尺寸、设备和单 batch 反向通过后运行。

每一个 B 实验必须使用同一候选 manifest、同一 seed、同一训练预算和同一
validation 选择规则。模型排序仅在 validation 选择完成、test 一次性评估后进行。

### A：消融与稳健性（待实现）

- `A-AUG-OFF`：关闭随机翻转/旋转/噪声，其他条件不变；
- `A-LOSS`：比较 Dice+CE 与预注册的替代损失；
- `A-SEED`：最终候选模型使用至少 3 个 seed；
- `A-GROUP-SENSITIVITY`：仅在患者/病例映射确认后，对分组策略做预注册敏感性分析。

## 6. Run ID 和交付物

推荐 Run ID：

```text
bus-uclm_<protocol>_<model>_<variant>_seed<seed>_<commit8>_<utcstamp>
```

例如：

```text
bus-uclm_candidateprefix_efficientvim_M4_seed42_b54934b1_20261017T120000Z
```

在患者级分组未验证时，ID 必须保留 `candidateprefix`，不能写 `patient`。

每次正式 Run 至少保存：

- 实验配置和命令行；
- Git commit、canonical `train.py` SHA-256；
- `INFO.csv` 与 split manifest SHA-256；
- Python/torch/torchvision/模型版本和设备摘要；
- train/validation/test 数量及标签分布；
- 每 epoch history；
- validation 最优 checkpoint；
- 只在恢复 checkpoint 后生成的 test metrics；
- MLflow Run ID 和 artifact 路径；
- 异常、提前停止和未计算指标的原因。

## 7. 启动正式实验前的停止条件

以下任意一项不满足，都只能做 dry-run 或修复工作，不能启动长训练：

1. patient/case 分组键仍未确认，且实验计划试图声称患者级独立测试；
2. CUDA 主机上的 PyTorch、数据路径和模型单 batch 反向未通过；
3. split manifest、代码 commit、环境锁定文件或 `INFO.csv` hash 未记录；
4. MLflow 正式训练集成未完成，无法为每次 Run 生成唯一 Run ID；
5. validation 选择和 test 一次性评估行为被改动或未被验证；
6. 磁盘、显存、checkpoint 保留策略未预检；
7. 结果将被直接写入正式 Overleaf/论文项目，且尚未经过 Practice 测试。

## 8. 当前建议顺序

先完成 patient/case 映射核对和 CUDA 单 batch 门禁，再把 MLflow、增强/损失配置
接入 `train.py`。门禁通过后，按 `B-EGE` → `B-EV-M1..M4` → 预注册消融 →
多 seed 稳健性运行。每个阶段只使用新 Run ID，不覆盖历史目录，不把探索性结果
自动写入论文。
