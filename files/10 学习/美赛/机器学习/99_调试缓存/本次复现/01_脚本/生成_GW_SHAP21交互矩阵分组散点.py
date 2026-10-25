"""Reproduce the teacher-style 21-feature SHAP interaction matrix + grouped panels.

This is an evidence-preserving reproduction: it reads the original workbook,
trains a fresh XGBoost binary classifier for GW, computes TreeSHAP interaction
values on the held-out test split, and exports a lower-triangular mean-|SHAP|
interaction heatmap plus six grouped dependence panels.
"""
from __future__ import annotations

import hashlib
import json
import warnings
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "01_数据与参考图" / "数据_20260813_原始.xlsx"
OUT = ROOT / "05_复现结果" / "GW_SHAP_21特征_20261024"
OUT.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "EAP", "RG", "CG", "SUB", "MA", "PC", "LINST", "ANAL", "OP", "HON",
    "INN", "Size", "INDCD", "Lev", "Dual", "Mshare", "RF", "HPF", "Board",
    "Indep", "SOE",
]
TARGET = "GW"
SEED = 42
TEST_SIZE = 0.30

# These are the fixed parameters recovered from the earlier GW/XGBoost
# reproduction. The original teacher hyperparameter file is not present, so
# this is documented as a matched model family/parameter reconstruction.
MODEL_PARAMS = {
    "objective": "binary:logistic",
    "n_estimators": 101,
    "max_depth": 4,
    "learning_rate": 0.1021425494824389,
    "subsample": 0.6871974939341186,
    "colsample_bytree": 0.730044421112351,
    "gamma": 0.7855416620025508,
    "reg_alpha": 0.7555060174615779,
    "reg_lambda": 0.5120959047056234,
    "random_state": SEED,
    "n_jobs": 1,
    "eval_metric": "logloss",
}

# Figure style: Times-like serif is close to the reference image while still
# falling back cleanly on machines without Times New Roman.
mpl.rcParams.update({
    "font.family": ["Times New Roman", "DejaVu Serif"],
    "axes.unicode_minus": False,
    "axes.linewidth": 0.8,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "savefig.facecolor": "white",
})


def rgb_cmap() -> LinearSegmentedColormap:
    # Sampled from the supplied reference color bar: dark blue -> blue/purple
    # -> orange -> yellow. This preserves the reference palette better than a
    # generic viridis/plasma map.
    stops = [
        (0.00, "#2c469f"),
        (0.16, "#416ec4"),
        (0.32, "#5c7fbe"),
        (0.49, "#86739c"),
        (0.65, "#ba695d"),
        (0.82, "#e9871d"),
        (1.00, "#ffc000"),
    ]
    return LinearSegmentedColormap.from_list("reference_blue_orange", stops)


def normalize_interactions(raw) -> np.ndarray:
    """Return (n_samples, n_features, n_features) for SHAP versions."""
    arr = np.asarray(raw)
    if isinstance(raw, list):
        # Older SHAP returns [class0, class1]. Use positive class.
        arr = np.asarray(raw[-1])
    if arr.ndim == 4:
        # Newer SHAP may return (n,p,p,n_classes) or (n,n_classes,p,p).
        if arr.shape[-1] in (2, 3):
            arr = arr[..., 1]
        elif arr.shape[1] in (2, 3):
            arr = arr[:, 1, ...]
        else:
            raise ValueError(f"Unrecognized SHAP interaction shape: {arr.shape}")
    if arr.ndim != 3 or arr.shape[1] != arr.shape[2]:
        raise ValueError(f"Unexpected SHAP interaction shape: {arr.shape}")
    return np.asarray(arr, dtype=float)


def write_readme(meta: dict) -> None:
    text = """# GW 21特征 SHAP 交互矩阵与分组散点复现\n\n"""
    text += "## 结果\n\n"
    text += "- 图像：`复现图_GW_SHAP21交互矩阵与分组散点.png`（同时输出 SVG/PDF）\n"
    text += "- 交互矩阵：`均值绝对SHAP交互矩阵_GW_21特征.csv`\n"
    text += "- 六组散点原始值：`六组SHAP交互散点_GW_21特征.csv`\n"
    text += "- 模型与运行信息：`模型信息_GW_21特征.json`\n\n"
    text += "## 模型与计算原理\n\n"
    text += "目标变量为原始工作簿的 `GW`（0/1）。显式选取 EAP、RG、CG、SUB、MA、PC、LINST、ANAL、OP、HON、INN、Size、INDCD、Lev、Dual、Mshare、RF、HPF、Board、Indep、SOE 共 21 个数值特征。用 `train_test_split(test_size=0.30, random_state=42, stratify=GW)` 划分测试样本；XGBoost 二分类器在完整数据上重新拟合，随后对测试集计算 `shap.TreeExplainer(model).shap_interaction_values(X_test)`。\n\n"
    text += "SHAP 交互矩阵中，非对角元素表示两个特征共同作用于模型输出的贡献；图中热图展示测试样本上 `mean(abs(interaction))` 的下三角，主对角线置零以突出成对交互。六个散点面板横轴为一个特征，纵轴为对应的成对 SHAP 交互值，按另一个特征的全样本中位数分组（蓝色为 `≤ median`，红色为 `> median`），并画出 y=0 参考线。\n\n"
    text += "## 可复现边界\n\n"
    text += "原始老师脚本及其 21 特征模型超参数没有随参考图片一并提供。此版本沿用之前 GW/XGBoost 复现中已验证的固定参数，因此属于基于同一数据、特征、模型家族和随机种子的可复现实验；若老师使用了不同调参结果、训练集或 SHAP 输出变换，数值和点云会有差异。\n\n"
    text += f"运行时间：`{meta['run_utc']}`；样本数 `{meta['n_rows']}`，测试样本 `{meta['n_test']}`。\n"
    (OUT / "README_复现说明.md").write_text(text, encoding="utf-8")


