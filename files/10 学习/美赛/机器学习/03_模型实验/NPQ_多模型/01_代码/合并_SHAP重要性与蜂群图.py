import argparse
import io
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split


# ---------------------------
# Unified style config
# ---------------------------
FONT_FAMILY = ["Times New Roman", "SimHei", "Microsoft YaHei", "DejaVu Sans"]
BASE_FONT_SIZE = 14
TITLE_FONT_SIZE = 14
LABEL_FONT_SIZE = 14
TICK_FONT_SIZE = 14
ANNO_FONT_SIZE = 14
BG_COLOR = "#ffffff"


def extract_shap_matrix(shap_values):
    """Convert different SHAP output formats to 2D array: [n_samples, n_features]."""
    if isinstance(shap_values, list):
        if len(shap_values) >= 2:
            return np.asarray(shap_values[1])
        return np.asarray(shap_values[0])

    arr = np.asarray(shap_values)
    if arr.ndim == 3:
        if arr.shape[2] >= 2:
            return arr[:, :, 1]
        return arr[:, :, 0]
    if arr.ndim == 2:
        return arr
    if arr.ndim == 1:
        return arr.reshape(-1, 1)

    raise ValueError(f"Unsupported SHAP shape: {arr.shape}")


def render_feature_importance_panel(feature_importance_df, dpi=300):
    """Render left panel (figure 2): horizontal bar chart with correlation color."""
    df_sorted = feature_importance_df.sort_values(by="Importance", ascending=True).copy()

    with plt.rc_context(
        {
            "font.family": FONT_FAMILY,
            "font.size": BASE_FONT_SIZE,
            "axes.unicode_minus": False,
        }
    ):
        fig, ax = plt.subplots(figsize=(11.2, 10.2), dpi=dpi)
        fig.patch.set_facecolor(BG_COLOR)
        ax.set_facecolor(BG_COLOR)

        norm = plt.Normalize(vmin=-1, vmax=1)
        cmap = plt.get_cmap("coolwarm")

        bars = ax.barh(
            df_sorted["Feature"],
            df_sorted["Importance"],
            color=cmap(norm(df_sorted["SR_Correlation"])),
            height=0.7,
        )

        ax.set_xlabel(
            "Mean SHAP Value (Average Impact on Model Output)",
            fontweight="bold",
            fontsize=LABEL_FONT_SIZE,
        )
        ax.set_ylabel("Features", fontweight="bold", fontsize=LABEL_FONT_SIZE)
        ax.set_title(
            "Feature Importance Visualization with Correlation Color Coding",
            fontweight="bold",
            fontsize=TITLE_FONT_SIZE,
            pad=12,
        )
        ax.tick_params(axis="x", labelsize=TICK_FONT_SIZE, length=6)
        ax.tick_params(axis="y", labelsize=TICK_FONT_SIZE, length=6)
        ax.spines["right"].set_visible(False)
        ax.spines["top"].set_visible(False)

        sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
        sm.set_array([])
        cbar = fig.colorbar(sm, ax=ax, pad=0.035)
        cbar.ax.tick_params(labelsize=TICK_FONT_SIZE)
        cbar.ax.set_ylabel(
            "Correlation with Target",
            fontsize=LABEL_FONT_SIZE,
            fontweight="bold",
        )

        max_bar_width = float(df_sorted["Importance"].max())
        for i, bar in enumerate(bars):
            corr = float(df_sorted.iloc[i]["SR_Correlation"])
            pct = float(df_sorted.iloc[i]["Percentage"])
            text_x = bar.get_width() + max_bar_width * 0.01
            ax.text(
                text_x,
                bar.get_y() + bar.get_height() / 2,
                f"r = {corr:.3f}    {pct:.2f}%",
                va="center",
                ha="left",
                color="black",
                fontsize=ANNO_FONT_SIZE,
                fontweight="bold",
            )

        ax.set_xlim([0, max_bar_width * 1.2])
        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        return plt.imread(buf)


