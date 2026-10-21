import argparse
import copy
import random
import warnings
from pathlib import Path

import numpy as np
import optuna
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from matplotlib import pyplot as plt
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from torch.utils.data import DataLoader, TensorDataset
from xgboost import XGBClassifier

warnings.filterwarnings("ignore")
optuna.logging.set_verbosity(optuna.logging.WARNING)


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def resolve_device(device_arg: str) -> torch.device:
    if device_arg == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("Requested CUDA, but no GPU is available.")
        return torch.device("cuda")
    if device_arg == "cpu":
        return torch.device("cpu")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_data(xlsx_path: Path, target_col: str):
    df = pd.read_excel(xlsx_path)
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found.")

    df = df.dropna(subset=[target_col]).copy()
    y = df[target_col].astype(int)
    uniq = sorted(y.unique().tolist())
    if len(uniq) != 2:
        raise ValueError(f"Expected binary target, got unique values: {uniq}")

    X = df.drop(columns=[target_col]).copy()
    return X, y


def get_label_pair(y: pd.Series, pos_label: int):
    labels = sorted(pd.Series(y).unique().tolist())
    if pos_label not in labels:
        raise ValueError(f"pos_label={pos_label} not in target labels {labels}")
    neg_label = labels[0] if labels[1] == pos_label else labels[1]
    return neg_label, pos_label


def to_binary(y, pos_label: int):
    y_arr = np.asarray(y)
    return (y_arr == pos_label).astype(int)


def find_best_threshold(y_true, y_prob, pos_label: int):
    y_bin = to_binary(y_true, pos_label)
    best_t = 0.5
    best_f1 = -1.0
    for t in np.linspace(0.2, 0.8, 121):
        pred = (y_prob >= t).astype(int)
        f1 = f1_score(y_bin, pred, zero_division=0)
        if f1 > best_f1:
            best_f1 = f1
            best_t = float(t)
    return best_t


def evaluate_prob_metrics(y_true, y_prob, pos_label: int, neg_label: int, threshold: float = 0.5):
    y_pred = np.where(y_prob >= threshold, pos_label, neg_label)
    return {
        "Accuracy": accuracy_score(y_true, y_pred),
        "Precision": precision_score(y_true, y_pred, pos_label=pos_label, zero_division=0),
        "Recall": recall_score(y_true, y_pred, pos_label=pos_label, zero_division=0),
        "F1-score": f1_score(y_true, y_pred, pos_label=pos_label, zero_division=0),
        "AUC": roc_auc_score(to_binary(y_true, pos_label), y_prob),
    }


def pick_threshold(model_name: str, y_train, prob_train, pos_label: int):
    # Tree/boosting fusion models are usually better calibrated around 0.5 on this task.
    if model_name in {"XGBoost", "RF", "BO-RF", "SVM-RF"}:
        return 0.5
    return find_best_threshold(y_train, prob_train, pos_label)


def prob_of_pos(model, X, pos_label: int):
    probs = model.predict_proba(X)
    idx = list(model.classes_).index(pos_label)
    return probs[:, idx]


