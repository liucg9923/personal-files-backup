# Protein / RNA / Complex 码本预训练交付说明

本版以附件 `rnaprotein (2)(1).zip` 为代码基线，落实 `task(1).md` 第 1460 行最后确定的算法要求。对话中其他模型升级建议没有混入实现；历史记录里的账号、额度、远程修改等操作也不属于此次代码任务。

这是按需求重新实现并测试的版本。附件没有包含历史助手声称写在 Windows 桌面上的 `pretrain_codebooks.py` 等文件的正文，无法逐字恢复那些未提供的文件，也不能把对话里的“已通过测试”当作本次测试证据。

## 1. 实际实现

| 阶段 | 输入及重建任务 | 更新哪些参数 | 固定哪些参数 |
|---|---|---|---|
| Protein | 遮蔽节点的 φ/ψ/ω、χ1–χ4 的 sin/cos，及氨基酸类型 | Protein 码本、角度和类型预测头 | 所有编码器、Joint 投影、其他码本、ΔG 头 |
| RNA | 遮蔽节点的 α/β/γ/δ/ε/ζ/χ 的 sin/cos，及 A/U/G/C/T 类型 | RNA 码本、角度和类型预测头 | 同上 |
| Complex | 至少一端被遮蔽的蛋白 CA–核酸 C4′ 距离分桶 | Complex 码本、距离预测头 | 所有编码器、Joint 投影、Protein/RNA 码本、ΔG 头 |
| 下游 | 原有 ΔG MSE 回归 | Protein/RNA/Joint 编码器、投影与 ΔG 头 | 三个码本 |

RNA 分支原本兼容 DNA 中的 T，予以保留。“RNA 侧链角”在这里对应糖苷键 χ；没有虚构蛋白质式 χ1–χ4 核酸侧链角。

保留原有 2 层 Protein + 2 层 RNA + 2 层 Joint IPA 风格几何注意力、模态分离投影、三处 `h+q` 提示融合与 Mean/Max → MLP。没有更换为新架构。

默认用全部 PRA310 的 310 个唯一结构，不根据 ΔG 标签或 fold 列筛选。预训练数据加载器只读取 CSV 的 `PDB` 列，即使 CSV 没有标签也可运行。

**未传入已有编码器 checkpoint 时，预训练使用固定随机初始化编码器。** 这遵循最后的明确要求；不等价于 Prompt-DDG 的联合编码器预训练，不保证相同效果。固定编码器和 Joint 投影的精确初始状态随码本保存，下游加载同一套状态后才开始更新编码器，避免随机换一套查询空间。新的 ΔG 预测头不从预训练加载。

预训练还训练辅助预测头，否则新建的随机预测头无法承担重建任务。这与对话最终方案中的“码本和预训练预测头”一致。

## 2. 梯度与遮蔽

- 预训练：编码器在 `eval()` + `no_grad()` 下计算；只有当前码本和辅助头进入优化器。解码器直接接收可求导的码本向量 `q`，不使用会切断码本重建梯度的 straight-through `q_st`，也不接收 `h+q`。
- 下游：三个码本 `requires_grad=False`；通过 straight-through 向编码器传递梯度，损失仍是原有 ΔG MSE。
- VQ 辅助损失明确为 `MSE(q, stopgrad(h)) + 0.25*MSE(h, stopgrad(q))`。默认余弦/归一化量化；在编码器固定时第二项不更新编码器。
- Protein/RNA 预训练总损失：`L_angle + L_type + 0.1*L_vq`；Complex：`L_distance + 0.1*L_vq`。角度损失只计算有效且被遮蔽的角；类型损失只计算被遮蔽的已知类型。
- 类型及其相关 pair 特征、角度值及有效性 mask、法向量、代表点布局与类型相关辅助标志一起隐藏。选中节点使用加噪声的锚点和随机正交局部框架；涉及这些节点的 pair 编码结果置零。IPA 的几何注意力和邻接图从扰动后的几何重新计算。
- 未选中的结构上下文仍保留；这是结构去噪，不能把它描述成“输入不含任何结构信息”。
- Complex 解码器只接收两端的量化向量，目标来自干净锚点距离。它不接收真实距离、原始坐标或 Joint pair 特征。距离单位为 Å，默认 32 桶：31 个边界均匀覆盖 2–22 Å，两端为开放桶。这是锚点距离，不是最小重原子距离。
- padding 节点输出零向量、索引 -1，不进入 VQ 损失、初始化、重置样本或使用率统计。

