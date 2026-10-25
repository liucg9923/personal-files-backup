import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os

# ---------------- 环境配置 ----------------
# 设置中文显示与绘图风格
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("paper", font_scale=1.2)
sns.set_style("whitegrid", {"font.sans-serif": ['SimHei', 'Arial']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')

# ---------------- 数据准备 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)

# 合并路段属性，用于深度分析
df_full = pd.merge(df_res, df_road, on='路段编号')

# ---------------- 绘图 1: 积水深度时空演化热力图 ----------------
def plot_spatio_temporal_heatmap():
    pivot_df = df_res.pivot(index="路段编号", columns="时间 (min)", values="积水深度 (cm)")
    
    plt.figure(figsize=(12, 7))
    ax = sns.heatmap(pivot_df, annot=True, fmt=".1f", cmap="YlGnBu", cbar_kws={'label': '积水深度 (cm)'})
    plt.title('城市路段积水深度时空演变矩阵', fontsize=16, pad=20)
    plt.ylabel('路段编号', fontsize=12)
    plt.xlabel('时间 (min)', fontsize=12)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, '图1_积水深度时空演化热力图.png'), dpi=300)
    plt.close()

# ---------------- 绘图 2: 通行能力与安全度的相空间演化 ----------------
def plot_phase_diagram():
    plt.figure(figsize=(10, 8))
    
    # 选取代表性路段展示轨迹
    selected_roads = ['L1', 'L2', 'L5', 'L8']
    colors = sns.color_palette("husl", len(selected_roads))
    
    for i, road in enumerate(selected_roads):
        data = df_res[df_res['路段编号'] == road]
        plt.plot(data['通行能力系数'], data['安全度'], marker='o', linestyle='-', 
                 color=colors[i], label=f'路段 {road}', alpha=0.7)
        
        # 标注起始点和终点
        plt.annotate('5min', (data['通行能力系数'].iloc[0], data['安全度'].iloc[0]), 
                     textcoords="offset points", xytext=(0,10), ha='center', fontsize=9)
        plt.annotate('60min', (data['通行能力系数'].iloc[-1], data['安全度'].iloc[-1]), 
                     textcoords="offset points", xytext=(0,-15), ha='center', fontsize=9, fontweight='bold')

    plt.title('路网状态相图：通行能力 vs 安全度演化轨迹', fontsize=16, pad=20)
    plt.xlabel('通行能力系数', fontsize=12)
    plt.ylabel('安全度评分', fontsize=12)
    plt.xlim(-0.05, 1.05)
    plt.ylim(-0.05, 1.05)
    plt.legend(title="典型路段", loc='lower left')
    plt.grid(True, linestyle='--', alpha=0.6)
    
    # 添加状态区域说明
    plt.fill_between([0, 0.2], [0, 0.2], color='red', alpha=0.1, label='高风险/瘫痪区')
    plt.fill_between([0.8, 1.0], [0.8, 1.0], color='green', alpha=0.1, label='安全/畅通区')
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, '图2_路网状态相图演化.png'), dpi=300)
    plt.close()

# ---------------- 绘图 3: 路段物理属性与内涝敏感性关联分析 ----------------
def plot_correlation_analysis():
    # 计算各路段的最大积水深度
    peak_depth = df_res.groupby('路段编号')['积水深度 (cm)'].max().reset_index()
    analysis_df = pd.merge(peak_depth, df_road, on='路段编号')
    
    # 选取关键属性进行分析
    features = ['最低标高 (m)', '设计排水能力 (L/s)', '地形坡度 (‰)']
    
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    fig.suptitle('路段物理属性与最大积水深度相关性分析', fontsize=18, y=1.05)
    
    for i, feature in enumerate(features):
        sns.regplot(x=feature, y='积水深度 (cm)', data=analysis_df, ax=axes[i], 
                    scatter_kws={'s': 80, 'alpha': 0.7, 'color': 'darkblue'},
                    line_kws={'color': 'red', 'linestyle': '--'})
        
        # 计算相关系数
        corr = analysis_df[feature].corr(analysis_df['积水深度 (cm)'])
        axes[i].set_title(f'{feature} (r={corr:.2f})', fontsize=14)
        axes[i].set_xlabel(feature, fontsize=12)
        axes[i].set_ylabel('最大积水深度 (cm)', fontsize=12)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, '图3_属性相关性分析.png'), dpi=300)
    plt.close()

# ---------------- 绘图 4: 路网整体韧性衰减与脆弱性分布 ----------------
def plot_resilience_viz():
    # 1. 整体平均通行能力随时间变化
    avg_stats = df_res.groupby('时间 (min)').agg({
        '通行能力系数': 'mean',
        '安全度': 'mean',
        '积水深度 (cm)': 'max'
    }).reset_index()
    
    fig, ax1 = plt.subplots(figsize=(12, 7))
    
    # 通行能力与安全度曲线
    ax1.plot(avg_stats['时间 (min)'], avg_stats['通行能力系数'], 'b-o', label='平均通行能力系数', linewidth=2)
    ax1.plot(avg_stats['时间 (min)'], avg_stats['安全度'], 'g--s', label='平均安全度评分', linewidth=2)
    ax1.set_xlabel('时间 (min)', fontsize=12)
    ax1.set_ylabel('状态评分 (0-1)', fontsize=12)
    ax1.set_ylim(-0.05, 1.05)
    ax1.legend(loc='upper right')
    
    # 双轴显示最大积水深度
    ax2 = ax1.twinx()
    ax2.fill_between(avg_stats['时间 (min)'], avg_stats['积水深度 (cm)'], color='orange', alpha=0.2, label='全路网最大积水深度')
    ax2.set_ylabel('全路网最大积水深度 (cm)', fontsize=12, color='orange')
    ax2.tick_params(axis='y', labelcolor='orange')
    
    plt.title('城市路网内涝韧性衰减曲线', fontsize=16, pad=20)
    ax1.grid(True, linestyle=':', alpha=0.6)
    
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, '图4_路网韧性衰减分析.png'), dpi=300)
    plt.close()

# ---------------- 运行所有绘图 ----------------
if __name__ == "__main__":
    print("正在生成专业级可视化图表...")
    plot_spatio_temporal_heatmap()
    plot_phase_diagram()
    plot_correlation_analysis()
    plot_resilience_viz()
    print(f"所有专业级图表已保存至: {output_dir}")
