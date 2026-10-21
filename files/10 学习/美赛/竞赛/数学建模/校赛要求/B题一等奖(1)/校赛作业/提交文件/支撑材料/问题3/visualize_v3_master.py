import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import networkx as nx
from matplotlib.gridspec import GridSpec
import os
from matplotlib import font_manager

# ---------------- 1. 极致学术风格与字体配置 ----------------
sns.set_context("paper", font_scale=1.5)
sns.set_style("white")

# 强制设置中文字体，解决乱码问题
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun', 'Arial']
plt.rcParams['axes.unicode_minus'] = False
plt.rc('font', family='SimHei') # 核心修复：强制全局使用黑体

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题3'
q1_res_file = r'g:\A.lsit\08.建模\校赛\问题1\问题1结果.csv'
path_res_file = os.path.join(output_dir, '典型疏散路径优化结果.csv')

# ---------------- 2. 数据加载 ----------------
df_road = pd.read_csv(os.path.join(data_dir, '附表 1.csv'), skiprows=1)
df_q1 = pd.read_csv(q1_res_file)
df_path_res = pd.read_csv(path_res_file)

# 拓扑定义
edges_def = {
    'L1': ('N1', 'N2'), 'L2': ('N2', 'N3'), 'L3': ('N3', 'N5'),
    'L4': ('N1', 'N4'), 'L5': ('N4', 'N5'), 'L6': ('N2', 'N4'),
    'L7': ('N1', 'N3'), 'L8': ('N4', 'N3')
}

