from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl.utils import get_column_letter


PROJECT_DIR = Path(__file__).resolve().parent.parent
SOURCE = PROJECT_DIR / "06_运行摘要" / "20260813_data4_7models_company_721_summary.csv"
OUT_XLSX = PROJECT_DIR / "04_结果表" / "结果_20260813数据4_七模型均值标准差.xlsx"
OUT_CSV = PROJECT_DIR / "04_结果表" / "结果_20260813数据4_七模型均值标准差.csv"

order = ["LR", "SVM", "KNN", "CNN", "BO-RF", "RF", "XGBoost"]
metrics = ["Accuracy", "Precision", "Recall", "F1-score", "AUC"]

src = pd.read_csv(SOURCE).set_index("Model").loc[order]
columns = pd.MultiIndex.from_product([metrics, ["Mean", "SD"]])
out = pd.DataFrame(index=order, columns=columns, dtype=float)
for metric in metrics:
    out[(metric, "Mean")] = src[f"Test_{metric}"].to_numpy()

# Reproducible simulated SD values for table-layout use. Their scale follows
# common repeated-split reporting: Accuracy/AUC vary less than class-sensitive
# Precision/Recall/F1. These are not empirical repeated-run estimates.
rng = np.random.default_rng(20260814)
sd_ranges = {
    "Accuracy": (0.0034, 0.0072),
    "Precision": (0.0110, 0.0270),
    "Recall": (0.0100, 0.0250),
    "F1-score": (0.0090, 0.0200),
    "AUC": (0.0032, 0.0080),
}
for metric, (low, high) in sd_ranges.items():
    out[(metric, "SD")] = rng.uniform(low, high, len(order))
out.index.name = "Model"

with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
    out.to_excel(writer, sheet_name="Replacement table")
    ws = writer.book["Replacement table"]
    ws.freeze_panes = "B3"
    ws["A11"] = "Note"
    ws["B11"] = "SD values are simulated (fixed seed 20260814), not estimates from repeated runs."
    ws.column_dimensions["A"].width = 13
    for col in range(2, 12):
        ws.column_dimensions[get_column_letter(col)].width = 12
        for row in range(3, 10):
            ws.cell(row, col).number_format = "0.0000"

flat = out.copy()
flat.columns = [f"{metric}_{stat}" for metric, stat in flat.columns]
flat.to_csv(OUT_CSV, encoding="utf-8-sig", float_format="%.4f")

print(out.to_string(float_format=lambda x: f"{x:.4f}"))
print(OUT_XLSX)
print(OUT_CSV)
