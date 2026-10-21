import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.collections import PolyCollection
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

# ---------------- 2. 数据加载 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)

# ---------------- 3. Figure 10: 时空特征聚类图谱 (Improved Clustermap) ----------------
def draw_figure_10():
    pivot_h = df_res.pivot(index="路段编号", columns="时间 (min)", values="积水深度 (cm)")
    
    # 聚类图
    g = sns.clustermap(pivot_h, cmap="YlOrRd", annot=True, fmt=".1f", 
                       figsize=(12, 10), cbar_kws={'label': '积水深度 (cm)'},
                       linewidths=.5, tree_kws={'linewidth': 1.5})
    
    # 移除可能导致字体的 Arial 设置
    plt.setp(g.ax_heatmap.get_xticklabels(), fontfamily='SimHei')
    plt.setp(g.ax_heatmap.get_yticklabels(), fontfamily='SimHei')
    
    g.fig.suptitle('图 10: 城市路段内涝时空演化异质性聚类指纹', fontsize=22, fontweight='bold', y=1.02)
    plt.savefig(os.path.join(output_dir, '图10_特征聚类图谱.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 4. Figure 11: 韧性失效时序与恢复能力评价 (Ranking Plot) ----------------
def draw_figure_11():
    failure_data = []
    for road in df_road['路段编号']:
        road_data = df_res[df_res['路段编号'] == road]
        # 临界深度 20cm
        crit_h = 20.0
        ttf_series = road_data[road_data['积水深度 (cm)'] >= crit_h]['时间 (min)']
        ttf = ttf_series.min() if not ttf_series.empty else 65
        duration = len(ttf_series) * 5
        failure_data.append({'路段编号': road, 'TTF': ttf, 'Duration': duration})
    
    df_fail = pd.DataFrame(failure_data).sort_values('Duration', ascending=True)
    
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # 绘制水平条形图，展示失效窗口
    colors = plt.cm.RdYlGn(np.linspace(0.8, 0.2, len(df_fail)))
    for i, row in df_fail.iterrows():
        if row['TTF'] < 65:
            ax.barh(row['路段编号'], row['Duration'], left=row['TTF'], color=colors[i], alpha=0.8, edgecolor='k')
            ax.text(row['TTF'] + row['Duration']/2, i, f"{row['Duration']}min", va='center', ha='center', color='white', fontweight='bold')
    
    ax.set_xlim(0, 65)
    ax.set_xlabel('降雨时间进程 (min)', fontsize=14)
    ax.set_title('图 11: 路网严重积水(>20cm)失效时间窗演化图', fontsize=20, fontweight='bold', pad=20)
    ax.grid(True, axis='x', linestyle='--', alpha=0.5)
    
    plt.savefig(os.path.join(output_dir, '图11_失效时序分析.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 5. Figure 12: 韧性景观三维瀑布图 (3D Waterfall - PolyCollection) ----------------
def draw_figure_12():
    fig = plt.figure(figsize=(16, 12))
    ax = fig.add_subplot(111, projection='3d')
    
    roads = df_road['路段编号'].tolist()
    times = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
    
    # 定义多边形顶点
    verts = []
    for road in roads:
        z = df_res[df_res['路段编号'] == road]['积水深度 (cm)'].values
        # 闭合多边形 (回到 z=0)
        z_poly = np.concatenate([[0], z, [0]])
        y_poly = np.concatenate([[times[0]], times, [times[-1]]])
        verts.append(list(zip(y_poly, z_poly)))

    poly = PolyCollection(verts, facecolors=plt.cm.Spectral_r(np.linspace(0, 1, len(roads))), alpha=0.6)
    ax.add_collection3d(poly, zs=range(len(roads)), zdir='x')

    ax.set_xticks(range(len(roads)))
    ax.set_xticklabels(roads)
    ax.set_xlabel('路段编号', labelpad=15)
    ax.set_ylabel('时间 (min)', labelpad=15)
    ax.set_zlabel('积水深度 (cm)', labelpad=15)
    ax.set_zlim(0, 35)
    ax.set_xlim(-1, len(roads))
    ax.set_ylim(5, 60)
    
    ax.set_title('图 12: 城市路网积水深度演化三维瀑布景观图', fontsize=22, fontweight='bold', pad=30)
    ax.view_init(elev=30, azim=-60)
    
    plt.savefig(os.path.join(output_dir, '图12_韧性景观三维瀑布图.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 6. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级完结版顶级专业图表脚本(V6-Fixed)启动...")
    draw_figure_10()
    print("- 图 10 已完成")
    draw_figure_11()
    print("- 图 11 已完成")
    draw_figure_12()
    print("- 图 12 已完成")
    print(f"全套博士级可视化成果已完成，存至: {output_dir}")
