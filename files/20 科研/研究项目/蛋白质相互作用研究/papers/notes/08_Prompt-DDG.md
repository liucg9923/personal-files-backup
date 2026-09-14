# Prompt-DDG — 微环境感知层次提示学习预测 PPI 突变效应

- **场地**：ICML 2024
- **作者**：Lirong Wu et al.（Westlake / Notre Dame）
- **代码**：https://github.com/LirongWu/Prompt-DDG
- **数据**：SKEMPI v2.0（7000 个突变，3 折交叉验证）
- **PDF**：`~/Downloads/科研相关/论文/李哥推荐/08_[突变ΔΔG]_微环境感知层次提示学习预测PPI突变效应_李哥推荐第一篇_arXiv 2024.pdf`
- **状态**：🟡 复现中（详见 [`baselines/prompt-ddg/`](../../baselines/prompt-ddg/README.md)）

## 1. 主任务

输入：野生型 PDB + 突变信息  
输出：结合亲和力变化 ΔΔG（标量回归）

## 2. 辅助状态 / 正反两面

**待精读补充**——目前已知架构含两阶段：
1. **Codebook Pre-training（VAE）**：学习残基微环境的离散 codebook（VQ-VAE 风格）
2. **DDG Prediction**：基于 codebook 提示，回归 ΔΔG

这是否构成 IFUM 那种"正反两面"还需精读判断。

## 3. Loss 公式拆解

**预训练阶段（VAE）**：
```
L_vae = loss_weight × e_q_loss + s_recon_loss + h_recon_loss + x_recon_loss
```
- `e_q_loss`：VQ commitment loss（codebook 学习）
- `s_recon_loss` / `h_recon_loss` / `x_recon_loss`：序列、隐表示、坐标的重建损失
- `loss_weight = 0.005`

**主训练阶段**：DDG 回归损失（待精读补充具体形式）

## 4. 可迁移核心

待精读后填。当前推测：
- 用 VQ-VAE 把残基微环境离散化 → 当作"提示"喂给 ΔΔG 预测器
- 这个"先学结构表示再做下游"的两阶段范式，可以套到我们自研模型

## 关键设计

- **Patch size = 128**：每次只看突变点周围的 128 个残基（局部窗口）
- **GA Encoder**：Geometry-Aware encoder，吃 backbone+CB 原子
- **3-fold CV**：按 complex 划分（不按 mutation），避免数据泄露

## SOTA 数字（论文 Table）

- Per-structure Pearson ≈ 0.47（在 SKEMPI v2 上）
- 训练时间论文称 < 4 小时（A100），M4 Pro 上估算 ~40 小时

## TODO

- [ ] 完整精读，填 §2 §4
- [ ] 跑通完整训练，与论文数字对比
- [ ] 拆解 Codebook 的离散表示如何被 prompt 进 DDG 预测器（找代码 module.py）
