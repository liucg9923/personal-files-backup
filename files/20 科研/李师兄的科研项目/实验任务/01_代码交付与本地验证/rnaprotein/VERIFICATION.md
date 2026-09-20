# 本次验证记录

## 执行环境

macOS arm64，本地独立虚拟环境；Python 3.12.14、PyTorch 2.7.1、NumPy 1.26.4、Pandas 2.3.3、SciPy 1.13.1、Biopython 1.81、pytest 9.1.1。训练计算使用 CPU。

未在师兄服务器或 AutoDL 上执行修改后的训练代码。未验证 CUDA、GPU 显存峰值或 AMP。

## 自动测试

命令：`python -m pytest -q test_pretrain.py`

最终结果：**17 passed in 10.51s**。原始测试输出在 `verification/pytest.txt`。

覆盖：

- VQ 的 padding 排除、空 mask、非默认维度；修复后的 commitment 权重与梯度分工。
- 预训练直接重建梯度到码本；把 VQ 辅助权重设为 0 时仍有非零码本梯度。
- 三阶段分别只更新当前码本和对应辅助头，所有编码器保持冻结。
- 遮蔽操作不改动缓存的干净目标，隐藏类型/角度/相关 mask/局部几何；涉及遮蔽节点的 pair 行列为零。
- 角度损失的 2π 周期性、无效角排除；Complex 仅使用至少一端被遮蔽的跨模态节点对。
- 初始化、统计、死码重置及对应优化器动量清理。
- checkpoint 精确恢复、维度/配置/内容错误拒绝；未完成三阶段不可下游加载。
- 下游码本冻结且编码器有梯度；全模型不受 padding 坐标数值影响。
- 不依赖 ΔG 列的结构数据加载；三阶段单命令与分阶段入口均可运行；下游命令行完成训练/评估/保存；拒绝覆盖旧结果。

## 真实数据检查

从原服务器只读获取 `PRA310/dual3d_interface256_rich`、`PRA310.csv` 和 `PRA201.csv`，在本地读取验证。

- 310/310 个预处理样本通过 `weights_only=True` 加载与 feature_schema 检查。
- 所有浮点特征均为有限值。
- 蛋白节点数范围 14–254；RNA 节点数范围 1–126。
- 额外将 6DCC（220/36）、3V7E（81/126）、4NKU（254/2）放在同一变长 batch 中测试默认 128 维模型。三个预训练任务损失有限，重建损失对当前码本梯度非零，编码器梯度为空。

具体证据在 `verification/data_and_stress_checks.json`。

## 真实数据三阶段短跑

默认模型：128 维节点、64/32 维 pair、各 2 层 IPA、256 项码本、归一化量化。

命令对应配置：`--device cpu --epochs 2 --max-samples 6 --batch-size 1 --init-batches 2 --threads 4 --max-pairs 256`。

使用 CSV 前 6 个真实复合物，每个阶段 2 个 epoch、每 epoch 6 个 batch。三阶段共 36 次优化步骤。结果保存和重新加载成功，每个 epoch 都执行了冻结 backbone 的逐项相等断言。

| 阶段 | 第 1 epoch 重建损失 | 第 2 epoch 重建损失 | 第 2 epoch 活跃码数 / 256 |
|---|---:|---:|---:|
| Protein | 3.576649 | 3.518451 | 237 |
| RNA | 1.941039 | 1.858677 | 49 |
| Complex | 3.342425 | 3.110709 | 243 |

上述是训练批次均值的均值，不是留出验证损失。每轮随机遮蔽和距离采样不同，两个数字下降仅是短跑观察；不能据此证明泛化改善。RNA 样本节点少，49/256 也不能当作“已经彻底解决码本坍缩”。日志保存在 `verification/real_pretrain_history.jsonl`。

## 真实数据下游加载

使用短跑 checkpoint，在 PRA201 fold 0 执行 1 个 epoch，限制为 **2 个训练 batch**，对全部 **29 个验证样本**执行评估，完成 best checkpoint、预测及 summary 保存。

训练前后逐位比较：

- Protein、RNA、Complex 三个码本均完全相同。
- Protein 编码器 57 个 tensor 改变、RNA 编码器 57 个 tensor 改变、Joint GA 40 个 tensor 改变、Joint 投影 2 个 tensor 改变。

对比证据：`verification/real_checkpoint_comparison.json`。这验证了真实数据下“冻结码本、训练编码器”的行为，不是仅检查 requires_grad 标志。

这次短跑没有有效训练亲和力模型，产生的分数不作为性能结果，也不与原有约 0.556 PCC 或 CoPRA 目标比较。

## 未验证的结论

未执行全部 310 结构的完整 50-epoch 预训练；未执行完整 PRA201/PRA310 五折调参实验；未验证长期码本稳定性或优于随机码本；没有任何“已超过论文指标”的结论。

全 PRA310 无标签预训练与原 train/val 复用均已记录在算法说明和运行元数据中；它们需要在正式实验报告里如实披露。
