"""Generate a reproducible, structural reconstruction of the teacher's ring SHAP plot.

The reference image does not have its original training script in the workspace.  This
script therefore records every modelling choice in ``模型信息.json`` and keeps the
result in a new folder.  It uses the same data file and XGBoost family as the existing
GW/SHAP workflow, then renders four concentric layers:

* category band: RIE / NIE / CIE / CC;
* purple mean absolute SHAP (relative importance) band;
* white average-rank band;
* the outer SHAP-value point band, coloured by the raw feature value.

The model is a real fitted XGBClassifier; the figure is not drawn from synthetic
points.  Exact pixel equality with the teacher's plot cannot be claimed without the
teacher's original split, search result, and plotting script.
"""

from __future__ import annotations

import json
import warnings
from collections import OrderedDict
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import cm, colors, patches
import numpy as np
import pandas as pd
import shap
from scipy.stats import randint, uniform
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from xgboost import XGBClassifier

warnings.filterwarnings("ignore")

ROOT = Path("/Users/liucg/我的文件/10 学习/美赛/机器学习")
DATA = ROOT / "01_数据与参考图" / "数据_20260813_原始.xlsx"
OUT = ROOT / "05_复现结果" / "GW_SHAP_环形_20261024"
OUT.mkdir(parents=True, exist_ok=True)

# ``MODEL_FEATURES`` follows the workbook's physical column order.  We keep that
# order during fitting because XGBoost's column subsampling is order-sensitive.  The
# separate ``FEATURES`` list is the label order around the reference ring.
MODEL_FEATURES = [
    "EAP", "RG", "CG", "SUB", "MA", "PC", "LINST", "ANAL", "OP", "HON",
    "INN", "Size", "INDCD", "Lev", "Dual", "Mshare", "RF", "HPF", "Board",
    "Indep", "SOE",
]
# The teacher figure orders the second block as LINST/PC/ANAL/MA and starts the CC
# block at Size.  These visible sector boundaries are reproduced explicitly below.
FEATURES = [
    "EAP", "RG", "CG", "SUB", "LINST", "PC", "ANAL", "MA", "OP", "INN",
    "HON", "Lev", "Size", "INDCD", "HPF", "Mshare", "RF", "Dual", "SOE",
    "Board", "Indep",
]
TARGET = "GW"
GROUPS = OrderedDict([
    ("RIE", ["EAP", "RG", "CG", "SUB"]),
    ("NIE", ["LINST", "PC", "ANAL", "MA"]),
    ("CIE", ["OP", "INN", "HON", "Lev"]),
    ("CC", ["Size", "INDCD", "HPF", "Mshare", "RF", "Dual", "SOE", "Board", "Indep"]),
])
GROUP_COLORS = {"RIE": "#2B5790", "NIE": "#397FB5", "CIE": "#58A8C7", "CC": "#F15A24"}


def fit_model(X: pd.DataFrame, y: pd.Series):
    """Fit the same model family used in the existing GW/SHAP notebooks.

    The historical notebooks perform a 30-draw random search on the training split;
    the scoring rule was negative MSE even though GW is binary.  We preserve that
    choice here so the search is auditable and comparable to those files.
    """
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.30, random_state=42, stratify=y
    )
    base = XGBClassifier(
        random_state=42,
        n_jobs=1,
        eval_metric="logloss",
        objective="binary:logistic",
    )
    param_dist = {
        "n_estimators": randint(50, 200),
        "max_depth": randint(3, 8),
        "learning_rate": uniform(0.01, 0.2),
        "subsample": uniform(0.6, 0.4),
        "colsample_bytree": uniform(0.6, 0.4),
        "gamma": uniform(0, 1),
        "reg_alpha": uniform(0, 1),
        "reg_lambda": uniform(0, 1),
    }
    search = RandomizedSearchCV(
        base,
        param_distributions=param_dist,
        n_iter=30,
        scoring="neg_mean_squared_error",
        cv=3,
        random_state=42,
        n_jobs=1,
        refit=True,
    )
    search.fit(X_train, y_train)
    return search, X_train, X_test, y_train, y_test


