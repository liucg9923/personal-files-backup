from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import randint, uniform
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from xgboost import XGBClassifier

try:
    import shap
except ImportError as exc:
    raise ImportError(
        "Failed to import shap. This is usually caused by NumPy/Numba version "
        "mismatch. Please try: pip install \"numpy<2.3\" \"numba>=0.60,<0.62\" "
        "shap --upgrade"
    ) from exc


# Keep style consistent with the existing figures.
mpl.rcParams['font.family'] = 'serif'
mpl.rcParams['font.serif'] = ['Times New Roman']
mpl.rcParams['mathtext.fontset'] = 'stix'

PROJECT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_DIR.parents[1]
BASE_DIR = PROJECT_DIR
DATA_PATH = PROJECT_DIR / '02_输入数据' / '输入_SHAP_TI_OI_EI.xlsx'
PNG_DIR = PROJECT_DIR / '04_图表_PNG'
SVG_DIR = PROJECT_DIR / '05_图表_SVG'
PNG_DIR.mkdir(parents=True, exist_ok=True)
SVG_DIR.mkdir(parents=True, exist_ok=True)


if not DATA_PATH.exists():
    raise FileNotFoundError(f'Cannot find data file: {DATA_PATH}')


df = pd.read_excel(DATA_PATH)
print('Data columns:', df.columns.tolist())
print('Data shape:', df.shape)

# The last column is treated as the target (same as existing script).
target_col = df.columns[-1]
feature_columns = [c for c in df.columns if c != target_col]

X = df[feature_columns].copy()
y_raw = df[target_col]

# Min-Max normalize TI/OI/EI so x-axis and color scale stay in [0, 1].
raw_col_map = {c.lower(): c for c in X.columns}
for key in ['ti', 'oi', 'ei']:
    if key in raw_col_map:
        col = raw_col_map[key]
        series = pd.to_numeric(X[col], errors='coerce')
        mn, mx = series.min(), series.max()
        if pd.isna(mn) or pd.isna(mx):
            continue
        if mx == mn:
            X[col] = 0.0
        else:
            X[col] = (series - mn) / (mx - mn)
        print(f'{col} range after Min-Max: [{X[col].min():.4f}, {X[col].max():.4f}]')

# Compatible with string or numeric labels.
y, label_classes = pd.factorize(y_raw)
y = pd.Series(y, index=df.index)
print('Label mapping:', dict(enumerate(label_classes)))
print('Class distribution:\n', y.value_counts().sort_index())
n_classes = y.nunique()

min_class_count = y.value_counts().min()
use_stratify = y if min_class_count >= 2 else None
if use_stratify is None:
    print('Warning: class count < 2 exists, stratify is disabled.')

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.3,
    random_state=42,
    stratify=use_stratify,
)

# Use randomized hyperparameter search to reduce underfitting risk.
model_kwargs = dict(random_state=42)
if n_classes <= 2:
    model_kwargs.update(eval_metric='logloss', objective='binary:logistic')
else:
    model_kwargs.update(
        eval_metric='mlogloss',
        objective='multi:softprob',
        num_class=int(n_classes),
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
    'reg_lambda': uniform(0, 1),
}

min_train_class_count = y_train.value_counts().min()
if min_train_class_count >= 2:
    cv_folds = min(5, int(min_train_class_count))
    scoring = 'roc_auc' if n_classes <= 2 else 'roc_auc_ovr'
    random_search = RandomizedSearchCV(
        estimator=model_xgb,
        param_distributions=param_dist,
        n_iter=60,
        scoring=scoring,
        cv=cv_folds,
        verbose=1,
        random_state=42,
        n_jobs=1,
    )
    random_search.fit(X_train, y_train)
    model = random_search.best_estimator_
    print(f'Best CV score ({scoring}): {random_search.best_score_:.4f}')
    print('Best parameters:', random_search.best_params_)
else:
    print(
        'Warning: training split has class count < 2. '
        'RandomizedSearchCV is skipped; falling back to direct fit.'
    )
    fallback_kwargs = dict(model_kwargs)
    fallback_kwargs.update(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
    )
    model = XGBClassifier(**fallback_kwargs)
    model.fit(X_train, y_train)

