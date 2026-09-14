import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("talk")
sns.set_style("whitegrid", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题2'
q1_output_dir = r'g:\A.lsit\08.建模\校赛\问题1'

# ---------------- 2. 数据加载与清洗 ----------------
# 跳过第一行标题行
df_resilience = pd.read_csv(os.path.join(data_dir, '附表 5.csv'), skiprows=1)
df_resilience.columns = ['一级指标', '二级指标', '计量单位', '片区现状值', '理想满分值', '权重']

# 数据清洗: 填充一级指标的空值 (ffill 处理合并单元格)
df_resilience['一级指标'] = df_resilience['一级指标'].ffill()

# ---------------- 3. 片区现状韧性评分计算 ----------------
# 归一化计算现状得分 (0-1)
scores = []
for i, row in df_resilience.iterrows():
    curr = float(row['片区现状值'])
    ideal = float(row['理想满分值'])
    weight = float(row['权重'])
    
    # 确定指标属性 (正向或负向)
    # 负向指标: 低洼路段占比, 积水消退半衰期, 应急响应时间
    negative_indicators = ['低洼路段占比', '积水消退半衰期', '应急响应时间']
    
    if row['二级指标'] in negative_indicators:
        # 负向指标评分模型: S = 1 - (X_curr - X_ideal) / X_curr (这是一种非线性衰减模型，更符合韧性特征)
        # 或者采用线性比例，但需注意 ideal 可能比 curr 小
        # 这里采用: S = ideal / curr (例如理想消退 20min，现状 40min，得分 0.5)
        score = min(1.0, ideal / curr if curr != 0 else 0)
    else:
        # 正向指标评分模型: S = X_curr / X_ideal
        score = min(1.0, curr / ideal if ideal != 0 else 1)
    
    weighted_score = score * weight
    scores.append({
        '一级指标': row['一级指标'],
        '二级指标': row['二级指标'],
        '权重': weight,
        '标准得分': round(score * 100, 2),
        '加权贡献': round(weighted_score * 100, 2)
    })

df_scores = pd.DataFrame(scores)
total_resilience_score = df_scores['加权贡献'].sum()

# 保存计算结果
df_scores.to_csv(os.path.join(output_dir, '片区韧性评价结果.csv'), index=False, encoding='utf-8-sig')

# ---------------- 4. 路段级薄弱环节识别 ----------------
df_road = pd.read_csv(os.path.join(data_dir, '附表 1.csv'), skiprows=1)
df_q1_res = pd.read_csv(os.path.join(q1_output_dir, '问题1结果.csv'))

# 聚合路段性能指标
road_perf = df_q1_res.groupby('路段编号').agg({
    '积水深度 (cm)': 'max',
    '通行能力系数': 'mean',
    '安全度': 'mean'
}).reset_index()

# 融合物理结构属性
df_vul = pd.merge(road_perf, df_road, on='路段编号')

# 构建多维薄弱指数 (Vulnerability Fingerprint)
def normalize(s, reverse=False):
    if reverse: return (s.max() - s) / (s.max() - s.min())
    return (s - s.min()) / (s.max() - s.min())

df_vul['暴露度'] = normalize(df_vul['积水深度 (cm)']) # 暴露于高水位
df_vul['敏感性'] = normalize(df_vul['最低标高 (m)'], reverse=True) # 标高越低越敏感
df_vul['恢复滞后性'] = normalize(df_vul['设计排水能力 (L/s)'], reverse=True) # 排水越差恢复越慢

# 综合脆弱性 = 暴露度 * 0.4 + 敏感性 * 0.3 + 恢复滞后性 * 0.3
df_vul['综合脆弱性'] = df_vul['暴露度'] * 0.4 + df_vul['敏感性'] * 0.3 + df_vul['恢复滞后性'] * 0.3
df_vul = df_vul.sort_values('综合脆弱性', ascending=False)

df_vul.to_csv(os.path.join(output_dir, '路段薄弱性识别.csv'), index=False, encoding='utf-8-sig')

# ---------------- 5. 顶级学术看板可视化 ----------------
fig = plt.figure(figsize=(22, 16))
gs = plt.GridSpec(2, 2, height_ratios=[1, 1], hspace=0.35, wspace=0.3)
fig.suptitle(f'城市内涝韧性综合评价与薄弱环节识别 (总得分: {total_resilience_score:.2f})', fontsize=28, fontweight='bold', y=0.97)

# (1) 韧性指标雷达图 (Radar Chart)
ax1 = fig.add_subplot(gs[0, 0], polar=True)
labels = df_scores['二级指标'].tolist()
stats = df_scores['标准得分'].tolist()
angles = np.linspace(0, 2*np.pi, len(labels), endpoint=False).tolist()
stats += stats[:1]
angles += angles[:1]
ax1.plot(angles, stats, 'o-', linewidth=3, color='#2c7fb8', label='现状得分')
ax1.fill(angles, stats, alpha=0.25, color='#2c7fb8')
ax1.set_xticks(angles[:-1])
ax1.set_xticklabels(labels, fontsize=12)
ax1.set_title('A. 韧性指标多维评价分布', fontsize=18, pad=40)

# (2) 指标影响程度贡献图 (Contribution Matrix)
ax2 = fig.add_subplot(gs[0, 1])
sns.barplot(data=df_scores, x='加权贡献', y='二级指标', hue='一级指标', dodge=False, ax=ax2, palette='husl')
ax2.set_title('B. 各二级指标对整体韧性的加权贡献', fontsize=18)
ax2.set_xlabel('贡献得分 (Weight * Normalized Score)')

# (3) 路段脆弱性空间相关性分析 (Bubble Plot)
ax3 = fig.add_subplot(gs[1, 0])
sc = ax3.scatter(df_vul['最低标高 (m)'], df_vul['积水深度 (cm)'], 
                s=df_vul['综合脆弱性']*800 + 100, 
                c=df_vul['综合脆弱性'], 
                cmap='RdYlGn_r', alpha=0.8, edgecolors='k')
for i, txt in enumerate(df_vul['路段编号']):
    ax3.annotate(txt, (df_vul['最低标高 (m)'][i], df_vul['积水深度 (cm)'][i]), xytext=(8,8), textcoords='offset points', fontsize=14)
ax3.set_title('C. 路段物理脆弱性识别 (气泡大小=风险指数)', fontsize=18)
ax3.set_xlabel('最低标高 (m)')
ax3.set_ylabel('峰值积水深度 (cm)')
plt.colorbar(sc, ax=ax3, label='综合脆弱性指数')

# (4) 韧性子系统对比与薄弱路段 Top 3
ax4 = fig.add_subplot(gs[1, 1])
sub_means = df_scores.groupby('一级指标')['标准得分'].mean().reset_index()
sns.barplot(data=sub_means, x='一级指标', y='标准得分', palette='Set2', ax=ax4)
ax4.set_title('D. 抵御-恢复-适应 三维子系统均衡度', fontsize=18)
ax4.set_ylim(0, 100)
# 添加文本说明
top3_weak = df_vul.head(3)['路段编号'].tolist()
info_text = f"薄弱环节分析:\n1. 恢复能力(消退时间)得分最低\n2. 关键薄弱路段: {', '.join(top3_weak)}\n3. 适应能力中预警覆盖尚可"
ax4.text(0.5, 60, info_text, transform=ax4.transAxes, fontsize=16, 
        bbox=dict(facecolor='white', alpha=0.8, edgecolor='red'), ha='center')

plt.tight_layout(rect=[0, 0.03, 1, 0.94])
plt.savefig(os.path.join(output_dir, '韧性评价综合看板.png'), dpi=300)

print(f"Resilience Analysis Complete. Score: {total_resilience_score:.2f}")
