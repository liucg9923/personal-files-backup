from pathlib import Path
import sys

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import randint, uniform
from sklearn.model_selection import KFold, RandomizedSearchCV, train_test_split
from xgboost import XGBClassifier, XGBRegressor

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


def is_classification_target(y: pd.Series) -> bool:
    y_non_na = y.dropna()
    uniq = pd.unique(y_non_na)
    if len(uniq) <= 10:
        if pd.api.types.is_object_dtype(y_non_na) or pd.api.types.is_bool_dtype(y_non_na):
            return True
        if pd.api.types.is_numeric_dtype(y_non_na):
            values = y_non_na.to_numpy(dtype=float)
            return np.all(np.isclose(values, np.round(values)))
    return False


def to_2d_shap(shap_values, n_samples: int, n_features: int) -> np.ndarray:
    if isinstance(shap_values, list):
        if len(shap_values) == 2:
            return np.asarray(shap_values[1])
        stacked = np.stack([np.asarray(v) for v in shap_values], axis=0)
        return np.mean(np.abs(stacked), axis=0)

    arr = np.asarray(shap_values)
    if arr.ndim == 2:
        return arr
    if arr.ndim == 3:
        if arr.shape[0] == n_samples and arr.shape[1] == n_features:
            return np.mean(np.abs(arr), axis=2)
        if arr.shape[1] == n_samples and arr.shape[2] == n_features:
            return np.mean(np.abs(arr), axis=0)
        if arr.shape[0] == n_features and arr.shape[1] == n_samples:
            return np.mean(np.abs(arr), axis=2).T
    raise ValueError(f"Unsupported SHAP shape: {arr.shape}")


def safe_name(text: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(text))