## 3. 码本坍缩的处理

采用有效编码器输出采样 + 10 次（归一化时为球面）k-means 初始化；每阶段默认读取 8 个 batch，特征池最多 8192 个节点。默认码本大小保留为 256，可显式调整。

每 epoch 记录活跃码数、使用比例、perplexity、量化误差、重建损失、实际覆盖结构数。连续 3 个 epoch 未使用的码重置为有效特征池中的向量，同时清除这些行的 Adam 动量；最后一个 epoch 不再重置，避免交付刚重置却未继续训练的码。

统计来自该 epoch 前向量化的累计分配，发生在任何 epoch 末重置之前；不能把它当成固定最终模型在留出集上的使用率。初始化样本少于码本数会明确记录，短跑中低使用率不能单独判定长期坍缩。这些措施帮助缓解和诊断坍缩，不保证性能或保证永不坍缩。

## 4. 放置方式与环境

压缩包解压成一个新的 `rnaprotein_vq_pretrain/` 目录，与原数据目录并排，不覆盖原 `rnaprotein/`：

```text
CoPRA_data/
├── rnaprotein/                    原代码，保留
├── rnaprotein_vq_pretrain/         本次交付
│   ├── pretrain_codebooks.py
│   ├── train.py
│   └── PRETRAIN_GUIDE.md
├── PRA310/
│   ├── splits/PRA310.csv
│   ├── splits/PRA201.csv
│   └── dual3d_interface256_rich/*.pt
└── runs/
```

也可以在其他位置运行，显式传入 `--csv`、`--processed-dir`、`--out-dir`。全部路径都可以是相对路径，不绑定某一位用户或服务器。

依赖仍为 torch、numpy、pandas、scipy、biopython；测试另外需要 pytest。`requirements-tested.txt` 记录本次本地测试版本，**不是经过验证的 CUDA 环境锁文件**。已有环境能运行原项目时，优先使用已有环境，勿在师兄共享环境中盲目升级依赖。本次未做 CUDA 验证。

若已有 `rich8_branch_then_joint_v1` 预处理数据，无需重新执行预处理。只有缺数据时才在独立副本中运行 `python preprocess.py --patch-size 256`，并准备 PDBs。

## 5. 先短跑，再正式跑

进入解压后的代码目录，在已激活的项目 Python 环境里执行。以下每次使用一个新的输出目录，脚本会拒绝覆盖已有非空目录。

```bash
python -m pytest -q test_pretrain.py

python pretrain_codebooks.py \
  --stage all --device cuda:0 \
  --epochs 2 --max-samples 6 --batch-size 1 --init-batches 2 \
  --out-dir ../runs/vq_smoke_01

python train.py \
  --dataset PRA201 \
  --pretrained ../runs/vq_smoke_01/pretrained_codebooks.pt \
  --folds 0 --epochs 1 --max-train-batches 2 \
  --batch-size 1 --eval-batch-size 1 --num-workers 0 \
  --out-dir ../runs/vq_finetune_smoke_01
```

没有 CUDA 时，预训练改成 `--device cpu`；下游无 CUDA 会自动用 CPU。CPU 短跑可以检查流程，不能替代 GPU 显存和 AMP 检查。

正式按要求用全部 PRA310（去掉所有 `--max-*` 烟雾测试限制；`--max-pairs` 仅是每个复合物的距离目标采样上限）：

```bash
python pretrain_codebooks.py \
  --stage all --device cuda:0 \
  --epochs 50 --batch-size 2 \
  --out-dir ../runs/pra310_codebooks_01

python train.py --dataset PRA201 \
  --pretrained ../runs/pra310_codebooks_01/pretrained_codebooks.pt \
  --out-dir ../runs/pra201_frozen_codebooks_01

python train.py --dataset PRA310 \
  --pretrained ../runs/pra310_codebooks_01/pretrained_codebooks.pt \
  --out-dir ../runs/pra310_frozen_codebooks_01
```

