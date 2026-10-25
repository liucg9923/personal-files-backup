import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import os

# ---------------- 1. 环境与风格配置 ----------------
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False
sns.set_context("paper", font_scale=1.5)
sns.set_style("ticks", {"font.sans-serif": ['SimHei', 'Microsoft YaHei', 'SimSun']})

data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'
res_file = os.path.join(output_dir, '问题1结果.csv')
road_file = os.path.join(data_dir, '附表 1.csv')

# ---------------- 2. 数据加载 ----------------
df_res = pd.read_csv(res_file)
df_road = pd.read_csv(road_file, skiprows=1)

# ---------------- 3. Figure 7: 时空热力景观与关键节点动力学嵌入 (Inset Visualization) ----------------
def draw_figure_7():
    fig, ax = plt.subplots(figsize=(14, 10))
    
    # 主图：积水深度时空热力图
    pivot_h = df_res.pivot(index="路段编号", columns="时间 (min)", values="积水深度 (cm)")
    im = sns.heatmap(pivot_h, cmap="magma", annot=True, fmt=".1f", ax=ax, cbar_kws={'label': '积水深度 (cm)', 'pad': 0.02})
    ax.set_title('图 7: 城市路网积水时空演化全景与关键节点(L5)动力学嵌入', fontsize=20, fontweight='bold', pad=20)
    
    # 嵌入图 (Inset): 针对积水最严重的 L5 路段进行微分分析
    ax_ins = inset_axes(ax, width="35%", height="30%", loc='lower left', bbox_to_anchor=(0.6, 0.1, 1, 1), bbox_transform=ax.transAxes)
    l5_data = df_res[df_res['路段编号'] == 'L5']
    ax_ins.plot(l5_data['时间 (min)'], l5_data['积水深度 (cm)'], 'r-o', markersize=4, label='深度 (H)')
    ax_ins.set_title('高危路段 L5 演化细节', fontsize=12, color='darkred')
    ax_ins.set_xlabel('Time', fontsize=10)
    ax_ins.set_ylabel('Depth', fontsize=10)
    ax_ins.grid(True, linestyle=':', alpha=0.5)
    
    plt.savefig(os.path.join(output_dir, '图7_时空热力与局部嵌入.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 4. Figure 8: 风险因子联合分布与边际概率 (Joint Plot with Marginals) ----------------
def draw_figure_8():
    # 准备数据：标高 vs 最大积水
    max_h = df_res.groupby('路段编号')['积水深度 (cm)'].max().reset_index()
    joint_df = pd.merge(max_h, df_road, on='路段编号')
    
    g = sns.JointGrid(data=joint_df, x='最低标高 (m)', y='积水深度 (cm)', space=0, ratio=5)
    
    # 散点图与回归线
    g.plot_joint(sns.regplot, color="teal", scatter_kws={'s': 150, 'alpha': 0.6, 'edgecolor': 'w'})
    
    # 边际分布 (Histograms)
    g.plot_marginals(sns.histplot, kde=True, color="teal", alpha=0.3)
    
    # 标注路段
    for i in range(len(joint_df)):
        g.ax_joint.text(joint_df['最低标高 (m)'][i], joint_df['积水深度 (cm)'][i]+1, joint_df['路段编号'][i], fontsize=12, fontweight='bold')
    
    g.fig.suptitle('图 8: 地形标高与内涝风险的联合边际分布分析', fontsize=20, fontweight='bold', y=1.05)
    g.ax_joint.set_xlabel('最低标高 (m)', fontsize=14)
    g.ax_joint.set_ylabel('最大积水深度 (cm)', fontsize=14)
    
    plt.savefig(os.path.join(output_dir, '图8_联合边际分布分析.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 5. Figure 9: 系统状态相转移流场图 (Vector/Streamplot Concept) ----------------
def draw_figure_9():
    fig, ax = plt.subplots(figsize=(12, 10))
    
    # 选取所有路段在不同时间的状态点
    colors = sns.color_palette("viridis", 8)
    for i, road in enumerate(df_road['路段编号']):
        data = df_res[df_res['路段编号'] == road]
        ax.plot(data['通行能力系数'], data['安全度'], color=colors[i], alpha=0.3, linewidth=1)
        ax.scatter(data['通行能力系数'], data['安全度'], c=data['时间 (min)'], cmap='viridis', s=40, edgecolor='none')
    
    # 绘制状态转移的“流向”
    # 我们用箭头表示 15min 到 45min 的主要转移
    for road in df_road['路段编号']:
        d15 = df_res[(df_res['路段编号'] == road) & (df_res['时间 (min)'] == 15)].iloc[0]
        d45 = df_res[(df_res['路段编号'] == road) & (df_res['时间 (min)'] == 45)].iloc[0]
        ax.annotate('', xy=(d45['通行能力系数'], d45['安全度']), xytext=(d15['通行能力系数'], d15['安全度']),
                    arrowprops=dict(arrowstyle="->", color='red', alpha=0.6, lw=2))

    ax.set_title('图 9: 路网状态空间相转移轨迹与演化矢量分析', fontsize=20, fontweight='bold', pad=20)
    ax.set_xlabel('通行能力系数 $C$', fontsize=16)
    ax.set_ylabel('安全度评分 $S$', fontsize=16)
    ax.grid(True, linestyle='--', alpha=0.3)
    
    # 添加状态区域标注
    ax.text(0.85, 0.85, '稳定/畅通区', fontsize=14, color='green', fontweight='bold', bbox=dict(facecolor='white', alpha=0.5))
    ax.text(0.05, 0.05, '失效/瘫痪区', fontsize=14, color='red', fontweight='bold', bbox=dict(facecolor='white', alpha=0.5))
    
    # 添加颜色条
    sm = plt.cm.ScalarMappable(cmap='viridis', norm=plt.Normalize(vmin=5, vmax=60))
    plt.colorbar(sm, label='时间 (min)', ax=ax)
    
    plt.savefig(os.path.join(output_dir, '图9_相转移矢量分析.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 6. 执行绘图 ----------------
if __name__ == "__main__":
    print("博士级顶级单体专业图表脚本(V4)启动...")
    draw_figure_7()
    print("- 图 7 已生成")
    draw_figure_8()
    print("- 图 8 已生成")
    draw_figure_9()
    print("- 图 9 已生成")
    print(f"最终极致可视化成果已存至: {output_dir}")
