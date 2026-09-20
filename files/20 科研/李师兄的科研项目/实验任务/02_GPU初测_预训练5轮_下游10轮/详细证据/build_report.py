from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
r=json.loads((ROOT/'gpu_trial_audit.json').read_text())
s=r['status']
integrity=json.loads((ROOT/'source_integrity.json').read_text())
assert integrity['all_original_files_unchanged'],integrity
lines=['# 服务器 GPU 初测记录（随机种子 42）','',
'本轮按师兄指定流程执行：检查空闲 GPU，在原项目旁新建副本，先验证预训练与下游衔接，再运行全量数据的首轮训练。',
'', '## 运行位置与配置','',
'- 主机：`jlu4090d`；账号：`lizongming`。',
'- GPU：物理 5 号 NVIDIA GeForce RTX 4090 D，24 GB；使用 UUID 限定可见设备，脚本内对应 `cuda:0`。',
'- Python：3.11.14；PyTorch：2.7.1+cu118；CUDA runtime：11.8；使用已有 `dassl` 环境，未安装或升级依赖。',
'- 工作副本：`/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919`。',
'- 所有新日志、checkpoint 和结果位于该副本的 `validation_runs/` 内。',
'- 种子：42；原始结构特征和数据划分直接只读复用。',
f"- 运行时间（服务器本地时间）：{s['started']} 至 {s['finished']}。",
'- 全量预训练：PRA310 的 310 个唯一结构，Protein、RNA、Complex 各 5 个 epoch，batch size 2；固定随机初始化编码器，只更新当前码本和辅助头。',
'- 下游：PRA201、PRA310 分别运行原有 5 折，每折 10 个 epoch；batch size 8，AMP 开启，Adam 学习率 1e-4；冻结三套码本，训练编码器和回归头。',
'- 此轮是首轮 GPU 训练试验，未使用 Optuna，也不是训练至收敛的结论。',
'', '## 运行完成与资源采样','',
'| 步骤 | 耗时（秒） | 采样最高显存（MiB） | 退出码 |',
'|---|---:|---:|---:|']
for step in s['steps']:
 lines.append(f"| {step['name']} | {step['seconds']:.2f} | {step['sampled_peak_process_mib']} | {step['returncode']} |")
lines += ['', '显存每约 2 秒采样一次，不能视为捕获了所有瞬时峰值。步骤实际命令、PID、起止时间保存在 `initial_trial_status.json`。',
'', '## 三阶段码本预训练','',
'| 阶段 | 首轮重建损失 | 第 5 轮重建损失 | 第 5 轮活跃码数/256 | perplexity | 累计死码重置 |',
'|---|---:|---:|---:|---:|---:|']
for stage,values in r['pretrain_last_epochs'].items():
 a,b=values['first'],values['last']
 lines.append(f"| {stage} | {a['reconstruction_loss']:.6f} | {b['reconstruction_loss']:.6f} | {b['active_codes']}/256 | {b['perplexity']:.2f} | {values['total_dead_resets']} |")
lines += ['', '15 个预训练 epoch 均覆盖全部 310 个结构。损失为训练 batch 均值的均值；使用率与 perplexity 是当轮前向分配的累计统计，不是留出集评估。',
'已独立用种子 42 重建初始化，确认预训练后的所有编码器及 Joint 投影与固定初始化逐项相同；三个码本均发生变化。',
'Complex 阶段的活跃码数从 256 降至 119，perplexity 从约 95.73 降至 32.96，表明分配变得更集中。后续长训练需要观察其使用率；这 5 轮结果不足以单独认定已经发生码本塌缩。',
'', '## 下游五折结果','',
'下表为各折按最佳验证 PCC 选定 checkpoint 后的指标均值 ± 标准差（总体标准差，ddof=0）。四项指标都来自该折同一个 checkpoint，没有分别挑选四项指标各自的最佳 epoch。',
'', '| 数据集 | PCC ↑ | SCC ↑ | RMSE ↓ | MAE ↓ |',
'|---|---:|---:|---:|---:|']
for dataset in ['pra201','pra310']:
 row=r['summary'][dataset]
 lines.append('| '+dataset.upper()+' | '+' | '.join(f"{row[k]['mean']:.4f} ± {row[k]['std']:.4f}" for k in ['pcc','scc','rmse','mae'])+' |')
lines += ['', '逐折分数如下，折编号与原脚本一致：', '',
'| 数据集 | 折 | 最佳 epoch | PCC | SCC | RMSE | MAE |',
'|---|---:|---:|---:|---:|---:|---:|']
for dataset in ['pra201','pra310']:
 for check in r['fold_checks'][dataset]:
  fold=check['fold']
  row=r['summary'][dataset]
  lines.append(f"| {dataset.upper()} | {fold} | {check['best_epoch']} | "+' | '.join(f"{row[k]['values'][fold]:.4f}" for k in ['pcc','scc','rmse','mae'])+' |')
lines += ['', '拼接各折验证预测后重新计算的 OOF 指标如下。相关系数的拼接结果不等于五折相关系数均值，不能混用比较口径。', '',
'| 数据集 | 样本数 | OOF PCC | OOF SCC | OOF RMSE | OOF MAE |',
'|---|---:|---:|---:|---:|---:|']
for dataset in ['pra201','pra310']:
 row=r['summary'][dataset]['oof_concatenated']
 lines.append(f"| {dataset.upper()} | {row['n']} | "+' | '.join(f"{row[k]:.4f}" for k in ['pcc','scc','rmse','mae'])+' |')
lines += ['', '这两套划分没有独立 test 行，原脚本使用同一 val 集选择 checkpoint 并报告结果。因此这里是沿用原协议的验证结果，不是独立测试性能。全 PRA310 无标签预训练还会看到与下游评估折重叠的结构。',
'', '## 代码与冻结行为核验','',
'- 两套数据各 5 折均完成 10 个 epoch，均保存 checkpoint、逐折指标、预测与汇总。',
'- 10 个最终 checkpoint 中的三套码本均与预训练 checkpoint 逐位相同。',
'- 10 折中 Protein、RNA、Joint 编码器和 Joint 投影均有参数更新。',
'- 最终 checkpoint 内所有 tensor 均为有限值。',
'- 部署的 42 个代码、说明与测试文件与已交付 ZIP 中对应文件哈希一致。',
f"- 训练前后核对原项目代码、原始划分和复用特征中的 {integrity['files_checked']} 个既有文件：全部 SHA-256 相同，无缺失或内容变化。",
'', '## 结论与限制','',
'服务器 CUDA 环境上的三阶段预训练、下游 AMP 训练、评估、保存和冻结行为均已验证通过。首轮五折指标只能代表本次 5-epoch 预训练和 10-epoch 下游配置，不足以判断模型最终上限。',
'本轮没有同预算随机码本对照，因此不能把结果归因于码本预训练；没有完整调参或长期码本稳定性结论。',
'初测结束后，训练进程与本轮 tmux 会话均已退出，5 号 GPU 无计算进程，显存回到 18 MiB。模型权重保存在服务器新副本内；本地证据包包含报告、命令、日志、预测和统计，不包含数据特征或模型权重。',
'', '详细证据：`gpu_trial_audit.json`、`gpu_smoke_status.json`、`initial_trial_status.json`，以及各输出目录的 `history.jsonl` / `history.json`、`fold_metrics.csv` 和 `summary.json`。','']
(ROOT/'服务器GPU初测记录-种子42.md').write_text('\n'.join(lines))
print(ROOT/'服务器GPU初测记录-种子42.md')
