# 4090 24GB：先 PRA201、再 PRA310，四张 GPU 并行调四个指标

只做下游亲和力真实训练，不重新预训练。`PRA201` 使用你给出的 `.../PRA201/pretrain/pretrained_codebooks.pt`，`PRA310` 使用对应的 PRA310 文件（你消息中的“210”按路径理解为 PRA201）。

当前为协议 v3，默认使用新目录 `runs/optuna_4090_v3`，与 v1/v2 分开。增加有效 batch 的梯度累积、OOM 自动重试、激活重计算、更省临时显存的注意力运算和 AMP dtype 选择。保留全部指标汇总、特征哈希、划分检查、负相关调度修正及各数据集独立的 VQ 权重。

## 启动

将本目录代码放到服务器现有代码目录，激活原来的 PyTorch/CUDA 环境：

```bash
python -m pip install -r requirements-optuna.txt

# 先看八条实际执行命令，不启动训练
GPU_IDS="0 1 2 3" bash run_optuna_4gpu.sh --dry-run

# 前台运行，建议放在 tmux 会话里
GPU_IDS="0 1 2 3" bash run_optuna_4gpu.sh
```

默认数据根目录为代码目录的上一级；CSV 为 `PRA310/splits/PRA201.csv` 和 `PRA310/splits/PRA310.csv`，特征为 `PRA310/dual3d_interface256_rich`。可显式指定：

```bash
GPU_IDS="0 1 2 3" \
DATA_ROOT=/data/lizongming/DeepRSMA/CoPRA_data \
OUT_ROOT=/data/lizongming/DeepRSMA/CoPRA_data/runs/optuna_4090_v3 \
bash run_optuna_4gpu.sh
```

也可以后台运行（停止方式见下方）：

```bash
nohup env GPU_IDS="0 1 2 3" DATA_ROOT=/data/lizongming/DeepRSMA/CoPRA_data \
  TIMEOUT_HOURS=0 bash run_optuna_4gpu.sh > optuna_launcher.log 2>&1 &
echo $! > optuna_launcher.pid
```

预训练文件默认已写好：

```text
/data/lizongming/DeepRSMA/CoPRA_data/runs/vq_final_20260920_000141_3293498/PRA201/pretrain/pretrained_codebooks.pt
/data/lizongming/DeepRSMA/CoPRA_data/runs/vq_final_20260920_000141_3293498/PRA310/pretrain/pretrained_codebooks.pt
```

可用 `PRA201_PRETRAINED`、`PRA310_PRETRAINED` 环境变量分别覆盖，或用 `PRETRAIN_ROOT` 覆盖共同父目录；特征目录用 `FEATURE_DIR` 覆盖。

## 实验定义

| GPU（按 GPU_IDS 顺序） | 第一个阶段 | 第二个阶段 | 目标 |
|---|---|---|---|
| 第 1 张 | PRA201_mse | PRA310_mse | 验证 MSE 最低 |
| 第 2 张 | PRA201_rmse | PRA310_rmse | 验证 RMSE 最低 |
| 第 3 张 | PRA201_scc | PRA310_scc | 验证 SCC 最高 |
| 第 4 张 | PRA201_pcc | PRA310_pcc | 验证 PCC 最高 |

共八个独立 study，**数据集串行、指标并行**。PRA201 的四个任务全部结束后，才启动 PRA310 的四个任务；同一时刻最多四个训练进程，每张卡一个。每个任务另有一个不训练的 Optuna 控制进程，训练子进程结束后显存释放。请只启动一份四卡启动器，启动器不管理其他用户或其他项目的 GPU 进程。

每个 study 上限 **500 次尝试**，合计最多 4000 次。默认每次完整做 **5 折 × 100 epoch**，不早停、不做 Optuna 剪枝。每次尝试都从给定预训练权重重新开始；每折使用该 trial 的同一个 seed 独立初始化。`TRIALS` 可调整尝试总数，`FOLDS="0 1 2 3 4"` 可指定折。

