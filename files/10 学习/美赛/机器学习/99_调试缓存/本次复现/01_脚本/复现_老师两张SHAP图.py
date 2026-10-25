"""Reproduce the two teacher SHAP figures from the local raw workbook.

This script deliberately keeps the model/data audit trail next to the figures.
The source workbook and the previous six-feature reproduction establish the
XGBClassifier setup; the teacher's original plotting script was not found, so
the polar geometry is a faithful reconstruction of the visible encodings rather
than a claim of pixel-identical source-code recovery.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
mpl.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.sans-serif": ["DejaVu Sans", "sans-serif"],
    "svg.fonttype": "none",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "axes.unicode_minus": False,
})
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgb
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.cm import ScalarMappable
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
import sys

sys.path.insert(0, "/Users/liucg/.codex/skills/nature-figure/scripts")
from audit_panel_alignment import require_matplotlib_panel_alignment


warnings.filterwarnings("ignore")

ROOT = Path("/Users/liucg/我的文件/10 学习/美赛/机器学习")
DATA = ROOT / "01_数据与参考图" / "数据_20260813_原始.xlsx"
OUT = ROOT / "05_复现结果" / "老师两图复现_20261024"
OUT.mkdir(parents=True, exist_ok=True)
SAVE_DPI = 600

TARGET = "GW"
# The order is the order used by the teacher's interaction matrix image.
FEATURES = [
    "EAP", "RG", "CG", "SUB", "MA", "PC", "LINST", "ANAL", "OP", "HON",
    "INN", "Size", "INDCD", "Lev", "Dual", "SOE", "Mshare", "RF", "HPF",
    "Board", "Indep",
]
# The ring image groups variables by the visible RIE/NIE/CIE/CC blocks.
RING_ORDER = [
    "EAP", "RG", "CG", "SUB", "LINST", "PC", "ANAL", "MA", "OP", "INN",
    "HON", "Lev", "Size", "INDCD", "HPF", "Mshare", "RF", "SOE", "Dual",
    "Board", "Indep",
]
CATEGORIES = {
    "RIE": ["EAP", "RG", "CG", "SUB"],
    "NIE": ["LINST", "PC", "ANAL", "MA"],
    "CIE": ["OP", "INN", "HON", "Lev"],
    "CC": ["Size", "INDCD", "HPF", "Mshare", "RF", "Dual", "SOE", "Board", "Indep"],
}
CATEGORY_COLORS = {
    "RIE": "#2b568e",
    "NIE": "#3f83b7",
    "CIE": "#5da8c9",
    "CC": "#f15a24",
}

# These are the selected parameters recorded in the earlier auditable
# reproduction. They are fixed here so that both new figures use one model.
MODEL_PARAMS = {
    "colsample_bytree": 0.730044421112351,
    "gamma": 0.7855416620025508,
    "learning_rate": 0.1021425494824389,
    "max_depth": 4,
    "n_estimators": 101,
    "reg_alpha": 0.7555060174615779,
    "reg_lambda": 0.5120959047056234,
    "subsample": 0.6871974939341186,
}


def extract_shap_matrix(values: object) -> np.ndarray:
    """Normalize SHAP's binary-class output to [samples, features]."""
    if isinstance(values, list):
        return np.asarray(values[1] if len(values) > 1 else values[0])
    arr = np.asarray(values)
    if arr.ndim == 3:
        return arr[:, :, 1] if arr.shape[2] > 1 else arr[:, :, 0]
    if arr.ndim == 2:
        return arr
    raise ValueError(f"Unexpected SHAP value shape: {arr.shape}")


