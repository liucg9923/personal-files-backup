# GW 21特征 SHAP 交互矩阵与分组散点复现

## 结果

- 图像：`复现图_GW_SHAP21交互矩阵与分组散点.png`（同时输出 SVG/PDF）
- 交互矩阵：`均值绝对SHAP交互矩阵_GW_21特征.csv`
- 六组散点原始值：`六组SHAP交互散点_GW_21特征.csv`
- 模型与运行信息：`模型信息_GW_21特征.json`

## 模型与计算原理

目标变量为原始工作簿的 `GW`（0/1）。显式选取 EAP、RG、CG、SUB、MA、PC、LINST、ANAL、OP、HON、INN、Size、INDCD、Lev、Dual、Mshare、RF、HPF、Board、Indep、SOE 共 21 个数值特征。用 `train_test_split(test_size=0.30, random_state=42, stratify=GW)` 划分测试样本；XGBoost 二分类器在完整数据上重新拟合，随后对测试集计算 `shap.TreeExplainer(model).shap_interaction_values(X_test)`。

SHAP 交互矩阵中，非对角元素表示两个特征共同作用于模型输出的贡献；图中热图展示测试样本上 `mean(abs(interaction))` 的下三角，主对角线置零以突出成对交互。六个散点面板横轴为一个特征，纵轴为对应的成对 SHAP 交互值，按另一个特征的全样本中位数分组（蓝色为 `≤ median`，红色为 `> median`），并画出 y=0 参考线。

## 可复现边界

原始老师脚本及其 21 特征模型超参数没有随参考图片一并提供。此版本沿用之前 GW/XGBoost 复现中已验证的固定参数，因此属于基于同一数据、特征、模型家族和随机种子的可复现实验；若老师使用了不同调参结果、训练集或 SHAP 输出变换，数值和点云会有差异。

运行时间：`2026-10-24T10:59:55.458448+00:00`；样本数 `22009`，测试样本 `6603`。
