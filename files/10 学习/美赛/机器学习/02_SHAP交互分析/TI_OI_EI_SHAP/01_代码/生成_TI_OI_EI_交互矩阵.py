from pathlib import Path
import sys
from datetime import datetime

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
        "Failed to import shap. Try: pip install \"numpy<2.3\" "
        "\"numba>=0.60,<0.62\" shap --upgrade"
    ) from exc


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")


mpl.rcParams["font.family"] = "serif"
mpl.rcParams["font.serif"] = ["Times New Roman"]
mpl.rcParams["mathtext.fontset"] = "stix"
mpl.rcParams["axes.unicode_minus"] = False


PROJECT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_DIR.parents[1]
BASE_DIR = PROJECT_DIR
DATA_PATH = WORKSPACE_ROOT / "03_模型实验" / "NPQ_多模型" / "03_输入数据" / "数据_0425_修改垄断行业属性.xlsx"
PNG_DIR = PROJECT_DIR / "04_图表_PNG"
SVG_DIR = PROJECT_DIR / "05_图表_SVG"
PNG_DIR.mkdir(parents=True, exist_ok=True)
SVG_DIR.mkdir(parents=True, exist_ok=True)

TARGET_COL = "NPQ"
GROUPS = {
    "TI": ["DataElem", "DRTI", "DigInfra", "DigiTrans", "AIapp"],
    "OI": ["OwnConc", "ExecComp", "ExecTen", "ExecAge", "DigExec"],
    "EI": ["Inst", "Med", "SCS", "HHI", "DigFin"],
}

PARAM_DIST = {
    "n_estimators": randint(50, 200),
    "max_depth": randint(3, 8),
    "learning_rate": uniform(0.01, 0.2),
    "subsample": uniform(0.6, 0.4),
    "colsample_bytree": uniform(0.6, 0.4),
    "gamma": uniform(0, 1),
    "reg_alpha": uniform(0, 1),
    "reg_lambda": uniform(0, 1),
}


def select_binary_shap(values):
    if isinstance(values, list):
        return np.asarray(values[1] if len(values) > 1 else values[0])
    arr = np.asarray(values)
    if arr.ndim == 3:
        # compatible with (n_samples, n_features, n_classes)
        return arr[:, :, 1] if arr.shape[-1] > 1 else arr[:, :, 0]
    return arr


def select_binary_interaction(values):
    if isinstance(values, list):
        return np.asarray(values[1] if len(values) > 1 else values[0])
    arr = np.asarray(values)
    if arr.ndim == 4:
        # compatible with (n_samples, n_features, n_features, n_classes)
        return arr[:, :, :, 1] if arr.shape[-1] > 1 else arr[:, :, :, 0]
    return arr


