# 修改报告

## 需求依据

读取用户提供的完整 `task(1).md`。最终算法要求位于第 1460 行；第 1464–1523 行记录了前一助手准备实现的方案，但只有文件名和操作摘要，没有实际新增文件正文。本版从附件压缩包重新实现需求，并独立执行验证，不声称逐字还原未提供的 Windows 文件。

原压缩包 SHA-256：`780bbebaae7ba0f6481fad15bd31d0db82a1601786a215dfc7548e06b38e4dc0`。输入压缩包和 task.md 均未修改。

需求优先级：采用最后明确指定的“固定编码器，仅训练码本和重建头；全 PRA310 预训练；下游冻结码本”方案，不采用前面对话中“预训练编码器”“新增跨模态注意力”等尚未采纳的建议。

## 文件与行为

| 文件 | 修改作用 |
|---|---|
| `pretrain_codebooks.py`（新增） | 三阶段训练、只优化当前码本及辅助头、初始化/死码重置、日志、数据哈希、完整 checkpoint、拒绝覆盖旧结果 |
| `pretrain_tasks.py`（新增） | 无标签结构加载；统一遮蔽类型/角度/几何；Protein/RNA 重建；Complex 锚点距离分桶 |
| `pretrain_io.py`（新增） | 版本化 checkpoint、配置/键/shape/有限值校验；精确恢复 backbone；下游冻结三个码本 |
| `vq.py` | 有效节点 mask、明确的 direct-q 与 STE 两种梯度路径、正确的 codebook/commitment 项、可选归一化、初始化和使用率工具 |
| `vq_models.py` | 修复 `VectorQuantizer(size, dim)` 的参数顺序错误 |
| `model.py` | 给三套 VQ 传有效节点 mask；保存模型配置；Joint 打包传播预训练遮蔽标志；支持码本尺寸/归一化配置 |
| `protein_modules.py`、`rna_modules.py`、`joint_modules.py` | 预训练时涉及遮蔽节点的 pair 特征置零；下游没有遮蔽标志时保持原计算 |
| `train.py` | 加 `--pretrained`，加载匹配的 backbone 和码本、冻结码本并验证；支持单折短跑；评估禁用梯度；添加协议说明、保护输出目录；保留原 MSE 和数据划分 |
| `pretrain/train_*_vq.py` | 把三个占位说明改为实际可运行入口 |
| `test_pretrain.py`（新增） | 17 项独立的行为/梯度/掩码/checkpoint/命令行测试 |
| `run_pretrain.sh`（新增）及 `run_pra*.sh` | 预训练启动入口；原下游脚本允许透传参数 |
| 文档及 `requirements-tested.txt` | 用法、已验证依赖、实验边界和参考来源 |

保持原样的主要文件：`preprocess.py`、`dataset.py`、`constants.py`、`geometry.py`、`geo_attention.py`、`encoders.py`、`layers.py`、`config.py`。没有更换预处理数据格式，也没有改动原模型的 IPA 块或回归头架构。

对全部文件的原始/交付 SHA-256 见交付包外的 `delivery_manifest.json`。相对原附件的文本差异另存 `changes_from_original.patch`，便于复核。

## 交付范围

交付包包含代码、测试、中文运行说明及小型验证记录。它不包含原始 PDB、PRA310 特征数据、Python 虚拟环境、Prompt-DDG 参考仓库，也不包含短跑训练权重。使用师兄已有的同版本 rich8 数据即可初测。

原服务器只读访问：确认连接身份和读取现成 PRA310 特征/CSV 到本地。没有在原服务器运行训练、安装包或修改项目文件；没有租用或操作 AutoDL；没有发送任何微信消息。
