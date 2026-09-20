# 历史 VQ 设计说明

以下为原附件中的设计记录。实际实现与可执行命令以 [PRETRAIN_GUIDE.md](PRETRAIN_GUIDE.md) 为准。
本版预训练固定编码器、训练码本及重建头，使用 direct-q 梯度；下游冻结码本，使用 straight-through 梯度训练编码器。

---


Final intended training pipeline

1. Protein structural vocabulary
Protein GAEncoder -> Protein VQ

2. RNA structural vocabulary
RNA GAEncoder -> RNA VQ

3. Interface vocabulary
Complex GAEncoder -> Complex VQ

4. Affinity fine-tuning
lookup:
qP, qR, qC

fusion:
hP+qP, hR+qR, hC+qC

then pooling and affinity prediction.

The VQ module follows Prompt-DDG style:
nearest neighbour quantization
straight-through estimator
codebook loss
commitment loss
