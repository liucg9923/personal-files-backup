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
sns.set_style("white", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题2'
scores_file = os.path.join(output_dir, '片区韧性评价结果.csv')
vul_file = os.path.join(output_dir, '路段薄弱性识别.csv')

# ---------------- 2. 数据加载 ----------------
df_scores = pd.read_csv(scores_file)
df_vul = pd.read_csv(vul_file)

# ---------------- 3. 看板 III: 韧性指纹与功能缺口分析 (Resilience Fingerprint & Gap) ----------------
def draw_dashboard_3():
    fig = plt.figure(figsize=(20, 12))
    gs = GridSpec(1, 2, width_ratios=[1, 1.2], wspace=0.3)
    fig.suptitle('城市内涝韧性指纹与评价维度解析 (Dashboard III)', fontsize=26, fontweight='bold', y=0.98)

    # (1) 专业级雷达图 (Radar Chart)
    ax1 = fig.add_subplot(gs[0, 0], polar=True)
    labels = df_scores['二级指标'].tolist()
    values = df_scores['标准得分'].tolist()
    angles = np.linspace(0, 2*np.pi, len(labels), endpoint=False).tolist()
    values += values[:1]
    angles += angles[:1]
    
    ax1.plot(angles, values, 'o-', linewidth=3, color='#e74c3c', label='现状性能')
    ax1.fill(angles, values, alpha=0.2, color='#e74c3c')
    ax1.plot(angles, [100]*len(angles), '--', color='gray', alpha=0.5, label='理想状态')
    ax1.set_xticks(angles[:-1])
    ax1.set_xticklabels(labels, fontsize=12)
    ax1.set_title('A. 韧性多维性能指纹 (现状 vs 理想)', fontsize=18, pad=40)
    ax1.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))

    # (2) 性能缺口排行 (Gap Analysis)
    ax2 = fig.add_subplot(gs[0, 1])
    df_scores['性能缺口'] = 100 - df_scores['标准得分']
    df_gap = df_scores.sort_values('性能缺口', ascending=False)
    
    # 颜色映射：缺口越大颜色越深
    colors = plt.cm.Reds(np.linspace(0.4, 0.9, len(df_gap)))
    bars = ax2.barh(df_gap['二级指标'], df_gap['性能缺口'], color=colors, edgecolor='k', alpha=0.8)
    
    # 添加数值标签
    for bar in bars:
        width = bar.get_width()
        ax2.text(width + 1, bar.get_y() + bar.get_height()/2, f'{width:.1f}%', va='center', fontsize=12, fontweight='bold')
    
    ax2.set_title('B. 系统韧性功能缺口排行 (Gap Analysis)', fontsize=18)
    ax2.set_xlabel('性能损失/缺口程度 (%)')
    ax2.set_xlim(0, 105)
    ax2.grid(True, axis='x', linestyle=':', alpha=0.6)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板3_韧性缺口分析.png'), dpi=300)
    plt.close()

# ---------------- 4. 看板 IV: 脆弱性全景热力与风险映射 (Vulnerability & Risk Landscape) ----------------
def draw_dashboard_4():
    fig = plt.figure(figsize=(20, 12))
    gs = GridSpec(2, 2, hspace=0.35, wspace=0.25)
    fig.suptitle('路网脆弱性全景热力与多维风险映射 (Dashboard IV)', fontsize=26, fontweight='bold', y=0.98)

    # (1) 暴露度-敏感性-滞后性 散点分布图 (3D Bubble Map)
    ax1 = fig.add_subplot(gs[0, 0])
    sc = ax1.scatter(df_vul['暴露度'], df_vul['敏感性'], 
                    s=df_vul['恢复滞后性']*1000 + 100, 
                    c=df_vul['综合脆弱性'], cmap='Spectral_r', alpha=0.8, edgecolors='w')
    ax1.set_xlabel('暴露度 (Exposure)', fontsize=14)
    ax1.set_ylabel('敏感性 (Sensitivity)', fontsize=14)
    ax1.set_title('A. 韧性评价“三要素”交互分布图', fontsize=18)
    plt.colorbar(sc, ax=ax1, label='综合脆弱性指数')
    for i, txt in enumerate(df_vul['路段编号']):
        ax1.annotate(txt, (df_vul['暴露度'][i], df_vul['敏感性'][i]), fontsize=12)

    # (2) 路段脆弱性因子贡献堆叠图 (Factor Contribution)
    ax2 = fig.add_subplot(gs[0, 1])
    df_vul_long = df_vul.sort_values('综合脆弱性', ascending=True)
    y_pos = np.arange(len(df_vul_long))
    
    ax2.barh(y_pos, df_vul_long['暴露度']*0.4, label='暴露度贡献', color='#fc8d59')
    ax2.barh(y_pos, df_vul_long['敏感性']*0.3, left=df_vul_long['暴露度']*0.4, label='敏感性贡献', color='#ffffbf')
    ax2.barh(y_pos, df_vul_long['恢复滞后性']*0.3, left=df_vul_long['暴露度']*0.4 + df_vul_long['敏感性']*0.3, label='恢复滞后性贡献', color='#91bfdb')
    
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(df_vul_long['路段编号'])
    ax2.set_title('B. 各路段脆弱性来源结构剖析', fontsize=18)
    ax2.legend(fontsize=10, loc='lower right')

    # (3) 物理属性与脆弱性的多维热图 (Feature Correlation Heatmap)
    ax3 = fig.add_subplot(gs[1, :])
    feat_cols = ['最低标高 (m)', '设计排水能力 (L/s)', '积水深度 (cm)', '安全度', '综合脆弱性']
    corr_df = df_vul[feat_cols].corr()
    sns.heatmap(corr_df, annot=True, cmap='coolwarm', fmt=".2f", ax=ax3, linewidths=1)
    ax3.set_title('C. 路段物理特征与内涝脆弱性相关性矩阵', fontsize=18)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板4_风险映射分析.png'), dpi=300)
    plt.close()

# ---------------- 5. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级专业可视化脚本(Q2-Pro)启动...")
    draw_dashboard_3()
    print("- 看板 3 已生成")
    draw_dashboard_4()
    print("- 看板 4 已生成")
    print(f"所有高质量可视化成果已存至: {output_dir}")