def render_beeswarm_panel(shap_values_2d, x_test, feature_columns, dpi=300):
    """Render right panel (figure 1): SHAP beeswarm plot."""
    with plt.rc_context(
        {
            "font.family": FONT_FAMILY,
            "font.size": BASE_FONT_SIZE,
            "axes.unicode_minus": False,
        }
    ):
        fig = plt.figure(figsize=(9.8, 10.2), dpi=dpi)
        fig.patch.set_facecolor(BG_COLOR)

        shap.summary_plot(
            shap_values_2d,
            x_test,
            feature_names=feature_columns,
            show=False,
            plot_type="dot",
            max_display=100,
            plot_size=None,
        )

        ax_main = plt.gca()
        ax_main.set_facecolor(BG_COLOR)
        ax_main.set_title(
            "Shapley Value Contribution (Bee Swarm Plot)",
            fontsize=TITLE_FONT_SIZE,
            fontweight="bold",
            pad=12,
        )
        ax_main.tick_params(axis="x", labelsize=TICK_FONT_SIZE)
        ax_main.tick_params(axis="y", labelsize=TICK_FONT_SIZE)
        ax_main.set_xlabel(ax_main.get_xlabel(), fontsize=LABEL_FONT_SIZE)
        ax_main.set_ylabel(ax_main.get_ylabel(), fontsize=LABEL_FONT_SIZE)

        # Apply unified tick/label style for colorbar axis if present.
        for extra_ax in fig.axes:
            extra_ax.set_facecolor(BG_COLOR)
            extra_ax.tick_params(labelsize=TICK_FONT_SIZE)
            if extra_ax is not ax_main and extra_ax.get_ylabel():
                extra_ax.set_ylabel(extra_ax.get_ylabel(), fontsize=LABEL_FONT_SIZE)

        plt.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        return plt.imread(buf)


def train_xgb_and_get_shap(excel_path, target_col="NPQ"):
    """Load data, train XGBoost, and return X_test + 2D SHAP matrix."""
    df = pd.read_excel(excel_path)
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found in {excel_path}")

    feature_columns = [col for col in df.columns if col != target_col]
    x = df[feature_columns]
    y_raw = df[target_col]
    y, _ = pd.factorize(y_raw)

    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=1,
        random_state=42,
        eval_metric="logloss",
        objective="binary:logistic",
    )
    model.fit(x_train, y_train)

    y_pred = model.predict(x_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"XGBoost test accuracy: {acc:.4f}")

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(x_test)
    shap_values_2d = extract_shap_matrix(shap_values)
    print(f"SHAP matrix shape: {shap_values_2d.shape}")

    return x_test, shap_values_2d, feature_columns


def stitch_panels(
    left_img,
    right_img,
    output_path,
    dpi=300,
    label_left="(a)",
    label_right="(b)",
    label_left_x=None,
    label_right_x=None,
    label_y=None,
    label_fontsize=None,
    label_offset=-0.012,
    bottom_margin=0.035,
):
    """Stitch two panels side-by-side and add configurable bottom panel labels."""
    with plt.rc_context(
        {
            "font.family": FONT_FAMILY,
            "font.size": BASE_FONT_SIZE,
            "axes.unicode_minus": False,
        }
    ):
        fig, axes = plt.subplots(
            1,
            2,
            figsize=(20, 10),
            dpi=dpi,
            gridspec_kw={"width_ratios": [1.08, 1.0]},
        )
        fig.patch.set_facecolor(BG_COLOR)
        for ax, img in zip(axes, [left_img, right_img]):
            ax.set_facecolor(BG_COLOR)
            ax.imshow(img)
            ax.axis("off")

        if label_fontsize is None:
            label_fontsize = BASE_FONT_SIZE

        # Put labels directly under each subplot for stable, paired layout.
        axes[0].text(
            0.5,
            label_offset,
            label_left,
            transform=axes[0].transAxes,
            ha="center",
            va="top",
            fontsize=label_fontsize,
            fontweight="normal",
            clip_on=False,
        )
        axes[1].text(
            0.5,
            label_offset,
            label_right,
            transform=axes[1].transAxes,
            ha="center",
            va="top",
            fontsize=label_fontsize,
            fontweight="normal",
            clip_on=False,
        )

        # Keep a small bottom margin so labels are visible but close to plots.
        plt.tight_layout(rect=[0, bottom_margin, 1, 1])

        # Export with tight bounding box to remove extra white edges.
        fig.savefig(
            output_path,
            dpi=dpi,
            facecolor=fig.get_facecolor(),
            bbox_inches="tight",
            pad_inches=0,
        )
        plt.close(fig)