# ---------------- 3. 问题3：动态路径规划顶级看板 ----------------
def draw_q3_master_dashboard():
    # 使用较暗的主题配色
    palette = sns.color_palette("viridis", as_cmap=True)
    
    fig = plt.figure(figsize=(26, 18), facecolor='white')
    gs = GridSpec(2, 2, figure=fig, hspace=0.35, wspace=0.3)
    fig.suptitle('城市内涝动态疏散路径规划与时空网络分析 (Master Dashboard III)', 
                 fontsize=36, fontweight='bold', y=0.98, fontfamily='SimHei')

    # (1) 动态路网流场图 (Snapshot at T=25min)
    ax1 = fig.add_subplot(gs[0, 0])
    G = nx.DiGraph()
    t_snap = 25
    for rid, (u, v) in edges_def.items():
        st = df_q1[(df_q1['路段编号'] == rid) & (df_q1['时间 (min)'] == t_snap)].iloc[0]
        G.add_edge(u, v, weight=st['通行能力系数'], safety=st['安全度'], label=rid)
    
    pos = {'N1': (0, 1), 'N2': (1, 2), 'N4': (1, 0), 'N3': (2, 1), 'N5': (3, 1)}
    edges = G.edges()
    # 调整线宽和颜色映射
    weights = [max(1, G[u][v]['weight'] * 20) for u, v in edges]
    edge_colors = [G[u][v]['safety'] for u, v in edges]
    
    nodes = nx.draw_networkx_nodes(G, pos, node_size=3500, node_color='#f7f9f9', 
                                  edgecolors='#2c3e50', linewidths=2, ax=ax1)
    edges_plot = nx.draw_networkx_edges(G, pos, width=weights, edge_color=edge_colors, 
                                       edge_cmap=plt.cm.RdYlGn, arrows=True, arrowsize=35, 
                                       ax=ax1, connectionstyle='arc3, rad = 0.1')
    nx.draw_networkx_labels(G, pos, font_size=18, font_weight='bold', font_family='SimHei', ax=ax1)
    
    # 添加色条
    sm = plt.cm.ScalarMappable(cmap=plt.cm.RdYlGn, norm=plt.Normalize(vmin=0, vmax=1))
    plt.colorbar(sm, ax=ax1, label='路径安全度评分', shrink=0.8)
    
    ax1.set_title(f'A. 路网动态流场态势 (T={t_snap}min, 宽度=能力, 颜色=安全度)', 
                 fontsize=22, fontweight='bold', pad=20, fontfamily='SimHei')
    ax1.axis('off')

    # (2) 路径优化 Pareto 前沿博弈 (Pareto Strategy Frontier)
    ax2 = fig.add_subplot(gs[0, 1])
    # 模拟多目标折衷 (Pareto 前沿)
    times_sim = np.linspace(1.5, 6.5, 30)
    safety_sim = 1.0 - ((times_sim - 1.5) / 5.0)**1.5
    ax2.plot(times_sim, safety_sim, '-', color='#d35400', linewidth=4, alpha=0.3)
    ax2.fill_between(times_sim, safety_sim, 0, color='#e67e22', alpha=0.05)
    
    # 标注典型场景
    markers = ['o', 's', '^']
    colors_sc = ['#2980b9', '#c0392b', '#27ae60']
    for i, row in df_path_res.iterrows():
        ax2.scatter(row['疏散历时(min)'], row['最低安全度'], s=500, marker=markers[i % 3],
                    color=colors_sc[i % 3], edgecolor='white', linewidth=2, 
                    label=f"{row['场景']} (T={row['出发时刻']}m)", zorder=10)
        # 添加指引线
        ax2.annotate(row['场景'], (row['疏散历时(min)'], row['最低安全度']), 
                     xytext=(15, 10), textcoords='offset points', fontsize=14, 
                     fontweight='bold', fontfamily='SimHei')
        
    ax2.set_xlabel('疏散总历时 (min)', fontsize=18, fontfamily='SimHei')
    ax2.set_ylabel('路径最低安全度', fontsize=18, fontfamily='SimHei')
    ax2.set_title('B. 疏散效率与路径安全度 Pareto 战略博弈', 
                 fontsize=22, fontweight='bold', pad=20, fontfamily='SimHei')
    ax2.set_ylim(0, 1.1)
    ax2.legend(fontsize=14, loc='lower left')
    ax2.grid(True, linestyle='--', alpha=0.3)

    # (3) 时空路径立方体演化轨迹 (Space-Time Path Evolution)
    ax3 = fig.add_subplot(gs[1, 0], projection='3d')
    node_coords = {'N1': (0, 1), 'N2': (1, 2), 'N4': (1, 0), 'N3': (2, 1), 'N5': (3, 1)}
    
    for i, row in df_path_res.iterrows():
        path = row['最优路径'].split(' -> ')
        path_nodes = ['N1']
        for rid in path:
            u, v = edges_def[rid]
            path_nodes.append(v)
        
        z = np.linspace(row['出发时刻'], row['出发时刻'] + row['疏散历时(min)'], len(path_nodes))
        x = [node_coords[n][0] for n in path_nodes]
        y = [node_coords[n][1] for n in path_nodes]
        
        ax3.plot(x, y, z, marker=markers[i % 3], markersize=10, linewidth=5, 
                 alpha=0.8, color=colors_sc[i % 3], label=row['场景'])
        # 在起点和终点画虚线到地面
        ax3.plot([x[0], x[0]], [y[0], y[0]], [0, z[0]], '--', color=colors_sc[i % 3], alpha=0.3)
        ax3.plot([x[-1], x[-1]], [y[-1], y[-1]], [0, z[-1]], '--', color=colors_sc[i % 3], alpha=0.3)

    ax3.set_title('C. 疏散路径时空立方体演化轨迹 (Space-Time Path)', 
                 fontsize=22, fontweight='bold', pad=30, fontfamily='SimHei')
    ax3.set_xlabel('空间维度 X', fontsize=14, fontfamily='SimHei')
    ax3.set_ylabel('空间维度 Y', fontsize=14, fontfamily='SimHei')
    ax3.set_zlabel('时间进程 (min)', fontsize=14, fontfamily='SimHei')
    ax3.view_init(elev=25, azim=-45)
    ax3.legend(loc='upper left', fontsize=12)

    # (4) 路网拓扑阻抗时空矩阵 (Network Impedance Spatio-Temporal Matrix)
    ax4 = fig.add_subplot(gs[1, 1])
    impedance_list = []
    for rid in df_road['路段编号']:
        for t in range(5, 65, 5):
            st = df_q1[(df_q1['路段编号'] == rid) & (df_q1['时间 (min)'] == t)].iloc[0]
            # 阻抗系数：考虑安全度惩罚
            imp = (1.0 / st['通行能力系数'] if st['通行能力系数'] > 0 else 15.0) * (2.0 - st['安全度'])
            impedance_list.append({'路段': rid, '时间': t, '阻抗': imp})
    
    df_imp = pd.DataFrame(impedance_list).pivot(index='路段', columns='时间', values='阻抗')
    sns.heatmap(df_imp, cmap='YlGnBu', annot=True, fmt=".1f", ax=ax4, 
                cbar_kws={'label': '路径通行阻抗综合指数'}, linewidths=0.5)
    ax4.set_title('D. 全路网时变通行阻抗综合时空热力云图', 
                 fontsize=22, fontweight='bold', pad=20, fontfamily='SimHei')
    ax4.set_xlabel('时间 (min)', fontsize=16, fontfamily='SimHei')
    ax4.set_ylabel('路段编号', fontsize=16, fontfamily='SimHei')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, 'Q3_顶级路径看板_V2.png'), dpi=300, bbox_inches='tight')
    plt.close()

if __name__ == "__main__":
    print("博士级专业可视化脚本(Q3-Pro-V2)启动...")
    draw_q3_master_dashboard()
    print("Q3 顶级看板 V2 已完成")