50 epoch 是可改的起点，未做效果选择。显存不足可先减 batch size；没有 GPU 实测峰值，不能保证默认 batch size 必然适合每张卡。

下游自动使用 checkpoint 记录的模型维度、码本大小、归一化和图参数；显式传入冲突参数会报错，避免不匹配的静默加载。保留 `run_pra201.sh`/`run_pra310.sh`，现在可追加 `--pretrained ...` 等参数。不传 `--pretrained` 是原始随机码本基线，会明确提示。

可分阶段运行：

```bash
python pretrain/train_protein_vq.py --out-dir ../runs/vq_p_01
python pretrain/train_rna_vq.py --input-checkpoint ../runs/vq_p_01/protein.pt --out-dir ../runs/vq_r_01
python pretrain/train_complex_vq.py --input-checkpoint ../runs/vq_r_01/rna.pt --out-dir ../runs/vq_c_01
```

上述链式命令都使用相同默认模型配置和数据；若改了模型尺寸、距离桶等参数，后续阶段也须传同样配置。`--input-checkpoint` 用于衔接已完成阶段，不恢复某个 epoch 中断时的优化器和随机数状态。Complex 阶段缺少 Protein/RNA 任一已完成码本会拒绝执行。下游拒绝不完整的三阶段 checkpoint。

可选 `--init-checkpoint existing_best_model.pt` 将已有完整 backbone 作为固定初始化，再学习新码本；若该 checkpoint 曾使用评估标签，必须另行说明其数据来源。默认不使用任何已有亲和力训练权重。

## 6. 输出与研究结论边界

- `protein.pt`、`rna.pt`、`complex.pt`：各阶段最后一次 checkpoint；记录完成阶段列表。
- `pretrained_codebooks.pt`：三个阶段都完成才产生，可交给 `train.py --pretrained`。
- checkpoint 保存全部固定 backbone 和三套码本、辅助头、模型配置、预训练配置、实际结构 ID、数据摘要与阶段信息。包含辅助头是为了阶段衔接，下游不加载这些头。
- `config.json`、`data_manifest.json`、`history.jsonl`：环境、参数、数据逐文件 SHA-256 和训练统计。loss 是 batch 均值的 epoch 均值，目标数量字段也是每 batch 平均；tokens/structures_seen 为 epoch 总量/唯一样本覆盖。
- 下游额外写 `run_protocol.json` 和 summary 的 protocol 字段，记录预训练范围及烟雾测试标记。

**用全部 PRA310 做无标签结构预训练，是对重叠下游折的传导式设置。** 即便没有读 ΔG 标签，也不能把它叫作“完全没有看到验证/测试结构”，或直接声称与严格独立测试设置公平等价。

保留附件中的既有 train/val 划分和最佳 val PCC 选择方式；没有 test 行时仍复用 val 作报告，但终端和元数据明确提示其非独立测试性质。文件名 `test_metrics.json` 等为兼容原工具保留。这次实现不擅自更改基准划分，也不声称已解决评估独立性。

短跑、训练损失下降、码本活跃，均不代表超过 CoPRA。完整五折结果、长期码本稳定性和相同评估协议下的性能仍需后续实验。

## 7. 参考实现核对

核对的是 [Prompt-DDG 官方源码](https://github.com/LirongWu/Prompt-DDG/tree/912249ea8b69b5291f613c9c1133ca3e36da26ed)，commit `912249ea8b69b5291f613c9c1133ca3e36da26ed`。

- `code/model.py` 中 VectorQuantizer 对特征/码本归一化，使用最近邻、VQ 损失和 straight-through。
- `code/train.py` 使用 `Adam(vae_model.parameters())` 联合更新预训练模型，不是本任务要求的固定编码器。
- 本版的有效特征初始化、使用率监测、死码重置，以及直接重建梯度到码本，是针对本任务的实现；不冒称为官方已有的完整机制。

具体文件变化与验证证据见 `CHANGE_REPORT.md`、`VERIFICATION.md`。