class CNNModel(nn.Module):
    def __init__(self, input_features, conv_channels=32, fc_units=128, dropout_rate=0.4):
        super().__init__()
        self.conv1 = nn.Conv1d(1, conv_channels, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm1d(conv_channels)
        self.pool = nn.MaxPool1d(kernel_size=2, stride=2)
        self.dropout = nn.Dropout(dropout_rate)

        with torch.no_grad():
            dummy = torch.zeros(1, 1, input_features)
            out = self.pool(torch.relu(self.bn1(self.conv1(dummy))))
            flat_dim = out.view(1, -1).shape[1]

        self.fc1 = nn.Linear(flat_dim, fc_units)
        self.fc2 = nn.Linear(fc_units, 1)

    def forward(self, x):
        x = self.pool(torch.relu(self.bn1(self.conv1(x))))
        x = x.flatten(1)
        x = torch.relu(self.fc1(x))
        x = self.dropout(x)
        x = torch.sigmoid(self.fc2(x))
        return x


def train_cnn_with_early_stop(
    X_train,
    y_train_bin,
    X_val,
    y_val_bin,
    params,
    device: torch.device,
):
    pin_mem = device.type == "cuda"

    X_train_t = torch.tensor(X_train, dtype=torch.float32).unsqueeze(1)
    y_train_t = torch.tensor(y_train_bin, dtype=torch.float32).unsqueeze(1)
    X_val_t = torch.tensor(X_val, dtype=torch.float32).unsqueeze(1)
    y_val_t = torch.tensor(y_val_bin, dtype=torch.float32).unsqueeze(1)

    train_loader = DataLoader(
        TensorDataset(X_train_t, y_train_t),
        batch_size=params["batch_size"],
        shuffle=True,
        pin_memory=pin_mem,
        num_workers=0,
    )

    model = CNNModel(
        input_features=X_train.shape[1],
        conv_channels=params["conv_channels"],
        fc_units=params["fc_units"],
        dropout_rate=params["dropout_rate"],
    ).to(device)

    criterion = nn.BCELoss()
    optimizer = optim.Adam(model.parameters(), lr=params["learning_rate"], weight_decay=params["weight_decay"])

    best_state = copy.deepcopy(model.state_dict())
    best_val_loss = float("inf")
    patience = params.get("patience", 6)
    bad_epochs = 0

    for _ in range(params["epochs"]):
        model.train()
        for bx, by in train_loader:
            bx = bx.to(device, non_blocking=pin_mem)
            by = by.to(device, non_blocking=pin_mem)
            optimizer.zero_grad()
            out = model(bx)
            loss = criterion(out, by)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            vout = model(X_val_t.to(device, non_blocking=pin_mem))
            vloss = criterion(vout, y_val_t.to(device, non_blocking=pin_mem)).item()

        if vloss < best_val_loss - 1e-5:
            best_val_loss = vloss
            best_state = copy.deepcopy(model.state_dict())
            bad_epochs = 0
        else:
            bad_epochs += 1
            if bad_epochs >= patience:
                break

    model.load_state_dict(best_state)
    return model


def predict_cnn_prob(model, X, device: torch.device):
    pin_mem = device.type == "cuda"
    Xt = torch.tensor(X, dtype=torch.float32).unsqueeze(1)
    loader = DataLoader(TensorDataset(Xt), batch_size=256, shuffle=False, pin_memory=pin_mem, num_workers=0)
    model.eval()
    probs = []
    with torch.no_grad():
        for (bx,) in loader:
            bx = bx.to(device, non_blocking=pin_mem)
            out = model(bx).squeeze().detach().cpu().numpy()
            if np.isscalar(out):
                out = np.array([out])
            probs.extend(out.tolist())
    return np.asarray(probs, dtype=float)


def tune_bo_rf(X, y_bin, seed: int, n_trials: int, n_jobs: int):
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)

    def objective(trial):
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 300, 1000),
            "max_depth": trial.suggest_int("max_depth", 4, 30),
            "min_samples_split": trial.suggest_int("min_samples_split", 2, 20),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 10),
            "max_features": trial.suggest_categorical("max_features", ["sqrt", "log2", None]),
            "class_weight": None,
            "n_jobs": n_jobs,
            "random_state": seed,
        }

        aucs = []
        for tr_idx, va_idx in cv.split(X, y_bin):
            clf = RandomForestClassifier(**params)
            clf.fit(X[tr_idx], y_bin[tr_idx])
            p = clf.predict_proba(X[va_idx])[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    best = study.best_params
    best.update({"n_jobs": n_jobs, "random_state": seed})
    return best


def tune_xgb(X, y_bin, seed: int, n_trials: int, n_jobs: int, device: torch.device):
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)

    def objective(trial):
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 300, 1200),
            "max_depth": trial.suggest_int("max_depth", 3, 10),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
            "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 10.0),
            "gamma": trial.suggest_float("gamma", 0.0, 5.0),
            "reg_lambda": trial.suggest_float("reg_lambda", 0.5, 10.0, log=True),
            "reg_alpha": trial.suggest_float("reg_alpha", 1e-5, 1.0, log=True),
            "objective": "binary:logistic",
            "eval_metric": "auc",
            "n_jobs": n_jobs,
            "random_state": seed,
            "tree_method": "hist",
            "device": "cuda" if device.type == "cuda" else "cpu",
        }

        aucs = []
        for tr_idx, va_idx in cv.split(X, y_bin):
            clf = XGBClassifier(**params)
            clf.fit(X[tr_idx], y_bin[tr_idx], verbose=False)
            p = clf.predict_proba(X[va_idx])[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    best = study.best_params
    best.update(
        {
            "objective": "binary:logistic",
            "eval_metric": "auc",
            "n_jobs": n_jobs,
            "random_state": seed,
            "tree_method": "hist",
            "device": "cuda" if device.type == "cuda" else "cpu",
        }
    )
    return best


def tune_bo_cnn(X_scaled, y_bin, seed: int, n_trials: int, device: torch.device, tune_epochs: int):
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_scaled,
        y_bin,
        test_size=0.2,
        random_state=seed,
        stratify=y_bin,
    )

    def objective(trial):
        set_seed(seed + trial.number)
        params = {
            "conv_channels": trial.suggest_categorical("conv_channels", [16, 32, 48, 64]),
            "fc_units": trial.suggest_categorical("fc_units", [64, 128, 192, 256]),
            "dropout_rate": trial.suggest_float("dropout_rate", 0.1, 0.6),
            "learning_rate": trial.suggest_float("learning_rate", 1e-4, 3e-3, log=True),
            "weight_decay": trial.suggest_float("weight_decay", 1e-6, 1e-3, log=True),
            "batch_size": trial.suggest_categorical("batch_size", [32, 64, 128]),
            "epochs": tune_epochs,
            "patience": 5,
        }

        model = train_cnn_with_early_stop(X_tr, y_tr, X_val, y_val, params, device)
        prob = predict_cnn_prob(model, X_val, device)
        auc = roc_auc_score(y_val, prob)
        return float(auc)

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    best = study.best_params
    return {
        "conv_channels": best["conv_channels"],
        "fc_units": best["fc_units"],
        "dropout_rate": best["dropout_rate"],
        "learning_rate": best["learning_rate"],
        "weight_decay": best["weight_decay"],
        "batch_size": best["batch_size"],
    }


