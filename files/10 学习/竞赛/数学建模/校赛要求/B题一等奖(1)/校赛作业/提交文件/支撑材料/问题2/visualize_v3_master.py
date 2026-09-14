import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
import os

# ---------------- 1. 极致学术风格配置 ----------------
sns.set_context("paper", font_scale=1.5)
sns.set_style("white")

# 强制设置中文字体，解决乱码问题
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun', 'Arial']
plt.rcParams['axes.unicode_minus'] = False
plt.rc('font', family='SimHei') # 核心修复：强制全局使用黑体

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题2'
scores_file = os.path.join(output_dir, '片区韧性评价结果.csv')
vul_file = os.path.join(output_dir, '路段薄弱性识别.csv')

# ---------------- 2. 数据加载 ----------------
df_scores = pd.read_csv(scores_file)
df_vul = pd.read_csv(vul_file)

# ---------------- 3. 问题2：内涝韧性评价顶级看板 ----------------
def draw_q2_master_dashboard():
    fig = plt.figure(figsize=(24, 16))
    gs = GridSpec(2, 2, figure=fig, hspace=0.3, wspace=0.3)
    fig.suptitle('城市内涝韧性综合评价顶级看板 (Master Dashboard II)', fontsize=32, fontweight='bold', y=0.98)

    # (1) 南丁格尔玫瑰图 (Nightingale Rose Diagram - Resilience Indicators)
    ax1 = fig.add_subplot(gs[0, 0], polar=True)
    labels = df_scores['二级指标'].tolist()
    values = df_scores['标准得分'].tolist()
    weights = df_scores['权重'].tolist()
    
    # 计算角度宽度 (由权重决定)
    widths = np.array(weights) * 2 * np.pi
    angles = np.concatenate(([0], np.cumsum(widths)[:-1]))
    
    colors = sns.color_palette("viridis", len(labels))
    bars = ax1.bar(angles, values, width=widths, bottom=0.0, color=colors, edgecolor='white', alpha=0.8, align='edge')
    
    ax1.set_xticks(angles)
    ax1.set_xticklabels(labels, fontsize=12)
    ax1.set_title('A. 韧性评价指标南丁格尔玫瑰图 (半径=得分, 宽度=权重)', fontsize=20, pad=40)

    # (2) 韧性子系统对比与功能缺口 (Subsystem Gap Analysis)
    ax2 = fig.add_subplot(gs[0, 1])
    sub_means = df_scores.groupby('一级指标').agg({'标准得分': 'mean', '加权贡献': 'sum'}).reset_index()
    x = np.arange(len(sub_means))
    ax2.bar(x, sub_means['标准得分'], color='#34495e', alpha=0.7, label='维度平均分')
    ax2.set_xticks(x)
    ax2.set_xticklabels(sub_means['一级指标'])
    ax2.set_ylim(0, 100)
    ax2.set_title('B. 抵御-恢复-适应 三大维度性能均衡性分析', fontsize=20)
    # 添加标注
    for i, v in enumerate(sub_means['标准得分']):
        ax2.text(i, v + 2, f'{v:.1f}', ha='center', fontweight='bold')
    ax2.grid(True, axis='y', linestyle=':', alpha=0.6)

    # (3) 路段脆弱性风险景观 (Vulnerability Risk Landscape)
    ax3 = fig.add_subplot(gs[1, 0])
    sns.kdeplot(data=df_vul, x='最低标高 (m)', y='积水深度 (cm)', fill=True, cmap="rocket_r", ax=ax3, alpha=0.5)
    sns.scatterplot(data=df_vul, x='最低标高 (m)', y='积水深度 (cm)', size='综合脆弱性', hue='综合脆弱性', 
                    palette='rocket_r', sizes=(100, 1000), ax=ax3, edgecolor='w')
    for i, row in df_vul.iterrows():
        ax3.text(row['最低标高 (m)']+0.1, row['积水深度 (cm)'], row['路段编号'], fontsize=12)
    ax3.set_title('C. 路段物理脆弱性空间密度分布', fontsize=20)

    # (4) 治理决策优先级象限 (Action Priority Matrix)
    ax4 = fig.add_subplot(gs[1, 1])
    # X=权重, Y=得分 (得分越低权重越高越优先)
    scatter = ax4.scatter(df_scores['权重'], df_scores['标准得分'], s=500, c=df_scores['加权贡献'], 
                         cmap='coolwarm', edgecolors='k', alpha=0.8)
    ax4.axvline(x=df_scores['权重'].mean(), color='gray', linestyle='--')
    ax4.axhline(y=50, color='gray', linestyle='--')
    ax4.set_xlabel('权重 (重要程度)')
    ax4.set_ylabel('标准得分 (性能水平)')
    ax4.set_title('D. 韧性提升治理决策优先级矩阵', fontsize=20)
    for i, txt in enumerate(df_scores['二级指标']):
        ax4.annotate(txt, (df_scores['权重'][i], df_scores['标准得分'][i]), fontsize=11, xytext=(5,5), textcoords='offset points')
    plt.colorbar(scatter, ax=ax4, label='当前韧性贡献度')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, 'Q2_顶级韧性看板.png'), dpi=300)
    plt.close()

if __name__ == "__main__":
    draw_q2_master_dashboard()
    print("Q2 顶级看板已完成")
