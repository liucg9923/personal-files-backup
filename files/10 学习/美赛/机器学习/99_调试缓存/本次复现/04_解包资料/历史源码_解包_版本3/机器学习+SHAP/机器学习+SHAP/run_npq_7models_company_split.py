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
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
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


def load_and_clean(xlsx_path: Path, drop_year_feature: bool = False, target_name: str | None = None):
    df = pd.read_excel(xlsx_path).copy()
    cols = list(df.columns)
    stock_col = cols[0]
    year_col = cols[1]
    target_col = target_name if target_name is not None else cols[-1]
    if target_col not in cols:
        raise KeyError(f"Target column not found: {target_col}")

    df[target_col] = pd.to_numeric(df[target_col], errors="coerce")
    # The original script uses labels 1/2 internally. Accept a conventional
    # 0/1 target by mapping it to the same internal representation.
    observed = set(df[target_col].dropna().unique())
    if observed and observed.issubset({0, 1}):
        df[target_col] = df[target_col] + 1
    df = df[df[target_col].isin([1, 2])].copy()
    df[target_col] = df[target_col].astype(int)
    df[stock_col] = df[stock_col].astype(str).str.strip()

    drop_cols = {stock_col, target_col}
    if drop_year_feature:
        drop_cols.add(year_col)
    feat_cols = [c for c in cols if c not in drop_cols]
    for c in feat_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    feat_cols = [c for c in feat_cols if df[c].notna().sum() > 0]

    return df, stock_col, target_col, feat_cols


def split_by_company(df: pd.DataFrame, stock_col: str, seed: int, train_ratio=0.7, test_ratio=0.2):
    firms = pd.Series(df[stock_col].unique()).sort_values().to_numpy()
    rng = np.random.default_rng(seed)
    firms = rng.permutation(firms)

    n = len(firms)
    n_train = int(round(n * train_ratio))
    n_test = int(round(n * test_ratio))
    if n_train + n_test >= n:
        n_test = max(1, n_test - 1)
    train_firms = set(firms[:n_train])
    test_firms = set(firms[n_train : n_train + n_test])
    val_firms = set(firms[n_train + n_test :])

    tr = df[df[stock_col].isin(train_firms)].copy()
    te = df[df[stock_col].isin(test_firms)].copy()
    va = df[df[stock_col].isin(val_firms)].copy()
    return tr, te, va


def find_valid_split(df: pd.DataFrame, stock_col: str, target_col: str, base_seed: int, max_tries=120):
    for i in range(max_tries):
        seed = base_seed + i
        tr, te, va = split_by_company(df, stock_col, seed)
        ok = (
            len(tr) > 0
            and len(te) > 0
            and len(va) > 0
            and tr[target_col].nunique() == 2
            and te[target_col].nunique() == 2
            and va[target_col].nunique() == 2
        )
        if ok:
            return tr, te, va, seed
    raise RuntimeError("Could not find a valid 7:2:1 company split with both classes in all subsets.")


def to_binary(y, pos_label=2):
    y = np.asarray(y)
    return (y == pos_label).astype(int)


def find_best_threshold(y_true, y_prob, pos_label=2):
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


def evaluate_prob_metrics(y_true, y_prob, pos_label=2, threshold=0.5):
    y_pred = np.where(y_prob >= threshold, pos_label, 1)
    return {
        "Accuracy": accuracy_score(y_true, y_pred),
        "Precision": precision_score(y_true, y_pred, pos_label=pos_label, zero_division=0),
        "Recall": recall_score(y_true, y_pred, pos_label=pos_label, zero_division=0),
        "F1-score": f1_score(y_true, y_pred, pos_label=pos_label, zero_division=0),
        "AUC": roc_auc_score(to_binary(y_true, pos_label), y_prob),
    }


def prob_of_pos(model, X, pos_label=2):
    probs = model.predict_proba(X)
    idx = list(model.classes_).index(pos_label)
    return probs[:, idx]