| 参数 | 搜索空间 |
|---|---|
| 初始 lr | 1e-5、2e-5、3e-5、4e-5、5e-5、6e-5、7e-5、8e-5、9e-5、1e-4 |
| batch size | 4、8、12、16、20、24、28、32 |
| dropout | 0.05、0.10、0.15、0.20、0.25、0.30、0.35 |
| seed | 0 到 2147483647 的整数 |
| RNA / Protein 编码器层数 | 共用 `branch_layers`，2、3、4 |
| Joint encoder 层数 | 独立 `joint_layers`，2、3、4 |

这里 dropout 对应现有模型的亲和力 MLP 中两个 Dropout 层。优化器沿用 Adam，weight decay 固定为 3e-6；ReduceLROnPlateau 监视当前 study 对应指标，保留 factor=0.5、patience=15、min_lr=1e-6。搜索的是**初始学习率**。验证 batch size 默认 1，可用 `EVAL_BATCH_SIZE` 调整；`NUM_WORKERS=0`、`THREADS=2` 为默认值。

## 24GB 显存保护

- 搜索的 batch size 是每次 optimizer 更新的**有效 batch size**，仍为 4～32、步长 4。
- 默认 `MICRO_BATCH_SIZE=2`，完整有效批次留在 CPU，切成每次最多 2 个样本才传入 GPU。比如有效 batch=32，累积 16 次再更新；最后不足整批的损失按真实样本数归一化，梯度裁剪和 AMP scaler 更新只做一次。
- 验证默认每次 1 个样本。默认启用激活重计算，以额外重算换取较少的中间激活保存；注意力的节点点积和聚合用张量收缩，避免大型广播临时张量，保持模型参数形状和权重兼容。
- AMP 默认 `auto`：支持 BF16 时用 BF16，否则 FP16；FP16 使用 GradScaler。可通过 `AMP_DTYPE=bfloat16` 或 `float16` 显式指定。`PYTORCH_CUDA_ALLOC_CONF` 未设置时，训练子进程会设置 `expandable_segments:True`，帮助减少变长输入造成的碎片。
- CUDA OOM 后退出该子进程，把 micro batch 减半（默认 2→1），验证 batch 降为 1，然后用相同 seed、相同有效 batch 和同组参数，从第一个 fold 的第一个 epoch 重跑。重试属于同一个 trial，不额外占 500 次额度。先前失败尝试的日志和指标保留，模型文件清理。
- micro/eval batch 都为 1 仍 OOM，则该 trial 记 FAIL 并继续下一组；不偷偷改变层数或有效 batch。代码/数据错误仍明确停止该 study。
- `runtime.json` 记录实际 micro batch、有效 batch、OOM 重试次数；`best_params.json` 包含最佳 trial 的运行配置，生成的复现命令会使用最终成功的 micro batch。每 epoch 的 `history.jsonl` 记录 PyTorch 峰值 allocated/reserved 显存（GiB）。

若更保守，启动时直接加 `MICRO_BATCH_SIZE=1`。梯度累积在数学上对样本平均损失进行相同的加权；浮点求和次序、Dropout 随机数和 AMP 会使其不保证与整批训练逐位一致，因此 v3 单独保存实验协议。这些措施不能保证任意结构、任意后台显存占用下都不 OOM；本地无 CUDA，GPU 峰值需在服务器实测。

四个 study 的反向传播损失都仍是 MSE；“优化 SCC/PCC”指 Optuna 以该验证指标选参数、选 epoch，并用该指标调度学习率，没有把训练损失改成 SCC/PCC。相关系数调度使用绝对阈值 `threshold_mode=abs, threshold=1e-4`，避免负值平台被相对阈值误认为持续进步；MSE/RMSE 保留相对阈值。

每折按当前目标指标选择最佳 epoch，Optuna 的 objective 是这些**每折最佳验证指标的算术平均**。不会把某一折某一 epoch 的多个指标独立拼成虚构的一行。每个 trial 同时保存按 MSE/RMSE/SCC/PCC 各自选 epoch 的四套完整指标；最终每个数据集有四个独立 study 最优参数结果。单折中 MSE 和 RMSE 单调对应，通常选中相同 epoch；仍按你的要求独立搜索。