def minmax_series(series: pd.Series) -> np.ndarray:
    arr = pd.to_numeric(series, errors="coerce").to_numpy(float)
    lo, hi = np.nanpercentile(arr, [1, 99])
    if not np.isfinite(lo) or hi <= lo:
        lo, hi = np.nanmin(arr), np.nanmax(arr)
    if hi <= lo:
        return np.full(arr.shape, 0.5)
    return np.clip((arr - lo) / (hi - lo), 0, 1)


def build_plot(X_test: pd.DataFrame, shap_values: np.ndarray, importance: pd.DataFrame):
    """Render the four-layer polar figure and return the Matplotlib figure."""
    mpl.rcParams.update({
        "font.family": ["Times New Roman", "DejaVu Serif"],
        "axes.unicode_minus": False,
    })
    n = len(FEATURES)
    dtheta = 2 * np.pi / n
    # Start at the top and move clockwise, as in the reference image.
    theta = np.arange(n) * dtheta
    ax_left = 0.205
    fig = plt.figure(figsize=(16, 15), facecolor="white")
    ax = fig.add_axes([ax_left, 0.05, 0.76, 0.90], projection="polar")
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_ylim(0, 3.15)
    ax.set_axis_off()

    inner, cat_outer = 0.62, 1.62
    imp_outer, rank_outer, point_outer = 2.02, 2.28, 2.92
    cat_width = dtheta * 0.992
    # Category layer and importance layer.
    purple = mpl.colormaps["Purples"]
    imp_norm = colors.Normalize(vmin=0.0, vmax=1.0)
    rel = importance["relative_importance"].to_numpy(float)
    for i, (feat, th) in enumerate(zip(FEATURES, theta)):
        group = importance.loc[importance["feature"] == feat, "category"].iloc[0]
        ax.bar(th, cat_outer - inner, width=cat_width, bottom=inner,
               color=GROUP_COLORS[group], edgecolor="#4a4a4a", linewidth=0.45,
               align="center", zorder=1)
        ax.bar(th, imp_outer - cat_outer, width=cat_width, bottom=cat_outer,
               color=purple(0.20 + 0.78 * float(rel[i])), edgecolor="#444444",
               linewidth=0.55, align="center", zorder=1)
        ax.bar(th, rank_outer - imp_outer, width=cat_width, bottom=imp_outer,
               color="#ffffff", edgecolor="#444444", linewidth=0.55,
               align="center", zorder=1)
        rank = int(importance.loc[importance.feature == feat, "average_rank"].iloc[0])
        ax.text(th, (imp_outer + rank_outer) / 2, str(rank), ha="center", va="center",
                fontsize=9, rotation=-(np.degrees(th)), color="#161616", zorder=3)

    # Outer SHAP point layer.  Values are mapped to a radial y-axis centred at zero;
    # each sector has a small angular jitter to avoid a solid vertical stripe.
    rng = np.random.default_rng(42)
    half = (point_outer - rank_outer) / 2
    rmid = rank_outer + half
    for i, feat in enumerate(FEATURES):
        vals = np.asarray(shap_values[:, i], float)
        qlo, qhi = np.nanpercentile(vals, [1, 99])
        scale = max(abs(qlo), abs(qhi), 1e-12)
        rv = rmid + np.clip(vals, -scale, scale) / scale * (half * 0.93)
        th0 = theta[i]
        th = th0 + rng.uniform(-dtheta * 0.43, dtheta * 0.43, len(vals))
        cvals = minmax_series(X_test[feat])
        ax.scatter(th, rv, c=cvals, cmap="RdYlBu_r", vmin=0, vmax=1,
                   s=2.3, alpha=0.56, linewidths=0, rasterized=True, zorder=4)
        # One local y-scale at the first sector reproduces the SHAP -1/0/1 cue.
        if i == 0:
            for yv, lab in [(-1, "-1"), (0, "0"), (1, "1")]:
                rr = rmid + np.clip(yv / scale, -1, 1) * (half * 0.93)
                ax.plot([th0 - dtheta * 0.45, th0 - dtheta * 0.38], [rr, rr],
                        color="#333333", lw=0.7, zorder=5)
                ax.text(th0 - dtheta * 0.47, rr, lab, ha="right", va="center",
                        fontsize=8, color="#222222", zorder=5)
            ax.text(th0 - dtheta * 0.60, rmid, "SHAP value", ha="right", va="center",
                    rotation=90, fontsize=9, fontweight="bold", color="#222222")

    # Outer circular guides and sector separators.
    for rr in [rank_outer, point_outer]:
        ax.plot(np.linspace(0, 2*np.pi, 720), np.full(720, rr), color="#3d3d3d",
                lw=0.75, zorder=5)
    for th in theta:
        ax.plot([th - dtheta * 0.5, th - dtheta * 0.5], [inner, point_outer],
                color="#3e3e3e", lw=0.6, zorder=5)

    # Feature labels around the outside.
    label_r = point_outer + 0.12
    for i, (feat, th) in enumerate(zip(FEATURES, theta)):
        deg = np.degrees(th)
        rotation = -deg
        ha = "left"
        if 90 < (deg % 360) < 270:
            rotation += 180
            ha = "right"
        ax.text(th, label_r, feat, ha=ha, va="center", rotation=rotation,
                rotation_mode="anchor", fontsize=9.2, color="#202020")

    # Left legend: two continuous scales, rank band, and category colours.
    lax = fig.add_axes([0.012, 0.08, 0.18, 0.84]); lax.axis("off")
    fsm = cm.ScalarMappable(norm=colors.Normalize(0, 1), cmap="RdYlBu_r")
    c1 = fig.add_axes([0.055, 0.61, 0.025, 0.27])
    cb1 = fig.colorbar(fsm, cax=c1); cb1.set_ticks([0, 1]); cb1.set_ticklabels(["Low", "High"])
    c1.set_ylabel("Feature value", rotation=90, labelpad=16, fontsize=10)
    c1.yaxis.set_label_position("left")
    c2 = fig.add_axes([0.125, 0.61, 0.025, 0.27])
    cb2 = fig.colorbar(cm.ScalarMappable(norm=colors.Normalize(0, 1), cmap="Purples"), cax=c2)
    cb2.set_ticks([0, 1]); cb2.set_ticklabels(["Low", "High"])
    c2.set_ylabel("Average relative importance", rotation=90, labelpad=16, fontsize=10)
    c2.yaxis.set_label_position("left")
    # Average ranking band (white with grey border).
    lax.add_patch(patches.Rectangle((0.54, 0.61), 0.18, 0.27, transform=lax.transAxes,
                                    facecolor="white", edgecolor="#888888", linewidth=1.0))
    lax.text(0.63, 0.49, "Average ranking", rotation=90, ha="center", va="center",
             fontsize=10, transform=lax.transAxes)
    lax.text(0.10, 0.92, "Factors", rotation=90, ha="center", va="center",
             fontsize=10, transform=lax.transAxes)
    y0, dy = 0.65, 0.095
    for j, (group, color) in enumerate(GROUP_COLORS.items()):
        yy = y0 - j * dy
        lax.add_patch(patches.Rectangle((0.84, yy), 0.14, 0.065, transform=lax.transAxes,
                                        facecolor=color, edgecolor="#777777", linewidth=0.6))
        lax.text(0.91, yy + 0.032, group, ha="center", va="center", color="white",
                 fontsize=9, fontweight="bold", transform=lax.transAxes)
    lax.text(0.995, y0 - 1.5*dy, "Category", rotation=90, ha="center", va="center",
             fontsize=10, transform=lax.transAxes)
    return fig


