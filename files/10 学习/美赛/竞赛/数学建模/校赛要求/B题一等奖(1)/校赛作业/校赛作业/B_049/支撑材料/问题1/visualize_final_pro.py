import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False
#sns.set_theme(style="ticks")
# 自定义专业配色
colors_road = sns.color_palette("viridis", 8)
colors_diverging = sns.color_palette("coolwarm", 10)

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')
rain_file = os.path.join(data_dir, '附表 2.csv')

# ---------------- 2. 数据加载与预处理 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)
df_rain = pd.read_csv(rain_file, skiprows=1)

# 清洗降雨数据用于绘图
rain_times = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
rain_vals = df_rain.iloc[0, 1:13].astype(float).values

# ---------------- 3. 看板 1: 积水动态演化全景看板 (Evolution Dynamics) ----------------
def draw_dashboard_1():
    fig = plt.figure(figsize=(18, 12))
    gs = GridSpec(2, 3, figure=fig, height_ratios=[1, 1.2])
    fig.suptitle('城市路网积水动态演化全景分析 (Dashboard I)', fontsize=22, fontweight='bold', y=0.98)

    # (1) 降雨强度与累计曲线 (Area Chart)
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.fill_between(rain_times, rain_vals, color='skyblue', alpha=0.4, label='时段雨量 (mm)')
    ax1.plot(rain_times, np.cumsum(rain_vals), color='navy', marker='d', label='累计雨量 (mm)')
    ax1.set_title('A. 极端降雨输入时程', fontsize=14, loc='left')
    ax1.set_xlabel('时间 (min)')
    ax1.legend()
    ax1.grid(True, linestyle=':', alpha=0.5)

    # (2) 路网积水深度分布热图 (Heatmap)
    ax2 = fig.add_subplot(gs[0, 1:])
    pivot_h = df_res.pivot(index="路段编号", columns="时间 (min)", values="积水深度 (cm)")
    sns.heatmap(pivot_h, cmap="YlOrRd", annot=True, fmt=".1f", ax=ax2, cbar_kws={'label': '深度 (cm)'})
    ax2.set_title('B. 全路网积水深度时空演化矩阵', fontsize=14, loc='left')

    # (3) 通行状态转换饼图 (Snapshot at 30 min)
    ax3 = fig.add_subplot(gs[1, 0])
    t30 = df_res[df_res['时间 (min)'] == 30]
    # 分类: 正常(h<5), 预警(5-20), 中断(>20)
    def classify(h):
        if h < 5: return '正常通行'
        if h < 20: return '缓行/预警'
        return '严重积水/中断'
    t30_status = t30['积水深度 (cm)'].apply(classify).value_counts()
    ax3.pie(t30_status, labels=t30_status.index, autopct='%1.1f%%', startangle=140, 
           colors=['#ff9999','#66b3ff','#99ff99'], explode=[0.05]*len(t30_status))
    ax3.set_title('C. 30min时刻路网服务状态构成', fontsize=14, loc='left')

    # (4) 各路段积水增长率分析 (Line Chart)
    ax4 = fig.add_subplot(gs[1, 1:])
    for i, road in enumerate(df_road['路段编号']):
        road_data = df_res[df_res['路段编号'] == road]
        ax4.plot(road_data['时间 (min)'], road_data['积水深度 (cm)'], label=road, color=colors_road[i], marker='.')
    ax4.axhline(y=30, color='red', linestyle='--', alpha=0.8, label='封闭阈值')
    ax4.set_title('D. 路段积水增长动力学曲线', fontsize=14, loc='left')
    ax4.set_xlabel('时间 (min)')
    ax4.set_ylabel('深度 (cm)')
    ax4.legend(ncol=2, fontsize=10)
    ax4.grid(True, linestyle='--', alpha=0.3)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板1_演化动力学.png'), dpi=300)
    plt.close()

