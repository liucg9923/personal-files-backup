import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
from mpl_toolkits.mplot3d import Axes3D
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("talk")
sns.set_style("white", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')

# ---------------- 2. 数据加载与融合 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)

# ---------------- 3. 看板 5: 三维时空景观与相空间导数 (3D Landscape & Phase Velocity) ----------------
def draw_dashboard_5():
    fig = plt.figure(figsize=(20, 14))
    fig.suptitle('城市路网内涝动力学三维演化与相空间稳定性分析 (Dashboard V)', fontsize=26, fontweight='bold', y=0.98)
    
    # (1) 3D 积水时空曲面 (3D Surface)
    ax1 = fig.add_subplot(2, 2, 1, projection='3d')
    pivot_h = df_res.pivot(index="时间 (min)", columns="路段编号", values="积水深度 (cm)")
    X = np.arange(len(pivot_h.columns))
    Y = pivot_h.index.values
    X, Y = np.meshgrid(X, Y)
    Z = pivot_h.values
    
    surf = ax1.plot_surface(X, Y, Z, cmap='viridis', edgecolor='none', alpha=0.8)
    ax1.set_xticks(np.arange(len(pivot_h.columns)))
    ax1.set_xticklabels(pivot_h.columns)
    ax1.set_xlabel('路段编号')
    ax1.set_ylabel('时间 (min)')
    ax1.set_zlabel('深度 (cm)')
    ax1.set_title('A. 路网积水时空演化三维流形', fontsize=16, pad=20)
    fig.colorbar(surf, ax=ax1, shrink=0.5, aspect=10, label='积水深度 (cm)')

    # (2) 积水变化速率相图 (dH/dt vs H)
    ax2 = fig.add_subplot(2, 2, 2)
    for road in df_road['路段编号']:
        data = df_res[df_res['路段编号'] == road].copy()
        data['dH_dt'] = data['积水深度 (cm)'].diff() / 5.0
        ax2.plot(data['积水深度 (cm)'], data['dH_dt'], 'o-', alpha=0.6, label=road)
    ax2.axhline(0, color='black', linestyle='--', alpha=0.3)
    ax2.set_xlabel('积水深度 $H$ (cm)')
    ax2.set_ylabel('积水变化率 $dH/dt$ (cm/min)')
    ax2.set_title('B. 积水演化相空间稳定性分析', fontsize=16, loc='left')
    ax2.legend(ncol=2, fontsize=10)
    ax2.grid(True, linestyle=':', alpha=0.6)

    # (3) 韧性损失的时空热力分布 (Functional Loss Distribution)
    ax3 = fig.add_subplot(2, 2, 3)
    pivot_loss = df_res.pivot(index="路段编号", columns="时间 (min)", values="通行能力系数")
    sns.heatmap(1 - pivot_loss, cmap="Reds", ax=ax3, cbar_kws={'label': '功能损失度'})
    ax3.set_title('C. 全路网功能损失度 $(1 - C)$ 时空分布', fontsize=16, loc='left')

    # (4) 累计积水总量与排水效率对比 (Scatter Matrix Influence)
    ax4 = fig.add_subplot(2, 2, 4)
    total_impact = df_res.groupby('路段编号').agg({
        '积水深度 (cm)': 'sum',
        '通行能力系数': 'mean'
    }).reset_index()
    total_impact = pd.merge(total_impact, df_road, on='路段编号')
    sns.scatterplot(data=total_impact, x='设计排水能力 (L/s)', y='积水深度 (cm)', 
                    size='长度 (m)', hue='最低标高 (m)', palette='coolwarm', sizes=(100, 500), ax=ax4)
    ax4.set_title('D. 累计积水影响与工程设计参数关联分析', fontsize=16, loc='left')
    ax4.set_ylabel('累积积水深度-时间积分')
    ax4.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=10)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '顶级专业看板5_三维动力学.png'), dpi=300)
    plt.close()

