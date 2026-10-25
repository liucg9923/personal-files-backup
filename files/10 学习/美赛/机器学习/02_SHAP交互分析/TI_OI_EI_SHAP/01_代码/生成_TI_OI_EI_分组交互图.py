# Auto-generated from notebook code cells.
# Source: .ipynb in current directory

# %% [cell 1]
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split, RandomizedSearchCV
from scipy.stats import randint, uniform
import shap
from pathlib import Path
import pandas as pd
import numpy as np
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")

PROJECT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_DIR.parents[1]
BASE_DIR = PROJECT_DIR
DATA_PATH = PROJECT_DIR / "02_输入数据" / "输入_SHAP_TI_OI_EI.xlsx"
df = pd.read_excel(DATA_PATH)

# 打印列名以确认
print("数据列名:")
print(df.columns.tolist())
print(f"\n数据形状: {df.shape}")

# 自动检测目标变量列（最后一列）
target_col = df.columns[-1]
print(f"目标变量列: {target_col}")

# 根据原始数据的列名重新定义特征列（前15列）
feature_columns = [c for c in df.columns if c != target_col]
print(f"特征列: {feature_columns}")

# 准备特征和目标变量
X = df[feature_columns]
y = df[target_col]

# Drop rows with missing target to avoid factorize -> -1 sentinel labels.
valid_mask = y.notna()
if not valid_mask.all():
    dropped = int((~valid_mask).sum())
    print(f"Warning: dropped {dropped} rows with missing target values.")
X = X.loc[valid_mask].reset_index(drop=True)
y = y.loc[valid_mask].reset_index(drop=True)

# 将标签转为0/1（兼容字符串和数值类型）
y, label_classes = pd.factorize(y)
y = pd.Series(y, index=X.index)
print(f"标签映射: {dict(enumerate(label_classes))}")
print(f"目标变量类别分布:\n{y.value_counts().sort_index()}")
n_classes = int(y.nunique())

# 划分训练集和测试集（类别样本数>=2才使用stratify）
min_class_count = y.value_counts().min()
use_stratify = y if min_class_count >= 2 else None
if use_stratify is None:
    print(f"警告：存在样本数<2的类别，已关闭stratify")
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.3, random_state=42, stratify=use_stratify
)

# XGBoost模型训练
model_kwargs = dict(random_state=42)
if n_classes <= 2:
    model_kwargs.update(eval_metric="logloss", objective="binary:logistic")
else:
    model_kwargs.update(
        eval_metric="mlogloss",
        objective="multi:softprob",
        num_class=n_classes,
    )
model_xgb = XGBClassifier(**model_kwargs)

param_dist = {
    'n_estimators': randint(50, 200),
    'max_depth': randint(3, 8),
    'learning_rate': uniform(0.01, 0.2),
    'subsample': uniform(0.6, 0.4),
    'colsample_bytree': uniform(0.6, 0.4),
    'gamma': uniform(0, 1),
    'reg_alpha': uniform(0, 1),
    'reg_lambda': uniform(0, 1)
}

random_search = RandomizedSearchCV(
    estimator=model_xgb,
    param_distributions=param_dist,
    n_iter=30,
    scoring='roc_auc' if n_classes <= 2 else 'roc_auc_ovr',
    cv=min(5, int(y_train.value_counts().min())),
    verbose=1,
    n_jobs=1
)

random_search.fit(X_train, y_train)
best_model = random_search.best_estimator_

# SHAP分析
explainer = shap.TreeExplainer(best_model)
shap_interaction_values = explainer.shap_interaction_values(X_test)
# 二分类时可能返回列表，取正类(index=1)
if isinstance(shap_interaction_values, list):
    shap_interaction_values = shap_interaction_values[1]
print("SHAP交互值计算完成，形状:", shap_interaction_values.shape)

# %% [cell 2]
print("X_test columns:", list(X_test.columns))
import matplotlib.pyplot as plt
import matplotlib as mpl

mpl.rcParams['font.family'] = ['Times New Roman', 'Microsoft YaHei', 'SimHei']
mpl.rcParams['mathtext.fontset'] = 'stix'
mpl.rcParams['axes.unicode_minus'] = False

PNG_DIR = PROJECT_DIR / "04_图表_PNG"
SVG_DIR = PROJECT_DIR / "05_图表_SVG"
PNG_DIR.mkdir(parents=True, exist_ok=True)
SVG_DIR.mkdir(parents=True, exist_ok=True)

MAIN_VARS = ["TI", "OI", "EI"]
INDCD_VAR = "INDCD" if "INDCD" in X_test.columns else "Monopoly"
POINT_SIZE = 24
POINT_ALPHA = 0.88
DEFAULT_COLORS = ["#2E6BFF", "#FF4D4F", "#C13CFF", "#00B8A9", "#FF9F1C"]

# Style and legend labels aligned with the sample figure.
DISPLAY_CONFIGS = {
    "FirmSize": {
        "labels": ["Small", "Medium", "Large"],
        "colors": ["#2E6BFF", "#FF4D4F", "#C13CFF"],
    },
    "SOE": {
        "labels": ["Non-SOE", "SOE"],
        "colors": ["#2E6BFF", "#FF4D4F"],
    },
    "INDCD": {
        "labels": ["Competitive", "Monopolistic"],
        "colors": ["#2E6BFF", "#FF4D4F"],
    },
    "Monopoly": {
        "labels": ["Competitive", "Monopolistic"],
        "colors": ["#2E6BFF", "#FF4D4F"],
    },
}

