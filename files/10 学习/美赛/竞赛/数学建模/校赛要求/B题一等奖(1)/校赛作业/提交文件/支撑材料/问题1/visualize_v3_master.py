import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
from mpl_toolkits.mplot3d import Axes3D
import os

# ---------------- 1. 极致学术风格配置 ----------------
sns.set_context("paper", font_scale=1.5)
sns.set_style("white")

# 强制设置中文字体，解决乱码问题
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun', 'Arial']
plt.rcParams['axes.unicode_minus'] = False
plt.rc('font', family='SimHei') # 核心修复：强制全局使用黑体

# 定义顶级配色方案
CMAP_DEPTH = sns.color_palette("flare", as_cmap=True)
CMAP_RISK = sns.color_palette("crest", as_cmap=True)
COLORS_ROAD = sns.color_palette("husl", 8)

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')
rain_file = os.path.join(data_dir, '附表 2.csv')

# ---------------- 2. 数据加载 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)
df_rain = pd.read_csv(rain_file, skiprows=1)
rain_vals = df_rain.iloc[0, 1:13].astype(float).values
times = np.arange(5, 65, 5)

# ---------------- 3. 问题1：积水动态演化顶级看板 ----------------
def draw_q1_master_dashboard():
    fig = plt.figure(figsize=(24, 16))
    gs = GridSpec(2, 3, figure=fig, height_ratios=[1, 1], hspace=0.3, wspace=0.3)
    fig.suptitle('城市路网积水动态演化深度分析看板 (Master Dashboard I)', fontsize=32, fontweight='bold', y=0.98)

    # (1) 3D 积水时空流形 (3D Spatio-Temporal Manifold)
    ax1 = fig.add_subplot(gs[0, 0], projection='3d')
    pivot_h = df_res.pivot(index="时间 (min)", columns="路段编号", values="积水深度 (cm)")
    X = np.arange(len(pivot_h.columns))
    Y = pivot_h.index.values
    X, Y = np.meshgrid(X, Y)
    Z = pivot_h.values
    surf = ax1.plot_surface(X, Y, Z, cmap='magma', edgecolor='none', alpha=0.9)
    ax1.set_xticks(np.arange(len(pivot_h.columns)))
    ax1.set_xticklabels(pivot_h.columns)
    ax1.set_title('A. 路网积水时空景观流形', fontsize=20, pad=20)
    ax1.set_zlabel('深度 (cm)')
    fig.colorbar(surf, ax=ax1, shrink=0.5, aspect=10, pad=0.1)

    # (2) 降雨-排水功率对冲图 (Rainfall-Drainage Flux)
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.fill_between(times, rain_vals, color='#3498db', alpha=0.3, label='降雨强度 (mm/5min)')
    # 计算全路网平均排水贡献 (简化模拟)
    avg_drain = df_road['设计排水能力 (L/s)'].mean() / 1000.0 * 5 # 转化为等效深度
    ax2.axhline(y=avg_drain, color='#e74c3c', linestyle='--', linewidth=3, label='系统平均排水阈值')
    ax2.set_title('B. 降雨负荷与排水阈值对冲分析', fontsize=20)
    ax2.set_xlabel('时间 (min)')
    ax2.legend()

    # (3) 通行能力损失分级热力图 (Capacity Loss Gradient)
    ax3 = fig.add_subplot(gs[0, 2])
    pivot_cap = df_res.pivot(index="路段编号", columns="时间 (min)", values="通行能力系数")
    sns.heatmap(pivot_cap, cmap="RdYlGn", annot=True, fmt=".1f", ax=ax3, cbar_kws={'label': '通行能力'})
    ax3.set_title('C. 路网通行服务水平时空梯度', fontsize=20)

    # (4) 积水增长速率相图 (Phase Space: dH/dt vs H)
    ax4 = fig.add_subplot(gs[1, 0])
    for i, road in enumerate(df_road['路段编号']):
        data = df_res[df_res['路段编号'] == road].copy()
        data['dH_dt'] = data['积水深度 (cm)'].diff() / 5.0
        ax4.plot(data['积水深度 (cm)'], data['dH_dt'], 'o-', color=COLORS_ROAD[i], alpha=0.6, label=road)
    ax4.set_title('D. 积水动力学稳定性相图 (dH/dt)', fontsize=20)
    ax4.set_xlabel('积水深度 H (cm)')
    ax4.set_ylabel('增长率 dH/dt')
    ax4.grid(True, linestyle=':', alpha=0.6)

    # (5) 路网脆弱性聚类雷达图 (Vulnerability Clustering)
    ax5 = fig.add_subplot(gs[1, 1:], polar=True)
    # 选取5个核心特征
    stats = df_res.groupby('路段编号').agg({'积水深度 (cm)': 'max', '安全度': 'min'}).reset_index()
    stats = pd.merge(stats, df_road, on='路段编号')
    cols = ['地形坡度 (‰)', '设计排水能力 (L/s)', '最低标高 (m)', '长度 (m)', '积水深度 (cm)']
    norm_stats = (stats[cols] - stats[cols].min()) / (stats[cols].max() - stats[cols].min())
    angles = np.linspace(0, 2*np.pi, len(cols), endpoint=False).tolist()
    angles += angles[:1]
    for i, road in enumerate(stats['路段编号']):
        values = norm_stats.iloc[i].tolist()
        values += values[:1]
        ax5.plot(angles, values, label=road, linewidth=2, alpha=0.7)
        ax5.fill(angles, values, alpha=0.05)
    ax5.set_xticks(angles[:-1])
    ax5.set_xticklabels(['坡度', '排水', '标高', '长度', '峰值积水'])
    ax5.set_title('E. 路段多维脆弱性指纹特征谱', fontsize=20, pad=30)
    ax5.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=10)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, 'Q1_顶级动力学看板.png'), dpi=300)
    plt.close()

if __name__ == "__main__":
    draw_q1_master_dashboard()
    print("Q1 顶级看板已完成")
