from pathlib import Path

import pandas as pd
from sklearn.impute import SimpleImputer
from xgboost import XGBClassifier

import 运行_NPQ_七模型公司划分 as base


PROJECT_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = PROJECT_DIR.parents[1]
ROOT = PROJECT_DIR
DATA = WORKSPACE_ROOT / "01_数据与参考图" / "数据_20260813_原始.xlsx"
OUT_CSV = PROJECT_DIR / "04_结果表" / "结果_20260813数据4_XGBoost_类别不平衡对比.csv"
OUT_XLSX = PROJECT_DIR / "04_结果表" / "结果_20260813数据4_XGBoost_类别不平衡对比.xlsx"


def main():
    seed = 42
    base.set_seed(seed)
    df, stock_col, target_col, features = base.load_and_clean(DATA, target_name="GW")
    train, test, val, _ = base.find_valid_split(df, stock_col, target_col, seed)
    imputer = SimpleImputer(strategy="median")
    x_train = imputer.fit_transform(train[features])
    x_test = imputer.transform(test[features])
    x_val = imputer.transform(val[features])
    y_train = base.to_binary(train[target_col].to_numpy(), 2)
    y_test_raw = test[target_col].to_numpy()
    y_val_raw = val[target_col].to_numpy()
    weight = float((y_train == 0).sum() / max((y_train == 1).sum(), 1))

    common = dict(
        n_estimators=1000, max_depth=6, learning_rate=.03, subsample=.9,
        colsample_bytree=.9, reg_lambda=2.0, reg_alpha=1e-3,
        objective="binary:logistic", eval_metric="auc", random_state=seed,
        n_jobs=-1, tree_method="hist", device="cpu",
    )
    rows = []
    for label, spw in [("Before", 1.0), ("After", weight)]:
        model = XGBClassifier(**common, scale_pos_weight=spw)
        model.fit(x_train, y_train, verbose=False)
        p_val = model.predict_proba(x_val)[:, 1]
        p_test = model.predict_proba(x_test)[:, 1]
        threshold = base.find_best_threshold(y_val_raw, p_val, 2)
        metrics = base.evaluate_prob_metrics(y_test_raw, p_test, 2, threshold)
        rows.append({"Treatment": label, "scale_pos_weight": spw,
                     "Threshold": threshold, **metrics})

    out = pd.DataFrame(rows)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    out.to_excel(OUT_XLSX, index=False)
    print(f"Training negative/positive: {(y_train==0).sum()}/{(y_train==1).sum()}")
    print(out.to_string(index=False))
    print(OUT_CSV)
    print(OUT_XLSX)


if __name__ == "__main__":
    main()
