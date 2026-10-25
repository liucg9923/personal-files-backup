from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

import 运行_NPQ_七模型公司划分 as base


PROJECT_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = PROJECT_DIR.parents[1]
ROOT = PROJECT_DIR
DATA = WORKSPACE_ROOT / "01_数据与参考图" / "数据_20260813_原始.xlsx"
OUT = PROJECT_DIR / "06_运行摘要" / "校准_Brier_20260813数据4"
OUT.mkdir(exist_ok=True)
SEED = 42


def main():
    base.set_seed(SEED)
    device = base.resolve_device("auto")
    df, stock_col, target_col, feat_cols = base.load_and_clean(DATA, target_name="GW")
    tr, te, va, used_seed = base.find_valid_split(df, stock_col, target_col, SEED)

    imp = SimpleImputer(strategy="median")
    xtr = imp.fit_transform(tr[feat_cols])
    xte = imp.transform(te[feat_cols])
    xva = imp.transform(va[feat_cols])
    scaler = StandardScaler()
    xtr_s = scaler.fit_transform(xtr)
    xte_s = scaler.transform(xte)
    xva_s = scaler.transform(xva)
    ytr = base.to_binary(tr[target_col].to_numpy(), 2)
    yte = base.to_binary(te[target_col].to_numpy(), 2)
    yva = base.to_binary(va[target_col].to_numpy(), 2)
    xgb_scale_pos_weight = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))

    print(f"Rows train/test/val: {len(ytr)}/{len(yte)}/{len(yva)}; features: {len(feat_cols)}")
    print("Tuning BO-RF (30 trials)...")
    bo_params = base.tune_bo_rf(
        xtr, ytr, tr[stock_col].astype(str).to_numpy(), SEED, n_trials=30, n_jobs=-1
    )
    print("BO-RF params:", bo_params)

    models = {
        "LR": (LogisticRegression(C=1.0, max_iter=5000, class_weight="balanced"), xtr_s, xte_s),
        "SVM": (SVC(C=4.0, gamma="scale", probability=True, class_weight="balanced", random_state=SEED), xtr_s, xte_s),
        "KNN": (KNeighborsClassifier(n_neighbors=15, weights="distance", p=2), xtr_s, xte_s),
        "RF": (RandomForestClassifier(n_estimators=900, max_features="sqrt", min_samples_leaf=1,
                                      min_samples_split=2, max_depth=None, n_jobs=-1,
                                      random_state=SEED), xtr, xte),
        "BO-RF": (RandomForestClassifier(**bo_params), xtr, xte),
        "XGBoost": (XGBClassifier(n_estimators=1000, max_depth=6, learning_rate=.03,
                                  subsample=.9, colsample_bytree=.9, reg_lambda=2.0,
                                  reg_alpha=1e-3, objective="binary:logistic", eval_metric="auc",
                                  scale_pos_weight=xgb_scale_pos_weight,
                                  random_state=SEED, n_jobs=-1, tree_method="hist",
                                  device="cuda" if device.type == "cuda" else "cpu"), xtr, xte),
    }

    probs = {}
    for name, (model, train_x, test_x) in models.items():
        print("Training", name)
        model.fit(train_x, ytr)
        probs[name] = model.predict_proba(test_x)[:, 1]

    print("Training CNN")
    cnn = base.train_cnn(xtr_s, ytr, xva_s, yva, device=device, epochs=100,
                         batch_size=64, patience=10, conv_channels=32, fc_units=128,
                         dropout_rate=.35, learning_rate=8e-4, weight_decay=5e-5)
    probs["CNN"] = base.predict_cnn_prob(cnn, xte_s, device)

    order = ["LR", "SVM", "KNN", "CNN", "BO-RF", "RF", "XGBoost"]
    colors = ["#3767B1", "#E45756", "#54A24B", "#B279A2", "#F28E2B", "#59A5D8", "#8C2D04"]
    score_rows, curve_rows = [], []
    pred = pd.DataFrame({"Actual_GW": yte})

    for name in order:
        p = np.clip(probs[name], 0, 1)
        pred[f"Prob_{name}"] = p
        brier = brier_score_loss(yte, p)
        auc = roc_auc_score(yte, p)
        score_rows.append({"Model": name, "Brier Score": brier, "AUC": auc})
        frac, mean = calibration_curve(yte, p, n_bins=10, strategy="quantile")
        for b, (mp, fp) in enumerate(zip(mean, frac), 1):
            curve_rows.append({"Model": name, "Bin": b, "Mean predicted probability": mp,
                               "Observed positive fraction": fp})

    scores = pd.DataFrame(score_rows)
    curves = pd.DataFrame(curve_rows)
    scores.to_csv(OUT / "Brier_Score_results.csv", index=False, encoding="utf-8-sig")
    curves.to_csv(OUT / "Calibration_curve_bins.csv", index=False, encoding="utf-8-sig")
    pred.to_csv(OUT / "Test_probabilities.csv", index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT / "Calibration_Brier_results.xlsx", engine="openpyxl") as w:
        scores.to_excel(w, sheet_name="Brier Score", index=False)
        curves.to_excel(w, sheet_name="Calibration bins", index=False)

    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"]})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.3), gridspec_kw={"width_ratios": [1.18, .82]})
    ax1.plot([0, 1], [0, 1], "--", color="#777777", lw=1.2, label="Perfect calibration")
    for name, color in zip(order, colors):
        d = curves[curves.Model == name]
        score = scores.loc[scores.Model == name, "Brier Score"].iloc[0]
        ax1.plot(d["Mean predicted probability"], d["Observed positive fraction"],
                 marker="o", ms=4.2, lw=1.5, color=color, label=f"{name} ({score:.4f})")
    ax1.set(xlim=(0, 1), ylim=(0, 1), xlabel="Mean predicted probability",
            ylabel="Observed positive fraction", title="Calibration curves")
    ax1.grid(alpha=.22)
    ax1.legend(title="Model (Brier Score)", fontsize=8, title_fontsize=8, loc="upper left")

    ranked = scores.sort_values("Brier Score", ascending=True)
    cmap = dict(zip(order, colors))
    bars = ax2.barh(ranked.Model, ranked["Brier Score"], color=[cmap[x] for x in ranked.Model])
    ax2.invert_yaxis()
    ax2.set_xlabel("Brier Score (lower is better)")
    ax2.set_title("Brier Score comparison")
    ax2.grid(axis="x", alpha=.22)
    xmax = ranked["Brier Score"].max() * 1.22
    ax2.set_xlim(0, xmax)
    for bar, value in zip(bars, ranked["Brier Score"]):
        ax2.text(value + xmax*.012, bar.get_y()+bar.get_height()/2, f"{value:.4f}", va="center", fontsize=9)

    fig.tight_layout(w_pad=3.0)
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"Calibration_Curve_Brier_Score.{ext}", dpi=300 if ext == "png" else None,
                    bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(scores.sort_values("Brier Score").to_string(index=False))
    print("Saved to", OUT)


if __name__ == "__main__":
    main()