def run_one_group(
    df: pd.DataFrame,
    group_idx: int,
    group_cols: list[str],
    n_iter: int = 60,
) -> tuple[pd.DataFrame, dict]:
    feature_cols = group_cols[:4]
    target_col = group_cols[4]

    work = df[group_cols].copy()
    work = work.dropna(subset=[target_col])
    work = work.dropna(subset=feature_cols)
    if work.empty:
        raise ValueError(f"Group {group_idx} has no rows after dropping missing values.")

    X = work[feature_cols].copy()
    y_raw = work[target_col].copy()
    cls_task = is_classification_target(y_raw)

    group_tag = f"group{group_idx}_{safe_name(target_col)}"
    print(f"\n===== Group {group_idx} =====")
    print(f"Columns: {group_cols}")
    print(f"Features: {feature_cols}")
    print(f"Target: {target_col}")
    print(f"Rows used: {len(work)}")
    print(f"Task type: {'classification' if cls_task else 'regression'}")

    if cls_task:
        y, label_classes = pd.factorize(y_raw)
        y = pd.Series(y, index=X.index)
        n_classes = int(y.nunique())
        min_class_count = int(y.value_counts().min())
        stratify = y if min_class_count >= 2 else None
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.3, random_state=42, stratify=stratify
        )

        model_kwargs = dict(random_state=42)
        if n_classes <= 2:
            model_kwargs.update(eval_metric="logloss", objective="binary:logistic")
        else:
            model_kwargs.update(
                eval_metric="mlogloss",
                objective="multi:softprob",
                num_class=n_classes,
            )
        base_model = XGBClassifier(**model_kwargs)

        train_min_count = int(y_train.value_counts().min())
        cv_folds = min(5, train_min_count)
        if cv_folds < 2:
            raise ValueError(
                f"Group {group_idx} has too few class samples for CV search (min={train_min_count})."
            )
        scoring = "roc_auc" if n_classes <= 2 else "roc_auc_ovr"
        search = RandomizedSearchCV(
            estimator=base_model,
            param_distributions=PARAM_DIST,
            n_iter=n_iter,
            scoring=scoring,
            cv=cv_folds,
            verbose=1,
            random_state=42,
            n_jobs=1,
        )
        search.fit(X_train, y_train)
        best_model = search.best_estimator_
        metric_name = scoring
        metric_value = float(search.best_score_)
        classes_info = dict(enumerate(label_classes.tolist()))
    else:
        y = pd.to_numeric(y_raw, errors="coerce")
        valid = y.notna()
        X = X.loc[valid].reset_index(drop=True)
        y = y.loc[valid].reset_index(drop=True)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.3, random_state=42
        )

        base_model = XGBRegressor(
            random_state=42,
            objective="reg:squarederror",
            eval_metric="rmse",
        )
        n_splits = min(5, len(X_train))
        if n_splits < 2:
            raise ValueError(f"Group {group_idx} has too few rows for CV search.")
        cv = KFold(n_splits=n_splits, shuffle=True, random_state=42)
        search = RandomizedSearchCV(
            estimator=base_model,
            param_distributions=PARAM_DIST,
            n_iter=n_iter,
            scoring="neg_root_mean_squared_error",
            cv=cv,
            verbose=1,
            random_state=42,
            n_jobs=1,
        )
        search.fit(X_train, y_train)
        best_model = search.best_estimator_
        metric_name = "neg_root_mean_squared_error"
        metric_value = float(search.best_score_)
        classes_info = {}

    print(f"Best CV score ({metric_name}): {metric_value:.6f}")
    print(f"Best params: {search.best_params_}")
    if classes_info:
        print(f"Label mapping: {classes_info}")

    explainer = shap.TreeExplainer(best_model)
    shap_values_raw = explainer.shap_values(X_test)
    shap_values = to_2d_shap(shap_values_raw, n_samples=len(X_test), n_features=X_test.shape[1])

    # SHAP beeswarm
    plt.figure(figsize=(7.6, 5.2))
    shap.summary_plot(shap_values, X_test, show=False)
    plt.title(f"SHAP Summary | Group {group_idx} | Target: {target_col}", fontsize=10)
    plt.tight_layout()
    out_png = PNG_DIR / f"{group_tag}_summary.png"
    out_svg = SVG_DIR / f"{group_tag}_summary.svg"
    plt.savefig(out_png, dpi=320, bbox_inches="tight")
    plt.savefig(out_svg, dpi=320, bbox_inches="tight")
    plt.close()

    # SHAP mean absolute bar
    plt.figure(figsize=(7.6, 5.2))
    shap.summary_plot(shap_values, X_test, plot_type="bar", show=False)
    plt.title(f"SHAP Importance | Group {group_idx} | Target: {target_col}", fontsize=10)
    plt.tight_layout()
    out_png_bar = PNG_DIR / f"{group_tag}_bar.png"
    out_svg_bar = SVG_DIR / f"{group_tag}_bar.svg"
    plt.savefig(out_png_bar, dpi=320, bbox_inches="tight")
    plt.savefig(out_svg_bar, dpi=320, bbox_inches="tight")
    plt.close()

    importance = np.abs(shap_values).mean(axis=0)
    imp_df = pd.DataFrame(
        {
            "group_index": group_idx,
            "group_columns": "|".join(group_cols),
            "target": target_col,
            "feature": X_test.columns,
            "mean_abs_shap": importance,
        }
    ).sort_values("mean_abs_shap", ascending=False)

    summary = {
        "group_index": group_idx,
        "target": target_col,
        "task_type": "classification" if cls_task else "regression",
        "rows_used": int(len(X)),
        "best_cv_metric": metric_name,
        "best_cv_score": metric_value,
        "best_params": str(search.best_params_),
        "summary_png": str(out_png),
        "summary_svg": str(out_svg),
        "bar_png": str(out_png_bar),
        "bar_svg": str(out_svg_bar),
    }
    return imp_df, summary


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Missing file: {DATA_PATH}")

    df = pd.read_excel(DATA_PATH)
    print(f"Data shape: {df.shape}")
    print(f"Columns ({len(df.columns)}): {df.columns.tolist()}")

    n_cols = len(df.columns)
    if n_cols % 5 != 0:
        raise ValueError(
            f"Expected columns divisible by 5, but got {n_cols}. "
            "Please ensure the sheet is arranged in 5-column groups."
        )

    groups = [df.columns[i : i + 5].tolist() for i in range(0, n_cols, 5)]
    print(f"Detected {len(groups)} groups (5 columns each).")

    all_importance = []
    all_summary = []
    for idx, cols in enumerate(groups, start=1):
        imp_df, summary = run_one_group(df=df, group_idx=idx, group_cols=cols, n_iter=60)
        all_importance.append(imp_df)
        all_summary.append(summary)

    importance_df = pd.concat(all_importance, ignore_index=True)
    summary_df = pd.DataFrame(all_summary)

    out_excel = PROJECT_DIR / "03_结果表" / "结果_SHAP_五组特征.xlsx"
    with pd.ExcelWriter(out_excel, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="model_summary", index=False)
        importance_df.to_excel(writer, sheet_name="feature_importance", index=False)

    print("\nAll groups completed.")
    print(f"Saved result workbook: {out_excel}")


if __name__ == "__main__":
    main()
