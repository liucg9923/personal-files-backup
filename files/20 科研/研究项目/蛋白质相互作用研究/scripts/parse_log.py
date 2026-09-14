"""解析 Prompt-DDG 训练日志并提取关键指标 + 画图"""
import sys
import re
import argparse
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ANSI = re.compile(r"\x1b\[[0-9;]*m")

PRE_RE = re.compile(
    r"(?P<ts>\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}).*\[pretrain\]\s+Epoch\s+(?P<epoch>\d+)\s+\|\s+Train Loss:\s+(?P<loss>[\d.eE+-]+)\s+\|\s+(?P<l1>[\d.eE+-]+)\s+(?P<l2>[\d.eE+-]+)\s+(?P<l3>[\d.eE+-]+)\s+(?P<l4>[\d.eE+-]+)"
)
TRAIN_RE = re.compile(
    r"(?P<ts>\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}).*\[train\]\s+Epoch\s+(?P<epoch>\d+)\s+Fold\s+(?P<fold>\d+)\s+\|\s+Loss\s+(?P<loss>[\d.eE+-]+)"
)
VAL_RE = re.compile(
    r"(?P<ts>\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}).*\[val\]\s+A-Pea\s+(?P<apea>[\d.eE+-]+)\s+A-Spe\s+(?P<aspe>[\d.eE+-]+)\s+\|\s+RMSE\s+(?P<rmse>[\d.eE+-]+)\s+MAE\s+(?P<mae>[\d.eE+-]+)\s+AUROC\s+(?P<auroc>[\d.eE+-]+)\s+\|\s+P-Pea\s+(?P<ppea>[\d.eE+-]+)\s+P-Spe\s+(?P<pspe>[\d.eE+-]+)"
)


def parse_log(path: Path):
    pre, train, val = [], [], []
    with path.open() as f:
        for raw in f:
            line = ANSI.sub("", raw)
            m = PRE_RE.search(line)
            if m:
                pre.append(m.groupdict())
                continue
            m = TRAIN_RE.search(line)
            if m:
                train.append(m.groupdict())
                continue
            m = VAL_RE.search(line)
            if m:
                val.append(m.groupdict())
    return pd.DataFrame(pre), pd.DataFrame(train), pd.DataFrame(val)


def make_plots(pre_df, train_df, val_df, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    if not pre_df.empty:
        pre_df = pre_df.astype({"epoch": int, "loss": float})
        plt.figure(figsize=(7, 4))
        plt.plot(pre_df["epoch"], pre_df["loss"], marker="o")
        plt.xlabel("Pretrain Epoch")
        plt.ylabel("VAE Total Loss")
        plt.title("Codebook Pretrain Loss")
        plt.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(out_dir / "pretrain_loss.png", dpi=140)
        plt.close()
    if not train_df.empty:
        train_df = train_df.astype({"epoch": int, "fold": int, "loss": float})
        plt.figure(figsize=(7, 4))
        for fold, sub in train_df.groupby("fold"):
            plt.plot(sub["epoch"], sub["loss"], label=f"fold {fold}", alpha=0.7)
        plt.xlabel("Train Epoch")
        plt.ylabel("DDG Loss")
        plt.title("Cross-Validation Train Loss")
        plt.legend()
        plt.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(out_dir / "train_loss.png", dpi=140)
        plt.close()
    if not val_df.empty:
        for col in ["apea", "aspe", "ppea", "pspe", "rmse", "mae", "auroc"]:
            val_df[col] = val_df[col].astype(float)
        val_df = val_df.reset_index(drop=True)
        val_df["val_idx"] = range(1, len(val_df) + 1)
        fig, axes = plt.subplots(1, 2, figsize=(12, 4))
        axes[0].plot(val_df["val_idx"], val_df["apea"], "o-", label="overall Pearson")
        axes[0].plot(val_df["val_idx"], val_df["ppea"], "s--", label="per-complex Pearson")
        axes[0].set_title("Validation Pearson")
        axes[0].set_xlabel("Validation #")
        axes[0].grid(alpha=0.3)
        axes[0].legend()
        axes[1].plot(val_df["val_idx"], val_df["rmse"], "o-", label="RMSE")
        axes[1].plot(val_df["val_idx"], val_df["mae"], "s--", label="MAE")
        axes[1].set_title("Validation RMSE/MAE")
        axes[1].set_xlabel("Validation #")
        axes[1].grid(alpha=0.3)
        axes[1].legend()
        plt.tight_layout()
        plt.savefig(out_dir / "val_metrics.png", dpi=140)
        plt.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_path")
    ap.add_argument("--out", default=None, help="Output directory for plots/CSVs")
    args = ap.parse_args()
    log_path = Path(args.log_path)
    out_dir = Path(args.out) if args.out else log_path.parent / (log_path.stem + "_parsed")
    pre_df, train_df, val_df = parse_log(log_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    pre_df.to_csv(out_dir / "pretrain.csv", index=False)
    train_df.to_csv(out_dir / "train.csv", index=False)
    val_df.to_csv(out_dir / "val.csv", index=False)
    make_plots(pre_df, train_df, val_df, out_dir)
    print(f"[parse_log] pretrain rows={len(pre_df)}  train rows={len(train_df)}  val rows={len(val_df)}")
    print(f"[parse_log] outputs at: {out_dir}")
    if not val_df.empty:
        print("\n=== Validation summary (last row) ===")
        last = val_df.iloc[-1]
        for col in ["apea", "aspe", "ppea", "pspe", "rmse", "mae", "auroc"]:
            print(f"  {col:>6s}: {float(last[col]):.4f}")


if __name__ == "__main__":
    main()