# ---------------- 4. 看板 2: 脆弱性与敏感性多维评价 (Vulnerability & Sensitivity) ----------------
def draw_dashboard_2():
    fig = plt.figure(figsize=(16, 10))
    gs = GridSpec(2, 2, figure=fig)
    fig.suptitle('路网内涝脆弱性与多因子敏感性分析 (Dashboard II)', fontsize=22, fontweight='bold', y=0.98)

    # 计算各路段的关键指标
    stats = df_res.groupby('路段编号').agg({
        '积水深度 (cm)': 'max',
        '通行能力系数': 'min',
        '安全度': 'min'
    }).reset_index()
    stats = pd.merge(stats, df_road, on='路段编号')

    # (1) 标高-排水-积水 三维散点图 (Bubble Chart)
    ax1 = fig.add_subplot(gs[0, 0])
    scatter = ax1.scatter(stats['最低标高 (m)'], stats['积水深度 (cm)'], 
                         s=stats['设计排水能力 (L/s)']/2, c=stats['地形坡度 (‰)'], 
                         cmap='coolwarm', alpha=0.7, edgecolors='w')
    ax1.set_title('A. 标高-排水-坡度多因子交互分析', fontsize=14, loc='left')
    ax1.set_xlabel('最低标高 (m)')
    ax1.set_ylabel('最大积水深度 (cm)')
    plt.colorbar(scatter, label='地形坡度 (‰)', ax=ax1)
    # 标注路段编号
    for i, txt in enumerate(stats['路段编号']):
        ax1.annotate(txt, (stats['最低标高 (m)'][i], stats['积水深度 (cm)'][i]))

    # (2) 通行能力损失小提琴图 (Violin Plot)
    ax2 = fig.add_subplot(gs[0, 1])
    sns.violinplot(data=df_res, x='路段编号', y='通行能力系数', palette="Set3", ax=ax2)
    ax2.set_title('B. 通行能力系数的时域分布波动', fontsize=14, loc='left')

    # (3) 安全度与积水深度的回归分析 (Regression)
    ax3 = fig.add_subplot(gs[1, 0])
    sns.regplot(data=df_res, x='积水深度 (cm)', y='安全度', ax=ax3, 
                scatter_kws={'alpha':0.3, 'color':'gray'}, line_kws={'color':'red'})
    ax3.set_title('C. 安全度对积水深度的敏感性回归', fontsize=14, loc='left')

    # (4) 路段属性雷达图 (Radar/Polar for L5 & L3 comparison)
    ax4 = fig.add_subplot(gs[1, 1], polar=True)
    categories = ['长度', '坡度', '排水能力', '标高(归一化)', '最大积水']
    # 简单的归一化处理用于展示
    def get_radar_data(road_id):
        r = stats[stats['路段编号'] == road_id].iloc[0]
        return [
            r['长度 (m)']/600, 
            r['地形坡度 (‰)']/4, 
            r['设计排水能力 (L/s)']/1000, 
            (r['最低标高 (m)']-198)/(204-198),
            r['积水深度 (cm)']/35
        ]
    angles = np.linspace(0, 2*np.pi, len(categories), endpoint=False).tolist()
    angles += angles[:1]
    
    for rid, color in zip(['L5', 'L3'], ['red', 'green']):
        values = get_radar_data(rid)
        values += values[:1]
        ax4.plot(angles, values, color=color, linewidth=2, label=f'路段 {rid}')
        ax4.fill(angles, values, color=color, alpha=0.25)
    
    ax4.set_xticks(angles[:-1])
    ax4.set_xticklabels(categories)
    ax4.set_title('D. 典型路段(高危L5 vs 稳健L3)物理指纹对比', fontsize=14, loc='left')
    ax4.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, '专业看板2_脆弱性分析.png'), dpi=300)
    plt.close()

# ---------------- 5. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级专业可视化脚本启动...")
    draw_dashboard_1()
    print("- 看板 1 已生成")
    draw_dashboard_2()
    print("- 看板 2 已生成")
    print(f"所有高质量可视化成果已存至: {output_dir}")
