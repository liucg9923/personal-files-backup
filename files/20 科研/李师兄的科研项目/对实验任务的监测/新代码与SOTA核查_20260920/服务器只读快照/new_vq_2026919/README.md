# Protein–RNA VQ 预训练补全版

**先读 [PRETRAIN_GUIDE.md](PRETRAIN_GUIDE.md)**：包含算法约定、短跑命令、正式三阶段预训练、下游冻结码本训练及评估边界。

本版以用户附件为基线，保留原 IPA 风格主干，补全真正的无标签码本预训练。没有提供经过完整训练、可用来比较分数的新权重。

```text
固定 Protein 编码器 → Protein VQ → 角度/类型重建
固定 RNA 编码器     → RNA VQ     → 角度/类型重建
固定两分支与 Joint  → Complex VQ → CA–C4′ 距离重建

保存固定 backbone 初始化 + 学到的三个码本
                     ↓
下游：加载同一初始化，冻结码本，训练编码器和 ΔG 头
```

预训练入口：`pretrain_codebooks.py` 或 `bash run_pretrain.sh`。
下游入口：`train.py --pretrained PATH/pretrained_codebooks.pt`。

以下保留原始几何架构说明。

---

# PRA rich hierarchical joint 3D model

Architecture:

```text
Protein rich features -> Protein stem/pair -> 2-layer Protein GA --\
                                                               +-> pack same interface -> 2-layer Joint GA -> Mean+Max -> MLP -> ΔG
RNA rich features     -> RNA stem/pair     -> 2-layer RNA GA ----/
```

The total GABlock count remains 6 (2 protein + 2 RNA + 2 joint), equal to the previous dual 3+3 architecture, but now the final stage explicitly models protein-RNA interactions.

## Rich protein geometry
Each residue remains one graph node but contains 8 geometry points:
`N, CA, C, O, CB, SC_CENTER, SC_FUNC1, SC_FUNC2`, plus `phi/psi/omega`, `chi1..chi4`, and an aromatic-ring normal when available.

`SC_FUNC1/2` preserve chemically meaningful distal groups (e.g. ARG NH1/NH2, ASP OD1/OD2, GLU OE1/OE2, LYS NZ, aromatic ring/OH etc.).

## Rich RNA geometry
Each nucleotide remains one graph node with:
`P, OP1, OP2, C4', C1', N1/N9, BASE_CENTER, BASE_EDGE`, plus `alpha,beta,gamma,delta,epsilon,zeta,chi` and a base-plane normal.

## Important
This uses a new processed schema and directory:

```text
PRA310/dual3d_interface256_rich
```

If the rich8 processed data is missing, preprocess from this package directory (existing rich8 data can be reused):

```bash
python preprocess.py --patch-size 256
```

Training defaults: branch layers=2, joint layers=2, node dim=128, branch pair dim=64, joint pair dim=32, cutoff=15A, KNN=15, Adam lr=1e-4, patience=50, best epoch selected by val PCC.

## Joint modality separation update
Before the joint encoder, branch embeddings now occupy disjoint blocks:
- Protein node: `[h_protein, zeros]`
- RNA node: `[zeros, h_rna]`

The 256-D block-sparse latent (with the default 128-D branch width) is mapped by a shared 256->128 projection before the Joint GA. Training prints total/trainable parameter counts, with a module breakdown on fold 0.
