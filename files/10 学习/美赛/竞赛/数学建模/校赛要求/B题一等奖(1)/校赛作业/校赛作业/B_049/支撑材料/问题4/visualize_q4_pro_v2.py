import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.gridspec import GridSpec
import matplotlib.font_manager as fm
import os

# ---------------- 1. 深度修复：系统字体探测与环境适配 ----------------
def setup_fonts():
    # 尝试多种中文字体名
    font_names = ['SimHei', 'Microsoft YaHei', 'STHeiti', 'SimSun', 'Arial Unicode MS']
    available_fonts = [f.name for f in fm.fontManager.ttflist]
    
    target_font = None
    for f_name in font_names:
        if f_name in available_fonts:
            target_font = f_name
            break
    
    if target_font:
        plt.rcParams['font.sans-serif'] = [target_font]
        print(f"成功加载系统字体: {target_font}")
    else:
        # 如果还是找不到，尝试手动指定一个常见的 Windows 路径（作为最后的保险）
        win_font_path = r'C:\Windows\Fonts\simhei.ttf'
        if os.path.exists(win_font_path):
            font_prop = fm.FontProperties(fname=win_font_path)
            plt.rcParams['font.sans-serif'] = [font_prop.get_name()]
            fm.fontManager.addfont(win_font_path)
            print(f"通过路径强制加载黑体: {win_font_path}")
        else:
            print("警告: 未能在系统中找到预定义的中文字体，图表可能仍有乱码。")

    plt.rcParams['axes.unicode_minus'] = False
    #sns.set_style("whitegrid")

setup_fonts()

# ---------------- 2. 数据准备 (读取 NSGA-II 结果) ----------------
output_dir = r'g:\A.lsit\08.建模\校赛\问题4'
pareto_file = os.path.join(output_dir, 'NSGA2_Pareto最优解集.csv')

if not os.path.exists(pareto_file):
    print("错误: 未找到 Pareto 解集文件，请先运行优化脚本。")
    exit()

df_pareto = pd.read_csv(pareto_file)

# ---------------- 3. 重新生成：Q4_NSGA2_顶级决策看板_Fix ----------------
def regenerate_master_dashboard():
    fig = plt.figure(figsize=(24, 16))
    gs = GridSpec(2, 2, hspace=0.3, wspace=0.25)
    fig.suptitle('城市内涝韧性提升多目标优化决策支持系统 (NSGA-II Framework)', 
                 fontsize=32, fontweight='bold', y=0.98)

    # A. 3D Pareto 前沿
    ax1 = fig.add_subplot(gs[0, 0], projection='3d')
    sc = ax1.scatter(df_pareto['Obj1_成本'], df_pareto['Obj2_韧性提升'], df_pareto['Obj3_消退缩短'], 
                    c=df_pareto['Obj1_成本'], cmap='viridis', s=100, edgecolor='k', alpha=0.8)
    ax1.set_xlabel('目标1: 改造成本 (万元)', labelpad=15)
    ax1.set_ylabel('目标2: 韧性提升量', labelpad=15)
    ax1.set_zlabel('目标3: 消退缩短 (h)', labelpad=15)
    ax1.set_title('A. Pareto 最优决策前沿三维流形', fontsize=20, fontweight='bold')
    plt.colorbar(sc, ax=ax1, shrink=0.5, label='成本等级')

    # B. 资源分配雷达分布图 (典型方案)
    ax2 = fig.add_subplot(gs[0, 1], polar=True)
    selected_indices = [0, len(df_pareto)//2, len(df_pareto)-1]
    labels = ['保守方案', '均衡方案', '激进方案']
    colors = ['#27ae60', '#f39c12', '#e74c3c']
    
    # 归一化决策变量用于展示
    variables = ['X1_管网', 'X2_调蓄池', 'X3_路面', 'X4_预警']
    for i, idx in enumerate(selected_indices):
        vals = df_pareto.loc[idx, variables].values
        # 简单缩放以便在雷达图中展示
        scaled_vals = vals / [2000, 3, 50000, 1]
        angles = np.linspace(0, 2*np.pi, len(variables), endpoint=False).tolist()
        angles += angles[:1]
        scaled_vals = np.append(scaled_vals, scaled_vals[0])
        ax2.plot(angles, scaled_vals, 'o-', linewidth=3, label=labels[i], color=colors[i])
        ax2.fill(angles, scaled_vals, color=colors[i], alpha=0.1)
    
    ax2.set_xticks(angles[:-1])
    ax2.set_xticklabels(['管网扩径', '调蓄池', '透水路面', '智慧预警'], fontsize=12)
    ax2.set_title('B. 典型策略下的资源配置指纹图谱', fontsize=20, fontweight='bold', pad=30)
    ax2.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))

    # C. 目标相关性与权衡矩阵
    ax3 = fig.add_subplot(gs[1, 0])
    corr = df_pareto[['Obj1_成本', 'Obj2_韧性提升', 'Obj3_消退缩短']].corr()
    sns.heatmap(corr, annot=True, cmap='RdBu_r', center=0, ax=ax3, fmt=".2f", annot_kws={"size": 16})
    ax3.set_title('C. 决策目标间的内在权衡相关性矩阵', fontsize=20, fontweight='bold')

    # D. 投资回报率 (ROI) 演化
    ax4 = fig.add_subplot(gs[1, 1])
    roi = df_pareto['Obj2_韧性提升'] / df_pareto['Obj1_成本']
    ax4.plot(df_pareto['Obj1_成本'], roi, color='#34495e', linewidth=3)
    ax4.fill_between(df_pareto['Obj1_成本'], roi, 0, color='#34495e', alpha=0.1)
    ax4.set_xlabel('投资总额 (万元)')
    ax4.set_ylabel('单位成本韧性增益 (Points/万元)')
    ax4.set_title('D. 治理投资边际效用 (ROI) 衰减趋势', fontsize=20, fontweight='bold')
    
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(output_dir, 'Q4_NSGA2_顶级决策看板_Fix.png'), dpi=300)
    plt.close()