# ---------------- 4. 看板 6: 多维特征聚类与路网异质性分析 (Clustering & Heterogeneity) ----------------
def draw_dashboard_6():
    fig = plt.figure(figsize=(18, 12))
    gs = GridSpec(2, 2, figure=fig, hspace=0.3)
    fig.suptitle('城市路网内涝异质性与特征聚类分析 (Dashboard VI)', fontsize=26, fontweight='bold', y=0.98)

    # (1) 各路段积水特征的小提琴分布 (Violin - Uncertainty & Variability)
    ax1 = fig.add_subplot(gs[0, 0])
    sns.violinplot(x='路段编号', y='积水深度 (cm)', data=df_res, palette="muted", inner="quart", ax=ax1)
    ax1.set_title('A. 路段积水深度概率密度分布', fontsize=16, loc='left')

    # (2) 归一化特征极坐标图 (Spider/Radar for All Roads)
    ax2 = fig.add_subplot(gs[0, 1], polar=True)
    # 选取 5 个核心评价指标
    stats = df_res.groupby('路段编号')['积水深度 (cm)'].max().reset_index()
    stats = pd.merge(stats, df_road, on='路段编号')
    
    # 归一化处理
    cols = ['地形坡度 (‰)', '设计排水能力 (L/s)', '最低标高 (m)', '长度 (m)', '积水深度 (cm)']
    norm_stats = stats[cols].copy()
    norm_stats = (norm_stats - norm_stats.min()) / (norm_stats.max() - norm_stats.min())
    
    angles = np.linspace(0, 2*np.pi, len(cols), endpoint=False).tolist()
    angles += angles[:1]
    
    for i, road in enumerate(stats['路段编号']):
        values = norm_stats.iloc[i].tolist()
        values += values[:1]
        ax2.plot(angles, values, label=road, linewidth=1.5, alpha=0.8)
    
    ax2.set_xticks(angles[:-1])
    ax2.set_xticklabels(['坡度', '排水', '标高', '长度', '峰值深度'])
    ax2.set_title('B. 路网多维韧性特征指纹图谱', fontsize=16, loc='left', pad=20)
    ax2.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=9)

    # (3) 积水深度与通行能力的耦合曲线 (Coupling Curve)
    ax3 = fig.add_subplot(gs[1, 0])
    # 模拟平滑曲线展示规律
    h_range = np.linspace(0, 40, 100)
    def cap_func(h):
        if h < 5: return 1.0
        if h < 10: return 0.8
        if h < 20: return 0.4
        if h < 30: return 0.1
        return 0.0
    c_vals = [cap_func(x) for x in h_range]
    ax3.plot(h_range, c_vals, 'k--', label='理论衰减函数')
    sns.scatterplot(data=df_res, x='积水深度 (cm)', y='通行能力系数', hue='路段编号', alpha=0.5, ax=ax3)
    ax3.set_title('C. 积水深度与通行能力的非线性耦合机制', fontsize=16, loc='left')
    ax3.set_xlabel('积水深度 (cm)')
    ax3.legend(ncol=2, fontsize=9)

    # (4) 降雨入渗与排水排涝的功率分析 (Power/Flux Analysis)
    ax4 = fig.add_subplot(gs[1, 1])
    # 简化：降雨贡献 vs 排水贡献
    avg_stats = df_res.groupby('路段编号').agg({'积水深度 (cm)': 'max'}).reset_index()
    avg_stats = pd.merge(avg_stats, df_road, on='路段编号')
    sns.barplot(x='路段编号', y='设计排水能力 (L/s)', data=avg_stats, color='gray', alpha=0.3, label='设计排水阈值', ax=ax4)
    ax4_twin = ax4.twinx()
    sns.lineplot(x='路段编号', y='积水深度 (cm)', data=avg_stats, color='red', marker='s', label='最大积水响应', ax=ax4_twin)
    ax4.set_title('D. 排水设计容量与实际积水响应对冲分析', fontsize=16, loc='left')
    ax4.set_ylabel('设计能力 (L/s)')
    ax4_twin.set_ylabel('最大深度 (cm)', color='red')
    ax4.legend(loc='upper left', fontsize=10)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '顶级专业看板6_异质性分析.png'), dpi=300)
    plt.close()

# ---------------- 5. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级顶级专业可视化脚本(V3)启动...")
    draw_dashboard_5()
    print("- 看板 5 已生成")
    draw_dashboard_6()
    print("- 看板 6 已生成")
    print(f"最终顶级可视化成果已存至: {output_dir}")
