import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from xgboost import XGBRegressor


def load_xlsx(path: Path) -> pd.DataFrame:
    return pd.read_excel(path)


def split_by_time_or_order(
    df: pd.DataFrame,
    year_col: str | None,
    train_year_start: int,
    train_year_end: int,
    test_year_start: int,
    test_year_end: int,
    val_year: int,
):
    if year_col and year_col in df.columns:
        years = pd.to_numeric(df[year_col], errors="coerce")
        train_mask = (years >= train_year_start) & (years <= train_year_end)
        test_mask = (years >= test_year_start) & (years <= test_year_end)
        val_mask = years == val_year

        train_df = df.loc[train_mask].copy()
        test_df = df.loc[test_mask].copy()
        val_df = df.loc[val_mask].copy()
        split_mode = f"year_col={year_col}"
    else:
        n = len(df)
        n_train = int(round(n * 9 / 12))
        n_test = int(round(n * 2 / 12))
        train_df = df.iloc[:n_train].copy()
        test_df = df.iloc[n_train : n_train + n_test].copy()
        val_df = df.iloc[n_train + n_test :].copy()
        split_mode = "order_9_2_1_fallback"

    if len(train_df) == 0 or len(test_df) == 0 or len(val_df) == 0:
        raise ValueError(
            f"Split failed: train={len(train_df)}, test={len(test_df)}, val={len(val_df)}. "
            "Please check year column or input ordering."
        )
    return train_df, test_df, val_df, split_mode


def rmse(y_true, y_pred):
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def build_models():
    return {
        "LinearRegression": Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("model", LinearRegression()),
            ]
        ),
        "SVR": Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("model", SVR(C=10.0, epsilon=0.01, kernel="rbf")),
            ]
        ),
        "RandomForest": Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=600,
                        max_depth=None,
                        random_state=42,
                        n_jobs=1,
                    ),
                ),
            ]
        ),
        "XGBoost": Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "model",
                    XGBRegressor(
                        n_estimators=800,
                        max_depth=6,
                        learning_rate=0.03,
                        subsample=0.9,
                        colsample_bytree=0.9,
                        objective="reg:squarederror",
                        random_state=42,
                        n_jobs=1,
                        tree_method="hist",
                    ),
                ),
            ]
        ),
    }


def eval_one(model, X_train, y_train, X_test, y_test, X_val, y_val):
    model.fit(X_train, y_train)
    pred_train = model.predict(X_train)
    pred_test = model.predict(X_test)
    pred_val = model.predict(X_val)

    return {
        "R2_Train": r2_score(y_train, pred_train),
        "R2_Test": r2_score(y_test, pred_test),
        "R2_Val": r2_score(y_val, pred_val),
        "RMSE_Test": rmse(y_test, pred_test),
        "RMSE_Val": rmse(y_val, pred_val),
        "MAE_Test": mean_absolute_error(y_test, pred_test),
        "MAE_Val": mean_absolute_error(y_val, pred_val),
    }


def main():
    parser = argparse.ArgumentParser(description="Regression on NPQ dataset with R2 output")
    parser.add_argument("--xlsx", type=str, default=None, help="Path to xlsx. Default: first *.xlsx in cwd")
    parser.add_argument("--target", type=str, default="数据要素利用水平", help="Continuous target column")
    parser.add_argument("--year-col", type=str, default="年份", help="Year column name; fallback to order split if not found")
    parser.add_argument("--out-prefix", type=str, default="npq_regression_r2")
    parser.add_argument("--train-year-start", type=int, default=2011)
    parser.add_argument("--train-year-end", type=int, default=2019)
    parser.add_argument("--test-year-start", type=int, default=2020)
    parser.add_argument("--test-year-end", type=int, default=2021)
    parser.add_argument("--val-year", type=int, default=2022)
    args = parser.parse_args()

    if args.xlsx is None:
        xlsx_files = list(Path(".").glob("*.xlsx"))
        if not xlsx_files:
            raise FileNotFoundError("No .xlsx file found in current folder.")
        xlsx = xlsx_files[0]
    else:
        xlsx = Path(args.xlsx)

    df = load_xlsx(xlsx)

    if args.target not in df.columns:
        target_aliases = ["DataElem", "数据要素利用水平"]
        found = [c for c in target_aliases if c in df.columns]
        if found:
            args.target = found[0]
        else:
            raise ValueError(f"Target column '{args.target}' not found.")

    train_df, test_df, val_df, split_mode = split_by_time_or_order(
        df=df,
        year_col=args.year_col,
        train_year_start=args.train_year_start,
        train_year_end=args.train_year_end,
        test_year_start=args.test_year_start,
        test_year_end=args.test_year_end,
        val_year=args.val_year,
    )

    drop_cols = {
        args.target,
        args.year_col,
        "NPQ",
        "新质生产力类别",
        "股票代码",
    }
    numeric_cols = set(df.select_dtypes(include=[np.number]).columns.tolist())
    candidate_feature_cols = [c for c in df.columns if c not in drop_cols]

    def to_numeric_frame(frame: pd.DataFrame) -> pd.DataFrame:
        out = frame.copy()
        for c in out.columns:
            if out[c].dtype == object:
                out[c] = out[c].astype(str).str.strip()
            out[c] = pd.to_numeric(out[c], errors="coerce")
        return out

    X_train_num = to_numeric_frame(train_df[candidate_feature_cols])
    X_test_num = to_numeric_frame(test_df[candidate_feature_cols])
    X_val_num = to_numeric_frame(val_df[candidate_feature_cols])

    valid_feature_cols = [c for c in candidate_feature_cols if X_train_num[c].notna().sum() > 0]
    if len(valid_feature_cols) == 0:
        raise ValueError("No valid numeric features after cleaning.")

    X_train = X_train_num[valid_feature_cols]
    X_test = X_test_num[valid_feature_cols]
    X_val = X_val_num[valid_feature_cols]
    y_train = pd.to_numeric(train_df[args.target], errors="coerce")
    y_test = pd.to_numeric(test_df[args.target], errors="coerce")
    y_val = pd.to_numeric(val_df[args.target], errors="coerce")

    keep_train = y_train.notna()
    keep_test = y_test.notna()
    keep_val = y_val.notna()
    X_train, y_train = X_train.loc[keep_train], y_train.loc[keep_train]
    X_test, y_test = X_test.loc[keep_test], y_test.loc[keep_test]
    X_val, y_val = X_val.loc[keep_val], y_val.loc[keep_val]

    models = build_models()
    rows = []
    for name, model in models.items():
        metrics = eval_one(model, X_train, y_train, X_test, y_test, X_val, y_val)
        rows.append({"Model": name, **metrics})
        print(f"{name}: Test R2={metrics['R2_Test']:.4f}, Val R2={metrics['R2_Val']:.4f}")

    result_df = pd.DataFrame(rows).sort_values("R2_Val", ascending=False)
    result_df.insert(1, "SplitMode", split_mode)
    result_df.insert(2, "TrainN", len(X_train))
    result_df.insert(3, "TestN", len(X_test))
    result_df.insert(4, "ValN", len(X_val))

    out_csv = Path(f"{args.out_prefix}_summary.csv")
    result_df.to_csv(out_csv, index=False, encoding="utf-8-sig")

    print("Done.")
    print(f"Split mode: {split_mode}")
    print(f"Train/Test/Val sizes: {len(X_train)}/{len(X_test)}/{len(X_val)}")
    print(f"Saved: {out_csv.name}")


if __name__ == "__main__":
    main()
