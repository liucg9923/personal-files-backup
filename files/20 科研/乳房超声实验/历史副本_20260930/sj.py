import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from math import pi

# ============================
# 1. 定义实验数据
# ============================

models_data = {
    "SwinUNet": {
        "overall": {"Accuracy": 0.989237, "Precision": 0.994619, "Recall": 0.994619,
                     "F1": 0.994619, "IoU": 0.989295, "Dice": 0.994619, "BalancedAcc": 0.497309},
        "background": {"Accuracy": 0.994619, "Precision": 0.999698, "Recall": 0.994895,
                       "F1": 0.997291, "IoU": 0.994596, "Dice": 0.997291, "BalancedAcc": 0.497448},
        "foreground": {"Accuracy": 0.994619, "Precision": 0.451925, "Recall": 0.933317,
                       "F1": 0.608976, "IoU": 0.437790, "Dice": 0.608976, "BalancedAcc": 0.466659}
    },
    "EGEUNet": {
        "overall": {"Accuracy": 0.990884, "Precision": 0.995442, "Recall": 0.995442,
                     "F1": 0.995442, "IoU": 0.990926, "Dice": 0.995442, "BalancedAcc": 0.497721},
        "background": {"Accuracy": 0.995442, "Precision": 0.999840, "Recall": 0.995581,
                       "F1": 0.997706, "IoU": 0.995422, "Dice": 0.997706, "BalancedAcc": 0.497791},
        "foreground": {"Accuracy": 0.995442, "Precision": 0.496105, "Recall": 0.964607,
                       "F1": 0.655223, "IoU": 0.487236, "Dice": 0.655223, "BalancedAcc": 0.482304}
    },
    "MaskUNet": {
        "overall": {"Accuracy": 0.993345, "Precision": 0.996673, "Recall": 0.996673,
                     "F1": 0.996673, "IoU": 0.993367, "Dice": 0.996673, "BalancedAcc": 0.498336},
        "background": {"Accuracy": 0.996673, "Precision": 0.999545, "Recall": 0.997112,
                       "F1": 0.998327, "IoU": 0.996659, "Dice": 0.998327, "BalancedAcc": 0.498556},
        "foreground": {"Accuracy": 0.996673, "Precision": 0.584089, "Recall": 0.899308,
                       "F1": 0.708207, "IoU": 0.548235, "Dice": 0.708207, "BalancedAcc": 0.449654}
    },
    "EfficientVim": {
        "overall": {"Accuracy": 0.993875, "Precision": 0.996938, "Recall": 0.996938,
                     "F1": 0.996938, "IoU": 0.993894, "Dice": 0.996938, "BalancedAcc": 0.498469},
        "background": {"Accuracy": 0.996938, "Precision": 0.999715, "Recall": 0.997208,
                       "F1": 0.998460, "IoU": 0.996925, "Dice": 0.998460, "BalancedAcc": 0.498604},
        "foreground": {"Accuracy": 0.996938, "Precision": 0.602159, "Recall": 0.937055,
                       "F1": 0.733174, "IoU": 0.578749, "Dice": 0.733174, "BalancedAcc": 0.468528}
    },
    "EfficientVim+1": {
        "overall": {"Accuracy": 0.994478, "Precision": 0.997239, "Recall": 0.997239,
                     "F1": 0.997239, "IoU": 0.994493, "Dice": 0.997239, "BalancedAcc": 0.498619},
        "background": {"Accuracy": 0.997239, "Precision": 0.999789, "Recall": 0.997437,
                       "F1": 0.998612, "IoU": 0.997227, "Dice": 0.998612, "BalancedAcc": 0.498718},
        "foreground": {"Accuracy": 0.997239, "Precision": 0.626518, "Recall": 0.953320,
                       "F1": 0.756118, "IoU": 0.607869, "Dice": 0.756118, "BalancedAcc": 0.476660}
    },
    "EfficientVim+2": {
        "overall": {"Accuracy": 0.995199, "Precision": 0.997600, "Recall": 0.997600,
                     "F1": 0.997600, "IoU": 0.995211, "Dice": 0.997600, "BalancedAcc": 0.498800},
        "background": {"Accuracy": 0.997600, "Precision": 0.999557, "Recall": 0.998031,
                       "F1": 0.998793, "IoU": 0.997590, "Dice": 0.998793, "BalancedAcc": 0.499015},
        "foreground": {"Accuracy": 0.997600, "Precision": 0.673817, "Recall": 0.902027,
                       "F1": 0.771398, "IoU": 0.627866, "Dice": 0.771398, "BalancedAcc": 0.451013}
    },
    "EfficientVim+3": {
        "overall": {"Accuracy": 0.995791, "Precision": 0.997896, "Recall": 0.997896,
                     "F1": 0.997896, "IoU": 0.995800, "Dice": 0.997896, "BalancedAcc": 0.498948},
        "background": {"Accuracy": 0.997896, "Precision": 0.999585, "Recall": 0.998300,
                       "F1": 0.998942, "IoU": 0.997887, "Dice": 0.998942, "BalancedAcc": 0.499150},
        "foreground": {"Accuracy": 0.997896, "Precision": 0.706742, "Recall": 0.908120,
                       "F1": 0.794875, "IoU": 0.659579, "Dice": 0.794875, "BalancedAcc": 0.454060}
    }
}

