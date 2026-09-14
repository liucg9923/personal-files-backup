# Prompt-DDG 复现

ICML 2024 · [arXiv:2405.10348](https://arxiv.org/abs/2405.10348) · [upstream](https://github.com/LirongWu/Prompt-DDG)

## 一键复现

```bash
./setup.sh        # clone upstream + 创建 conda 环境 + 应用 mps_macos_compat.patch
./run.sh sanity   # 快速验证整套流程（约 30 分钟）
./run.sh mini     # 一晚跑完版（pre 200 + train 1000，约 7 小时）
./run.sh full     # 论文原配（pre 2000 + train 7000，M4 Pro 约 38 小时；建议 5090）
```

## 我们做了哪些改动（patches/mps_macos_compat.patch）

| 文件 | 改动 | 原因 |
|------|------|------|
| `code/train.py` | `device` 选择加 MPS 分支；`num_workers=4 → 0` | M4 Pro 用 MPS；macOS multiprocessing fork 兼容 |
| `code/model.py` | 同 device 改造 | 同上 |
| `code/module.py` | 同 device 改造 | 同上 |
| `code/trainer.py` | `recursive_to` 兼容 MPS（不再硬调 `.cuda()`）| 原代码 try-except 在 MPS 上仍报错 |
| `code/utils.py` | `set_seed` 包护 `torch.cuda.*` 调用；加 MPS seed | 防 AttributeError |
| `configs/param_configs.json` | sanity check 用的 epoch 缩减 | 见 `configs/sanity.json` |

## 配置矩阵（configs/）

| 配置 | pre_epoch | max_epoch | val_freq | M4 Pro 估时 | 用途 |
|------|-----------|-----------|----------|------------|------|
| sanity | 10 | 50 | 25 | ~30 min | 验证 MPS / 数据流 / metric 正确性 |
| mini | 200 | 1000 | 200 | ~7 h | 一晚跑完，能拿到接近收敛的 baseline 数字 |
| full | 2000 | 7000 | 1000 | ~38 h | 论文原配（建议 5090 / 周末） |

## 关键性能（M4 Pro 实测）

| 指标 | 数值 |
|------|------|
| Pretrain step | ~50 s/step（含 MPS 编译开销，稳态可能更快）|
| Train step | ~5.5 s/fold（每 epoch 跑 3 fold = 16.5s）|
| Validate batch | ~2.7 s/batch（forward only）|
| Validate per fold | ~80 batch × 2.7s × 3 fold ≈ 11 min |

## 复现结果（待填）

待完整训练完成后填入：
- per-structure Pearson / Spearman
- per-structure RMSE / MAE
- 与论文数字的差异分析