def get_group_cv(seed: int, n_splits: int = 3):
    try:
        from sklearn.model_selection import StratifiedGroupKFold

        cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        return cv, True
    except Exception:
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        return cv, False


def fold_preprocess(X_train, X_valid, scale: bool):
    imputer = SimpleImputer(strategy="median")
    Xtr = imputer.fit_transform(X_train)
    Xva = imputer.transform(X_valid)
    if scale:
        scaler = StandardScaler()
        Xtr = scaler.fit_transform(Xtr)
        Xva = scaler.transform(Xva)
    return Xtr, Xva


def tune_lr(X, y_bin, groups, seed: int, n_trials: int):
    cv, use_groups = get_group_cv(seed)

    def objective(trial):
        c = trial.suggest_float("C", 1e-3, 50.0, log=True)
        aucs = []
        splitter = cv.split(X, y_bin, groups=groups) if use_groups else cv.split(X, y_bin)
        for tr_idx, va_idx in splitter:
            Xtr, Xva = fold_preprocess(X[tr_idx], X[va_idx], scale=True)
            clf = LogisticRegression(C=c, max_iter=4000, class_weight="balanced")
            clf.fit(Xtr, y_bin[tr_idx])
            p = clf.predict_proba(Xva)[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return {"C": study.best_params["C"]}


def tune_svm(X, y_bin, groups, seed: int, n_trials: int):
    cv, use_groups = get_group_cv(seed)

    def objective(trial):
        c = trial.suggest_float("C", 0.1, 100.0, log=True)
        gamma = trial.suggest_float("gamma", 1e-4, 1.0, log=True)
        aucs = []
        splitter = cv.split(X, y_bin, groups=groups) if use_groups else cv.split(X, y_bin)
        for tr_idx, va_idx in splitter:
            Xtr, Xva = fold_preprocess(X[tr_idx], X[va_idx], scale=True)
            clf = SVC(C=c, gamma=gamma, probability=True, class_weight="balanced", random_state=seed)
            clf.fit(Xtr, y_bin[tr_idx])
            p = clf.predict_proba(Xva)[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return study.best_params


def tune_knn(X, y_bin, groups, seed: int, n_trials: int):
    cv, use_groups = get_group_cv(seed)

    def objective(trial):
        n_neighbors = trial.suggest_int("n_neighbors", 5, 61, step=2)
        weights = trial.suggest_categorical("weights", ["uniform", "distance"])
        p_metric = trial.suggest_categorical("p", [1, 2])
        aucs = []
        splitter = cv.split(X, y_bin, groups=groups) if use_groups else cv.split(X, y_bin)
        for tr_idx, va_idx in splitter:
            Xtr, Xva = fold_preprocess(X[tr_idx], X[va_idx], scale=True)
            clf = KNeighborsClassifier(n_neighbors=n_neighbors, weights=weights, p=p_metric)
            clf.fit(Xtr, y_bin[tr_idx])
            p = clf.predict_proba(Xva)[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return study.best_params


def tune_rf(X, y_bin, groups, seed: int, n_trials: int, n_jobs: int):
    cv, use_groups = get_group_cv(seed)

    def objective(trial):
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 500, 1400),
            "max_depth": trial.suggest_int("max_depth", 4, 40),
            "min_samples_split": trial.suggest_int("min_samples_split", 2, 24),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 12),
            "max_features": trial.suggest_categorical("max_features", ["sqrt", "log2", None]),
            "n_jobs": n_jobs,
            "random_state": seed,
        }
        aucs = []
        splitter = cv.split(X, y_bin, groups=groups) if use_groups else cv.split(X, y_bin)
        for tr_idx, va_idx in splitter:
            Xtr, Xva = fold_preprocess(X[tr_idx], X[va_idx], scale=False)
            clf = RandomForestClassifier(**params)
            clf.fit(Xtr, y_bin[tr_idx])
            p = clf.predict_proba(Xva)[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    best = study.best_params
    best.update({"n_jobs": n_jobs, "random_state": seed})
    return best


def tune_xgb(X, y_bin, groups, seed: int, n_trials: int, n_jobs: int, device: torch.device):
    cv, use_groups = get_group_cv(seed)

    def objective(trial):
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 400, 1400),
            "max_depth": trial.suggest_int("max_depth", 3, 10),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
            "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 10.0),
            "gamma": trial.suggest_float("gamma", 0.0, 4.0),
            "reg_lambda": trial.suggest_float("reg_lambda", 0.5, 12.0, log=True),
            "reg_alpha": trial.suggest_float("reg_alpha", 1e-5, 1.0, log=True),
            "objective": "binary:logistic",
            "eval_metric": "auc",
            "n_jobs": n_jobs,
            "random_state": seed,
            "tree_method": "hist",
            "device": "cuda" if device.type == "cuda" else "cpu",
        }
        aucs = []
        splitter = cv.split(X, y_bin, groups=groups) if use_groups else cv.split(X, y_bin)
        for tr_idx, va_idx in splitter:
            Xtr, Xva = fold_preprocess(X[tr_idx], X[va_idx], scale=False)
            clf = XGBClassifier(**params)
            clf.fit(Xtr, y_bin[tr_idx], verbose=False)
            p = clf.predict_proba(Xva)[:, 1]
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


