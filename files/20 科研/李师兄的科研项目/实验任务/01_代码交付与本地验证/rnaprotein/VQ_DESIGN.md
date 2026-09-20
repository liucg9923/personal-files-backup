# 历史 VQ 设计说明

以下为原附件中的设计记录。实际实现与可执行命令以 [PRETRAIN_GUIDE.md](PRETRAIN_GUIDE.md) 为准。
本版预训练固定编码器、训练码本及重建头，使用 direct-q 梯度；下游冻结码本，使用 straight-through 梯度训练编码器。

---

Implemented VQ foundation.

Final target pipeline:

Protein pretraining:
Protein GAEncoder -> Protein VQ -> protein_codebook.pt

RNA pretraining:
RNA GAEncoder -> RNA VQ -> rna_codebook.pt

Complex pretraining:
Protein encoder + RNA encoder -> Complex GAEncoder -> Complex VQ -> complex_codebook.pt

Fine-tuning:
query the three codebooks and use vectors as structural prompts.
