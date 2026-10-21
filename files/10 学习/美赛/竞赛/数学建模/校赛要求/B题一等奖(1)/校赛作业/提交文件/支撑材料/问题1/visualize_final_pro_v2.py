import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
from scipy.stats import gaussian_kde
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("talk") # 使用演讲级别的大尺寸字体
sns.set_style("white", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')

# ---------------- 2. 数据加载与融合 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)
df_full = pd.merge(df_res, df_road, on='路段编号')

# ---------------- 3. 看板 3: 网络功能损失与累积概率分布 (Functional Loss & CDF) ----------------
def draw_dashboard_3():
    fig = plt.figure(figsize=(18, 12))
    gs = GridSpec(2, 2, figure=fig, hspace=0.3, wspace=0.25)
    fig.suptitle('城市路网内涝功能损失与概率特性分析 (Dashboard III)', fontsize=24, fontweight='bold', y=0.98)

    # (1) 各路段安全度的时间箱线图 (Boxplot - Temporal Stability)
    ax1 = fig.add_subplot(gs[0, 0])
    sns.boxplot(x='路段编号', y='安全度', data=df_res, palette="vlag", ax=ax1)
    sns.stripplot(x='路段编号', y='安全度', data=df_res, size=4, color=".3", linewidth=0, alpha=0.4, ax=ax1)
    ax1.set_title('A. 路段安全度时域波动特征', fontsize=16, loc='left', pad=10)
    ax1.set_ylim(-0.05, 1.05)

    # (2) 积水深度的累积分布函数 (CDF - Criticality Analysis)
    ax2 = fig.add_subplot(gs[0, 1])
    time_points = [15, 30, 45, 60]
    colors = sns.color_palette("rocket", len(time_points))
    for i, t in enumerate(time_points):
        subset = df_res[df_res['时间 (min)'] == t]['积水深度 (cm)']
        sns.ecdfplot(subset, label=f'T = {t} min', color=colors[i], ax=ax2, linewidth=3)
    ax2.axvline(x=20, color='gray', linestyle='--', alpha=0.5)
    ax2.annotate('中度积水阈值', xy=(20, 0.5), xytext=(25, 0.4), arrowprops=dict(arrowstyle="->"))
    ax2.set_title('B. 积水深度累积分布演化 (CDF)', fontsize=16, loc='left', pad=10)
    ax2.set_xlabel('积水深度 (cm)')
    ax2.legend()

    # (3) 排水能力与最大积水的联合分布 (Joint Distribution)
    ax3 = fig.add_subplot(gs[1, 0])
    max_h = df_res.groupby('路段编号')['积水深度 (cm)'].max().reset_index()
    joint_data = pd.merge(max_h, df_road, on='路段编号')
    sns.kdeplot(data=joint_data, x='设计排水能力 (L/s)', y='积水深度 (cm)', fill=True, cmap="Blues", ax=ax3, alpha=0.6)
    sns.scatterplot(data=joint_data, x='设计排水能力 (L/s)', y='积水深度 (cm)', s=100, color='darkblue', ax=ax3)
    for i, row in joint_data.iterrows():
        ax3.text(row['设计排水能力 (L/s)']+10, row['积水深度 (cm)'], row['路段编号'], fontsize=12)
    ax3.set_title('C. 排水效能与内涝峰值的联合密度估计', fontsize=16, loc='left', pad=10)

    # (4) 路网功能损失面积 (Area - Resilience Quantifier)
    ax4 = fig.add_subplot(gs[1, 1])
    avg_cap = df_res.groupby('时间 (min)')['通行能力系数'].mean().reset_index()
    ax4.fill_between(avg_cap['时间 (min)'], 1, avg_cap['通行能力系数'], color='red', alpha=0.2, label='功能损失 (Loss)')
    ax4.plot(avg_cap['时间 (min)'], avg_cap['通行能力系数'], 'r-o', linewidth=3, label='系统性能 (Capacity)')
    ax4.set_ylim(0, 1.1)
    ax4.set_title('D. 系统整体韧性损失(Resilience Loss)量化', fontsize=16, loc='left', pad=10)
    ax4.set_xlabel('时间 (min)')
    ax4.set_ylabel('性能水平')
    ax4.legend()
    ax4.grid(True, linestyle=':', alpha=0.6)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板3_功能损失分析.png'), dpi=300)
    plt.close()

# ---------------- 4. 看板 4: 物理机制与临界性分析 (Physics & Criticality) ----------------
def draw_dashboard_4():
    fig = plt.figure(figsize=(18, 12))
    gs = GridSpec(2, 2, figure=fig, hspace=0.3, wspace=0.25)
    fig.suptitle('路网内涝物理机制与状态临界性分析 (Dashboard IV)', fontsize=24, fontweight='bold', y=0.98)

    # (1) 坡度-标高-风险热力散点 (Risk Terrain)
    ax1 = fig.add_subplot(gs[0, 0])
    max_h = df_res.groupby('路段编号')['积水深度 (cm)'].max().reset_index()
    risk_df = pd.merge(max_h, df_road, on='路段编号')
    sc = ax1.scatter(risk_df['地形坡度 (‰)'], risk_df['最低标高 (m)'], 
                    c=risk_df['积水深度 (cm)'], s=risk_df['长度 (m)']*2, 
                    cmap='RdYlGn_r', edgecolors='k', alpha=0.8)
    plt.colorbar(sc, ax=ax1, label='最大积水深度 (cm)')
    ax1.set_title('A. 地形因子对风险的空间约束分析', fontsize=16, loc='left', pad=10)
    ax1.set_xlabel('地形坡度 (‰)')
    ax1.set_ylabel('最低标高 (m)')
    for i, txt in enumerate(risk_df['路段编号']):
        ax1.annotate(txt, (risk_df['地形坡度 (‰)'][i], risk_df['最低标高 (m)'][i]), xytext=(5,5), textcoords='offset points')

    # (2) 状态相转移轨迹 (Phase Transition Snapshot)
    ax2 = fig.add_subplot(gs[0, 1])
    # 选取 T=15, 30, 45, 60 四个快照展示所有路段状态分布
    snapshot_times = [15, 30, 45, 60]
    markers = ['o', 's', '^', 'D']
    for i, t in enumerate(snapshot_times):
        sub = df_res[df_res['时间 (min)'] == t]
        ax2.scatter(sub['通行能力系数'], sub['安全度'], s=120, label=f'T={t}min', alpha=0.7, marker=markers[i])
    ax2.set_xlabel('通行能力系数')
    ax2.set_ylabel('安全度评分')
    ax2.set_title('B. 路网状态在相空间中的离散化演变', fontsize=16, loc='left', pad=10)
    ax2.legend(title='演化时点')
    ax2.grid(True, linestyle='--', alpha=0.4)

    # (3) 降雨强度与积水深度的滞后响应 (Hysteresis/Lag Analysis)
    ax3 = fig.add_subplot(gs[1, 0])
    # 计算全路网平均积水
    avg_h = df_res.groupby('时间 (min)')['积水深度 (cm)'].mean().reset_index()
    # 获取时段雨量
    rain_df = pd.DataFrame({'时间 (min)': [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60],
                           '雨量': [4, 6, 9, 11, 10, 8, 6, 4, 2, 2, 1, 1]})
    ax3.plot(rain_df['雨量'], avg_h['积水深度 (cm)'], 'g-o', linewidth=2, alpha=0.8)
    # 标注时间点
    for i, t in enumerate(rain_df['时间 (min)']):
        ax3.annotate(f'{t}m', (rain_df['雨量'][i], avg_h['积水深度 (cm)'][i]), fontsize=10)
    ax3.set_title('C. 降雨强度-积水深度响应回线 (滞后效应分析)', fontsize=16, loc='left', pad=10)
    ax3.set_xlabel('时段雨量 (mm)')
    ax3.set_ylabel('平均积水深度 (cm)')

    # (4) 路网脆弱性排序 (Vulnerability Ranking)
    ax4 = fig.add_subplot(gs[1, 1])
    v_rank = risk_df.sort_values('积水深度 (cm)', ascending=True)
    colors_rank = plt.cm.RdYlGn_r(np.linspace(0, 1, len(v_rank)))
    ax4.barh(v_rank['路段编号'], v_rank['积水深度 (cm)'], color=colors_rank)
    ax4.set_title('D. 基于最大积水深度的路网脆弱性层级排序', fontsize=16, loc='left', pad=10)
    ax4.set_xlabel('最大积水深度 (cm)')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板4_物理机制分析.png'), dpi=300)
    plt.close()

# ---------------- 5. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级专业可视化脚本(V2)启动...")
    draw_dashboard_3()
    print("- 看板 3 已生成")
    draw_dashboard_4()
    print("- 看板 4 已生成")
    print(f"所有高质量可视化成果已存至: {output_dir}")