def tune_bo_rf(X, y_bin, groups, seed: int, n_trials: int, n_jobs: int):
    try:
        from sklearn.model_selection import StratifiedGroupKFold

        cv = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=seed)
        split_iter = lambda: cv.split(X, y_bin, groups=groups)
        use_groups = True
    except Exception:
        cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)
        split_iter = lambda: cv.split(X, y_bin)
        use_groups = False

    def objective(trial):
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 400, 1200),
            "max_depth": trial.suggest_int("max_depth", 4, 30),
            "min_samples_split": trial.suggest_int("min_samples_split", 2, 20),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 10),
            "max_features": trial.suggest_categorical("max_features", ["sqrt", "log2", None]),
            "class_weight": None,
            "n_jobs": n_jobs,
            "random_state": seed,
        }
        aucs = []
        for idx in split_iter():
            tr_idx, va_idx = idx
            clf = RandomForestClassifier(**params)
            clf.fit(X[tr_idx], y_bin[tr_idx])
            p = clf.predict_proba(X[va_idx])[:, 1]
            aucs.append(roc_auc_score(y_bin[va_idx], p))
        return float(np.mean(aucs))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    best = study.best_params
    best.update({"n_jobs": n_jobs, "random_state": seed})
    if use_groups:
        best["class_weight"] = None
    return best


class CNNModel(nn.Module):
    def __init__(self, input_features, conv_channels=32, fc_units=128, dropout_rate=0.35):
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


def train_cnn(
    X_train,
    y_train_bin,
    X_val,
    y_val_bin,
    device: torch.device,
    epochs=100,
    batch_size=64,
    patience=10,
    conv_channels=32,
    fc_units=128,
    dropout_rate=0.35,
    learning_rate=8e-4,
    weight_decay=5e-5,
):
    pin_mem = device.type == "cuda"
    X_train_t = torch.tensor(X_train, dtype=torch.float32).unsqueeze(1)
    y_train_t = torch.tensor(y_train_bin, dtype=torch.float32).unsqueeze(1)
    X_val_t = torch.tensor(X_val, dtype=torch.float32).unsqueeze(1)
    y_val_t = torch.tensor(y_val_bin, dtype=torch.float32).unsqueeze(1)

    train_loader = DataLoader(
        TensorDataset(X_train_t, y_train_t),
        batch_size=batch_size,
        shuffle=True,
        pin_memory=pin_mem,
        num_workers=0,
    )

    model = CNNModel(
        input_features=X_train.shape[1],
        conv_channels=conv_channels,
        fc_units=fc_units,
        dropout_rate=dropout_rate,
    ).to(device)
    criterion = nn.BCELoss()
    optimizer = optim.Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay)

    best_state = copy.deepcopy(model.state_dict())
    best_val_loss = float("inf")
    bad_epochs = 0

    for _ in range(epochs):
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