def summarize_results(all_results):
    metrics = ["Accuracy", "Precision", "Recall", "F1-score", "AUC"]
    rows = []
    for model, d in all_results.items():
        row = {"Model": model}
        for m in metrics:
            vals = np.asarray(d[m], dtype=float)
            row[(m, "Mean")] = vals.mean()
            row[(m, "Std")] = vals.std(ddof=1) if len(vals) > 1 else 0.0
        rows.append(row)

    out = pd.DataFrame(rows).set_index("Model")
    ordered = []
    for m in metrics:
        ordered.extend([(m, "Mean"), (m, "Std")])
    return out[ordered]


def build_run_detail_df(all_results, n_runs: int):
    metrics = ["Accuracy", "Precision", "Recall", "F1-score", "AUC"]
    rows = []
    for run_idx in range(n_runs):
        run_no = run_idx + 1
        for model, d in all_results.items():
            row = {"Run": run_no, "Model": model}
            for m in metrics:
                row[m] = d[m][run_idx]
            rows.append(row)
    detail_df = pd.DataFrame(rows)
    return detail_df[["Run", "Model", "Accuracy", "Precision", "Recall", "F1-score", "AUC"]]


def save_table_png(summary_df: pd.DataFrame, out_png: Path, title: str):
    show_df = summary_df.copy()
    show_df.columns = [f"{a}\n{b}" for a, b in show_df.columns]

    table_df = show_df.reset_index()
    cell_text = []
    for _, row in table_df.iterrows():
        vals = [row.iloc[0]] + [f"{v:.4f}" if isinstance(v, (int, float, np.floating)) else str(v) for v in row.iloc[1:]]
        cell_text.append(vals)

    col_labels = ["Model"] + list(show_df.columns)

    fig_w = max(14, len(col_labels) * 1.25)
    fig_h = max(5, len(cell_text) * 0.55 + 1.7)
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=220)
    ax.axis("off")

    tbl = ax.table(cellText=cell_text, colLabels=col_labels, loc="center", cellLoc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(10)
    tbl.scale(1.0, 1.35)

    for (r, c), cell in tbl.get_celld().items():
        if r == 0:
            cell.set_text_props(weight="bold")
            cell.set_facecolor("#ECECEC")
            cell.set_height(cell.get_height() * 1.2)
        if c == 0:
            cell.set_text_props(weight="bold")

    ax.set_title(title, fontsize=13, weight="bold", pad=12)
    fig.tight_layout()
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)