def save_heatmap(matrix: np.ndarray, labels: list[str], title: str, out_png: Path, out_svg: Path):
    fig, ax = plt.subplots(figsize=(8.6, 7.2))
    im = ax.imshow(matrix, cmap="YlOrRd")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_title(title, fontsize=11)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.ax.set_ylabel("Mean |interaction SHAP|", rotation=90, va="bottom", fontsize=9)
    plt.tight_layout()
    plt.savefig(out_png, dpi=320, bbox_inches="tight")
    plt.savefig(out_svg, dpi=320, bbox_inches="tight")
    plt.close(fig)


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Missing input file: {DATA_PATH}")

    df = pd.read_excel(DATA_PATH)
    expected_cols = [c for cols in GROUPS.values() for c in cols] + [TARGET_COL]
    missing_cols = [c for c in expected_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    work = df[expected_cols].copy()
    before = len(work)
    work = work.dropna(subset=[TARGET_COL]).copy()
    dropped_target_na = before - len(work)
    feature_cols = [c for c in expected_cols if c != TARGET_COL]
    rows_with_feature_na = int(work[feature_cols].isna().any(axis=1).sum())
    print(f"Rows before filtering: {before}")
    print(f"Rows after target filter: {len(work)} (dropped target-NA: {dropped_target_na})")
    print(f"Rows with feature NA kept: {rows_with_feature_na}")

    X = work[feature_cols].copy()
    y_raw = work[TARGET_COL].copy()
    y, label_classes = pd.factorize(y_raw)
    y = pd.Series(y, index=work.index)

    n_classes = int(y.nunique())
    if n_classes != 2:
        raise ValueError(f"This script expects binary NPQ. Found classes: {n_classes}")
    print(f"Label mapping: {dict(enumerate(label_classes.tolist()))}")
    print(f"Class distribution:\n{y.value_counts().sort_index()}")

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.3,
        random_state=42,
        stratify=y,
    )

    base_model = XGBClassifier(
        random_state=42,
        eval_metric="logloss",
        objective="binary:logistic",
    )

    random_search = RandomizedSearchCV(
        estimator=base_model,
        param_distributions=PARAM_DIST,
        n_iter=60,
        scoring="roc_auc",
        cv=5,
        verbose=1,
        random_state=42,
        n_jobs=1,
    )
    random_search.fit(X_train, y_train)
    model = random_search.best_estimator_
    print(f"Best CV score (roc_auc): {random_search.best_score_:.6f}")
    print(f"Best params: {random_search.best_params_}")

    explainer = shap.TreeExplainer(model)
    shap_values_test = select_binary_shap(explainer.shap_values(X_test))
    shap_values_all = select_binary_shap(explainer.shap_values(X))
    interaction_values_test = select_binary_interaction(explainer.shap_interaction_values(X_test))
    if interaction_values_test.ndim != 3:
        raise ValueError(f"Unexpected interaction shape: {interaction_values_test.shape}")
    print(f"SHAP values (test) shape: {shap_values_test.shape}")
    print(f"SHAP values (all) shape: {shap_values_all.shape}")
    print(f"SHAP interaction (test) shape: {interaction_values_test.shape}")

    # Export TI / OI / EI grouped raw data (with NPQ)
    ti_data = work[GROUPS["TI"] + [TARGET_COL]].copy()
    oi_data = work[GROUPS["OI"] + [TARGET_COL]].copy()
    ei_data = work[GROUPS["EI"] + [TARGET_COL]].copy()

    # Feature importance from standard SHAP values
    feature_importance = pd.DataFrame(
        {
            "feature": X_test.columns,
            "mean_abs_shap": np.abs(shap_values_test).mean(axis=0),
        }
    ).sort_values("mean_abs_shap", ascending=False)
    feature_to_group = {}
    for gname, cols in GROUPS.items():
        for c in cols:
            feature_to_group[c] = gname
    feature_importance["group"] = feature_importance["feature"].map(feature_to_group)

    # 15x15 mean absolute interaction matrix
    interaction_15 = np.abs(interaction_values_test).mean(axis=0)
    labels_15 = X_test.columns.tolist()
    heat15_png = PNG_DIR / "interaction_matrix_15features.png"
    heat15_svg = SVG_DIR / "interaction_matrix_15features.svg"
    save_heatmap(
        matrix=interaction_15,
        labels=labels_15,
        title="SHAP Interaction Matrix (15 Features)",
        out_png=heat15_png,
        out_svg=heat15_svg,
    )

    # 3x3 group interaction matrix (TI/OI/EI)
    col_index = {c: i for i, c in enumerate(labels_15)}
    group_names = list(GROUPS.keys())
    group_matrix = np.zeros((len(group_names), len(group_names)), dtype=float)
    for i, gi in enumerate(group_names):
        idx_i = [col_index[c] for c in GROUPS[gi]]
        for j, gj in enumerate(group_names):
            idx_j = [col_index[c] for c in GROUPS[gj]]
            block = interaction_values_test[:, idx_i][:, :, idx_j]
            group_matrix[i, j] = np.mean(np.abs(block))

    heat3_png = PNG_DIR / "interaction_matrix_TI_OI_EI.png"
    heat3_svg = SVG_DIR / "interaction_matrix_TI_OI_EI.svg"
    save_heatmap(
        matrix=group_matrix,
        labels=group_names,
        title="SHAP Interaction Matrix (TI / OI / EI)",
        out_png=heat3_png,
        out_svg=heat3_svg,
    )
    group_interaction_df = pd.DataFrame(group_matrix, index=group_names, columns=group_names)

    # Per-sample TI/OI/EI SHAP contribution (test set)
    y_test_arr = y_test.to_numpy()
    y_test_original = label_classes[y_test_arr]
    pred_prob = model.predict_proba(X_test)[:, 1]
    ti_idx = [col_index[c] for c in GROUPS["TI"]]
    oi_idx = [col_index[c] for c in GROUPS["OI"]]
    ei_idx = [col_index[c] for c in GROUPS["EI"]]
    ti_oi_ei_shap = pd.DataFrame(
        {
            "TI_shap_sum": shap_values_test[:, ti_idx].sum(axis=1),
            "OI_shap_sum": shap_values_test[:, oi_idx].sum(axis=1),
            "EI_shap_sum": shap_values_test[:, ei_idx].sum(axis=1),
            "pred_prob_positive_class": pred_prob,
            "y_test_encoded": y_test_arr,
            "y_test_original": y_test_original,
        },
        index=X_test.index,
    ).reset_index(names="row_index")

    # Per-sample TI/OI/EI SHAP contribution (all rows)
    y_all_arr = y.to_numpy()
    y_all_original = label_classes[y_all_arr]
    pred_prob_all = model.predict_proba(X)[:, 1]
    ti_oi_ei_shap_all = pd.DataFrame(
        {
            "TI_shap_sum": shap_values_all[:, ti_idx].sum(axis=1),
            "OI_shap_sum": shap_values_all[:, oi_idx].sum(axis=1),
            "EI_shap_sum": shap_values_all[:, ei_idx].sum(axis=1),
            "pred_prob_positive_class": pred_prob_all,
            "y_encoded": y_all_arr,
            "y_original": y_all_original,
        },
        index=X.index,
    ).reset_index(names="row_index")

    model_info = pd.DataFrame(
        [
            {
                "data_file": str(DATA_PATH),
                "rows_used": int(len(work)),
                "target": TARGET_COL,
                "positive_class_label": label_classes[1],
                "best_cv_metric": "roc_auc",
                "best_cv_score": float(random_search.best_score_),
                "best_params": str(random_search.best_params_),
                "interaction_15_png": str(heat15_png),
                "interaction_15_svg": str(heat15_svg),
                "interaction_3_png": str(heat3_png),
                "interaction_3_svg": str(heat3_svg),
            }
        ]
    )

    out_excel = PROJECT_DIR / "03_结果表" / "结果_TI_OI_EI_交互矩阵.xlsx"
    try:
        with pd.ExcelWriter(out_excel, engine="openpyxl") as writer:
            model_info.to_excel(writer, sheet_name="model_info", index=False)
            ti_data.to_excel(writer, sheet_name="TI_data", index=False)
            oi_data.to_excel(writer, sheet_name="OI_data", index=False)
            ei_data.to_excel(writer, sheet_name="EI_data", index=False)
            feature_importance.to_excel(writer, sheet_name="feature_importance", index=False)
            group_interaction_df.to_excel(writer, sheet_name="group_interaction")
            ti_oi_ei_shap_all.to_excel(writer, sheet_name="TI_OI_EI_shap_all", index=False)
            ti_oi_ei_shap.to_excel(writer, sheet_name="TI_OI_EI_shap_test", index=False)
    except PermissionError:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_excel = PROJECT_DIR / "03_结果表" / f"结果_TI_OI_EI_交互矩阵_{ts}.xlsx"
        with pd.ExcelWriter(out_excel, engine="openpyxl") as writer:
            model_info.to_excel(writer, sheet_name="model_info", index=False)
            ti_data.to_excel(writer, sheet_name="TI_data", index=False)
            oi_data.to_excel(writer, sheet_name="OI_data", index=False)
            ei_data.to_excel(writer, sheet_name="EI_data", index=False)
            feature_importance.to_excel(writer, sheet_name="feature_importance", index=False)
            group_interaction_df.to_excel(writer, sheet_name="group_interaction")
            ti_oi_ei_shap_all.to_excel(writer, sheet_name="TI_OI_EI_shap_all", index=False)
            ti_oi_ei_shap.to_excel(writer, sheet_name="TI_OI_EI_shap_test", index=False)

    print(f"Saved workbook: {out_excel}")
    print(f"Saved interaction heatmaps: {heat15_png}, {heat3_png}")


if __name__ == "__main__":
    main()