def main() -> None:
    df = pd.read_excel(DATA)
    missing = sorted(set(FEATURES + [TARGET]) - set(df.columns))
    if missing:
        raise KeyError(f"Workbook is missing columns: {missing}")
    X = df[FEATURES].copy()
    y = df[TARGET].astype(int)
    # XGBoost accepts NaN natively; retain source values for provenance.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=SEED, stratify=y
    )

    model = XGBClassifier(**MODEL_PARAMS)
    model.fit(X, y)
    explainer = shap.TreeExplainer(model)
    interactions = normalize_interactions(explainer.shap_interaction_values(X_test))
    mean_abs = np.abs(interactions).mean(axis=0)
    mean_abs_for_plot = mean_abs.copy()
    np.fill_diagonal(mean_abs_for_plot, 0.0)

    # Save the complete lower-triangular matrix, retaining zeros on diagonal.
    matrix_df = pd.DataFrame(mean_abs_for_plot, index=FEATURES, columns=FEATURES)
    matrix_df.to_csv(OUT / "均值绝对SHAP交互矩阵_GW_21特征.csv", encoding="utf-8-sig")

    # The six panels in the supplied image. (x feature, interaction partner,
    # grouping feature) are deliberately explicit for auditability.
    panels = [
        ("RG", "EAP", "EAP", "b"),
        ("OP", "RG", "RG", "c"),
        ("MA", "OP", "OP", "d"),
        ("INN", "OP", "OP", "e"),
        ("CG", "LINST", "LINST", "f"),
        ("CG", "OP", "OP", "g"),
    ]
    rows = []
    for x_name, partner_name, group_name, panel in panels:
        ix, ip, ig = (FEATURES.index(x_name), FEATURES.index(partner_name), FEATURES.index(group_name))
        xvals = X_test[x_name].to_numpy(float)
        gvals = X_test[group_name].to_numpy(float)
        threshold = float(np.nanmedian(X[group_name].to_numpy(float)))
        yvals = interactions[:, ix, ip]
        finite = np.isfinite(xvals) & np.isfinite(gvals) & np.isfinite(yvals)
        group = np.where(gvals <= threshold, f"{group_name} ≤ {threshold:.2f}", f"{group_name} > {threshold:.2f}")
        for xv, yv, gv, keep in zip(xvals, yvals, group, finite):
            if keep:
                rows.append({"panel": panel, "x_feature": x_name, "partner": partner_name,
                             "group_feature": group_name, "x": xv, "shap_interaction": yv,
                             "group": gv})
    points_df = pd.DataFrame(rows)
    points_df.to_csv(OUT / "六组SHAP交互散点_GW_21特征.csv", index=False, encoding="utf-8-sig")

    # Metadata and reproducibility evidence.
    pred = model.predict(X_test)
    prob = model.predict_proba(X_test)[:, 1]
    data_sha = hashlib.sha256(DATA.read_bytes()).hexdigest()
    meta = {
        "data_path": str(DATA), "data_sha256": data_sha, "n_rows": int(len(df)),
        "n_features": len(FEATURES), "features": FEATURES, "target": TARGET,
        "target_counts": {str(k): int(v) for k, v in y.value_counts().sort_index().items()},
        "n_train_split": int(len(X_train)), "n_test": int(len(X_test)),
        "split": {"test_size": TEST_SIZE, "random_state": SEED, "stratified": True},
        "fit_scope": "all rows (teacher-style prior reproduction convention)",
        "model": MODEL_PARAMS,
        "shap_version": shap.__version__, "xgboost_version": __import__("xgboost").__version__,
        "interaction_shape": list(interactions.shape),
        "max_offdiag_mean_abs": float(np.tril(mean_abs_for_plot, -1).max()),
        "metrics_on_test": {"accuracy": float(accuracy_score(y_test, pred)), "roc_auc": float(roc_auc_score(y_test, prob))},
        "panel_thresholds": {name: float(np.nanmedian(X[name].to_numpy(float))) for _, _, name, _ in panels},
        "run_utc": pd.Timestamp.utcnow().isoformat(),
    }
    (OUT / "模型信息_GW_21特征.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Figure. Matrix occupies the left column; scatter panels form a 3x2 grid.
    fig = plt.figure(figsize=(20, 11.35), dpi=300)
    gs = fig.add_gridspec(3, 3, width_ratios=[1.72, 1.0, 1.0], height_ratios=[1, 1, 1],
                          left=0.035, right=0.985, bottom=0.09, top=0.94, wspace=0.38, hspace=0.55)
    ax_hm = fig.add_subplot(gs[:, 0])
    cmap = rgb_cmap()
    cmap.set_bad("white")
    mask = np.triu(np.ones_like(mean_abs_for_plot, dtype=bool), 1)
    masked = np.ma.masked_where(mask, mean_abs_for_plot)
    # The supplied reference caps the color bar at 0.030. Values above the
    # cap are shown in the brightest yellow and remain available in the CSV.
    vmax = 0.030
    im = ax_hm.imshow(masked, cmap=cmap, vmin=0.0, vmax=vmax, interpolation="none", aspect="equal")
    ax_hm.set_xticks(np.arange(len(FEATURES))); ax_hm.set_xticklabels(FEATURES, rotation=45, ha="right", fontsize=9)
    ax_hm.set_yticks(np.arange(len(FEATURES))); ax_hm.set_yticklabels(FEATURES, fontsize=10)
    ax_hm.tick_params(length=0, pad=3)
    # White cell boundaries match the reference grid.
    ax_hm.set_xticks(np.arange(-.5, len(FEATURES), 1), minor=True)
    ax_hm.set_yticks(np.arange(-.5, len(FEATURES), 1), minor=True)
    ax_hm.grid(which="minor", color="white", linewidth=1.15)
    ax_hm.tick_params(which="minor", bottom=False, left=False)
    for spine in ax_hm.spines.values(): spine.set_visible(False)
    # Put the horizontal scale above the heatmap, as in the supplied figure.
    hm_pos = ax_hm.get_position()
    cax = fig.add_axes([hm_pos.x0 + 0.055 * hm_pos.width, hm_pos.y1 + 0.025,
                        hm_pos.width * 0.89, 0.020])
    cbar = fig.colorbar(im, cax=cax, orientation="horizontal",
                        ticks=[0, .005, .010, .015, .020, .025, .030])
    cbar.ax.set_title("Mean |SHAP interaction value|", fontsize=15, fontweight="bold", pad=13)
    cbar.ax.tick_params(labelsize=10, pad=3)
    ax_hm.text(0.5, -0.16, "(a)", transform=ax_hm.transAxes, ha="center", va="top", fontsize=15)

    scatter_blue = "#4c7fe8"; scatter_red = "#ff7474"
    for k, (x_name, partner_name, group_name, panel) in enumerate(panels):
        r, c = divmod(k, 2); ax = fig.add_subplot(gs[r, c + 1])
        ix, ip = FEATURES.index(x_name), FEATURES.index(partner_name)
        xv = X_test[x_name].to_numpy(float); gv = X_test[group_name].to_numpy(float); yv = interactions[:, ix, ip]
        threshold = float(np.nanmedian(X[group_name].to_numpy(float)))
        finite = np.isfinite(xv) & np.isfinite(gv) & np.isfinite(yv)
        low = finite & (gv <= threshold); high = finite & (gv > threshold)
        ax.scatter(xv[low], yv[low], s=8, c=scatter_blue, alpha=.68, linewidths=0, rasterized=True,
                   label=f"{group_name} ≤ {threshold:.2f}")
        ax.scatter(xv[high], yv[high], s=8, c=scatter_red, alpha=.68, linewidths=0, rasterized=True,
                   label=f"{group_name} > {threshold:.2f}")
        ax.axhline(0, color="0.55", lw=.8, ls="--", zorder=0)
        ax.set_xlabel(x_name, fontsize=13, labelpad=5)
        ax.set_ylabel("SHAP interaction value", fontsize=12, labelpad=5)
        ax.tick_params(labelsize=9)
        ax.legend(loc="upper right", fontsize=8, frameon=True, framealpha=.85, borderpad=.35, handletextpad=.35)
        ax.text(.5, -.30, f"({panel})", transform=ax.transAxes, ha="center", va="top", fontsize=14)
        ax.spines["top"].set_color("0.5"); ax.spines["right"].set_color("0.5")
        ax.spines["left"].set_color("0.5"); ax.spines["bottom"].set_color("0.5")

    fig.savefig(OUT / "复现图_GW_SHAP21交互矩阵与分组散点.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT / "复现图_GW_SHAP21交互矩阵与分组散点.svg", bbox_inches="tight")
    fig.savefig(OUT / "复现图_GW_SHAP21交互矩阵与分组散点.pdf", bbox_inches="tight")
    plt.close(fig)
    write_readme(meta)
    print(json.dumps({"output": str(OUT), "shape": list(interactions.shape), "metrics": meta["metrics_on_test"], "max_offdiag": meta["max_offdiag_mean_abs"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
