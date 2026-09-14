# Models

我们自研的模型迭代。每个版本一个子目录：

```
models/
├── v0/      # 第一个 working baseline（基于某个 idea）
├── v1/      # ...
└── ...
```

每个版本目录建议包含：
- `README.md`：版本说明（基于哪个 idea、与上一版的差异、跑出的数字）
- `model.py`：模型定义
- `train.py`：训练入口
- `configs/`：训练配置

## 当前

无（尚在 baseline 阶段）。等 Prompt-DDG 复现拿到对照数字后开始 v0。
