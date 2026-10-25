from pathlib import Path
import json
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
import shap

warnings.filterwarnings('ignore')
ROOT = Path('/Users/liucg/我的文件/10 学习/美赛/机器学习')
DATA = ROOT / '01_数据与参考图' / '数据_20260813_原始.xlsx'
OUT = ROOT / '99_调试缓存' / '本次复现' / '03_中间输出' / 'GW_SHAP六特征'
OUT.mkdir(parents=True, exist_ok=True)

# The teacher notebook uses these seven columns from the same data source.
FEATURES = ['RIE', 'NIE', 'CIE', 'SOE', 'RF', 'HPF']
TARGET = 'GW'
REQUIRED = FEATURES + [TARGET]
df = pd.read_excel(DATA, usecols=REQUIRED)
df = df.dropna(subset=REQUIRED).reset_index(drop=True)
X = df[FEATURES].astype(float)
y = df[TARGET].astype(int)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.3, random_state=42, stratify=y
)

# Fixed best parameters recorded by the teacher notebook's 30-run search.
params = {
    'colsample_bytree': 0.730044421112351,
    'gamma': 0.7855416620025508,
    'learning_rate': 0.1021425494824389,
    'max_depth': 4,
    'n_estimators': 101,
    'reg_alpha': 0.7555060174615779,
    'reg_lambda': 0.5120959047056234,
    'subsample': 0.6871974939341186,
}
model = XGBClassifier(
    random_state=42,
    n_jobs=1,
    eval_metric='logloss',
    objective='binary:logistic',
    **params,
)
# Match the teacher notebook: refit the selected model on all rows, then plot the held-out split.
model.fit(X, y)
explainer = shap.TreeExplainer(model)
interaction = np.asarray(explainer.shap_interaction_values(X_test))
if interaction.ndim == 4:
    interaction = interaction[:, :, :, 1]
if interaction.ndim != 3:
    raise RuntimeError(f'Unexpected SHAP interaction shape: {interaction.shape}')

# Save a flat, auditable point table for the workbook.
rows = []
for main in ['RIE', 'NIE', 'CIE']:
    mi = FEATURES.index(main)
    for group in ['RF', 'SOE', 'HPF']:
        gi = FEATURES.index(group)
        tmp = pd.DataFrame({
            'row_index': X_test.index.to_numpy(),
            'main_variable': main,
            'group_variable': group,
            'x_value': X_test[main].to_numpy(),
            'group_value': X_test[group].to_numpy(),
            'shap_interaction_value': interaction[:, mi, gi],
            'target_GW': y_test.to_numpy(),
        })
        rows.append(tmp)
points = pd.concat(rows, ignore_index=True)
points.to_csv(OUT / 'shap_points.csv', index=False, encoding='utf-8-sig')

# Plot in the same 3 x 3 layout as the teacher's reference.
plt.rcParams['font.family'] = ['Times New Roman', 'DejaVu Serif']
plt.rcParams['axes.unicode_minus'] = False
fig, axes = plt.subplots(3, 3, figsize=(15.0, 11.5), constrained_layout=False)
main_vars = ['RIE', 'NIE', 'CIE']
groups = [
    ('RF', {0: 'East', 1: 'West', 2: 'Central'}, ['#4F7FF0', '#FF6B6B', '#B54ED1']),
    ('SOE', {0: 'Non-SOE', 1: 'SOE'}, ['#4F7FF0', '#FF6B6B']),
    ('HPF', {0: 'Non-HPF', 1: 'HPF'}, ['#4F7FF0', '#FF6B6B']),
]
for r, (group, labels, colors) in enumerate(groups):
    gi = FEATURES.index(group)
    for c, main in enumerate(main_vars):
        ax = axes[r, c]
        mi = FEATURES.index(main)
        x = X_test[main].to_numpy()
        vals = X_test[group].to_numpy()
        yv = interaction[:, mi, gi]
        for val, label, color in zip(sorted(labels), labels.values(), colors):
            mask = vals == val
            ax.scatter(x[mask], yv[mask], s=18, c=color, alpha=0.78, edgecolors='none', label=label)
        ax.axhline(0, color='#9a9a9a', linestyle=(0, (4, 3)), linewidth=1.0)
        ax.set_xlabel(main, fontsize=12)
        ax.set_ylabel('SHAP interaction value', fontsize=11)
        ax.legend(loc='upper right', frameon=True, framealpha=0.9, fontsize=9)
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_color('#8f8f8f')
            spine.set_linewidth(1.0)
        ax.tick_params(labelsize=9)
        ax.text(0.5, -0.26, f'({chr(97 + r*3 + c)})', transform=ax.transAxes,
                ha='center', va='top', fontsize=11)
fig.subplots_adjust(left=0.07, right=0.98, bottom=0.08, top=0.98, wspace=0.32, hspace=0.55)
fig.savefig(OUT / 'shap_reproduction.png', dpi=300, bbox_inches='tight')
fig.savefig(OUT / 'shap_reproduction.svg', dpi=300, bbox_inches='tight')

info = {
    'data_file': str(DATA),
    'rows_used': int(len(df)),
    'train_rows': int(len(X_train)),
    'test_rows': int(len(X_test)),
    'features': FEATURES,
    'target': TARGET,
    'model': 'XGBClassifier',
    'model_fit': 'selected model refit on all rows; SHAP plotted on random_state=42 test split',
    'params': params,
    'shap_interaction_shape': list(interaction.shape),
    'class_counts': {str(k): int(v) for k, v in y.value_counts().sort_index().items()},
}
(OUT / 'model_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(info, ensure_ascii=False))
print('png', OUT / 'shap_reproduction.png')
print('csv', OUT / 'shap_points.csv')