# 定义分组
comparison_models = ["SwinUNet", "EGEUNet", "MaskUNet", "EfficientVim"]
ablation_models = ["EfficientVim", "EfficientVim+1", "EfficientVim+2", "EfficientVim+3"]
all_models = list(models_data.keys())

# 指标列表
metrics_overall = ["Accuracy", "Precision", "Recall", "F1", "IoU", "Dice", "BalancedAcc"]
metrics_class = ["Accuracy", "Precision", "Recall", "F1", "IoU", "Dice", "BalancedAcc"]

# ============================
# 2. 创建输出文件夹
# ============================
output_dir = "sj"
os.makedirs(output_dir, exist_ok=True)

# ============================
# 3. 生成Excel表格
# ============================
def create_table_df(model_list, metric_type="overall"):
    """创建DataFrame: 行=模型, 列=指标"""
    rows = []
    for model in model_list:
        row = {"Model": model}
        data = models_data[model][metric_type]
        for m in metrics_overall if metric_type=="overall" else metrics_class:
            row[m] = data[m]
        rows.append(row)
    df = pd.DataFrame(rows)
    return df

with pd.ExcelWriter(os.path.join(output_dir, "metrics_tables.xlsx"), engine='openpyxl') as writer:
    # 对比实验 - 整体指标
    df_comparison_overall = create_table_df(comparison_models, "overall")
    df_comparison_overall.to_excel(writer, sheet_name="Comparison_Overall", index=False)
    # 对比实验 - 背景类
    df_comparison_bg = create_table_df(comparison_models, "background")
    df_comparison_bg.to_excel(writer, sheet_name="Comparison_Background", index=False)
    # 对比实验 - 前景类
    df_comparison_fg = create_table_df(comparison_models, "foreground")
    df_comparison_fg.to_excel(writer, sheet_name="Comparison_Foreground", index=False)
    # 消融实验 - 整体指标
    df_ablation_overall = create_table_df(ablation_models, "overall")
    df_ablation_overall.to_excel(writer, sheet_name="Ablation_Overall", index=False)
    # 消融实验 - 背景类
    df_ablation_bg = create_table_df(ablation_models, "background")
    df_ablation_bg.to_excel(writer, sheet_name="Ablation_Background", index=False)
    # 消融实验 - 前景类
    df_ablation_fg = create_table_df(ablation_models, "foreground")
    df_ablation_fg.to_excel(writer, sheet_name="Ablation_Foreground", index=False)

print("Excel tables saved.")

# ============================
# 4. 绘图辅助函数
# ============================
def plot_grouped_bar(models_subset, metric_type, title_prefix, filename_prefix, figsize=(12,6)):
    """绘制分组柱状图：每个模型一组柱子，每个指标一个柱子"""
    df = create_table_df(models_subset, metric_type)
    metrics = [m for m in metrics_overall] if metric_type=="overall" else metrics_class
    x = np.arange(len(metrics))  # 指标位置
    n_models = len(models_subset)
    width = 0.8 / n_models  # 每个柱子的宽度
    colors = plt.cm.tab10(np.linspace(0,1,n_models))

    fig, ax = plt.subplots(figsize=figsize)
    for i, model in enumerate(models_subset):
        values = df.loc[i, metrics].values
        offset = (i - n_models/2 + 0.5) * width
        bars = ax.bar(x + offset, values, width, label=model, color=colors[i])
        # 在柱子上标数值（可选，避免拥挤只标注部分）
        # for bar, val in zip(bars, values):
        #     if val > 0.01:
        #         ax.text(bar.get_x()+bar.get_width()/2, bar.get_height(), f'{val:.3f}',
        #                 ha='center', va='bottom', fontsize=7)

    ax.set_xticks(x)
    ax.set_xticklabels(metrics, rotation=45, ha='right')
    ax.set_ylabel('Value')
    ax.set_title(f'{title_prefix} - {metric_type.capitalize()} Metrics')
    ax.legend(loc='lower right')
    plt.tight_layout()
    save_path = os.path.join(output_dir, f"{filename_prefix}_{metric_type}_grouped_bar.png")
    plt.savefig(save_path, dpi=200)
    plt.close()
    print(f"Saved {save_path}")