例如按 MSE 选中第 37 epoch，就在同一条记录里保存第 37 epoch 的 MSE、RMSE、MAE、SCC、PCC；PCC 自己最好的 epoch 另存一条。汇总带有折编号、各折所选 epoch、每个指标的均值、标准差和有限值折数。相关系数未定义时记为空并显示有效折数，不会假装成五折都有分数。

搜索期间只跑 train/val，**不读取或评价 test 样本**。如果原 CSV 没有独立 test 划分，最优验证分数不是独立测试性能。确定参数后可运行对应 study 的 `rerun_best.sh`，复现最佳 trial 的训练并使用原训练脚本评价 test；无 test 时原脚本会明确标注复用 val。由于同时调 seed，后续固定最佳超参数再用多个 seed 验证会更利于判断稳定性。

## 预训练权重与层数变化

三个码本逐值加载并冻结；Protein/RNA 编码器、Joint 编码器、投影、模态嵌入和归一化等结构主干均加载权重并参与下游微调；亲和力预测头随机初始化。

默认预训练加载接口仍严格检查架构；调参显式启用 `--pretrained-depth-policy repeat-last`：

- 同层数：全部对应加载。
- 加深：前面的层对应加载，新增层复制该编码器的最后一个预训练层，复制后各层参数独立训练。
- 减少层数：保留前 N 层，多出的预训练层不使用。
- 只允许层数不同；维度、码本规格等仍需匹配，缺权重或损坏权重直接报错。

这是初始化迁移，改变层数后不保证原预训练模型函数不变。每折输出 `pretrained_load_fold_N.json`，包含层映射、未使用的源层张量和加载数量。

## 一周预算、停止与续跑

四卡启动器默认 `TIMEOUT_HOURS=168`，将这一周平均分成两阶段：PRA201 最多启动新 trial 84 小时，之后四个任务全部结束，再给 PRA310 84 小时。到时不再启动新 trial，当前 trial（及其 OOM 重试）会跑完，因此总用时可能超过一周。每个 study 仍最多 500 次尝试，时间预算可能先到。

**若要先把 PRA201 四个 study 各 500 次都跑完，再开始 PRA310，请用 `TIMEOUT_HOURS=0`，上面的后台启动命令已如此设置。** 这不会自动一周停止，可随时用 STOP 或信号停止。单独运行 `tune_optuna.py` 时，`--timeout-hours` 表示该 study 自己的预算。

默认输出目录是 `${DATA_ROOT}/runs/optuna_4090_v3`。相同 `OUT_ROOT` 再启动即可续跑，计数累计到 500，不额外加 500。续跑时再次先检查 PRA201，已经达到 500 次的 study 会直接结束，再进入 PRA310；时间预算在每次启动重新计时。失败和手动中断的 trial 也计入总尝试数，但不参与最优选择。中断的 trial 不从 epoch 中途续训。修改数据、折、epoch、micro batch 或训练协议需要新输出目录，以免混用不同协议。

启动时校验 CSV、预训练权重和本次 train/val 涉及的特征文件内容哈希，检测同一 fold 中 train/val/test 的 PDB ID 是否交叉，以及 train/val 标签是否有限。这里对 test 只检查 CSV 内的分区 ID，不加载 test 特征或计算 test 指标。启动后请保持输入文件不变。

```bash
# 平稳停止全部任务：当前 trial 完成后停
touch /data/lizongming/DeepRSMA/CoPRA_data/runs/optuna_4090_v3/STOP

# 只平稳停止一个 study
touch /data/lizongming/DeepRSMA/CoPRA_data/runs/optuna_4090_v3/PRA201_mse/STOP

# 马上停止后台启动器及其八个任务；已完成 trial 保留
kill -TERM "$(cat optuna_launcher.pid)"

# 只立即停止一个任务
kill -TERM "$(cat /data/lizongming/DeepRSMA/CoPRA_data/runs/optuna_4090_v3/PRA201_mse/worker.pid)"
```