def save_current_figure(name):
    plt.savefig(PNG_DIR / f"{name}.png", format="png", dpi=300)
    plt.savefig(SVG_DIR / f"{name}.svg", format="svg", dpi=300)

def _sorted_unique(values):
    uniq = pd.unique(values)
    try:
        return sorted(uniq)
    except TypeError:
        return list(uniq)

def _resolve_categories(interact_var, category_values):
    uniq_vals = _sorted_unique(category_values)
    cfg = DISPLAY_CONFIGS.get(interact_var, {})
    cfg_labels = cfg.get("labels", [])
    cfg_colors = cfg.get("colors", [])

    labels = []
    colors = []
    for i, val in enumerate(uniq_vals):
        labels.append(cfg_labels[i] if i < len(cfg_labels) else str(val))
        colors.append(cfg_colors[i] if i < len(cfg_colors) else DEFAULT_COLORS[i % len(DEFAULT_COLORS)])
    return uniq_vals, labels, colors

def _prepare_plot_categories(interact_var, category_values):
    cfg = DISPLAY_CONFIGS.get(interact_var, {})
    cfg_labels = cfg.get("labels", [])
    n_cfg = len(cfg_labels)
    uniq_vals = _sorted_unique(category_values)

    # If a configured grouped label count exists and raw values are too granular
    # (e.g., FirmSize is continuous), collapse them into quantile groups.
    if n_cfg > 0 and len(uniq_vals) > n_cfg:
        s = pd.Series(category_values)
        if pd.api.types.is_numeric_dtype(s):
            ranks = s.rank(method="first")
            groups = pd.qcut(ranks, q=n_cfg, labels=False, duplicates="drop")
            group_vals = groups.to_numpy()
            uniq_group_vals = _sorted_unique(group_vals)
            colors = cfg.get("colors", DEFAULT_COLORS)[: len(uniq_group_vals)]
            labels = cfg_labels[: len(uniq_group_vals)]
            return group_vals, uniq_group_vals, labels, colors

    uniq_vals, labels, colors = _resolve_categories(interact_var, category_values)
    return category_values, uniq_vals, labels, colors

def plot_grouped_interaction(ax, main_var, interact_var, panel_label=None):
    main_idx = X_test.columns.get_loc(main_var)
    inter_idx = X_test.columns.get_loc(interact_var)

    x = X_test[main_var].to_numpy()
    y = shap_interaction_values[:, main_idx, inter_idx]
    cat_raw = X_test[interact_var].to_numpy()
    cat_plot, uniq_vals, labels, colors = _prepare_plot_categories(interact_var, cat_raw)
    for val, label, color in zip(uniq_vals, labels, colors):
        mask = cat_plot == val
        ax.scatter(
            x[mask],
            y[mask],
            s=POINT_SIZE,
            c=color,
            alpha=POINT_ALPHA,
            edgecolors="none",
            label=label,
        )

    ax.axhline(0, color="#9a9a9a", linestyle=(0, (4, 3)), linewidth=1.1)
    ax.set_facecolor("white")
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_color("#8f8f8f")
        spine.set_linewidth(1.0)

    xlabel = main_var if panel_label is None else f"{main_var}\n({panel_label})"
    ax.set_xlabel(xlabel, fontsize=11)
    ax.set_ylabel("SHAP interaction value", fontsize=11)
    ax.legend(
        loc="upper right",
        frameon=True,
        framealpha=0.9,
        facecolor="white",
        edgecolor="#cfcfcf",
        fontsize=9,
    )

def plot_single_interaction(main_var, interact_var, name):
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    plot_grouped_interaction(ax, main_var, interact_var)
    plt.tight_layout()
    save_current_figure(name)
    plt.close(fig)

# %% [cell 3]
print("\nGenerating TI/OI/EI with FirmSize interaction plots...")
for var in MAIN_VARS:
    plot_single_interaction(
        main_var=var,
        interact_var="FirmSize",
        name=f"{var}_FirmSize",
    )

# %% [cell 4]
print("\nGenerating TI/OI/EI with INDCD interaction plots...")
for var in MAIN_VARS:
    plot_single_interaction(
        main_var=var,
        interact_var=INDCD_VAR,
        name=f"{var}_{INDCD_VAR}",
    )

# %% [cell 5]
print("\nGenerating TI/OI/EI with SOE interaction plots...")
for var in MAIN_VARS:
    plot_single_interaction(
        main_var=var,
        interact_var="SOE",
        name=f"{var}_SOE",
    )

print("\nAll single interaction plots are generated.")

# %% [cell 6]
# 3 rows (FirmSize/SOE/INDCD) x 3 cols (TI/OI/EI)
interact_vars = ["FirmSize", "SOE", INDCD_VAR]

subplot_labels = list("abcdefghi")

fig = plt.figure(figsize=(15, 12))

for idx in range(9):
    row = idx // 3
    col = idx % 3
    interact_var = interact_vars[row]
    main_var = MAIN_VARS[col]

    ax = fig.add_subplot(3, 3, idx + 1)
    plot_grouped_interaction(ax, main_var, interact_var, panel_label=subplot_labels[idx])

plt.tight_layout(h_pad=3.0, w_pad=2.5)
plt.savefig(PNG_DIR / f"combined_FirmSize_SOE_{INDCD_VAR}.png", format="png", dpi=220)
plt.savefig(SVG_DIR / f"combined_FirmSize_SOE_{INDCD_VAR}.svg", format="svg", dpi=220)
plt.close(fig)
print("Combined figure is saved!")
