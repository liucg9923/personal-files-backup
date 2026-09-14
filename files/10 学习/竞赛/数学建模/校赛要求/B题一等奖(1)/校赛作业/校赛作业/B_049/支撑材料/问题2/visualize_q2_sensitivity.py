import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("talk")
sns.set_style("whitegrid", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题2'
scores_file = os.path.join(output_dir, '片区韧性评价结果.csv')

# ---------------- 2. 数据加载 ----------------
df_scores = pd.read_csv(scores_file)

# ---------------- 3. 看板 V: 决策支持与指标敏感性分析 (Decision Support & Sensitivity) ----------------
def draw_dashboard_5():
    fig = plt.figure(figsize=(20, 12))
    gs = GridSpec(2, 2, height_ratios=[1.2, 1], hspace=0.35, wspace=0.25)
    fig.suptitle('韧性提升决策支持与指标敏感性深度分析 (Dashboard V)', fontsize=26, fontweight='bold', y=0.98)

    # (1) 权重 vs 得分 散点矩阵 (Strategic Priority Matrix)
    ax1 = fig.add_subplot(gs[0, 0])
    # 优先级识别：高权重且低得分的指标是优先提升项
    scatter = ax1.scatter(df_scores['权重'], df_scores['标准得分'], 
                         s=df_scores['加权贡献']*20 + 100, 
                         c=df_scores['加权贡献'], cmap='viridis_r', alpha=0.8, edgecolors='k')
    ax1.set_xlabel('指标权重 (Importance)', fontsize=14)
    ax1.set_ylabel('现状标准得分 (Performance)', fontsize=14)
    ax1.set_title('A. 治理优先级象限分析 (Strategic Matrix)', fontsize=18)
    # 划分象限
    ax1.axvline(x=df_scores['权重'].mean(), color='gray', linestyle='--', alpha=0.5)
    ax1.axhline(y=50, color='gray', linestyle='--', alpha=0.5)
    ax1.text(0.13, 10, '优先改进区', color='red', fontsize=12, fontweight='bold')
    ax1.text(0.08, 90, '优势保持区', color='green', fontsize=12, fontweight='bold')
    
    for i, txt in enumerate(df_scores['二级指标']):
        ax1.annotate(txt, (df_scores['权重'][i], df_scores['标准得分'][i]), fontsize=11)
    plt.colorbar(scatter, ax=ax1, label='韧性贡献度')

    # (2) 指标提升敏感性模拟 (Tornado Chart Concept)
    ax2 = fig.add_subplot(gs[0, 1])
    # 模拟：如果每个指标提升 10%，总分会增加多少？
    df_scores['提升贡献'] = 10.0 * df_scores['权重'] 
    df_sens = df_scores.sort_values('提升贡献', ascending=True)
    ax2.barh(df_sens['二级指标'], df_sens['提升贡献'], color='skyblue', edgecolor='k', alpha=0.8)
    ax2.set_title('B. 韧性提升敏感性分析 (各指标提升10%对总分的边际贡献)', fontsize=18)
    ax2.set_xlabel('总分提升量 (Points)')

    # (3) 子系统贡献层级 (Hierarchical Contribution)
    ax3 = fig.add_subplot(gs[1, :])
    sub_contribution = df_scores.groupby('一级指标')['加权贡献'].sum().reset_index()
    # 绘制水平堆叠图，展示各子系统对总分（49.53）的构成
    left = 0
    colors_sub = sns.color_palette("Set2", 3)
    for i, row in sub_contribution.iterrows():
        ax3.barh(['总韧性得分构成'], row['加权贡献'], left=left, color=colors_sub[i], label=row['一级指标'], edgecolor='k', height=0.6)
        ax3.text(left + row['加权贡献']/2, 0, f"{row['加权贡献']:.1f}", va='center', ha='center', fontweight='bold')
        left += row['加权贡献']
    
    ax3.set_xlim(0, 100)
    ax3.set_title('C. 总韧性得分的子系统构成比例', fontsize=18)
    ax3.legend(loc='upper right')
    ax3.set_xlabel('韧性分数 (Total = 49.53)')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板5_决策敏感性分析.png'), dpi=300)
    plt.close()

if __name__ == "__main__":
    draw_dashboard_5()
    print("- 看板 5 已生成")