续跑前移除你创建的相应 `STOP` 文件。同一 study 具有操作系统互斥锁，重复启动会拒绝运行，独立 SQLite 数据库避免八个 study 争用同一数据库。输出目录建议放服务器本地磁盘，避免网络文件系统上的 SQLite 锁问题。

非有限损失以及降到最小 micro batch 仍然 OOM 的 trial 记 FAIL 后继续。训练代码或数据错误会停止该 study；该阶段有 worker 非正常退出时，启动器不会进入下一数据集，请根据对应日志修复后续跑。

## 看结果

```text
optuna_4090_v3/
  logs/PRA201_mse.log             # 每个 worker 一份日志
  PRA201_mse/                     # 其余七个 study 结构相同
    study.sqlite3                # 持久化 trial 与 Optuna 搜索历史
    protocol.json                # 数据/预训练文件哈希与训练协议
    trials.csv                   # 已尝试参数、状态、分数
    trial_metrics.csv            # 每 trial × 四种选择规则，五个指标的平铺汇总
    best_metrics.csv             # 当前最优 trial 的四条完整指标记录
    best_params.json             # 最优参数、分数、模型目录、四套指标
    rerun_best.sh                # 最优参数复现并评价 test 的命令
    trials/trial_00000/
      params.json
      command.json
      train.log
      result.json
      runtime.json              # micro/effective batch、OOM 重试记录
      oom_attempt_01.log        # 只有发生 OOM 重试时才有
      training/
        selection_summary.json
        selection_fold_metrics.csv
        pretrained_load_fold_0.json
        fold_0/
          history.jsonl
          best_val_metrics.json
          best_val_mse.pt
          best_val_rmse.pt
          best_val_scc.pt
          best_val_pcc.pt
```

为了避免 4000 次 × 五折 × 四套模型占满磁盘，默认只保留各 study 当前最优 trial 的模型权重，其他 trial 的参数、日志、指标和曲线仍保留。`KEEP_CHECKPOINTS=all` 可保留全部模型。`best_params.json` 每个 trial 结束后更新；`--export-only` 可从已有数据库重新导出汇总，无需启动训练。

查看某 study 按自身目标选出的全部伴随指标时，打开 `best_metrics.csv` 中 `is_objective_selection=True` 的那一行即可；JSON 对应 `best_params.json` 的 `selected_validation_metrics`。`trials.csv` 也增加了 `user_attrs_selected_val_mse/rmse/mae/scc/pcc` 五个标量列。

若仅单独启动某个任务：

```bash
python -u tune_optuna.py --dataset PRA201 --metric mse --gpu 0 \
  --data-root /data/lizongming/DeepRSMA/CoPRA_data \
  --out-root /data/lizongming/DeepRSMA/CoPRA_data/runs/optuna_4090_v3
```

Optuna API 参考：[Study.optimize / 持久化 study](https://optuna.readthedocs.io/en/stable/reference/generated/optuna.study.Study.html)。

显存策略参考：[PyTorch 梯度累积](https://docs.pytorch.org/docs/main/notes/amp_examples.html)、[激活重计算](https://docs.pytorch.org/docs/stable/checkpoint.html)、[CUDA 内存分配](https://docs.pytorch.org/docs/main/notes/cuda.html)。

## 下一轮可考虑的搜索项

当前仍只搜索约定的参数，没有自动扩大搜索空间。若第一轮后还有预算，我建议优先考虑 `weight_decay`（例如 1e-6、3e-6、1e-5、3e-5、1e-4），其次是预训练主干和新预测头的学习率比例；需要另建协议和输出目录。暂不搜索特征维度或码本大小，它们会破坏现有权重的形状兼容。

选出的验证最优分数含有调参选择带来的乐观偏差；固定前几组参数再用多个 seed 复跑，并在独立 test 或外层交叉验证上评价，才更利于判断泛化。参考：[scikit-learn 对嵌套与非嵌套交叉验证的说明](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html)。