explainer = shap.TreeExplainer(model)
shap_interaction_values = explainer.shap_interaction_values(X_test)
if isinstance(shap_interaction_values, list):
    selected_class = 1 if len(shap_interaction_values) > 1 else 0
    shap_interaction_values = shap_interaction_values[selected_class]
    print(f'Class-wise interaction detected, using class index: {selected_class}')

print('SHAP interaction shape:', shap_interaction_values.shape)


# Resolve feature names robustly (supports TI/ti style differences).
column_map = {c.lower(): c for c in X_test.columns}
required = ['ti', 'oi', 'ei']
missing = [v for v in required if v not in column_map]
if missing:
    raise ValueError(f'Missing required columns for pairwise interaction: {missing}')

TI = column_map['ti']
OI = column_map['oi']
EI = column_map['ei']
pairs = [(TI, OI), (TI, EI), (OI, EI)]
subplot_labels = ['(a)', '(b)', '(c)']

fig, axes = plt.subplots(1, 3, figsize=(16, 4.2), sharey=True)
y_limits = []
panel_color_ranges = []
for idx, (main_var, interact_var) in enumerate(pairs):
    shap.dependence_plot(
        (main_var, interact_var),
        shap_interaction_values,
        X_test,
        ax=axes[idx],
        show=False,
    )
    # Keep x-axis consistent with Min-Max scaled TI/OI/EI.
    axes[idx].set_xlim(0.0, 1.0)
    # Keep default SHAP interaction y-axis look (data-driven).
    y_limits.append(axes[idx].get_ylim())
    # Improve color separation using data-driven stretch (similar to sample style).
    color_vals = pd.to_numeric(X_test[interact_var], errors='coerce').to_numpy()
    finite_vals = color_vals[np.isfinite(color_vals)]
    if finite_vals.size > 0:
        vmin, vmax = np.quantile(finite_vals, [0.05, 0.95])
        if vmax <= vmin:
            vmin, vmax = float(np.min(finite_vals)), float(np.max(finite_vals))
    else:
        vmin, vmax = 0.0, 1.0
    panel_color_ranges.append((float(vmin), float(vmax)))

    for coll in axes[idx].collections:
        if hasattr(coll, 'set_clim'):
            coll.set_clim(vmin, vmax)

    axes[idx].set_xlabel(f'{main_var}', fontsize=10)
    axes[idx].text(0.5, -0.16, subplot_labels[idx], transform=axes[idx].transAxes,
                   ha='center', va='top', fontsize=10)

# Keep y-axis ticks consistent across all three panels.
y_min = min(v[0] for v in y_limits)
y_max = max(v[1] for v in y_limits)
yticks = np.linspace(y_min, y_max, 7)
for ax in axes:
    ax.set_ylim(y_min, y_max)
    ax.set_yticks(yticks)

# Keep colorbar tick ranges aligned with each panel's stretched color range.
cbar_axes = [a for a in fig.axes if a not in axes]
for i, cax in enumerate(cbar_axes):
    if i < len(panel_color_ranges):
        vmin, vmax = panel_color_ranges[i]
        tick_positions = np.linspace(vmin, vmax, 6)
        tick_labels = [f'{v:.2f}' for v in np.linspace(0.0, 1.0, 6)]
        cax.set_ylim(vmin, vmax)
        cax.set_yticks(tick_positions)
        cax.set_yticklabels(tick_labels)

plt.tight_layout(w_pad=1.2, h_pad=0.6)
out_png = PNG_DIR / 'combined_TI_OI_EI_pairwise.png'
out_svg = SVG_DIR / 'combined_TI_OI_EI_pairwise.svg'
plt.savefig(out_png, format='png', dpi=450, bbox_inches='tight')
plt.savefig(out_svg, format='svg', dpi=450, bbox_inches='tight')
plt.close(fig)

print(f'Saved PNG: {out_png}')
print(f'Saved SVG: {out_svg}')
