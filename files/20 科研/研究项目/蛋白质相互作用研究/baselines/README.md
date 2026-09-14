# Baselines

我们对各篇 baseline 的复现。**采用 patch 模式**：不 vendor upstream 源码，只存：
- `setup.sh`：一键克隆 upstream + 装环境 + 应用 patch
- `patches/`：我们对 upstream 的所有改动（git diff 格式）
- `configs/`：我们的训练配置（sanity / mini / full）
- `README.md`：复现报告（数据集、metric、SOTA、我们的数字）

upstream 代码本地落到 `baselines/<name>/upstream/`，已加入 `.gitignore`，不污染主仓库。

## 复现状态

| Baseline | 论文 | 上游仓库 | 状态 | 我们的最佳数字 | 论文报告 |
|----------|------|---------|------|---------------|---------|
| **prompt-ddg** | ICML 2024 | [LirongWu/Prompt-DDG](https://github.com/LirongWu/Prompt-DDG) | 🟡 sanity 已通 / 完整训练待跑 | TBD | per-struct Pearson ≈ 0.47 |
| dgcddg | TCBB 2023 | [lennylv/DGCddG](https://github.com/lennylv/DGCddG) | ⏳ 备选 | – | per-struct Pearson ≈ 0.65 |

图例：⏳ 待开始 / 🟡 进行中 / 🟢 完成
