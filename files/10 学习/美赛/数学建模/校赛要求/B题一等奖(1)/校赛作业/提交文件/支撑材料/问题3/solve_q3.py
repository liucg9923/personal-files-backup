import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import networkx as nx
from matplotlib.gridspec import GridSpec
import os
import heapq

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("talk")
sns.set_style("white", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题3'
q1_res_file = r'g:\A.lsit\08.建模\校赛\问题1\问题1结果.csv'

# ---------------- 2. 数据加载与网络构建 ----------------
df_road = pd.read_csv(os.path.join(data_dir, '附表 1.csv'), skiprows=1)
df_q1 = pd.read_csv(q1_res_file)

# 假设路网拓扑结构 (L1-L8 构成一个连通图)
# 根据路段编号模拟节点关系，建立拓扑图
# 节点: N1(起点集), N2, N3, N4, N5(终点/安全点)
# 路段连接定义:
edges_def = {
    'L1': ('N1', 'N2'),
    'L2': ('N2', 'N3'),
    'L3': ('N3', 'N5'),
    'L4': ('N1', 'N4'),
    'L5': ('N4', 'N5'),
    'L6': ('N2', 'N4'),
    'L7': ('N1', 'N3'),
    'L8': ('N4', 'N3')
}

# 基础自由流速度 (m/min): 主干路 60km/h=1000m/min, 次干路 40km/h=666m/min, 支路 30km/h=500m/min
def get_free_speed(priority):
    if '主干' in priority: return 1000
    if '次干' in priority: return 666
    return 500

# ---------------- 3. 双目标动态路径优化模型 ----------------
# 目标: Min(Time), Max(Safety)
# 综合代价函数: Cost = w1 * Time_norm + w2 * (1 - Safety_norm)
# 采用时变 Dijkstra 算法

def solve_dynamic_path(start_node, end_node, start_time_min, weight_safety=0.5):
    # 初始化
    times = {node: float('inf') for node in ['N1', 'N2', 'N3', 'N4', 'N5']}
    safeties = {node: 1.0 for node in ['N1', 'N2', 'N3', 'N4', 'N5']}
    paths = {node: [] for node in ['N1', 'N2', 'N3', 'N4', 'N5']}
    
    times[start_node] = start_time_min
    pq = [(start_time_min, start_node)]
    
    while pq:
        curr_time, u = heapq.heappop(pq)
        
        if curr_time > times[u]: continue
        if u == end_node: break
        
        # 遍历邻接边
        for road_id, (n_start, n_end) in edges_def.items():
            if n_start == u:
                v = n_end
                road_info = df_road[df_road['路段编号'] == road_id].iloc[0]
                length = road_info['长度 (m)']
                v_free = get_free_speed(road_info['通行优先级'])
                
                # 获取当前时刻的路段状态
                # 寻找最接近当前时刻的 T (5, 10, ..., 60)
                t_lookup = min(60, max(5, int(np.ceil(curr_time / 5.0) * 5)))
                state = df_q1[(df_q1['路段编号'] == road_id) & (df_q1['时间 (min)'] == t_lookup)].iloc[0]
                
                cap_coeff = state['通行能力系数']
                safety = state['安全度']
                
                # 计算通行时间 (若系数为0则设为无穷大)
                if cap_coeff > 0:
                    travel_time = length / (v_free * cap_coeff)
                else:
                    travel_time = 1e6 # 路段封闭
                
                # 综合代价 (双目标权重整合)
                # 为简化，主目标为时间，安全度作为约束或惩罚项
                edge_cost = travel_time * (1 + (1 - safety) * weight_safety * 5) 
                
                if times[u] + edge_cost < times[v]:
                    times[v] = times[u] + edge_cost
                    # 记录真实时间累积
                    # 记录真实安全度 (取路径最小值)
                    safeties[v] = min(safeties[u], safety)
                    paths[v] = paths[u] + [road_id]
                    heapq.heappush(pq, (times[v], v))
                    
    # 计算最终真实时间
    real_time = 0
    curr_t = start_time_min
    for rid in paths[end_node]:
        r_info = df_road[df_road['路段编号'] == rid].iloc[0]
        t_lookup = min(60, max(5, int(np.ceil(curr_t / 5.0) * 5)))
        st = df_q1[(df_q1['路段编号'] == rid) & (df_q1['时间 (min)'] == t_lookup)].iloc[0]
        v_f = get_free_speed(r_info['通行优先级'])
        dur = r_info['长度 (m)'] / (v_f * st['通行能力系数']) if st['通行能力系数'] > 0 else 1e6
        real_time += dur
        curr_t += dur
        
    return paths[end_node], round(real_time, 2), round(safeties[end_node], 2)

# ---------------- 4. 典型场景求解 ----------------
# 场景：降雨开始后 15min，从 N1 疏散到安全点 N5
scenarios = [
    {'name': '初期疏散 (T=5min)', 'start_t': 5},
    {'name': '高峰期疏散 (T=20min)', 'start_t': 20},
    {'name': '后期疏散 (T=40min)', 'start_t': 40}
]

results = []
for sc in scenarios:
    path, time, safe = solve_dynamic_path('N1', 'N5', sc['start_t'])
    results.append({
        '场景': sc['name'],
        '出发时刻': sc['start_t'],
        '最优路径': " -> ".join(path),
        '疏散历时(min)': time,
        '最低安全度': safe
    })

df_path_res = pd.DataFrame(results)
df_path_res.to_csv(os.path.join(output_dir, '典型疏散路径优化结果.csv'), index=False, encoding='utf-8-sig')

# ---------------- 5. 顶级学术级可视化 ----------------
def visualize_q3():
    # (1) 路径时空演化多子图
    fig = plt.figure(figsize=(20, 14))
    gs = GridSpec(2, 2, height_ratios=[1, 1], hspace=0.3, wspace=0.2)
    fig.suptitle('城市内涝动态疏散路径优化模型分析 (Time-Varying Network Optimization)', fontsize=26, fontweight='bold', y=0.97)

    # A. 路网拓扑与路径示意图
    ax1 = fig.add_subplot(gs[0, 0])
    G = nx.DiGraph()
    for rid, (u, v) in edges_def.items():
        G.add_edge(u, v, label=rid)
    pos = {'N1': (0, 1), 'N2': (1, 2), 'N4': (1, 0), 'N3': (2, 1), 'N5': (3, 1)}
    nx.draw(G, pos, with_labels=True, node_size=2000, node_color='lightgray', font_weight='bold', ax=ax1, arrows=True)
    edge_labels = nx.get_edge_attributes(G, 'label')
    nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=12, ax=ax1)
    ax1.set_title('A. 疏散片区路网拓扑结构 (N1:起点, N5:安全点)', fontsize=16)

    # B. 不同出发时刻的疏散耗时与安全度对比
    ax2 = fig.add_subplot(gs[0, 1])
    x = np.arange(len(df_path_res))
    ax2.bar(x - 0.2, df_path_res['疏散历时(min)'], 0.4, label='疏散耗时 (min)', color='#3498db', alpha=0.8)
    ax2_twin = ax2.twinx()
    ax2_twin.plot(x, df_path_res['最低安全度'], 'o-', color='#e74c3c', linewidth=3, label='路径安全度')
    ax2.set_xticks(x)
    ax2.set_xticklabels(df_path_res['场景'])
    ax2.set_ylabel('耗时 (min)')
    ax2_twin.set_ylabel('安全度评分')
    ax2.set_title('B. 不同出发时刻下最优路径性能指标对比', fontsize=16)
    ax2.legend(loc='upper left')
    ax2_twin.legend(loc='upper right')

    # C. 全路网路段代价时空云图 (以 L1-L8 在 60min 内的阻抗变化)
    ax3 = fig.add_subplot(gs[1, :])
    # 计算阻抗 = 1 / (v_free * cap_coeff)
    impedance_list = []
    for rid in df_road['路段编号']:
        r_info = df_road[df_road['路段编号'] == rid].iloc[0]
        v_f = get_free_speed(r_info['通行优先级'])
        for t in range(5, 65, 5):
            st = df_q1[(df_q1['路段编号'] == rid) & (df_q1['时间 (min)'] == t)].iloc[0]
            imp = 1.0 / (v_f * st['通行能力系数']) if st['通行能力系数'] > 0 else 5.0 # 5.0 为封路惩罚
            impedance_list.append({'路段': rid, '时间': t, '阻抗指数': imp})
    
    df_imp = pd.DataFrame(impedance_list).pivot(index='路段', columns='时间', values='阻抗指数')
    sns.heatmap(df_imp, cmap='YlOrBr', annot=True, fmt=".2f", ax=ax3, cbar_kws={'label': '路段通行阻抗'})
    ax3.set_title('C. 路网通行阻抗时空演化矩阵 (阻抗越高通行越难)', fontsize=16)

    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    plt.savefig(os.path.join(output_dir, '动态疏散路径优化看板.png'), dpi=300)
    plt.close()

if __name__ == "__main__":
    visualize_q3()
    print(f"Problem 3 Solution Complete. Results saved to {output_dir}")