def main() -> None:
    raw = pd.read_excel(DATA, usecols=MODEL_FEATURES + [TARGET])
    missing_rows = int(raw.isna().any(axis=1).sum())
    df = raw.dropna().reset_index(drop=True)
    X = df[MODEL_FEATURES].astype(float)
    y = df[TARGET].astype(int)
    search, X_train, X_test, y_train, y_test = fit_model(X, y)
    model = search.best_estimator_
    shap_values = np.asarray(shap.TreeExplainer(model).shap_values(X_test), dtype=float)
    if shap_values.ndim == 3:
        shap_values = shap_values[:, :, 1]
    if isinstance(shap_values, list):
        shap_values = np.asarray(shap_values[1], dtype=float)
    if shap_values.shape != (len(X_test), len(MODEL_FEATURES)):
        raise RuntimeError(f"unexpected SHAP shape: {shap_values.shape}")
    # Reorder SHAP columns and test features only for display/export; model fitting
    # above remains in the workbook order.
    display_idx = [MODEL_FEATURES.index(f) for f in FEATURES]
    shap_values = shap_values[:, display_idx]
    X_test = X_test[FEATURES]

    category_for = {f: g for g, fs in GROUPS.items() for f in fs}
    mean_abs = np.mean(np.abs(shap_values), axis=0)
    imp = pd.DataFrame({"feature": FEATURES, "mean_abs_shap": mean_abs})
    imp["relative_importance"] = imp.mean_abs_shap / max(imp.mean_abs_shap.max(), 1e-12)
    imp["average_rank"] = imp.mean_abs_shap.rank(method="min", ascending=False).astype(int)
    imp["category"] = imp.feature.map(category_for)
    imp = imp[["feature", "category", "mean_abs_shap", "relative_importance", "average_rank"]]
    imp.to_csv(OUT / "特征重要性_环形SHAP.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(shap_values, columns=FEATURES).to_csv(OUT / "SHAP值_测试集_21特征.csv", index=False, encoding="utf-8-sig")

    fig = build_plot(X_test, shap_values, imp)
    fig.savefig(OUT / "复现图_环形SHAP_21特征.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT / "复现图_环形SHAP_21特征.svg", dpi=300, bbox_inches="tight")
    plt.close(fig)

    model.save_model(OUT / "模型_XGBClassifier_GW.json")
    info = {
        "data_file": str(DATA), "rows_in_source": int(len(raw)), "missing_rows_dropped": missing_rows,
        "rows_used": int(len(df)), "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)), "features": FEATURES, "target": TARGET,
        "model_feature_order": MODEL_FEATURES,
        "model": "XGBClassifier", "model_fit": "RandomizedSearchCV on train split; SHAP on held-out test split",
        "search_scoring": "neg_mean_squared_error", "search_n_iter": 30, "cv": 3,
        "random_state": 42, "best_params": search.best_params_,
        "best_cv_score": float(search.best_score_),
        "class_counts": {str(k): int(v) for k, v in y.value_counts().sort_index().items()},
        "groups": GROUPS,
        "assumptions": [
            "The original ring-figure training script was not found in the workspace.",
            "The reference ring places Lev as the fourth CIE sector and starts CC at Size; this visible sector boundary is reproduced.",
            "This is a structural reconstruction; exact teacher-model pixel identity is not claimed.",
        ],
        "source_evidence": [
            "03_模型实验/NPQ_多模型/02_笔记本/SHAP_特征重要性工作流.ipynb (XGBoost + GW + EAP/RG/CG/SUB workflow)",
            "01_数据与参考图/参考图_03_环形SHAP.png (feature label order and category boundaries)",
        ],
    }
    (OUT / "模型信息.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))
    print("figure", OUT / "复现图_环形SHAP_21特征.png")


if __name__ == "__main__":
    main()