def tune_cnn_holdout(X_train_s, y_train_bin, X_val_s, y_val_bin, device: torch.device, seed: int, n_trials: int):
    def objective(trial):
        set_seed(seed + trial.number)
        params = {
            "conv_channels": trial.suggest_categorical("conv_channels", [16, 32, 48, 64]),
            "fc_units": trial.suggest_categorical("fc_units", [64, 128, 192, 256]),
            "dropout_rate": trial.suggest_float("dropout_rate", 0.1, 0.6),
            "learning_rate": trial.suggest_float("learning_rate", 1e-4, 3e-3, log=True),
            "weight_decay": trial.suggest_float("weight_decay", 1e-6, 1e-3, log=True),
            "batch_size": trial.suggest_categorical("batch_size", [32, 64, 128]),
        }
        model = train_cnn(
            X_train_s,
            y_train_bin,
            X_val_s,
            y_val_bin,
            device=device,
            epochs=50,
            batch_size=params["batch_size"],
            patience=7,
            conv_channels=params["conv_channels"],
            fc_units=params["fc_units"],
            dropout_rate=params["dropout_rate"],
            learning_rate=params["learning_rate"],
            weight_decay=params["weight_decay"],
        )
        p = predict_cnn_prob(model, X_val_s, device)
        return float(roc_auc_score(y_val_bin, p))

    study = optuna.create_study(direction="maximize")
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return study.best_params