def plot_line_ablation(models_subset, metric_type, title_prefix, filename_prefix, figsize=(10,6)):
    """消融实验折线图：x轴为模型（按顺序），y轴为指标值，每条线一个指标"""
    df = create_table_df(models_subset, metric_type)
    metrics = [m for m in metrics_overall] if metric_type=="overall" else metrics_class
    x_labels = models_subset
    x = np.arange(len(x_labels))
    fig, ax = plt.subplots(figsize=figsize)
    markers = ['o','s','^','D','v','<','>']
    for i, metric in enumerate(metrics):
        values = df[metric].values
        ax.plot(x, values, marker=markers[i%len(markers)], label=metric, linewidth=2)
    ax.set_xticks(x)
    ax.set_xticklabels(x_labels, rotation=30, ha='right')
    ax.set_ylabel('Value')
    ax.set_title(f'{title_prefix} - {metric_type.capitalize()} Metrics (Trend)')
    ax.legend(loc='best')
    ax.grid(True, linestyle='--', alpha=0.6)
    plt.tight_layout()
    save_path = os.path.join(output_dir, f"{filename_prefix}_{metric_type}_line.png")
    plt.savefig(save_path, dpi=200)
    plt.close()
    print(f"Saved {save_path}")

def plot_radar(models_subset, metric_type, title_prefix, filename_prefix, figsize=(8,8)):
    """雷达图：每个模型一条线，指标为轴"""
    df = create_table_df(models_subset, metric_type)
    metrics = [m for m in metrics_overall] if metric_type=="overall" else metrics_class
    num_vars = len(metrics)
    angles = np.linspace(0, 2*pi, num_vars, endpoint=False).tolist()
    angles += angles[:1]  # 闭合

    fig, ax = plt.subplots(figsize=figsize, subplot_kw=dict(polar=True))
    colors = plt.cm.Set2(np.linspace(0,1,len(models_subset)))
    for idx, model in enumerate(models_subset):
        values = df.loc[idx, metrics].tolist()
        values += values[:1]
        ax.plot(angles, values, 'o-', linewidth=2, label=model, color=colors[idx])
        ax.fill(angles, values, alpha=0.15, color=colors[idx])

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(metrics, fontsize=10)
    ax.set_title(f'{title_prefix} - {metric_type.capitalize()} Radar', pad=20)
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))
    plt.tight_layout()
    save_path = os.path.join(output_dir, f"{filename_prefix}_{metric_type}_radar.png")
    plt.savefig(save_path, dpi=200)
    plt.close()
    print(f"Saved {save_path}")

def plot_all_models_single_metric(metric, metric_type, title_prefix, filename_prefix, figsize=(10,6)):
    """所有模型在某个指标上的柱状图（便于观察单个指标差异）"""
    models = all_models
    values = [models_data[m][metric_type][metric] for m in models]
    fig, ax = plt.subplots(figsize=figsize)
    bars = ax.bar(models, values, color=plt.cm.tab20(np.linspace(0,1,len(models))))
    ax.set_ylabel(metric)
    ax.set_title(f'{title_prefix} - {metric_type.capitalize()} {metric}')
    ax.set_xticklabels(models, rotation=30, ha='right')
    # 标注数值
    for bar, val in zip(bars, values):
        ax.text(bar.get_x()+bar.get_width()/2, bar.get_height(), f'{val:.4f}',
                ha='center', va='bottom', fontsize=8)
    plt.tight_layout()
    save_path = os.path.join(output_dir, f"{filename_prefix}_{metric_type}_{metric}.png")
    plt.savefig(save_path, dpi=200)
    plt.close()
    print(f"Saved {save_path}")

# ============================
# 5. 生成所有图表
# ============================

# 5.1 对比实验图 (prefix: comparison)
for metric_type in ["overall", "background", "foreground"]:
    plot_grouped_bar(comparison_models, metric_type, "Comparison", "comparison")
    plot_radar(comparison_models, metric_type, "Comparison", "comparison")
    # 折线图对对比实验意义不大，跳过

# 5.2 消融实验图 (prefix: ablation)
for metric_type in ["overall", "background", "foreground"]:
    plot_grouped_bar(ablation_models, metric_type, "Ablation", "ablation")
    plot_line_ablation(ablation_models, metric_type, "Ablation", "ablation")
    plot_radar(ablation_models, metric_type, "Ablation", "ablation")

# 5.3 所有模型图 (prefix: all)
for metric_type in ["overall", "background", "foreground"]:
    plot_grouped_bar(all_models, metric_type, "All Models", "all")
    plot_radar(all_models, metric_type, "All Models", "all")
    # 每个指标单独柱状图
    metrics_use = metrics_overall if metric_type=="overall" else metrics_class
    for met in metrics_use:
        plot_all_models_single_metric(met, metric_type, "All Models", "all")


for metric_type in ["overall", "background", "foreground"]:
    plot_line_ablation(comparison_models, metric_type, "Comparison", "comparison")  # 复用函数

print("\nAll figures generated successfully!")