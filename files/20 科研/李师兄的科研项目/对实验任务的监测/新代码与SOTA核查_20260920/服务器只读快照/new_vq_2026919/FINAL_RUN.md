# 最终实验入口

只运行 `run_vq_full.sh`。它按顺序完成：

1. PRA201：用全部 201 个结构进行 500 epoch 单阶段 VQ 预训练，再做 PRA201 五折 ΔG 训练。
2. PRA310：从新的随机初始化重新进行 500 epoch 单阶段 VQ 预训练，再做 PRA310 五折 ΔG 训练。

每一批预训练同时计算蛋白重建、RNA 重建和蛋白-RNA 距离重建。蛋白编码器、RNA 编码器、联合投影、Joint GA 和三个 VQ 码本都会更新；下游加载预训练编码器和码本，冻结三个码本，重新随机初始化 ΔG 头，并以纯 MSE 微调其余网络。

每个数据集各自保存：

- `pretrain/history.jsonl` 和 `pretrain.log`：500 个预训练 epoch 的记录；
- `pretrain/pretrained_codebooks.pt`：三个 VQ 码本和预训练结构网络；
- `pretrain/vq_codebooks.pt`：仅三个码本的明确导出；
- `pretrain/joint_last.pt`：每 10 epoch 更新的可恢复检查点；
- `finetune.log`：每个下游 epoch 的 train 随后 val 指标；
- `finetune/fold_*/best_model.pt`：每一折按最高验证 PCC 选择的模型；
- `finetune/summary.json` 与 `fold_metrics.csv`：五折汇总。

服务器前台运行命令：

```bash
cd /data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919
GPU_ID=6 BATCH_SIZE=2 bash run_vq_full.sh
```

脚本不使用 `nohup`。`CUDA_VISIBLE_DEVICES=6` 会让进程内的 `cuda:0` 对应物理 6 号卡。