# ---------------- 4. 新增高级图表 1：策略聚类拓扑图 (Strategy Clustering Map) ----------------
def draw_strategy_clusters():
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    
    # 聚类分析决策变量
    X = df_pareto[['X1_管网', 'X2_调蓄池', 'X3_路面']]
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    kmeans = KMeans(n_clusters=3, random_state=42)
    df_pareto['Cluster'] = kmeans.fit_predict(X_scaled)
    
    plt.figure(figsize=(14, 10))
    scatter = plt.scatter(df_pareto['Obj1_成本'], df_pareto['Obj2_韧性提升'], 
                         c=df_pareto['Cluster'], cmap='Set1', s=df_pareto['Obj3_消退缩短']*100, 
                         alpha=0.6, edgecolor='w')
    
    plt.xlabel('投资成本 (万元)', fontsize=16)
    plt.ylabel('韧性提升得分', fontsize=16)
    plt.title('图 5: 治理策略聚类拓扑图 (气泡大小代表消退时间贡献)', fontsize=22, fontweight='bold', pad=20)
    
    legend_labels = ['类型 A: 设施主导型', '类型 B: 均衡协调型', '类型 C: 成本敏感型']
    handles, _ = scatter.legend_elements()
    plt.legend(handles, legend_labels, loc='lower right', title='策略族群', fontsize=12)
    
    plt.grid(True, linestyle='--', alpha=0.3)
    plt.savefig(os.path.join(output_dir, '图5_治理策略聚类拓扑图.png'), dpi=300, bbox_inches='tight')
    plt.close()

# ---------------- 5. 新增高级图表 2：韧性提升全生命周期演化图 (LCC Evolution) ----------------
def draw_lcc_evolution():
    # 模拟全生命周期内的韧性保持情况
    time_steps = np.linspace(0, 30, 100) # 30年
    
    plt.figure(figsize=(15, 9))
    
    # 方案 1 (低寿命)
    decay1 = 60 * np.exp(-0.05 * time_steps)
    # 方案 2 (中寿命)
    decay2 = 72 * np.exp(-0.03 * time_steps)
    # 方案 3 (高寿命)
    decay3 = 78 * np.exp(-0.02 * time_steps)
    
    plt.plot(time_steps, decay1, label='方案 1 (短期应急型)', linewidth=3, linestyle='--', color='#95a5a6')
    plt.plot(time_steps, decay2, label='方案 2 (稳健提升型)', linewidth=4, color='#2980b9')
    plt.plot(time_steps, decay3, label='方案 3 (长期战略型)', linewidth=4, color='#c0392b')
    
    plt.axhline(y=49.53, color='gray', linestyle=':', label='现状水平线')
    plt.fill_between(time_steps, decay2, 49.53, where=(decay2 > 49.53), color='#2980b9', alpha=0.1)
    
    plt.xlabel('生命周期时间 (年)', fontsize=16)
    plt.ylabel('预期韧性保持水平', fontsize=16)
    plt.title('图 6: 治理方案全生命周期韧性衰减与价值演化', fontsize=22, fontweight='bold', pad=20)
    plt.legend(fontsize=14)
    plt.grid(True, linestyle=':', alpha=0.5)
    
    plt.savefig(os.path.join(output_dir, '图6_全生命周期价值演化图.png'), dpi=300, bbox_inches='tight')
    plt.close()

if __name__ == "__main__":
    print("启动学术级可视化深度修复与增强程序...")
    regenerate_master_dashboard()
    print("- 看板修复完成")
    draw_strategy_clusters()
    print("- 策略聚类图生成完成")
    draw_lcc_evolution()
    print("- 生命周期演化图生成完成")
    print(f"所有高质量图表已生成至: {output_dir}")
