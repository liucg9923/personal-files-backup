import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from mpl_toolkits.mplot3d import Axes3D
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("talk")
#sns.set_style("white")

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')

# ---------------- 2. 数据加载 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)

# ---------------- 3. Figure 10: 时空特征聚类图谱 (Clustered Heatmap - Pattern Recognition) ----------------
def draw_figure_10():
    # 提取积水深度时空矩阵
    pivot_h = df_res.pivot(index="路段编号", columns="时间 (min)", values="积水深度 (cm)")
    
    # 使用 seaborn 的 clustermap 进行自动聚类
    g = sns.clustermap(pivot_h, cmap="YlOrRd", annot=True, fmt=".1f", 
                       figsize=(14, 12), cbar_kws={'label': '积水深度 (cm)'},
                       dendrogram_ratio=0.15, colors_ratio=0.03,
                       linewidths=.5)
    
    g.fig.suptitle('图 10: 基于积水演化特征的路段异质性聚类图谱', fontsize=22, fontweight='bold', y=1.02)
    plt.savefig(os.path.join(output_dir, '图10_特征聚类图谱.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 4. Figure 11: 路网失效时序分析 (Time-to-Failure & Duration) ----------------
def draw_figure_11():
    # 计算各路段超过 20cm (严重积水) 的时长
    failure_data = []
    for road in df_road['路段编号']:
        road_data = df_res[df_res['路段编号'] == road]
        # 找到第一次超过 20cm 的时间 (Time to Failure)
        ttf_series = road_data[road_data['积水深度 (cm)'] >= 20]['时间 (min)']
        ttf = ttf_series.min() if not ttf_series.empty else 65 # 如果没超过，设为 65
        # 计算超过 20cm 的总时长 (Duration)
        duration = len(ttf_series) * 5
        failure_data.append({'路段编号': road, '触发时间 (min)': ttf, '失效时长 (min)': duration})
    
    df_fail = pd.DataFrame(failure_data).sort_values('失效时长 (min)', ascending=False)
    
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # 绘制双条形图：触发时间 vs 持续时长
    bar_width = 0.4
    indices = np.arange(len(df_fail))
    
    ax.bar(indices - bar_width/2, df_fail['触发时间 (min)'], bar_width, label='首次积水>20cm时间', color='#3498db', alpha=0.8)
    ax.bar(indices + bar_width/2, df_fail['失效时长 (min)'], bar_width, label='严重积水持续时长', color='#e74c3c', alpha=0.8)
    
    ax.set_xticks(indices)
    ax.set_xticklabels(df_fail['路段编号'])
    ax.set_ylabel('时间/时长 (min)')
    ax.set_title('图 11: 路网关键阈值触发时序与失效韧性评价', fontsize=20, fontweight='bold', pad=20)
    ax.legend()
    ax.grid(True, axis='y', linestyle=':', alpha=0.6)
    
    # 添加数值标注
    for i, v in enumerate(df_fail['失效时长 (min)']):
        ax.text(i + bar_width/2, v + 1, f'{v}m', ha='center', fontsize=10)

    plt.savefig(os.path.join(output_dir, '图11_失效时序分析.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 5. Figure 12: 韧性景观三维瀑布图 (3D Waterfall - Perspective) ----------------
def draw_figure_12():
    fig = plt.figure(figsize=(16, 12))
    ax = fig.add_subplot(111, projection='3d')
    
    # 准备瀑布图数据
    roads = df_road['路段编号'].tolist()
    times = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
    
    colors = plt.cm.viridis(np.linspace(0, 1, len(roads)))
    
    for i, road in enumerate(roads):
        data = df_res[df_res['路段编号'] == road]
        z = data['积水深度 (cm)'].values
        x = np.ones_like(z) * i
        y = data['时间 (min)'].values
        
        # 绘制 3D 线条并填充下方区域
        ax.plot(x, y, z, color=colors[i], linewidth=2, label=road)
        ax.add_collection3d(plt.fill_between(y, 0, z, color=colors[i], alpha=0.1), zs=i, zdir='x')

    ax.set_xticks(np.arange(len(roads)))
    ax.set_xticklabels(roads)
    ax.set_xlabel('路段编号', labelpad=15)
    ax.set_ylabel('时间 (min)', labelpad=15)
    ax.set_zlabel('积水深度 (cm)', labelpad=15)
    ax.set_title('图 12: 城市路网内涝韧性景观演化三维瀑布图', fontsize=22, fontweight='bold', pad=30)
    ax.view_init(elev=25, azim=-45) # 调整视角
    
    plt.savefig(os.path.join(output_dir, '图12_韧性景观三维瀑布图.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 6. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级完结版顶级专业图表脚本(V5)启动...")
    draw_figure_10()
    print("- 图 10 已生成")
    draw_figure_11()
    print("- 图 11 已生成")
    draw_figure_12()
    print("- 图 12 已生成")
    print(f"全套博士级可视化成果已完成，存至: {output_dir}")
