# 历史 VQ 设计说明

以下为原附件中的设计记录。实际实现与可执行命令以 [PRETRAIN_GUIDE.md](PRETRAIN_GUIDE.md) 为准。
本版预训练固定编码器、训练码本及重建头，使用 direct-q 梯度；下游冻结码本，使用 straight-through 梯度训练编码器。

---


Integrated Prompt-VQ version.

Forward:
Protein GA -> VQ_P -> hP+qP
RNA GA -> VQ_R -> hR+qR
Joint interface GA -> VQ_C -> hC+qC

The original dataset and geometry pipeline are kept.