def extract_shap_interaction(values: object) -> np.ndarray:
    """Normalize SHAP interaction output to [samples, features, features]."""
    if isinstance(values, list):
        arr = np.asarray(values[1] if len(values) > 1 else values[0])
    else:
        arr = np.asarray(values)
    if arr.ndim == 4:
        # Some SHAP versions append a class dimension.
        arr = arr[:, :, :, 1] if arr.shape[3] > 1 else arr[:, :, :, 0]
    if arr.ndim != 3 or arr.shape[1] != arr.shape[2]:
        raise ValueError(f"Unexpected SHAP interaction shape: {arr.shape}")
    return arr


def blend_with_white(hex_color: str, white_fraction: float) -> tuple[float, float, float]:
    rgb = np.asarray(to_rgb(hex_color), dtype=float)
    return tuple(rgb * (1.0 - white_fraction) + white_fraction)


def train_and_explain() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, np.ndarray, np.ndarray, dict]:
    raw = pd.read_excel(DATA)
    required = FEATURES + [TARGET]
    missing_columns = [c for c in required if c not in raw.columns]
    if missing_columns:
        raise KeyError(f"Missing columns in {DATA}: {missing_columns}")
    # XGBoost accepts missing numeric values natively. Retain all source rows
    # so the rare high-RG observations remain in the displayed point cloud.
    clean = raw.reset_index(drop=True)
    X = clean[FEATURES].astype(float)
    y = clean[TARGET].astype(int)
    _, X_test, _, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42, stratify=y
    )
    model = XGBClassifier(
        random_state=42,
        n_jobs=1,
        eval_metric="logloss",
        objective="binary:logistic",
        **MODEL_PARAMS,
    )
    # Same convention as the previous reproduction: fit the selected model on
    # all clean rows, then use a fixed held-out split only for SHAP display.
    model.fit(X, y)
    explainer = shap.TreeExplainer(model)
    shap_values = extract_shap_matrix(explainer.shap_values(X_test))
    interactions = extract_shap_interaction(explainer.shap_interaction_values(X_test))
    info = {
        "data_file": str(DATA),
        "raw_rows": int(len(raw)),
        "rows_used_after_dropna": int(len(clean)),
        "dropped_rows": 0,
        "source_missing_values": {c: int(raw[c].isna().sum()) for c in FEATURES if int(raw[c].isna().sum()) > 0},
        "train_split_rows_for_display": int(len(X) - len(X_test)),
        "test_split_rows_for_display": int(len(X_test)),
        "target": TARGET,
        "features": FEATURES,
        "ring_order": RING_ORDER,
        "model": "XGBClassifier",
        "model_fit": "selected model refit on all source rows; SHAP plotted on random_state=42 stratified test split",
        "params": MODEL_PARAMS,
        "shap_values_shape": list(shap_values.shape),
        "shap_interaction_shape": list(interactions.shape),
        "class_counts": {str(k): int(v) for k, v in y.value_counts().sort_index().items()},
        "category_mapping": CATEGORIES,
    }
    return X, X_test, y_test, shap_values, interactions, info