def main():
    parser = argparse.ArgumentParser(description="7-model classification with company-level 7:2:1 split")
    parser.add_argument("--xlsx", type=str, default=None)
    parser.add_argument("--target-col", type=str, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--drop-year-feature", action="store_true")
    parser.add_argument("--tune-models", action="store_true")
    parser.add_argument("--lr-trials", type=int, default=20)
    parser.add_argument("--svm-trials", type=int, default=25)
    parser.add_argument("--knn-trials", type=int, default=20)
    parser.add_argument("--rf-trials", type=int, default=30)
    parser.add_argument("--xgb-trials", type=int, default=30)
    parser.add_argument("--bo-rf-trials", type=int, default=30)
    parser.add_argument("--cnn-trials", type=int, default=10)
    parser.add_argument("--cnn-epochs", type=int, default=100)
    parser.add_argument("--device", type=str, default="auto", choices=["auto", "cpu", "cuda"])
    parser.add_argument("--out-prefix", type=str, default="npq_7models_company_721")
    args = parser.parse_args()

    set_seed(args.seed)
    device = resolve_device(args.device)

    if args.xlsx is None:
        xlsx_files = list(Path(".").glob("*.xlsx"))
        if not xlsx_files:
            raise FileNotFoundError("No .xlsx file found.")
        xlsx = xlsx_files[0]
    else:
        xlsx = Path(args.xlsx)

    df, stock_col, target_col, feat_cols = load_and_clean(
        xlsx, drop_year_feature=args.drop_year_feature, target_name=args.target_col
    )
    tr, te, va, used_seed = find_valid_split(df, stock_col, target_col, args.seed)

    X_train_df = tr[feat_cols]
    X_test_df = te[feat_cols]
    X_val_df = va[feat_cols]
    y_train = tr[target_col].values
    y_test = te[target_col].values
    y_val = va[target_col].values

    imputer = SimpleImputer(strategy="median")
    X_train = imputer.fit_transform(X_train_df.values)
    X_test = imputer.transform(X_test_df.values)
    X_val = imputer.transform(X_val_df.values)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)
    X_val_s = scaler.transform(X_val)

    y_train_bin = to_binary(y_train, pos_label=2)
    y_test_bin = to_binary(y_test, pos_label=2)
    y_val_bin = to_binary(y_val, pos_label=2)
    xgb_scale_pos_weight = float((y_train_bin == 0).sum() / max((y_train_bin == 1).sum(), 1))

    print(f"Device: {device}")
    print(f"Rows train/test/val: {len(y_train)}/{len(y_test)}/{len(y_val)}")
    print(f"Firms train/test/val: {tr[stock_col].nunique()}/{te[stock_col].nunique()}/{va[stock_col].nunique()}")
    print(f"Seed for split: {used_seed}")
    print(f"Feature count: {len(feat_cols)}")

    # defaults
    lr_params = {"C": 1.0}
    svm_params = {"C": 4.0, "gamma": "scale"}
    knn_params = {"n_neighbors": 15, "weights": "distance", "p": 2}
    rf_params = {
        "n_estimators": 900,
        "max_features": "sqrt",
        "min_samples_leaf": 1,
        "min_samples_split": 2,
        "max_depth": None,
        "n_jobs": args.n_jobs,
        "random_state": args.seed,
    }
    xgb_params = {
        "n_estimators": 1000,
        "max_depth": 6,
        "learning_rate": 0.03,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "reg_lambda": 2.0,
        "reg_alpha": 1e-3,
        "scale_pos_weight": xgb_scale_pos_weight,
        "objective": "binary:logistic",
        "eval_metric": "auc",
        "random_state": args.seed,
        "n_jobs": args.n_jobs,
        "tree_method": "hist",
        "device": "cuda" if device.type == "cuda" else "cpu",
    }
    cnn_params = {
        "conv_channels": 32,
        "fc_units": 128,
        "dropout_rate": 0.35,
        "learning_rate": 8e-4,
        "weight_decay": 5e-5,
        "batch_size": 64,
    }

    print("Tuning BO-RF...")
    bo_rf_params = tune_bo_rf(
        X_train,
        y_train_bin,
        groups=tr[stock_col].astype(str).values,
        seed=args.seed,
        n_trials=args.bo_rf_trials,
        n_jobs=args.n_jobs,
    )
    print("BO-RF params:", bo_rf_params)

    if args.tune_models:
        print("Tuning LR/SVM/KNN/RF/XGB/CNN...")
        groups_train = tr[stock_col].astype(str).values
        lr_params = tune_lr(X_train, y_train_bin, groups_train, args.seed, args.lr_trials)
        svm_params = tune_svm(X_train, y_train_bin, groups_train, args.seed, args.svm_trials)
        knn_params = tune_knn(X_train, y_train_bin, groups_train, args.seed, args.knn_trials)
        rf_params = tune_rf(X_train, y_train_bin, groups_train, args.seed, args.rf_trials, args.n_jobs)
        xgb_params = tune_xgb(X_train, y_train_bin, groups_train, args.seed, args.xgb_trials, args.n_jobs, device)
        cnn_params = tune_cnn_holdout(X_train_s, y_train_bin, X_val_s, y_val_bin, device, args.seed, args.cnn_trials)
        print("LR params:", lr_params)
        print("SVM params:", svm_params)
        print("KNN params:", knn_params)
        print("RF params:", rf_params)
        print("XGB params tuned.")
        print("CNN params:", cnn_params)

    # Always derive the imbalance weight from the training subset only. This
    # also restores it if tune_xgb returned a fresh parameter dictionary.
    xgb_params["scale_pos_weight"] = xgb_scale_pos_weight
    print(f"XGBoost scale_pos_weight: {xgb_scale_pos_weight:.6f}")

    results = []

    # LR
    lr = LogisticRegression(C=lr_params["C"], max_iter=5000, class_weight="balanced")
    lr.fit(X_train_s, y_train_bin)
    p_val = lr.predict_proba(X_val_s)[:, 1]
    p_test = lr.predict_proba(X_test_s)[:, 1]
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "LR", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    # SVM
    svm = SVC(
        C=svm_params["C"],
        gamma=svm_params["gamma"],
        probability=True,
        class_weight="balanced",
        random_state=args.seed,
    )
    svm.fit(X_train_s, y_train_bin)
    p_val = svm.predict_proba(X_val_s)[:, 1]
    p_test = svm.predict_proba(X_test_s)[:, 1]
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "SVM", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    # KNN
    knn = KNeighborsClassifier(
        n_neighbors=knn_params["n_neighbors"],
        weights=knn_params["weights"],
        p=knn_params["p"],
    )
    knn.fit(X_train_s, y_train_bin)
    p_val = knn.predict_proba(X_val_s)[:, 1]
    p_test = knn.predict_proba(X_test_s)[:, 1]
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "KNN", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    # RF
    rf = RandomForestClassifier(**rf_params)
    rf.fit(X_train, y_train_bin)
    p_val = rf.predict_proba(X_val)[:, 1]
    p_test = rf.predict_proba(X_test)[:, 1]
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "RF", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    # BO-RF
    borf = RandomForestClassifier(**bo_rf_params)
    borf.fit(X_train, y_train_bin)
    p_val = borf.predict_proba(X_val)[:, 1]
    p_test = borf.predict_proba(X_test)[:, 1]
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "BO-RF", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    # XGBoost
    xgb = XGBClassifier(**xgb_params)
    xgb.fit(X_train, y_train_bin, verbose=False)
    p_val = xgb.predict_proba(X_val)[:, 1]
    p_test = xgb.predict_proba(X_test)[:, 1]
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "XGBoost", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    # CNN
    cnn = train_cnn(
        X_train_s,
        y_train_bin,
        X_val_s,
        y_val_bin,
        device=device,
        epochs=args.cnn_epochs,
        batch_size=cnn_params["batch_size"],
        patience=10,
        conv_channels=cnn_params["conv_channels"],
        fc_units=cnn_params["fc_units"],
        dropout_rate=cnn_params["dropout_rate"],
        learning_rate=cnn_params["learning_rate"],
        weight_decay=cnn_params["weight_decay"],
    )
    p_val = predict_cnn_prob(cnn, X_val_s, device)
    p_test = predict_cnn_prob(cnn, X_test_s, device)
    t = find_best_threshold(y_val, p_val, 2)
    m_test = evaluate_prob_metrics(y_test, p_test, 2, t)
    m_val = evaluate_prob_metrics(y_val, p_val, 2, t)
    results.append({"Model": "CNN", "Threshold": t, **{f"Test_{k}": v for k, v in m_test.items()}, **{f"Val_{k}": v for k, v in m_val.items()}})

    out_df = pd.DataFrame(results)
    out_df = out_df.sort_values("Test_AUC", ascending=False).reset_index(drop=True)

    split_info = pd.DataFrame(
        [
            {"Item": "file", "Value": str(xlsx.name)},
            {"Item": "split_rule", "Value": "company_level_7:2:1"},
            {"Item": "drop_year_feature", "Value": str(args.drop_year_feature)},
            {"Item": "tune_models", "Value": str(args.tune_models)},
            {"Item": "seed_used", "Value": str(used_seed)},
            {"Item": "rows_train", "Value": str(len(tr))},
            {"Item": "rows_test", "Value": str(len(te))},
            {"Item": "rows_val", "Value": str(len(va))},
            {"Item": "firms_train", "Value": str(tr[stock_col].nunique())},
            {"Item": "firms_test", "Value": str(te[stock_col].nunique())},
            {"Item": "firms_val", "Value": str(va[stock_col].nunique())},
            {"Item": "target", "Value": target_col},
        ]
    )

    out_csv = Path(f"{args.out_prefix}_summary.csv")
    out_info_csv = Path(f"{args.out_prefix}_split_info.csv")
    out_df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    split_info.to_csv(out_info_csv, index=False, encoding="utf-8-sig")

    print("Done.")
    print(f"Saved summary: {out_csv.name}")
    print(f"Saved split info: {out_info_csv.name}")


if __name__ == "__main__":
    main()