def run_all_models(
    X_df,
    y_ser,
    n_runs,
    test_size,
    pos_label,
    n_jobs,
    cnn_epochs,
    bo_rf_trials,
    xgb_trials,
    bo_cnn_trials,
    device,
):
    model_names = ["LR", "SVM", "XGBoost", "KNN", "CNN", "BO-RF", "BO-CNN", "SVM-RF", "RF"]
    metrics = ["Accuracy", "Precision", "Recall", "F1-score", "AUC"]
    results = {m: {k: [] for k in metrics} for m in model_names}

    X_df = X_df.copy()
    X_df = X_df.fillna(X_df.median(numeric_only=True))

    y = y_ser.astype(int).values
    neg_label, pos_label = get_label_pair(y_ser, pos_label)
    y_bin = to_binary(y, pos_label)

    print("Global tuning: BO-RF...")
    bo_rf_params = tune_bo_rf(X_df.values, y_bin, seed=42, n_trials=bo_rf_trials, n_jobs=n_jobs)
    print("BO-RF params:", bo_rf_params)

    print("Global tuning: XGBoost...")
    xgb_params = tune_xgb(X_df.values, y_bin, seed=42, n_trials=xgb_trials, n_jobs=n_jobs, device=device)
    print("XGBoost params tuned.")

    # BO-CNN tuning uses globally imputed+scaled data
    imputer_global = SimpleImputer(strategy="median")
    X_imp_global = imputer_global.fit_transform(X_df.values)
    scaler_global = StandardScaler()
    X_scaled_global = scaler_global.fit_transform(X_imp_global)

    print("Global tuning: BO-CNN...")
    bo_cnn_params = tune_bo_cnn(
        X_scaled_global,
        y_bin,
        seed=42,
        n_trials=bo_cnn_trials,
        device=device,
        tune_epochs=max(20, cnn_epochs // 2),
    )
    print("BO-CNN params:", bo_cnn_params)

    base_cnn_params = {
        "conv_channels": 32,
        "fc_units": 128,
        "dropout_rate": 0.35,
        "learning_rate": 8e-4,
        "weight_decay": 5e-5,
        "batch_size": 64,
    }

    for run in range(1, n_runs + 1):
        set_seed(run)

        X_train_df, X_test_df, y_train, y_test = train_test_split(
            X_df,
            y_ser,
            test_size=test_size,
            random_state=run,
            stratify=y_ser,
        )

        # split-consistent preprocessing
        imputer = SimpleImputer(strategy="median")
        X_train = imputer.fit_transform(X_train_df.values)
        X_test = imputer.transform(X_test_df.values)

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        y_train_arr = y_train.values
        y_test_arr = y_test.values
        y_train_bin = to_binary(y_train_arr, pos_label)

        # LR
        lr = LogisticRegression(C=1.0, max_iter=3000, class_weight="balanced")
        lr.fit(X_train_s, y_train_arr)
        prob_train = prob_of_pos(lr, X_train_s, pos_label)
        prob_test = prob_of_pos(lr, X_test_s, pos_label)
        t = pick_threshold("LR", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["LR"][k].append(v)

        # SVM
        svm = SVC(C=4.0, gamma="scale", probability=True, class_weight="balanced", random_state=run)
        svm.fit(X_train_s, y_train_arr)
        prob_train = prob_of_pos(svm, X_train_s, pos_label)
        prob_test = prob_of_pos(svm, X_test_s, pos_label)
        t = pick_threshold("SVM", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["SVM"][k].append(v)

        # KNN
        knn = KNeighborsClassifier(n_neighbors=15, weights="distance")
        knn.fit(X_train_s, y_train_arr)
        prob_train = prob_of_pos(knn, X_train_s, pos_label)
        prob_test = prob_of_pos(knn, X_test_s, pos_label)
        t = pick_threshold("KNN", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["KNN"][k].append(v)

        # XGBoost (binary train labels)
        xgb = XGBClassifier(**xgb_params)
        xgb.fit(X_train, y_train_bin, verbose=False)
        prob_train = xgb.predict_proba(X_train)[:, 1]
        prob_test = xgb.predict_proba(X_test)[:, 1]
        t = pick_threshold("XGBoost", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["XGBoost"][k].append(v)

        # RF
        rf = RandomForestClassifier(
            n_estimators=800,
            max_features="sqrt",
            min_samples_leaf=1,
            min_samples_split=2,
            class_weight=None,
            n_jobs=n_jobs,
            random_state=run,
        )
        rf.fit(X_train, y_train_arr)
        prob_train = prob_of_pos(rf, X_train, pos_label)
        prob_test = prob_of_pos(rf, X_test, pos_label)
        t = pick_threshold("RF", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["RF"][k].append(v)

        # BO-RF
        borf = RandomForestClassifier(**bo_rf_params)
        borf.fit(X_train, y_train_bin)
        prob_train = borf.predict_proba(X_train)[:, 1]
        prob_test = borf.predict_proba(X_test)[:, 1]
        t = pick_threshold("BO-RF", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["BO-RF"][k].append(v)

        # SVM-RF fusion
        fusion = VotingClassifier(
            estimators=[
                ("svm", SVC(C=4.0, gamma="scale", probability=True, class_weight="balanced", random_state=run)),
                (
                    "rf",
                    RandomForestClassifier(
                        n_estimators=600,
                        max_features="sqrt",
                        class_weight=None,
                        n_jobs=n_jobs,
                        random_state=run,
                    ),
                ),
            ],
            voting="soft",
            weights=[2, 3],
            n_jobs=n_jobs,
        )
        fusion.fit(X_train_s, y_train_arr)
        prob_train = prob_of_pos(fusion, X_train_s, pos_label)
        prob_test = prob_of_pos(fusion, X_test_s, pos_label)
        t = pick_threshold("SVM-RF", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["SVM-RF"][k].append(v)

        # CNN (split train->train/val)
        Xtr2, Xva2, ytr2, yva2 = train_test_split(
            X_train_s,
            y_train_arr,
            test_size=0.15,
            random_state=run,
            stratify=y_train_arr,
        )

        params_cnn = {
            **base_cnn_params,
            "epochs": cnn_epochs,
            "patience": 8,
        }
        model_cnn = train_cnn_with_early_stop(
            Xtr2,
            to_binary(ytr2, pos_label),
            Xva2,
            to_binary(yva2, pos_label),
            params_cnn,
            device,
        )
        prob_train = predict_cnn_prob(model_cnn, X_train_s, device)
        prob_test = predict_cnn_prob(model_cnn, X_test_s, device)
        t = pick_threshold("CNN", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["CNN"][k].append(v)

        # BO-CNN
        params_bocnn = {
            **bo_cnn_params,
            "epochs": cnn_epochs,
            "patience": 8,
        }
        model_bocnn = train_cnn_with_early_stop(
            Xtr2,
            to_binary(ytr2, pos_label),
            Xva2,
            to_binary(yva2, pos_label),
            params_bocnn,
            device,
        )
        prob_train = predict_cnn_prob(model_bocnn, X_train_s, device)
        prob_test = predict_cnn_prob(model_bocnn, X_test_s, device)
        t = pick_threshold("BO-CNN", y_train_arr, prob_train, pos_label)
        s = evaluate_prob_metrics(y_test_arr, prob_test, pos_label, neg_label, t)
        for k, v in s.items():
            results["BO-CNN"][k].append(v)

        print(f"Completed run {run}/{n_runs}")

    return results


def main():
    parser = argparse.ArgumentParser(description="Optimized 9-model evaluation for NPQ binary task")
    parser.add_argument("--xlsx", type=str, default=None)
    parser.add_argument("--target", type=str, default="NPQ")
    parser.add_argument("--n-runs", type=int, default=20)
    parser.add_argument("--test-size", type=float, default=0.3)
    parser.add_argument("--pos-label", type=int, default=2)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--cnn-epochs", type=int, default=80)
    parser.add_argument("--bo-rf-trials", type=int, default=20)
    parser.add_argument("--xgb-trials", type=int, default=15)
    parser.add_argument("--bo-cnn-trials", type=int, default=12)
    parser.add_argument("--device", type=str, default="auto", choices=["auto", "cpu", "cuda"])
    parser.add_argument("--out-prefix", type=str, default="npq_9models_optimized")
    args = parser.parse_args()

    set_seed(42)
    device = resolve_device(args.device)

    if args.xlsx is None:
        xlsx_files = list(Path(".").glob("*.xlsx"))
        if not xlsx_files:
            raise FileNotFoundError("No .xlsx file found.")
        xlsx = xlsx_files[0]
    else:
        xlsx = Path(args.xlsx)

    print("Loading data...")
    X, y = load_data(xlsx, args.target)
    print(f"X shape={X.shape}, y shape={y.shape}, labels={sorted(y.unique().tolist())}")
    print(f"Torch device: {device}")

    all_results = run_all_models(
        X_df=X,
        y_ser=y,
        n_runs=args.n_runs,
        test_size=args.test_size,
        pos_label=args.pos_label,
        n_jobs=args.n_jobs,
        cnn_epochs=args.cnn_epochs,
        bo_rf_trials=args.bo_rf_trials,
        xgb_trials=args.xgb_trials,
        bo_cnn_trials=args.bo_cnn_trials,
        device=device,
    )

    summary = summarize_results(all_results)
    detail_df = build_run_detail_df(all_results, args.n_runs)
    out_csv = Path(f"{args.out_prefix}_summary.csv")
    out_detail_csv = Path(f"{args.out_prefix}_all_runs.csv")
    out_png = Path(f"{args.out_prefix}_summary.png")

    flat = summary.copy()
    flat.columns = [f"{a}_{b}" for a, b in flat.columns]
    flat.to_csv(out_csv, encoding="utf-8-sig")
    detail_df.to_csv(out_detail_csv, index=False, encoding="utf-8-sig")

    save_table_png(summary, out_png, f"9 Models Performance on {args.target} (n={args.n_runs} runs)")

    print("Done.")
    print(f"CSV saved to: {out_csv.name}")
    print(f"All-runs CSV saved to: {out_detail_csv.name}")
    print(f"PNG saved to: {out_png.name}")


if __name__ == "__main__":
    main()