def render_interaction_matrix(
    X_test: pd.DataFrame, interactions: np.ndarray, out_png: Path, out_svg: Path, out_pdf: Path
) -> None:
    """Render panel (a) plus the six conditional interaction panels (b)-(g)."""
    plt.rcParams.update({
        "font.family": ["Times New Roman", "DejaVu Serif"],
        "axes.unicode_minus": False,
    })
    n = len(FEATURES)
    mean_abs_raw = np.abs(interactions).mean(axis=0)
    # The reference heatmap is a pairwise-interaction overview: the main
    # effects on the diagonal are zeroed so the off-diagonal 0--0.03 scale is
    # readable.
    mean_abs = mean_abs_raw.copy()
    np.fill_diagonal(mean_abs, 0.0)
    lower_mask = np.tril(np.ones_like(mean_abs, dtype=bool), k=0)
    matrix = np.ma.masked_where(~lower_mask, mean_abs)

    fig = plt.figure(figsize=(18.0, 11.0), dpi=300, facecolor="white")
    gs = fig.add_gridspec(3, 3, width_ratios=[1.30, 1.0, 1.0], wspace=0.52, hspace=0.90)
    ax_h = fig.add_subplot(gs[:, 0])
    cmap = LinearSegmentedColormap.from_list("interaction_blue_yellow", ["#243b86", "#4778c5", "#c06c6c", "#ffbd00", "#fff400"])
    im = ax_h.imshow(matrix, origin="upper", interpolation="nearest", cmap=cmap, aspect="equal")
    ax_h.set_xticks(np.arange(n), FEATURES, rotation=90, ha="center", fontsize=7.5)
    ax_h.set_yticks(np.arange(n), FEATURES, fontsize=9)
    ax_h.tick_params(length=0)
    ax_h.set_xticks(np.arange(-0.5, n, 1), minor=True)
    ax_h.set_yticks(np.arange(-0.5, n, 1), minor=True)
    ax_h.grid(which="minor", color="white", linewidth=1.0)
    ax_h.tick_params(which="minor", bottom=False, left=False)
    ax_h.set_xlim(-0.5, n - 0.5)
    ax_h.set_ylim(n - 0.5, -0.5)
    ax_h.set_title("Mean |SHAP interaction value|", fontsize=13, fontweight="bold", pad=14)
    cax = fig.add_axes([0.085, 0.925, 0.34, 0.018])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.ax.xaxis.set_ticks_position("top")
    cb.ax.xaxis.set_label_position("top")
    cb.ax.tick_params(labelsize=8, pad=2)

    scatter_axes = []
    panel_specs = [
        ("RG", "EAP"),
        ("OP", "RG"),
        ("MA", "OP"),
        ("INN", "OP"),
        ("CG", "LINST"),
        ("CG", "OP"),
    ]
    pair_rows = []
    blue = "#4f7ff0"
    red = "#ff6b6b"
    for k, (x_name, color_name) in enumerate(panel_specs):
        r, c = divmod(k, 2)
        ax = fig.add_subplot(gs[r, c + 1])
        scatter_axes.append(ax)
        xi, ci = FEATURES.index(x_name), FEATURES.index(color_name)
        x = X_test[x_name].to_numpy(dtype=float)
        color_values = X_test[color_name].to_numpy(dtype=float)
        threshold = float(X_test[color_name].median())
        y = interactions[:, xi, ci]
        masks = [color_values <= threshold, color_values > threshold]
        labels = [f"{color_name} ≤ {threshold:.2f}", f"{color_name} > {threshold:.2f}"]
        for mask, label, color in zip(masks, labels, [blue, red]):
            ax.scatter(x[mask], y[mask], s=7, alpha=0.65, c=color, edgecolors="none", rasterized=True, label=label)
            pair_rows.append(pd.DataFrame({
                "panel": chr(98 + k),
                "x_feature": x_name,
                "color_feature": color_name,
                "x_value": x[mask],
                "color_value": color_values[mask],
                "shap_interaction_value": y[mask],
                "group": label,
            }))
        ax.axhline(0, color="#9a9a9a", linestyle="--", linewidth=0.9)
        ax.set_xlabel(x_name, fontsize=11)
        ax.set_ylabel("SHAP interaction value", fontsize=10)
        ax.tick_params(labelsize=8)
        ax.legend(loc="upper right", fontsize=7.5, frameon=True, framealpha=0.9, markerscale=1.5)
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_color("#969696")
            spine.set_linewidth(0.9)
        ax.text(0.5, -0.27, f"({chr(98 + k)})", transform=ax.transAxes, ha="center", va="top", fontsize=11)

    ax_h.text(0.5, -0.14, "(a)", transform=ax_h.transAxes, ha="center", va="top", fontsize=11)
    require_matplotlib_panel_alignment(
        fig,
        axes=[ax_h, *scatter_axes],
        panel_ids=["a", "b", "c", "d", "e", "f", "g"],
        row_groups=[["b", "c"], ["d", "e"], ["f", "g"]],
        column_groups=[["b", "d", "f"], ["c", "e", "g"]],
        exemptions=[{
            "panels": ["a"],
            "checks": ["panel-width", "column", "row"],
            "reason": "heatmap intentionally spans three rows and uses a wider hero column",
        }],
        json_out=OUT / "交互矩阵_面板对齐.json",
        overlay_svg=OUT / "交互矩阵_面板对齐_QA.svg",
        require_panel_labels=False,
        strict=True,
    )
    fig.savefig(out_png, dpi=SAVE_DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(out_svg, dpi=SAVE_DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(out_pdf, dpi=SAVE_DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    pd.concat(pair_rows, ignore_index=True).to_csv(OUT / "交互分组散点_完整.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(mean_abs_raw, index=FEATURES, columns=FEATURES).to_csv(OUT / "平均绝对SHAP交互矩阵_含对角原值.csv", encoding="utf-8-sig")
    pd.DataFrame(mean_abs, index=FEATURES, columns=FEATURES).to_csv(OUT / "平均绝对SHAP交互矩阵.csv", encoding="utf-8-sig")


def render_ring(
    X_test: pd.DataFrame, shap_values: np.ndarray, out_png: Path, out_svg: Path, out_pdf: Path
) -> None:
    """Render the category/rank/feature-value polar SHAP overview."""
    plt.rcParams.update({"font.family": ["Times New Roman", "DejaVu Serif"], "axes.unicode_minus": False})
    mean_abs = np.abs(shap_values).mean(axis=0)
    ranking = pd.Series(mean_abs, index=FEATURES).rank(method="min", ascending=False).astype(int)
    category_of = {feature: category for category, items in CATEGORIES.items() for feature in items}
    order_idx = [FEATURES.index(f) for f in RING_ORDER]
    ordered_mean = mean_abs[order_idx]
    vmin, vmax = float(np.nanmin(ordered_mean)), float(np.nanmax(ordered_mean))
    rel = (ordered_mean - vmin) / (vmax - vmin + 1e-12)
    feature_cmap = plt.get_cmap("RdYlBu_r")

    fig = plt.figure(figsize=(15.0, 14.5), dpi=300, facecolor="white")
    ax = fig.add_axes([0.15, 0.04, 0.82, 0.92], projection="polar")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_ylim(0.0, 5.38)
    ax.set_axis_off()
    n = len(RING_ORDER)
    width = 2.0 * np.pi / n

    # Category blocks and a lightness encoding of mean relative importance.
    for j, feature in enumerate(RING_ORDER):
        theta = j * width
        category = category_of[feature]
        color = blend_with_white(CATEGORY_COLORS[category], 0.58 - 0.35 * float(rel[j]))
        ax.bar(theta, 1.55, width=width * 0.985, bottom=1.00, color=color, edgecolor="#4e4e4e", linewidth=0.55, align="edge")
        rank = int(ranking[feature])
        ax.text(theta + width / 2, 2.72, str(rank), ha="center", va="center", fontsize=8.5, rotation=-(j + 0.5) * 360 / n + 90, rotation_mode="anchor")
        # Separate rank and scatter annuli.
        ax.bar(theta, 0.32, width=width * 0.985, bottom=2.62, color="#f2f1f6", edgecolor="#4e4e4e", linewidth=0.55, align="edge")

        values = X_test[feature].to_numpy(dtype=float)
        sv = shap_values[:, FEATURES.index(feature)].astype(float)
        finite = np.isfinite(values) & np.isfinite(sv)
        values, sv = values[finite], sv[finite]
        low, high = np.nanpercentile(values, [1, 99]) if len(values) else (0.0, 1.0)
        if high <= low:
            high = low + 1.0
        value_norm = np.clip((values - low) / (high - low), 0, 1)
        robust_scale = np.nanpercentile(np.abs(sv), 90) or 1.0
        # The outer strip carries feature value as color and SHAP as radial
        # displacement around a feature-value baseline.
        # Deterministic angular jitter is a layout aid, not simulated data.
        jitter = np.linspace(-0.43 * width, 0.43 * width, len(values), endpoint=False)
        angles = theta + width / 2 + jitter
        baseline = 3.43 + 0.62 * value_norm
        radii = baseline + 0.40 * np.tanh(sv / (robust_scale + 1e-12))
        ax.scatter(angles, radii, c=feature_cmap(value_norm), s=2.5, alpha=0.43, linewidths=0, rasterized=True)
        ax.plot([theta, theta], [1.0, 4.65], color="#5c5c5c", linewidth=0.45, alpha=0.9)
        # A local zero-SHAP guide in every sector.
        ax.plot([theta + 0.04 * width, theta + 0.96 * width], [3.43, 3.43], color="#85a85b", linewidth=0.7, alpha=0.85)

        label_angle = (theta + width / 2) * 180 / np.pi
        rotation = -label_angle + 90
        if 90 < label_angle < 270:
            rotation += 180
        ax.text(theta + width / 2, 5.14, feature, fontsize=9, ha="center", va="center", rotation=rotation, rotation_mode="anchor")

    # Circular guides for the three visible bands.
    t = np.linspace(0, 2 * np.pi, 600)
    for radius in [1.0, 2.55, 2.94, 4.65]:
        ax.plot(t, np.full_like(t, radius), color="#555555", linewidth=0.65)
    # Inner hole is intentionally blank, as in the reference.

    # Legends/color scales are separate from the polar axis to preserve space.
    value_ax = fig.add_axes([0.035, 0.62, 0.030, 0.28])
    value_norm_obj = Normalize(vmin=0, vmax=1)
    value_cb = fig.colorbar(ScalarMappable(norm=value_norm_obj, cmap=feature_cmap), cax=value_ax)
    value_cb.set_ticks([])
    value_cb.ax.set_ylabel("")
    value_cb.ax.tick_params(labelsize=8)
    value_ax.yaxis.set_ticks_position("left")

    rank_ax = fig.add_axes([0.085, 0.62, 0.030, 0.28])
    rank_cmap = LinearSegmentedColormap.from_list("rank", ["#f5f4fa", "#6246a8"])
    rank_cb = fig.colorbar(ScalarMappable(norm=Normalize(vmin=1, vmax=n), cmap=rank_cmap), cax=rank_ax)
    rank_cb.set_ticks([])
    rank_cb.ax.set_ylabel("")
    rank_cb.ax.tick_params(labelsize=8)
    rank_ax.yaxis.set_ticks_position("left")
    # Rank 1 is the high-importance end of the scale, shown at the top.
    rank_ax.invert_yaxis()
    fig.text(0.050, 0.905, "High", ha="center", va="bottom", fontsize=8)
    fig.text(0.050, 0.605, "Low", ha="center", va="top", fontsize=8)
    fig.text(0.100, 0.905, "High", ha="center", va="bottom", fontsize=8)
    fig.text(0.100, 0.605, "Low", ha="center", va="top", fontsize=8)
    fig.text(0.022, 0.755, "Feature value", rotation=90, ha="center", va="center", fontsize=10)
    fig.text(0.072, 0.755, "Average ranking", rotation=90, ha="center", va="center", fontsize=10)

    cat_ax = fig.add_axes([0.12, 0.61, 0.12, 0.30])
    cat_ax.axis("off")
    cat_ax.text(0.72, 0.97, "Category", ha="center", va="top", fontsize=10, rotation=90)
    for j, (category, color) in enumerate(CATEGORY_COLORS.items()):
        y = 0.82 - j * 0.20
        cat_ax.add_patch(plt.Rectangle((0.10, y - 0.06), 0.45, 0.13, transform=cat_ax.transAxes, color=color, ec="#6c6c6c", lw=0.5))
        cat_ax.text(0.33, y, category, transform=cat_ax.transAxes, ha="center", va="center", color="white", fontsize=9, fontweight="bold")

    fig.text(0.060, 0.55, "SHAP value", rotation=90, ha="center", va="center", fontsize=10, fontweight="bold")
    fig.text(0.061, 0.49, "High", ha="center", va="center", fontsize=8)
    fig.text(0.061, 0.43, "Low", ha="center", va="center", fontsize=8)
    fig.text(0.50, 0.025, "Category blocks, average ranking, feature value and SHAP contribution", ha="center", fontsize=10)
    fig.savefig(out_png, dpi=SAVE_DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(out_svg, dpi=SAVE_DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(out_pdf, dpi=SAVE_DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    pd.DataFrame({"feature": FEATURES, "mean_abs_shap": mean_abs, "average_rank": [int(ranking[f]) for f in FEATURES], "category": [category_of.get(f, "") for f in FEATURES]}).to_csv(OUT / "平均SHAP重要性与排名.csv", index=False, encoding="utf-8-sig")


def main() -> None:
    X, X_test, y_test, shap_values, interactions, info = train_and_explain()
    ring_png = OUT / "复现图_环形SHAP_XGBClassifier.png"
    ring_svg = OUT / "复现图_环形SHAP_XGBClassifier.svg"
    ring_pdf = OUT / "复现图_环形SHAP_XGBClassifier.pdf"
    matrix_png = OUT / "复现图_SHAP交互矩阵与分组散点_XGBClassifier.png"
    matrix_svg = OUT / "复现图_SHAP交互矩阵与分组散点_XGBClassifier.svg"
    matrix_pdf = OUT / "复现图_SHAP交互矩阵与分组散点_XGBClassifier.pdf"
    render_ring(X_test, shap_values, ring_png, ring_svg, ring_pdf)
    render_interaction_matrix(X_test, interactions, matrix_png, matrix_svg, matrix_pdf)
    info.update({
        "outputs": [str(ring_png), str(matrix_png)],
        "figure_claims": {
            "ring": "Feature-level TreeSHAP contributions are shown in category blocks; color encodes feature value and the rank annulus encodes mean absolute SHAP ranking.",
            "interaction": "The heatmap is mean absolute pairwise SHAP interaction magnitude; scatter panels show selected interaction values conditional on a thresholded second feature.",
        },
        "reproduction_limit": "Teacher plotting code was not found locally; the data/model are auditable, while the ring geometry and category ordering are a structural reconstruction of the reference encoding.",
    })
    (OUT / "模型与复现说明.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "复现原理与限制.md").write_text(
        "# 两张老师 SHAP 图的复现说明\n\n"
        "- 数据：`01_数据与参考图/数据_20260813_原始.xlsx`，目标为 `GW`。只保留 21 个图中出现的数值特征；25 个 Board/Indep 缺失值保留为 XGBoost 原生缺失值。\n"
        "- 模型：`XGBClassifier`，使用上一版已核实的固定参数；模型在完整源数据上训练，SHAP 展示使用 `random_state=42`、分层 30% 测试切分。\n"
        "- 环形图：TreeSHAP 的单变量贡献，点的颜色对应特征值；内圈按 RIE/NIE/CIE/CC 分组（CIE 为 OP、INN、HON、Lev，CC 从 Size 开始），浅深表示组内相对重要性，白环数字为全局平均绝对 SHAP 排名。\n"
        "- 交互图：`TreeExplainer.shap_interaction_values` 给出样本级两两贡献；左侧为 `mean(abs(interaction))` 的下三角，右侧为六个指定特征对的交互值散点，并按图中阈值着色。\n"
        "- 限制：当前工作区未发现老师的原始绘图脚本，因此不能声称逐像素复原；模型、数据清洗、SHAP 数组和导出文件均已保存，环形几何属于依据参考图可见编码的结构性重绘。\n",
        encoding="utf-8",
    )
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