def main():
    project_dir = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Combine feature-importance chart (left) + SHAP beeswarm (right) into one figure."
    )
    parser.add_argument(
        "--excel",
        default=str(project_dir / "03_输入数据" / "数据_0425_修改垄断行业属性.xlsx"),
        help="Excel data path used to train XGBoost and compute SHAP.",
    )
    parser.add_argument(
        "--feature-csv",
        default=str(project_dir / "05_SHAP结果" / "结果_SHAP_特征重要性.csv"),
        help="CSV path for left feature-importance chart. Relative paths are resolved from this script folder.",
    )
    parser.add_argument(
        "--output",
        default=str(project_dir / "05_SHAP结果" / "图表_SHAP重要性与蜂群.png"),
        help="Output image path. Relative paths are resolved from this script folder.",
    )
    parser.add_argument("--dpi", type=int, default=300, help="Output dpi.")
    parser.add_argument("--label-left", default="(a)", help="Left panel label text.")
    parser.add_argument("--label-right", default="(b)", help="Right panel label text.")
    parser.add_argument(
        "--label-left-x",
        type=float,
        default=None,
        help="Left label x position in figure coordinates [0, 1]. Default: auto-center under left subplot.",
    )
    parser.add_argument(
        "--label-right-x",
        type=float,
        default=None,
        help="Right label x position in figure coordinates [0, 1]. Default: auto-center under right subplot.",
    )
    parser.add_argument(
        "--label-y",
        type=float,
        default=None,
        help="(Legacy) Figure-level label y position; kept for compatibility.",
    )
    parser.add_argument(
        "--label-fontsize",
        type=int,
        default=None,
        help="Panel label font size. Default: BASE_FONT_SIZE for consistent style.",
    )
    parser.add_argument(
        "--label-offset",
        type=float,
        default=-0.012,
        help="Axes-relative y offset for panel labels (negative means below each subplot).",
    )
    parser.add_argument(
        "--bottom-margin",
        type=float,
        default=0.035,
        help="Bottom margin reserved for labels in figure coordinates [0, 1].",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent

    excel_path = Path(args.excel)
    if not excel_path.is_absolute():
        excel_path = script_dir / excel_path

    feature_csv_path = Path(args.feature_csv)
    if not feature_csv_path.is_absolute():
        feature_csv_path = script_dir / feature_csv_path

    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = script_dir / output_path

    if not feature_csv_path.exists():
        raise FileNotFoundError(f"Not found: {feature_csv_path.resolve()}")

    feature_importance_df = pd.read_csv(feature_csv_path)
    required_cols = {"Feature", "Importance", "Percentage", "SR_Correlation"}
    missing_cols = required_cols - set(feature_importance_df.columns)
    if missing_cols:
        raise ValueError(f"Missing columns in feature csv: {missing_cols}")

    x_test, shap_values_2d, feature_columns = train_xgb_and_get_shap(excel_path)

    left_img = render_feature_importance_panel(feature_importance_df, dpi=args.dpi)
    right_img = render_beeswarm_panel(shap_values_2d, x_test, feature_columns, dpi=args.dpi)

    stitch_panels(
        left_img,
        right_img,
        output_path=output_path,
        dpi=args.dpi,
        label_left=args.label_left,
        label_right=args.label_right,
        label_left_x=args.label_left_x,
        label_right_x=args.label_right_x,
        label_y=args.label_y,
        label_fontsize=args.label_fontsize,
        label_offset=args.label_offset,
        bottom_margin=args.bottom_margin,
    )
    # Avoid Windows console encoding issues on non-ASCII absolute paths.
    try:
        print(f"Combined figure saved to: {output_path}")
    except UnicodeEncodeError:
        print(f"Combined figure saved to: {args.output}")


if __name__ == "__main__":
    main()
